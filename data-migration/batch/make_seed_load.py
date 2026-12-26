"""새 시드 게시물을 운영에 넣고, 정한 회원의 공유와 보관으로 붙이는 batch 하나를 만든다(2026-11-19 정콩 지시, sql/29_load_seed.sql).

사용(data-migration/에서):
  python3 batch/make_seed_load.py --existing <운영 게시물 번호 파일> --member <회원 번호> --name expo-safety-1119
  python3 batch/make_seed_load.py --seed ../seed/zones/_expo/seed_data.json --round expo-jamsil-1119 --member <회원 번호> --name <이름>
  python3 batch/make_seed_load.py --seed <파일> --name <이름>      # 회원에게 붙이지 않고 SEEDED 게시물만 넣는다

--existing은 한 줄에 운영 게시물 번호 하나(첫 칸)를 적은 파일이고, 그 게시물은 장소를 건드리지 않고 공유만 붙인다.
--seed는 seed 회차 seed_data.json이다(reels의 shortcode, canonical_url, author_username, description, thumbnail_file,
kakao_place_ids와 places, 해외 장소는 google_places와 google_place_ids). 운영에 이미 있는 게시물은 SQL이 찾아 공유만 붙인다.
새 게시물의 표지 키는 yeogidam/prod/instagram-thumbnails/<shortcode>.webp이고, upload_thumbnails.py가 올린 기록
(work/upload/uploaded_keys.txt)에 있을 때만 넣는다. 올리지 않은 게시물은 표지 없이 들어가니 먼저 올린다.
표지를 만들거나 올린 기록이 없는 게시물이 있으면 멈추고, 일부러 넣을 때만 --allow-no-cover를 붙인다. 확인(preflight.sql)이 실패했거나
추출 중인 게시물 때문에 멈추면 걸린 게시물이 표로 나오니 --exclude로 빼고 다시 만든다.
새 카카오 장소의 사진은 카카오 대표 사진을 먼저 쓰고, 없으면 게시물 표지를 쓴다. 그래서 make_place_photos.py --seed <파일>을 먼저
돌리고, 넣기 직전에 --upload를 붙여 한 번 더 돌린다.
--thumbs-prepared를 주면 prepare_thumbnails.py가 만든 로컬 WebP(work/thumbs/<키>)가 있는 키도 넣는다. 정콩 확인 뒤 표지를
올리고 바로 넣을 때 쓰고, 넣기 전에 키가 모두 올린 기록에 있는지 다시 본다.
결과는 work/batch/<이름>/batch.sql, preflight.sql(확인과 미리 보기, 작업용 DB의 sl_* 표만 씀), batch.b64다.
되돌리기는 make_batch.py --rollback <batch 번호>(sql/40_rollback.sql)다.
"""
import argparse
import ast
import base64
import datetime as dt
import gzip
import hashlib
import json
import os
import subprocess

from make_batch import COLLATION, ROOT, SECTION, app_caption, google_place_row, place_refs, place_row, quote, text_or_none
from make_place_photos import photo_key

TEMPLATE = os.path.join(ROOT, "sql", "29_load_seed.sql")
THUMB_PREFIX = "yeogidam/prod/instagram-thumbnails/"


def sections():
    parts = SECTION.split(open(TEMPLATE, encoding="utf-8").read())
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def uploaded_keys(prepared=False):
    path = os.path.join(ROOT, "work", "upload", "uploaded_keys.txt")
    keys = set(open(path, encoding="utf-8").read().split()) if os.path.exists(path) else set()
    if prepared:
        base = os.path.join(ROOT, "work", "thumbs")
        for folder, _, files in os.walk(os.path.join(base, THUMB_PREFIX.rstrip("/"))):
            keys |= {os.path.relpath(os.path.join(folder, f), base) for f in files if f.endswith(".webp")}
    return keys


def ids_list(value):
    """seed 회차는 장소 ID 목록을 목록이나 「['123']」 같은 글자로 적어서 둘 다 목록으로 바꾼다."""
    if isinstance(value, str):
        value = ast.literal_eval(value) if value.strip() else []
    return [str(v) for v in value or []]


def no_place_photo(place_ids):
    return {i for i in place_ids if photo_key(i) is None}


