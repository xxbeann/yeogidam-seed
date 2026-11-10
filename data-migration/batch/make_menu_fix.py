"""batch가 넣은 메뉴에 섞인 카카오맵 사진 메뉴판 항목이나 안내 문장을 seed-data가 바로잡은 값으로 바꾸는 SQL을 만든다(2026-11-09, sql/28_fix_place_menus.sql).

사용(data-migration/에서):
  python3 batch/make_menu_fix.py --batch 24 --fix menufix_20261109
  python3 batch/make_menu_fix.py --batch 24 --fix menufix_20261110 --file ../seed/zones/_placeinfo/menu_fixes_20261110.json
  python3 batch/make_menu_fix.py --batch 24 --fix menufix_test --rehearsal          # 로컬 리허설 DB(ydm-rehearsal)에 돌린다
  python3 batch/make_menu_fix.py --batch 24 --fix menufix_test --undo --rehearsal   # 되돌리기를 리허설 DB에 돌린다

입력은 seed zones/_placeinfo/menu_fixes_<날짜>.json(장소마다 placeId, kakaoPlaceId, menus_applied, menus_fixed, 있으면 source)이다.
source가 없거나 「batch <--batch 번호>」이면 batch 기록이 있는 장소로, 그 밖이면(연결 바꾸기로 넣은 새 장소 등) batch 기록이 없는 장소로
넘기고, SQL이 작업용 DB의 기록과 견줘 다르면 멈춘다. 두 메뉴 값은
make_batch.py와 같은 #610 표기 검사(info_json)를 다시 거친다. 결과는 work/batch/<fix>/batch.sql, preflight.sql(확인 부분만, 임시 표만 씀),
batch.b64(gzip과 base64 한 줄), undo.sql(되돌리기)이다. 서버에는 make_ssm_bundle.py로 묶어 보내도 된다.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import subprocess

from make_batch import COLLATION, LOCAL_MYSQL, ROOT, SECTION, info_json, quote

TEMPLATE = os.path.join(ROOT, "sql", "28_fix_place_menus.sql")
DEFAULT_FILE = os.path.join(os.path.dirname(ROOT), "seed", "zones", "_placeinfo", "menu_fixes_20261109.json")

# 바로잡은 메뉴(batch 기록이 있으면 지금 기록 값, 없으면 백업에 남긴 바로잡은 값) 그대로인 장소만 원래 메뉴로 되돌리고,
# batch 기록도 원래 값으로 되돌린다.
UNDO = """SET time_zone = '+00:00';
USE {{STAGE}};
SELECT IF((SELECT COUNT(*) FROM mg_fix_backup WHERE fix = @fix AND table_name = 'places') > 0, 'ok',
          (SELECT 'stop' UNION SELECT 'no backup for fix')) AS assert_backup;
START TRANSACTION;
UPDATE {{TARGET}}.places p
JOIN mg_fix_backup b ON b.fix = @fix AND b.table_name = 'places' AND b.row_id = p.id
LEFT JOIN mg_conv_place_info i ON i.batch_id = @batch AND i.place_id = p.id
SET p.menus = JSON_EXTRACT(b.payload, '$.menus')
WHERE IF(i.place_id IS NOT NULL, p.menus <=> i.menus,
         JSON_CONTAINS_PATH(b.payload, 'one', '$.menus_fixed')
         AND IF(JSON_TYPE(JSON_EXTRACT(b.payload, '$.menus_fixed')) = 'NULL', p.menus IS NULL,
                p.menus <=> JSON_EXTRACT(b.payload, '$.menus_fixed')));
