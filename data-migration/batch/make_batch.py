"""데이터 클렌징 batch 하나를 만든다. seed의 회차(round) 하나나 고른 게시물들을 운영 실패 게시물에 채우는 SQL이고, 몇 개를 넣든 batch 하나다.

사용(data-migration/에서):
  python3 batch/make_batch.py --round 2026-11-01            # 그 회차에서 장소를 찾은 게시물을 모두 batch 하나로 만든다
  python3 batch/make_batch.py DSHfMZFiQCY DfEwP0iAQF8        # 고른 게시물만 batch 하나로 만든다
  python3 batch/make_batch.py --round 2026-11-01 --rehearsal # 같은 SQL을 로컬 리허설 DB(ydm-rehearsal)에 돌린다
  python3 batch/make_batch.py --rollback 13                  # batch 13을 되돌리는 SQL을 만든다(sql/40_rollback.sql)

결과는 work/batch/<이름>/batch.sql과 batch.b64(gzip과 base64 한 줄)이고, 서버(ssh나 AWS 콘솔 Session Manager)에 붙여 넣을 명령을 찍는다.
2026-11-01 정콩 결정: 데이터 클렌징으로 운영에 넣는 일은 한 번에 batch 하나로 넣고 batch 번호로 관리한다. 서버 mysql 클라이언트는
utf8mb4_general_ci로 붙으므로 맨 앞에 연결 콜레이션을 맞추는 줄을 넣는다.
"""
import argparse
import base64
import datetime as dt
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import run_sql  # noqa: E402

TEMPLATE = os.path.join(ROOT, "sql", "26_fill_batch.sql")
ROLLBACK = os.path.join(ROOT, "sql", "40_rollback.sql")
DEFAULT_ZONE = os.path.join(os.path.dirname(ROOT), "seed", "zones", "_rdsfailed")
LOCAL_MYSQL = os.environ.get("MYSQL_CLIENT", "/opt/homebrew/opt/mysql@8.0/bin/mysql")
COLLATION = "utf8mb4_0900_ai_ci"
SECTION = re.compile(r"^-- ==== (head|check|begin|apply|tail) ====$", re.M)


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