def seed_rows(path, round_, shortcodes, fetched, uploaded, exclude=()):
    data = json.load(open(path, encoding="utf-8"))
    places = {str(p["kakao_place_id"]): p for p in data.get("places") or []}
    google_places = {str(g["google_place_id"]): g for g in data.get("google_places") or []}
    reels = data["reels"]
    if round_:
        reels = [r for r in reels if r.get("round", data.get("round")) == round_]
        if not reels:
            raise SystemExit(f"회차 {round_}의 게시물이 seed 파일에 없습니다.")
    if shortcodes:
        reels = [r for r in reels if r["shortcode"] in shortcodes]
        missing = set(shortcodes) - {r["shortcode"] for r in reels}
        if missing:
            raise SystemExit(f"seed 파일에 없는 shortcode가 있습니다: {sorted(missing)}")
    if exclude:
        missing = set(exclude) - {r["shortcode"] for r in reels}
        if missing:
            raise SystemExit(f"--exclude에 적은 shortcode가 넣을 게시물에 없습니다: {sorted(missing)}")
        reels = [r for r in reels if r["shortcode"] not in exclude]
    reel_rows, place_rows, listing, no_thumb, kakao_ids = [], [], [], [], set()
    for reel in reels:
        reel = dict(reel, kakao_place_ids=ids_list(reel.get("kakao_place_ids")), google_place_ids=ids_list(reel.get("google_place_ids")))
        refs = place_refs(reel)
        if not refs:
            continue
        missing = [f"{p}:{i}" for p, i in refs if i not in (places if p == "KAKAO" else google_places)]
        if missing:
            raise SystemExit(f"{reel['shortcode']}의 장소가 seed places나 google_places에 없습니다: {missing}")
        if len(set(refs)) != len(refs):
            raise SystemExit(f"{reel['shortcode']}의 장소 목록에 같은 장소가 두 번 있습니다.")
        ord_ = len(reel_rows) + 1
        key = THUMB_PREFIX + reel["shortcode"] + ".webp"
        thumbnail = key if key in uploaded else None
        if thumbnail is None:
            no_thumb.append(reel["shortcode"])
        url = text_or_none(reel.get("canonical_url")) or f"https://www.instagram.com/p/{reel['shortcode']}/"
        reel_rows.append((ord_, reel["shortcode"], None, app_caption(reel.get("author_username"), reel.get("description")),
                          text_or_none(reel.get("author_username"), 100), thumbnail, url))
        names = []
        for slot, (provider, place_id) in enumerate(refs, start=1):
            if provider == "KAKAO":
                kakao_ids.add(place_id)
                place_rows.append(place_row(ord_, slot, places[place_id]))
                names.append(places[place_id]["name"])
            else:
                row, name = google_place_row(ord_, slot, google_places[place_id], fetched)
                place_rows.append(row)
                names.append(f"{name}(Google)")
        listing.append((reel["shortcode"], names))
    return reel_rows, place_rows, listing, no_thumb, kakao_ids


def existing_rows(path, start):
    ids = []
    for line in open(path, encoding="utf-8"):
        first = line.strip().split("\t")[0] if line.strip() else ""
        if first.isdigit():
            ids.append(int(first))
    if len(set(ids)) != len(ids):
        raise SystemExit("--existing 파일에 같은 게시물 번호가 두 번 있습니다.")
    return [(start + n, None, media_id, None, None, None, None) for n, media_id in enumerate(ids, start=1)]


