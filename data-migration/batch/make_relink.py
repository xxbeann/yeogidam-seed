"""게시물에 잘못 붙은 장소를 옳은 장소로 바꾸는 SQL 하나를 만든다(2026-11-09 정콩 결정, sql/72_relink_places.sql).

사용(data-migration/에서):
  python3 batch/make_relink.py --file <seed-data 결과 파일> --fix relink_20261109
  python3 batch/make_relink.py --file <파일> --fix relink_test --rehearsal   # 로컬 리허설 DB(ydm-rehearsal)에 돌린다

결과는 work/batch/<fix>/batch.sql, preflight.sql(확인과 미리 보기, 작업용 DB의 rl_* 표만 씀), batch.b64(gzip과 base64 한 줄)이다.
바꾸거나 지운 행의 원래 값은 작업용 DB의 mg_fix_backup(fix = --fix)에 남는다. 옳은 장소의 영업시간과 메뉴는 make_batch.py와 같은
#610 표기 검사(info_json)를 다시 거친다.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import subprocess

from make_batch import COLLATION, LOCAL_MYSQL, ROOT, SECTION, info_json, quote, text_or_none

TEMPLATE = os.path.join(ROOT, "sql", "72_relink_places.sql")


def sections():
    parts = SECTION.split(open(TEMPLATE, encoding="utf-8").read())
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def pick(item, *keys):
    for key in keys:
        if key in item:
            return item[key]
    return None


def relink_row(item):
    shortcode = pick(item, "shortcode")
    wrong = pick(item, "wrongPlaceId", "placeId", "wrong_place_id")
    if not isinstance(shortcode, str) or type(wrong) is not int:
        raise SystemExit(f"shortcode와 잘못 붙은 placeId가 필요합니다: {item}")
    correct = pick(item, "correct", "correctPlace", "correct_place")
    if not correct:
        return (shortcode, wrong) + (None,) * 10
    kakao_id = str(pick(correct, "kakao_place_id", "kakaoPlaceId"))
    if not kakao_id.isdigit():
        raise SystemExit(f"{shortcode}: 옳은 장소의 kakao_place_id가 틀렸습니다 {kakao_id}")
    name = pick(correct, "name")
    hours, menus = info_json({"kakao_place_id": kakao_id, "name": name,
                              "opening_hours": pick(correct, "opening_hours", "openingHours"), "menus": pick(correct, "menus")})
    road = text_or_none(pick(correct, "road_address", "roadAddress"))
    land = text_or_none(pick(correct, "address", "land_lot_address", "landLotAddress")) or road
    lat, lng = pick(correct, "latitude", "y"), pick(correct, "longitude", "x")
    return (shortcode, wrong, kakao_id, name, text_or_none(pick(correct, "category", "category_name"), 100), land, road,
            None if lat is None else f"{float(lat):.10f}", None if lng is None else f"{float(lng):.10f}",
            text_or_none(pick(correct, "telephone", "phone"), 30), hours, menus)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True, help="seed-data가 만든 옳은 장소 파일(JSON, items 목록이나 목록 자체)")
    parser.add_argument("--fix", required=True, help="mg_fix_backup에 남길 이름(한 번만 쓴다, 예: relink_20261109)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    parser.add_argument("--rehearsal", action="store_true", help="로컬 리허설 DB에 돌린다")
    args = parser.parse_args()

    data = json.load(open(args.file, encoding="utf-8"))
    items = data if isinstance(data, list) else pick(data, "items", "pairs", "links", "relinks")
    rows = [relink_row(item) for item in items]
    if not rows:
        raise SystemExit("바꿀 짝이 없습니다.")
    part = sections()

    def fill(text):
        return text.replace("{{TARGET}}", args.target).replace("{{STAGE}}", args.stage)

    values = ",\n".join("(" + ", ".join(quote(v) for v in row) + ")" for row in rows)
    head = (f"SET NAMES utf8mb4 COLLATE {COLLATION};\n"
            f"SET @fix = {quote(args.fix)};\n"
            + fill(part["head"]).replace("{{RELINK_ROWS}}", values))
    sql = head + fill(part["begin"]) + fill(part["apply"]) + fill(part["tail"])
    found = sum(1 for r in rows if r[2] is not None)
    print(f"연결 바꾸기: 짝 {len(rows)}개(옳은 장소를 찾은 짝 {found}, 못 찾은 짝 {len(rows) - found}), fix {args.fix}")

    if args.rehearsal:
        cnf = os.path.join(ROOT, "work", "rehearsal", "client.cnf")
        cmd = [LOCAL_MYSQL, f"--defaults-extra-file={cnf}", "--default-character-set=utf8mb4", "--table", "--show-warnings"]
        raise SystemExit(subprocess.run(cmd, input=sql, text=True).returncode)

    out_dir = os.path.join(ROOT, "work", "batch", args.fix)
    os.makedirs(out_dir, exist_ok=True)
    data_bytes = sql.encode("utf-8")
    sha = hashlib.sha256(data_bytes).hexdigest()
    b64 = base64.b64encode(gzip.compress(data_bytes, compresslevel=9, mtime=0)).decode("ascii")
    for name, content in (("batch.sql", sql), ("preflight.sql", head), ("batch.b64", b64)):
        with open(os.open(os.path.join(out_dir, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(content)
    print(f"\n파일: {os.path.relpath(out_dir, ROOT)}/batch.sql, preflight.sql, batch.b64({len(b64)}자), sha256 {sha}")
    print(f"서버 ~/yeogidam-migration에서 batch-{args.fix}.sql로 풀어 sha256을 맞춘 뒤 mysql로 돌린다(make_batch.py와 같다).")


if __name__ == "__main__":
    main()
