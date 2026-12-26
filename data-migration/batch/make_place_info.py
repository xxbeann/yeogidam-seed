"""운영 장소의 비어 있는 영업시간과 메뉴를 seed 결과 파일 값으로 채우는 batch 하나를 만든다(2026-11-09 정콩 지시).

사용(data-migration/에서):
  python3 batch/make_place_info.py                         # seed zones/_placeinfo/place_info_20261109.json으로 만든다
  python3 batch/make_place_info.py --file <seed 결과 파일>
  python3 batch/make_place_info.py --limit 5 --rehearsal   # 앞 5곳만 로컬 리허설 DB(ydm-rehearsal)에 돌린다
  python3 batch/make_batch.py --rollback 24                # 되돌리기는 batch와 같다(sql/40_rollback.sql)

결과는 work/batch/<이름>/batch.sql, preflight.sql(확인 부분만, 임시 표만 씀), batch.b64(gzip과 base64 한 줄)이다.
값은 make_batch.py와 같은 #610 표기 검사(info_json)를 다시 거치고, 운영에는 컬럼이 비어 있을 때만 채운다(sql/27_fill_place_info.sql).
"""
import argparse
import base64
import datetime as dt
import gzip
import hashlib
import json
import os
import subprocess

from make_batch import COLLATION, LOCAL_MYSQL, ROOT, SECTION, info_json, quote

TEMPLATE = os.path.join(ROOT, "sql", "27_fill_place_info.sql")
DEFAULT_FILE = os.path.join(os.path.dirname(ROOT), "seed", "zones", "_placeinfo", "place_info_20261109.json")


def seed_commit(path):
    out = subprocess.run(["git", "-C", os.path.dirname(path), "log", "-1", "--format=%h", "--", os.path.basename(path)],
                         capture_output=True, text=True)
    return out.stdout.strip()


def sections():
    parts = SECTION.split(open(TEMPLATE, encoding="utf-8").read())
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def load_rows(path, limit):
    data = json.load(open(path, encoding="utf-8"))
    rows, seen = [], set()
    for item in data["places"]:
        place_id, kakao_id = item["placeId"], str(item["kakaoPlaceId"])
        if type(place_id) is not int or place_id < 1 or not kakao_id.isdigit():
            raise SystemExit(f"placeId와 kakaoPlaceId가 틀렸습니다: {place_id}, {kakao_id}")
        if place_id in seen:
            raise SystemExit(f"placeId {place_id}가 두 번 있습니다.")
        seen.add(place_id)
        hours, menus = info_json({"kakao_place_id": kakao_id, "name": f"place {place_id}",
                                  "opening_hours": item.get("opening_hours"), "menus": item.get("menus")})
        if hours is None and menus is None:
            continue
        rows.append((place_id, kakao_id, hours, menus))
    return rows[:limit] if limit else rows


def build_sql(rows, commit, note, target="yeogidam", stage="yeogidam_migration"):
    """(확인 부분 SQL, 전체 SQL)을 만든다. 노트북과 서버의 넣기 문지기(server/gate.py)가 함께 쓴다."""
    part = sections()

    def fill(text):
        return text.replace("{{TARGET}}", target).replace("{{STAGE}}", stage)

    values = ",\n".join("(" + ", ".join(quote(v) for v in row) + ")" for row in rows)
    head = (f"SET NAMES utf8mb4 COLLATE {COLLATION};\n"
            f"SET @seed_commit = {quote(commit)};\n"
            f"SET @note = {quote(note)};\n"
            + fill(part["head"]).replace("{{INFO_ROWS}}", values))
    sql = head + fill(part["begin"]) + fill(part["apply"]) + fill(part["tail"])
    return head, sql


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=DEFAULT_FILE, help="seed-data가 만든 장소 영업시간과 메뉴 파일")
    parser.add_argument("--name", help="결과 폴더 이름(없으면 place-info-<파일 날짜>)")
    parser.add_argument("--limit", type=int, help="앞에서 이만큼만 넣는다(리허설용)")
    parser.add_argument("--note", help="mg_batch 메모(없으면 날짜, 파일, seed 커밋, 수로 만든다)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    parser.add_argument("--rehearsal", action="store_true", help="로컬 리허설 DB에 돌린다")
    args = parser.parse_args()

    rows = load_rows(args.file, args.limit)
    if not rows:
        raise SystemExit("넣을 값이 있는 장소가 없습니다.")
    commit = seed_commit(args.file)
    hours_n = sum(1 for r in rows if r[2] is not None)
    menus_n = sum(1 for r in rows if r[3] is not None)
    rel = os.path.relpath(args.file, os.path.dirname(ROOT))
    note = args.note or (f"{dt.date.today().isoformat()} 영업시간과 메뉴 채우기: {rel}, seed {commit or '없음'}, "
                         f"장소 {len(rows)}곳(영업시간 {hours_n}, 메뉴 {menus_n}), 비어 있는 컬럼만, sql/27_fill_place_info.sql")
    head, sql = build_sql(rows, commit, note, args.target, args.stage)
    print(f"영업시간과 메뉴 batch: 장소 {len(rows)}곳(영업시간 {hours_n}, 메뉴 {menus_n}), seed {commit or '없음'}")

    if args.rehearsal:
        cnf = os.path.join(ROOT, "work", "rehearsal", "client.cnf")
        cmd = [LOCAL_MYSQL, f"--defaults-extra-file={cnf}", "--default-character-set=utf8mb4", "--table", "--show-warnings"]
        raise SystemExit(subprocess.run(cmd, input=sql, text=True).returncode)

    label = args.name or "place-info-" + os.path.splitext(os.path.basename(args.file))[0].rsplit("_", 1)[-1]
    out_dir = os.path.join(ROOT, "work", "batch", label)
    os.makedirs(out_dir, exist_ok=True)
    data = sql.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    b64 = base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")
    for name, content in (("batch.sql", sql), ("preflight.sql", head), ("batch.b64", b64)):
        with open(os.open(os.path.join(out_dir, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(content)
    file_name = f"batch-{label}.sql"
    print(f"\n파일: {os.path.relpath(out_dir, ROOT)}/batch.sql, preflight.sql, batch.b64({len(b64)}자), sha256 {sha}")
    print("\n서버 ~/yeogidam-migration에서(Session Manager면 먼저 sudo su - ec2-user):")
    print(f"echo '<batch.b64>' | base64 -d | gunzip > {file_name}")
    print(f"sha256sum {file_name}")
    print(f"mysql --defaults-extra-file=my.cnf --ssl --default-character-set=utf8mb4 --table --show-warnings < {file_name}")


if __name__ == "__main__":
    main()