def seed_commit(path):
    out = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(path)), "log", "-1", "--format=%h", "--",
                          os.path.basename(path)], capture_output=True, text=True)
    return out.stdout.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", help="seed 회차 seed_data.json")
    parser.add_argument("--round", help="seed 파일에서 이 회차(reel의 round 칸)의 게시물만 넣는다")
    parser.add_argument("--shortcodes", nargs="*", help="seed 파일에서 이 게시물만 넣는다")
    parser.add_argument("--exclude", nargs="*", default=[], help="seed 파일에서 이 게시물은 뺀다(확인이 멈추며 보여 준 게시물)")
    parser.add_argument("--allow-no-cover", action="store_true", help="표지를 만들거나 올린 기록이 없는 게시물도 넣는다")
    parser.add_argument("--existing", help="공유만 붙일 운영 게시물 번호 파일(한 줄에 하나)")
    parser.add_argument("--member", type=int, help="공유와 보관을 붙일 회원 번호(없으면 게시물만 넣는다)")
    parser.add_argument("--google", help="fetch_google_places.py가 만든 Places API 값 파일(seed에 Google 장소가 있을 때)")
    parser.add_argument("--thumbs-prepared", action="store_true", help="아직 올리지 않았어도 로컬 WebP가 있는 표지 키를 넣는다")
    parser.add_argument("--name", required=True, help="결과 폴더 이름(work/batch/<이름>)")
    parser.add_argument("--note", help="mg_batch 메모(없으면 날짜, 이름, 게시물 수, 회원, seed 커밋으로 만든다)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    args = parser.parse_args()
    if not args.seed and not args.existing:
        raise SystemExit("--seed나 --existing 가운데 하나는 줍니다.")

    fetched = json.load(open(args.google, encoding="utf-8"))["places"] if args.google else {}
    reel_rows, place_rows, listing, no_thumb, commit = [], [], [], [], ""
    if args.seed:
        uploaded = uploaded_keys(args.thumbs_prepared)
        reel_rows, place_rows, listing, no_thumb, place_ids = seed_rows(args.seed, args.round, args.shortcodes, fetched, uploaded,
                                                                        args.exclude)
        commit = seed_commit(args.seed)
    if args.existing:
        reel_rows += existing_rows(args.existing, len(reel_rows))
    if not reel_rows:
        raise SystemExit("넣을 게시물이 없습니다.")
    note = args.note or (f"{dt.date.today().isoformat()} 시드 적재 {args.name}: 게시물 {len(reel_rows)}개"
                         f"(seed {len(listing)}, 운영 게시물 번호 {len(reel_rows) - len(listing)}), "
                         f"회원 {'붙임' if args.member else '없음'}, seed {commit or '없음'}, sql/29_load_seed.sql")
    part = sections()

    def fill(text):
        return text.replace("{{TARGET}}", args.target).replace("{{STAGE}}", args.stage)

    def values(rows):
        return ",\n".join("(" + ", ".join(quote(v) for v in row) + ")" for row in rows)

    place_sql = ("INSERT INTO sl_place (reel_ord, slot, place_key, map_provider, external_place_id, country_code, expected_place_id, "
                 "name, category, land_lot_address, road_address, latitude, longitude, kakao_place_url, telephone, opening_hours, "
                 "menus, thumbnail_key)\nVALUES\n" + ",\n".join(place_rows) + ";") if place_rows else ""
    head = (f"SET NAMES utf8mb4 COLLATE {COLLATION};\n"
            f"SET @seed_commit = {quote(commit)};\n"
            f"SET @note = {quote(note)};\n"
            f"SET @member = {quote(args.member)};\n"
            + fill(part["head"]).replace("{{REEL_ROWS}}", values(reel_rows)).replace("{{PLACE_ROWS}}", place_sql))
    sql = head + fill(part["begin"]) + fill(part["apply"]) + fill(part["tail"])
    print(f"시드 적재: 게시물 {len(reel_rows)}개(seed {len(listing)}, 운영 게시물 번호 {len(reel_rows) - len(listing)}), "
          f"seed 장소 줄 {len(place_rows)}개, 회원 {'붙임' if args.member else '없음'}, seed {commit or '없음'}")
    for code, names in listing[:40]:
        print(f"  {code}: {', '.join(names)}")
    if len(listing) > 40:
        print(f"  ... 외 {len(listing) - 40}개")
    kakao = no_place_photo(place_ids) if args.seed else set()
    if kakao:
        print(f"알림: 카카오 대표 사진이 없는 seed 카카오 장소 {len(kakao)}곳은 운영에 없으면 게시물 표지로 들어갑니다"
              f"(사진을 받지 않았으면 make_place_photos.py --seed부터 돌립니다): {', '.join(sorted(kakao)[:10])}")
    if no_thumb:
        text = f"표지를 올린 기록이 없는 seed 게시물이 {len(no_thumb)}개 있습니다: {', '.join(no_thumb[:10])}"
        if not args.allow_no_cover:
            # 표지 없이 넣으면 게시물과 새 Google 장소가 사진 없이 남고, 넣은 뒤 채우는 도구가 없다(2026-12-26).
            raise SystemExit(f"멈춤: {text}\nprepare_thumbnails.py --only seed로 표지를 만들고 --thumbs-prepared를 붙입니다. "
                             "운영에 이미 있는 게시물이거나 표지 없이 넣기로 했으면 --allow-no-cover를 붙입니다.")
        print(f"알림: {text}. 운영에 없으면 표지 없이 들어갑니다.")

    out_dir = os.path.join(ROOT, "work", "batch", args.name)
    os.makedirs(out_dir, exist_ok=True)
    data = sql.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    b64 = base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")
    for name, content in (("batch.sql", sql), ("preflight.sql", head), ("batch.b64", b64)):
        with open(os.open(os.path.join(out_dir, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(content)
    print(f"\n파일: {os.path.relpath(out_dir, ROOT)}/batch.sql, preflight.sql, batch.b64({len(b64)}자), sha256 {sha}")


if __name__ == "__main__":
    main()