def place_row(media_id, ord_, place):
    land_lot = text_or_none(place.get("address")) or text_or_none(place.get("road_address")) or ""
    values = [
        media_id,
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
    out = subprocess.run(["git", "-C", zone, "log", "-1", "--format=%h", "--", "seed_data.json"], capture_output=True, text=True)
    return out.stdout.strip()


def sections():
    parts = SECTION.split(open(TEMPLATE, encoding="utf-8").read())
    # parts: [머리 주석, 'head', 본문, 'check', 본문, ...]
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def pick_reels(data, shortcodes, round_):
    default_round = data.get("round")
    reels = data["reels"]
    if round_:
        picked = [r for r in reels if r.get("round", default_round) == round_ and r.get("kakao_place_ids")]
        if not picked:
            raise SystemExit(f"회차 {round_}에서 장소를 찾은 게시물이 없습니다.")
        return picked
    picked = []
    for code in shortcodes:
        found = [r for r in reels if r.get("shortcode") == code]
        if len(found) != 1:
            raise SystemExit(f"{code}가 seed 파일 reels에 {len(found)}번 있습니다.")
        if not found[0].get("kakao_place_ids"):
            raise SystemExit(f"{code}에는 찾은 장소가 없습니다(실패로 둔 게시물입니다).")
        picked.append(found[0])
    return picked


def build_fill(args):
    data = json.load(open(os.path.join(args.zone, "seed_data.json"), encoding="utf-8"))
    reels = pick_reels(data, args.shortcodes, args.round)
    places = {str(p["kakao_place_id"]): p for p in data["places"]}
    rows, listing = [], []
    for reel in reels:
        if not reel.get("rds_media_id"):
            raise SystemExit(f"{reel['shortcode']}에 rds_media_id가 없습니다.")
        ids = [str(i) for i in reel["kakao_place_ids"]]
        missing = [i for i in ids if i not in places]
        if missing:
            raise SystemExit(f"{reel['shortcode']}의 장소가 seed places에 없습니다: {missing}")
        if len(set(ids)) != len(ids):
            raise SystemExit(f"{reel['shortcode']}의 장소 목록에 같은 장소가 두 번 있습니다.")
        media_id = int(reel["rds_media_id"])
        rows += [place_row(media_id, n, places[i]) for n, i in enumerate(ids, start=1)]
        listing.append((reel["shortcode"], media_id, [places[i]["name"] for i in ids]))
    commit = seed_commit(args.zone)
    label = args.round or (listing[0][0] + (f"-and-{len(listing) - 1}" if len(listing) > 1 else ""))
    note = args.note or (f"{dt.date.today().isoformat()} 데이터 클렌징 batch: "
                         + (f"회차 {args.round}, " if args.round else "")
                         + f"게시물 {len(listing)}개({', '.join(code for code, _, _ in listing)}), "
                         + f"seed {commit or '없음'}, sql/26_fill_batch.sql")
    part = sections()

    def fill(text):
        return text.replace("{{TARGET}}", args.target).replace("{{STAGE}}", args.stage)

    def per_media(code, media_id):
        return f"SET @shortcode = {quote(code)};\nSET @media_id = {media_id};\n"

    sql = (f"SET NAMES utf8mb4 COLLATE {COLLATION};\n"
           f"SET @seed_commit = {quote(commit)};\n"
           f"SET @note = {quote(note)};\n"
           + fill(part["head"]).replace("{{PLACE_ROWS}}", ",\n".join(rows))
           + "".join(per_media(code, mid) + fill(part["check"]) for code, mid, _ in listing)
           + fill(part["begin"])
           + "".join(per_media(code, mid) + fill(part["apply"]) for code, mid, _ in listing)
           + fill(part["tail"]))
    print(f"batch: 게시물 {len(listing)}개, 장소 {len(rows)}곳, seed {commit or '없음'}")
    for code, media_id, names in listing:
        print(f"  {code} (media {media_id}): {', '.join(names)}")
    return sql, label


def build_rollback(args):
    sql = run_sql.render(ROLLBACK, args.target, args.stage, COLLATION, "yeogidam_prewipe", [("batch", str(int(args.rollback)))])
    print(f"batch {args.rollback}을 되돌리는 SQL입니다. 더 늦은 batch가 남아 있으면 SQL이 확인 단계에서 멈추므로 늦은 batch부터 되돌립니다.")
    return sql, f"rollback-{int(args.rollback)}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("shortcodes", nargs="*", help="batch에 넣을 게시물 shortcode")
    parser.add_argument("--round", help="seed 회차(round). 그 회차에서 장소를 찾은 게시물을 모두 넣는다")
    parser.add_argument("--rollback", type=int, help="되돌릴 batch 번호")
    parser.add_argument("--zone", default=DEFAULT_ZONE, help="seed 파일이 있는 zone 폴더")
    parser.add_argument("--note", help="mg_batch 메모(없으면 날짜, 회차, 게시물, seed 커밋으로 만든다)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    parser.add_argument("--rehearsal", action="store_true", help="로컬 리허설 DB에 돌린다")
    args = parser.parse_args()
    if sum(bool(x) for x in (args.shortcodes, args.round, args.rollback is not None)) != 1:
        raise SystemExit("shortcode 목록, --round, --rollback 가운데 하나만 줍니다.")

    sql, label = build_rollback(args) if args.rollback is not None else build_fill(args)
    if args.rehearsal:
        cnf = os.path.join(ROOT, "work", "rehearsal", "client.cnf")
        cmd = [LOCAL_MYSQL, f"--defaults-extra-file={cnf}", "--default-character-set=utf8mb4", "--table", "--show-warnings"]
        raise SystemExit(subprocess.run(cmd, input=sql, text=True).returncode)

    out_dir = os.path.join(ROOT, "work", "batch", label)
    os.makedirs(out_dir, exist_ok=True)
    data = sql.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    b64 = base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")
    for name, content in (("batch.sql", sql), ("batch.b64", b64)):
        with open(os.open(os.path.join(out_dir, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(content)
    file_name = f"batch-{label}.sql"
    print(f"\n파일: {os.path.relpath(out_dir, ROOT)}/batch.sql, batch.b64({len(b64)}자), sha256 {sha}")
    print("\n서버 ~/yeogidam-migration에서(Session Manager면 먼저 sudo su - ec2-user):")
    print(f"echo '{b64}' | base64 -d | gunzip > {file_name}")
    print(f"sha256sum {file_name}")
    print(f"mysql --defaults-extra-file=my.cnf --ssl --default-character-set=utf8mb4 --table --show-warnings < {file_name}")


if __name__ == "__main__":
    main()
