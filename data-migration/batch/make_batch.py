"""데이터 클렌징 batch 하나를 만든다. seed의 회차(round) 하나나 고른 게시물들을 운영 실패 게시물에 채우는 SQL이고, 몇 개를 넣든 batch 하나다.

사용(data-migration/에서):
  python3 batch/make_batch.py --round 2026-11-01            # 그 회차에서 장소를 찾은 게시물을 모두 batch 하나로 만든다
  python3 batch/make_batch.py DSHfMZFiQCY DfEwP0iAQF8        # 고른 게시물만 batch 하나로 만든다
  python3 batch/make_batch.py --round 2026-11-01 --rehearsal # 같은 SQL을 로컬 리허설 DB(ydm-rehearsal)에 돌린다
  python3 batch/make_batch.py --rollback 13                  # batch 13을 되돌리는 SQL을 만든다(sql/40_rollback.sql)
  python3 batch/make_batch.py --round 2026-11-09 --skip-place-info  # 영업시간과 메뉴는 빼고 넣는다

결과는 work/batch/<이름>/batch.sql과 batch.b64(gzip과 base64 한 줄)이고, 서버(ssh나 AWS 콘솔 Session Manager)에 붙여 넣을 명령을 찍는다.
2026-11-01 정콩 결정: 데이터 클렌징으로 운영에 넣는 일은 한 번에 batch 하나로 넣고 batch 번호로 관리한다. 서버 mysql 클라이언트는
utf8mb4_general_ci로 붙으므로 맨 앞에 연결 콜레이션을 맞추는 줄을 넣는다.
seed 장소 항목의 opening_hours, menus(Flyway V6)는 조회 API PR #610 표기(2026-11-07 정콩 결정)인지 다시 보고 JSON으로 넣는다.
키가 없거나 null이면 넣지 않는다.
해외 장소(2026-11-19 정콩 지시)는 seed 파일 맨 위 google_places와 reel의 google_place_ids(섞이면 place_order)로 받고, 값은
fetch_google_places.py가 Places API에서 받은 파일을 --google로 넘겨 앱이 넣는 Google 장소와 같은 꼴로 넣는다.
  python3 batch/make_batch.py --round 2026-11-19-2 --google work/failed_1119_2/google_places.json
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
from make_place_photos import photo_key  # noqa: E402

TEMPLATE = os.path.join(ROOT, "sql", "26_fill_batch.sql")
ROLLBACK = os.path.join(ROOT, "sql", "40_rollback.sql")
DEFAULT_ZONE = os.path.join(os.path.dirname(ROOT), "seed", "zones", "_rdsfailed")
LOCAL_MYSQL = os.environ.get("MYSQL_CLIENT", "/opt/homebrew/opt/mysql@8.0/bin/mysql")
COLLATION = "utf8mb4_0900_ai_ci"
SECTION = re.compile(r"^-- ==== (head|check|begin|apply|tail) ====$", re.M)
DAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
CLOCK = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
MAX_PRICE = 2_147_483_647  # 앱 서버가 가격을 Integer로 읽는다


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


def info_json(place):
    """장소 항목의 영업시간과 메뉴를 #610 형식 JSON 글자로 바꾼다. 자정을 넘는 구간은 시작 요일에 적고(closesAt이 opensAt보다 이르면
    다음 날 닫음), 24:00은 closesAt에만 쓰며, 여는 시각과 닫는 시각이 같으면 안 된다. 요일 순서는 월요일부터 맞춘다."""
    where = f"{place['kakao_place_id']} {place['name']}"
    hours, menus = place.get("opening_hours"), place.get("menus")
    if hours is not None:
        if not isinstance(hours, list) or not hours or not all(isinstance(d, dict) for d in hours):
            raise SystemExit(f"{where}: opening_hours는 요일 목록이거나 null이어야 합니다.")
        days = [d.get("dayOfWeek") for d in hours]
        if any(d not in DAYS for d in days) or len(set(days)) != len(days):
            raise SystemExit(f"{where}: 요일 이름이 틀렸거나 겹칩니다 {days}")
        normalized = []
        for day in sorted(hours, key=lambda d: DAYS.index(d["dayOfWeek"])):
            periods = day.get("periods")
            if not isinstance(periods, list) or not all(isinstance(p, dict) for p in periods):
                raise SystemExit(f"{where}: {day['dayOfWeek']}의 periods는 목록이어야 합니다(휴무는 []).")
            for p in periods:
                opens, closes = p.get("opensAt"), p.get("closesAt")
                if not (isinstance(opens, str) and CLOCK.fullmatch(opens) and isinstance(closes, str)
                        and (CLOCK.fullmatch(closes) or closes == "24:00")) or opens == closes:
                    raise SystemExit(f"{where}: 시각은 HH:mm(24:00은 closesAt에만)이고 여는 시각과 닫는 시각이 달라야 합니다 {p}")
            normalized.append({"dayOfWeek": day["dayOfWeek"],
                               "periods": [{"opensAt": p["opensAt"], "closesAt": p["closesAt"]} for p in periods]})
        hours = normalized
    if menus is not None:
        if not isinstance(menus, list) or not menus or not all(isinstance(m, dict) for m in menus):
            raise SystemExit(f"{where}: menus는 메뉴 목록이거나 null이어야 합니다.")
        for m in menus:
            price = m.get("price")
            if not (isinstance(m.get("name"), str) and m["name"].strip()) \
                    or not (price is None or (type(price) is int and 0 <= price <= MAX_PRICE)):
                raise SystemExit(f"{where}: 메뉴는 이름과 0 이상의 정수 가격(모르면 null)이어야 합니다 {m}")
        menus = [{"name": m["name"].strip(), "price": m.get("price")} for m in menus]
    return tuple(None if v is None else json.dumps(v, ensure_ascii=False, separators=(",", ":")) for v in (hours, menus))


def place_row(media_id, ord_, place, skip_info=False):
    land_lot = text_or_none(place.get("address")) or text_or_none(place.get("road_address")) or ""
    values = [
        media_id,
        ord_,
        str(place["kakao_place_id"]),
        "KAKAO",
        str(place["kakao_place_id"]),
        "KR",
        None,
        place["name"],
        text_or_none(place.get("category"), 100),
        land_lot,
        text_or_none(place.get("road_address")),
        f"{float(place['latitude']):.10f}",
        f"{float(place['longitude']):.10f}",
        "https://place.map.kakao.com/" + str(place["kakao_place_id"]),
        text_or_none(place.get("telephone"), 30),
        *((None, None) if skip_info else info_json(place)),
        photo_key(place["kakao_place_id"]),
    ]
    return "(" + ", ".join(quote(v) for v in values) + ")"


def google_place_row(media_id, ord_, google, fetched):
    """Google 장소 한 줄. 장소 키는 'GOOGLE:<장소 ID>'다. 새 장소 값은 Places API에서 받은 앱과 같은 꼴을 쓰고, 가게가 아닌
    주소 장소는 seed-data가 적은 가게 이름을 쓴다. 운영에 있다고 본 장소(existing_place_id)는 SQL이 그 장소인지 확인만 하므로
    seed 값을 그대로 둔다. 앱처럼 전화번호, 영업시간, 메뉴는 넣지 않고 사진은 게시물 표지를 쓴다."""
    place_id = str(google["google_place_id"])
    existing = google.get("existing_place_id")
    if existing is not None:
        if type(existing) is not int:
            raise SystemExit(f"{place_id}: existing_place_id는 정수여야 합니다 {existing}")
        name, address, country = google.get("name"), google.get("address"), google.get("country_code")
        lat, lng, category = google.get("latitude"), google.get("longitude"), google.get("category")
    else:
        api = fetched.get(place_id)
        if api is None:
            raise SystemExit(f"{place_id}의 Places API 값이 --google 파일에 없습니다(fetch_google_places.py로 받아 주세요).")
        if api["id"] != place_id:
            raise SystemExit(f"{place_id}를 Places API가 {api['id']}로 돌려줬습니다. seed의 장소 ID를 바꾼 뒤 다시 만드세요.")
        name = api["name"] if api["establishment"] and not google.get("address_place") else google.get("name")
        address, country, lat, lng, category = api["address"], api["country"], api["latitude"], api["longitude"], api["category"]
    if not name or not address or lat is None or lng is None or not (isinstance(country, str) and len(country) == 2):
        raise SystemExit(f"{place_id}: Google 장소의 이름, 주소, 좌표, 나라가 필요합니다.")
    values = [media_id, ord_, "GOOGLE:" + place_id, "GOOGLE", place_id, country, existing, text_or_none(name, 255),
              text_or_none(category, 100), text_or_none(address, 255), None, f"{float(lat):.10f}", f"{float(lng):.10f}",
              None, None, None, None, None]
    return "(" + ", ".join(quote(v) for v in values) + ")", name


def place_refs(reel):
    """게시물의 장소를 칸 순서대로 (지도 제공자, 장소 ID) 목록으로 돌려준다. 카카오와 Google이 섞이면 place_order를 따른다."""
    kakao = [str(i) for i in reel.get("kakao_place_ids") or []]
    google = [str(i) for i in reel.get("google_place_ids") or []]
    order = reel.get("place_order")
    if not order:
        if kakao and google:
            raise SystemExit(f"{reel['shortcode']}: 카카오 장소와 Google 장소가 섞이면 place_order가 필요합니다.")
        return [("KAKAO", i) for i in kakao] + [("GOOGLE", i) for i in google]
    refs = [tuple(str(entry).split(":", 1)) for entry in order]
    if any(len(r) != 2 or r[0] not in ("KAKAO", "GOOGLE") or not r[1] for r in refs):
        raise SystemExit(f"{reel['shortcode']}: place_order는 'KAKAO:<id>'나 'GOOGLE:<id>' 목록이어야 합니다.")
    if sorted(i for p, i in refs if p == "KAKAO") != sorted(kakao) or sorted(i for p, i in refs if p == "GOOGLE") != sorted(google):
        raise SystemExit(f"{reel['shortcode']}: place_order가 kakao_place_ids, google_place_ids와 다릅니다.")
    return refs


APP_CAPTION = re.compile(r'^[^"“”＂\n]*\S (?:on|-) [^"“”＂\n]{2,60}: "')


def app_caption(author, caption):
    """캡션을 앱이 저장하는 꼴로 돌려준다. 앱은 인스타 og:description을 「133 likes, 1 comments - 계정 - December 24, 2026: "본문"」처럼
    그대로 저장하고, 화면은 첫 따옴표 앞을 머리말로 보고 버린다. 본문만 넣으면 본문에 따옴표가 있는 글은 앞부분이 잘려 보이므로
    「계정 on Instagram: "본문"」으로 감싼다(2026-12-26). 이미 앱 꼴이거나 빈 캡션은 그대로 둔다."""
    text = text_or_none(caption)
    if text is None or APP_CAPTION.match(text):
        return text
    head = text_or_none(author)
    return (f"{head} on Instagram: " if head else "Instagram: ") + f'"{text}"'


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
        picked = [r for r in reels if r.get("round", default_round) == round_
                  and (r.get("kakao_place_ids") or r.get("google_place_ids"))]
        if not picked:
            raise SystemExit(f"회차 {round_}에서 장소를 찾은 게시물이 없습니다.")
        return picked
    picked = []
    for code in shortcodes:
        found = [r for r in reels if r.get("shortcode") == code]
        if len(found) != 1:
            raise SystemExit(f"{code}가 seed 파일 reels에 {len(found)}번 있습니다.")
        if not (found[0].get("kakao_place_ids") or found[0].get("google_place_ids")):
            raise SystemExit(f"{code}에는 찾은 장소가 없습니다(실패로 둔 게시물입니다).")
        picked.append(found[0])
    return picked


def build_fill(args):
    data = json.load(open(os.path.join(args.zone, "seed_data.json"), encoding="utf-8"))
    reels = pick_reels(data, args.shortcodes, args.round)
    places = {str(p["kakao_place_id"]): p for p in data["places"]}
    google_places = {str(g["google_place_id"]): g for g in data.get("google_places") or []}
    fetched = json.load(open(args.google, encoding="utf-8"))["places"] if args.google else {}
    rows, listing, meta = [], [], {}
    for reel in reels:
        if not reel.get("rds_media_id"):
            raise SystemExit(f"{reel['shortcode']}에 rds_media_id가 없습니다.")
        refs = place_refs(reel)
        missing = [f"{p}:{i}" for p, i in refs if i not in (places if p == "KAKAO" else google_places)]
        if missing:
            raise SystemExit(f"{reel['shortcode']}의 장소가 seed places나 google_places에 없습니다: {missing}")
        if len(set(refs)) != len(refs):
            raise SystemExit(f"{reel['shortcode']}의 장소 목록에 같은 장소가 두 번 있습니다.")
        media_id = int(reel["rds_media_id"])
        names = []
        for n, (provider, place_id) in enumerate(refs, start=1):
            if provider == "KAKAO":
                rows.append(place_row(media_id, n, places[place_id], args.skip_place_info))
                names.append(places[place_id]["name"])
            else:
                row, name = google_place_row(media_id, n, google_places[place_id], fetched)
                rows.append(row)
                names.append(f"{name}(Google)")
        author = text_or_none((reel.get("author_username") or "").strip().lower(), 100)
        meta[media_id] = (app_caption(author, reel.get("description")), author)
        listing.append((reel["shortcode"], media_id, names))
    commit = getattr(args, "commit", None) or seed_commit(args.zone)   # 서버(server/gate.py)에는 git 저장소가 없어 커밋을 받아 쓴다
    label = args.round or (listing[0][0] + (f"-and-{len(listing) - 1}" if len(listing) > 1 else ""))
    note = args.note or (f"{dt.date.today().isoformat()} 데이터 클렌징 batch: "
                         + (f"회차 {args.round}, " if args.round else "")
                         + f"게시물 {len(listing)}개({', '.join(code for code, _, _ in listing)}), "
                         + f"seed {commit or '없음'}, sql/26_fill_batch.sql")
    part = sections()

    def fill(text):
        return text.replace("{{TARGET}}", args.target).replace("{{STAGE}}", args.stage)

    def per_media(code, media_id):
        caption, author = meta[media_id]
        return (f"SET @shortcode = {quote(code)};\nSET @media_id = {media_id};\n"
                f"SET @seed_caption = {quote(caption)};\nSET @seed_author = {quote(author)};\n")

    sql = (f"SET NAMES utf8mb4 COLLATE {COLLATION};\n"
           f"SET @seed_commit = {quote(commit)};\n"
           f"SET @note = {quote(note)};\n"
           + fill(part["head"]).replace("{{PLACE_ROWS}}", ",\n".join(rows))
           + "".join(per_media(code, mid) + fill(part["check"]) for code, mid, _ in listing)
           + fill(part["begin"])
           + "".join(per_media(code, mid) + fill(part["apply"]) for code, mid, _ in listing)
           + fill(part["tail"]))
    print(f"batch: 게시물 {len(listing)}개, 장소 {len(rows)}곳, seed {commit or '없음'}")
    used = {i: places[i] for reel in reels for p, i in place_refs(reel) if p == "KAKAO"}
    if args.skip_place_info:
        print("  영업시간과 메뉴는 넣지 않습니다(--skip-place-info).")
    else:
        print(f"  영업시간이 있는 장소 {sum(1 for p in used.values() if p.get('opening_hours') is not None)}곳, "
              f"메뉴가 있는 장소 {sum(1 for p in used.values() if p.get('menus') is not None)}곳(운영에 있던 장소는 비어 있을 때만 채움)")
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
    parser.add_argument("--skip-place-info", action="store_true", help="seed의 영업시간과 메뉴를 넣지 않는다(2026-11-09 정콩 지시로 batch 22에 씀)")
    parser.add_argument("--google", help="fetch_google_places.py가 만든 Places API 값 파일(회차에 Google 장소가 있을 때)")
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