UPDATE mg_conv_place_info i
JOIN mg_fix_backup b ON b.fix = @fix AND b.table_name = 'mg_conv_place_info' AND b.row_id = i.place_id
SET i.menus = JSON_EXTRACT(b.payload, '$.menus')
WHERE i.batch_id = @batch;
COMMIT;
SELECT b.row_id AS place_id, p.menus <=> JSON_EXTRACT(b.payload, '$.menus') AS restored
FROM mg_fix_backup b
JOIN {{TARGET}}.places p ON p.id = b.row_id
WHERE b.fix = @fix AND b.table_name = 'places'
ORDER BY b.row_id;
"""


def sections():
    parts = SECTION.split(open(TEMPLATE, encoding="utf-8").read())
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def load_rows(path, batch):
    data = json.load(open(path, encoding="utf-8"))
    rows, seen = [], set()
    for item in data["places"]:
        place_id, kakao_id = item["placeId"], str(item["kakaoPlaceId"])
        if type(place_id) is not int or place_id < 1 or not kakao_id.isdigit():
            raise SystemExit(f"placeId와 kakaoPlaceId가 틀렸습니다: {place_id}, {kakao_id}")
        if place_id in seen:
            raise SystemExit(f"placeId {place_id}가 두 번 있습니다.")
        seen.add(place_id)
        place = {"kakao_place_id": kakao_id, "name": f"place {place_id}", "opening_hours": None}
        applied = info_json({**place, "menus": item.get("menus_applied")})[1]
        fixed = info_json({**place, "menus": item.get("menus_fixed")})[1]
        if applied is None or applied == fixed:
            raise SystemExit(f"placeId {place_id}: menus_applied가 비었거나 menus_fixed와 같습니다.")
        source = item.get("source")
        rows.append((place_id, kakao_id, applied, fixed, 1 if source is None or source == f"batch {batch}" else 0))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=DEFAULT_FILE, help="seed-data가 만든 메뉴 바로잡기 파일")
    parser.add_argument("--batch", type=int, required=True, help="메뉴를 넣은 batch 번호(mg_conv_place_info 기록)")
    parser.add_argument("--fix", required=True, help="mg_fix_backup에 남길 이름(한 번만 쓴다, 예: menufix_20261109)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    parser.add_argument("--undo", action="store_true", help="--rehearsal과 함께 되돌리기를 돌린다")
    parser.add_argument("--rehearsal", action="store_true", help="로컬 리허설 DB에 돌린다")
    args = parser.parse_args()

    rows = load_rows(args.file, args.batch)
    part = sections()

    def fill(text):
        return text.replace("{{TARGET}}", args.target).replace("{{STAGE}}", args.stage)

    values = ",\n".join("(" + ", ".join(quote(v) for v in row) + ")" for row in rows)
    prefix = f"SET NAMES utf8mb4 COLLATE {COLLATION};\nSET @fix = {quote(args.fix)};\nSET @batch = {args.batch};\n"
    head = prefix + fill(part["head"]).replace("{{FIX_ROWS}}", values)
    sql = head + fill(part["begin"]) + fill(part["apply"]) + fill(part["tail"])
    undo = prefix + fill(UNDO)
    emptied = sum(1 for r in rows if r[3] is None)
    no_record = [r[0] for r in rows if not r[4]]
    print(f"메뉴 바로잡기: 장소 {len(rows)}곳(메뉴를 고침 {len(rows) - emptied}, 메뉴를 비움 {emptied}), batch {args.batch}, fix {args.fix}")
    if no_record:
        print(f"batch {args.batch} 기록이 없는 장소: {', '.join(map(str, no_record))}(지금 메뉴만 견준다)")

    if args.rehearsal:
        cnf = os.path.join(ROOT, "work", "rehearsal", "client.cnf")
        cmd = [LOCAL_MYSQL, f"--defaults-extra-file={cnf}", "--default-character-set=utf8mb4", "--table", "--show-warnings"]
        raise SystemExit(subprocess.run(cmd, input=undo if args.undo else sql, text=True).returncode)

    out_dir = os.path.join(ROOT, "work", "batch", args.fix)
    os.makedirs(out_dir, exist_ok=True)
    data = sql.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    b64 = base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")
    for name, content in (("batch.sql", sql), ("preflight.sql", head), ("batch.b64", b64), ("undo.sql", undo)):
        with open(os.open(os.path.join(out_dir, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(content)
    print(f"\n파일: {os.path.relpath(out_dir, ROOT)}/batch.sql, preflight.sql, batch.b64({len(b64)}자), undo.sql, sha256 {sha}")


if __name__ == "__main__":
    main()
