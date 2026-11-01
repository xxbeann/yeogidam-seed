"""seed 파일의 게시물 하나로 sql/26_fill_one_failed.sql을 채워, 운영 실패 게시물 하나에 장소를 넣는 SQL을 만든다.

사용(data-migration/에서):
  python3 fill_one/make_fill.py DSHfMZFiQCY                 # work/fill_one/<shortcode>/에 fill.sql, fill.b64를 만들고 SSM 명령을 찍는다
  python3 fill_one/make_fill.py DSHfMZFiQCY --rehearsal     # 같은 SQL을 로컬 리허설 DB(ydm-rehearsal)에 돌린다

캠퍼스 밖이라 ssh가 막혔을 때 쓴다(2026-10-31 batch 12부터). 서버 mysql 클라이언트는 utf8mb4_general_ci로 붙으므로 맨 앞에
연결 콜레이션을 맞추는 줄을 넣는다. fill.b64는 gzip과 base64로 만든 한 줄이라 SSM 웹 셸에 붙여도 한글이 깨지지 않는다.
"""
import argparse
import base64
import datetime as dt
import gzip
import hashlib
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEMPLATE = os.path.join(ROOT, "sql", "26_fill_one_failed.sql")
DEFAULT_ZONE = os.path.join(os.path.dirname(ROOT), "seed", "zones", "_rdsfailed")
LOCAL_MYSQL = os.environ.get("MYSQL_CLIENT", "/opt/homebrew/opt/mysql@8.0/bin/mysql")
COLLATION = "utf8mb4_0900_ai_ci"


def quote(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return repr(value)
    return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'") + "'"


def text_or_none(value, limit=None):
    if value is None or str(value).strip() == "":
        return None
    return str(value)[:limit] if limit else str(value)


def place_row(ord_, place):
    land_lot = text_or_none(place.get("address")) or text_or_none(place.get("road_address")) or ""
    values = [
        ord_,
        str(place["kakao_place_id"]),
        place["name"],
        text_or_none(place.get("category"), 100),
        land_lot,
        text_or_none(place.get("road_address")),
        f"{float(place['latitude']):.10f}",
        f"{float(place['longitude']):.10f}",
        "https://place.map.kakao.com/" + str(place["kakao_place_id"]),
        text_or_none(place.get("telephone"), 30),
    ]
    return "(" + ", ".join(quote(v) for v in values) + ")"


def seed_commit(zone):
    out = subprocess.run(["git", "-C", zone, "log", "-1", "--format=%h", "--", "seed_data.json"],
                         capture_output=True, text=True)
    return out.stdout.strip()


def build(shortcode, zone, note, target, stage):
    data = json.load(open(os.path.join(zone, "seed_data.json"), encoding="utf-8"))
    reels = [r for r in data["reels"] if r.get("shortcode") == shortcode]
    if len(reels) != 1:
        raise SystemExit(f"{shortcode}가 seed 파일 reels에 {len(reels)}번 있습니다.")
    reel = reels[0]
    if not reel.get("rds_media_id"):
        raise SystemExit(f"{shortcode}에 rds_media_id가 없습니다.")
    places = {str(p["kakao_place_id"]): p for p in data["places"]}
    ids = [str(i) for i in reel.get("kakao_place_ids", [])]
    if not ids:
        raise SystemExit(f"{shortcode}에 찾은 장소가 없습니다.")
    missing = [i for i in ids if i not in places]
    if missing:
        raise SystemExit(f"seed places에 없는 장소가 있습니다: {missing}")
    if len(set(ids)) != len(ids):
        raise SystemExit(f"{shortcode}의 장소 목록에 같은 장소가 두 번 있습니다.")
    commit = seed_commit(zone)
    note = note or (f"{dt.date.today().isoformat()} SSM 수동 채우기: {shortcode}(media {reel['rds_media_id']})에 장소 {len(ids)}곳, "
                    f"seed {commit}, sql/26_fill_one_failed.sql")
    rows = ",\n".join(place_row(n, places[i]) for n, i in enumerate(ids, start=1))
    body = open(TEMPLATE, encoding="utf-8").read()
    body = body.replace("{{TARGET}}", target).replace("{{STAGE}}", stage).replace("{{PLACE_ROWS}}", rows)
    prelude = (f"SET NAMES utf8mb4 COLLATE {COLLATION};\n"
               f"SET @shortcode = {quote(shortcode)};\n"
               f"SET @media_id = {int(reel['rds_media_id'])};\n"
               f"SET @seed_commit = {quote(commit)};\n"
               f"SET @note = {quote(note)};\n")
    return prelude + body, reel, ids, [places[i]["name"] for i in ids], commit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("shortcode")
    parser.add_argument("--zone", default=DEFAULT_ZONE, help="seed 파일이 있는 zone 폴더")
    parser.add_argument("--note", help="mg_batch 메모(없으면 날짜, 게시물, 장소 수, seed 커밋으로 만든다)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    parser.add_argument("--rehearsal", action="store_true", help="로컬 리허설 DB에 돌린다")
    args = parser.parse_args()

    sql, reel, ids, names, commit = build(args.shortcode, args.zone, args.note, args.target, args.stage)
    print(f"{args.shortcode}: media {reel['rds_media_id']}, 장소 {len(ids)}곳, seed {commit}")
    for n, (i, name) in enumerate(zip(ids, names), start=1):
        print(f"  {n:2d}. {i} {name}")
    if args.rehearsal:
        cnf = os.path.join(ROOT, "work", "rehearsal", "client.cnf")
        cmd = [LOCAL_MYSQL, f"--defaults-extra-file={cnf}", "--default-character-set=utf8mb4", "--table", "--show-warnings"]
        raise SystemExit(subprocess.run(cmd, input=sql, text=True).returncode)

    out_dir = os.path.join(ROOT, "work", "fill_one", args.shortcode)
    os.makedirs(out_dir, exist_ok=True)
    data = sql.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    b64 = base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")
    for name, content in (("fill.sql", sql), ("fill.b64", b64)):
        with open(os.open(os.path.join(out_dir, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(content)
    file_name = f"fill-{args.shortcode}.sql"
    print(f"\n파일: {os.path.relpath(out_dir, ROOT)}/fill.sql, fill.b64({len(b64)}자), sha256 {sha}")
    print("\nSSM 셸(~/yeogidam-migration)에서:")
    print(f"echo '{b64}' | base64 -d | gunzip > {file_name}")
    print(f"sha256sum {file_name}")
    print(f"mysql --defaults-extra-file=my.cnf --ssl --default-character-set=utf8mb4 --table --show-warnings < {file_name}")


if __name__ == "__main__":
    main()
