"""게시물에 잘못 붙은 장소를 옳은 장소로 바꾸는 SQL 하나를 만든다(2026-11-09 정콩 결정, sql/72_relink_places.sql).

사용(data-migration/에서):
  python3 batch/make_relink.py --file <seed-data 결과 파일> --fix relink_20261109
  python3 batch/make_relink.py --file <파일> --fix relink_test --rehearsal   # 로컬 리허설 DB(ydm-rehearsal)에 돌린다

결과는 work/batch/<fix>/batch.sql, preflight.sql(확인과 미리 보기, 작업용 DB의 rl_* 표만 씀), batch.b64(gzip과 base64 한 줄)이다.
파일에 adds(줄마다 shortcode, order, place)가 있으면 기존 연결을 모두 빼는 게시물에 그 칸 순서대로 장소를 새로 붙인다(2026-11-10).
place가 null인 칸은 넘긴다.
기존 연결을 두고 그 사이에 칸을 붙이는 게시물은 lists(게시물마다 list의 position과 칸의 link_id나 add_kakao_id)를 함께 받아,
바꾸기와 빼기를 한 뒤 그 게시물의 연결을 칸 순서대로 다시 넣는다(2026-11-11 정콩 결정 「게시물 순서대로」). 붙일 칸이 없는 lists는 쓰지 않는다.
바꾸거나 지운 행의 원래 값은 작업용 DB의 mg_fix_backup(fix = --fix)에 남는다. 옳은 장소의 영업시간과 메뉴는 make_batch.py와 같은
#610 표기 검사(info_json)를 다시 거친다.
옳은 장소가 해외라 Google에만 있는 짝(correct_google, 2026-11-19 정콩 결정)은 fetch_google_places.py가 Places API에서 받은 값
파일을 --google로 받아 앱이 넣는 Google 장소와 같은 꼴로 넣는다. correct_google이 있는데 값이 없으면 빼기로 읽지 않고 멈춘다.
  python3 batch/make_relink.py --file <파일> --google work/link_audit_1119/google_places_20261119.json --fix relink_google_20261119
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import subprocess

from make_batch import COLLATION, LOCAL_MYSQL, ROOT, SECTION, info_json, quote, text_or_none
from make_place_photos import photo_key

TEMPLATE = os.path.join(ROOT, "sql", "72_relink_places.sql")


def sections():
    parts = SECTION.split(open(TEMPLATE, encoding="utf-8").read())
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def pick(item, *keys):
    for key in keys:
        if key in item:
            return item[key]
    return None


def google_values(shortcode, google, fetched):
    """Google 장소 값을 (장소 ID, 나라, 운영에 있다고 본 place_id, 이름, 업종, 주소, 위도, 경도)로 돌려준다. 운영에 이미 있는
    장소(existing_place_id)는 SQL이 그 장소인지 확인만 하므로 seed 값을 그대로 쓰고, 새 장소는 Places API 값(이름, 주소, 나라,
    좌표, 업종)을 쓴다. 가게가 아닌 주소 장소는 Places API 이름이 주소라서 seed-data가 적은 가게 이름을 쓴다."""
    place_id = text_or_none(pick(google, "google_place_id", "googlePlaceId"))
    if place_id is None:
        raise SystemExit(f"{shortcode}: Google 장소에 google_place_id가 없습니다.")
    existing = pick(google, "existing_place_id", "existingPlaceId")
    if existing is not None:
        if type(existing) is not int:
            raise SystemExit(f"{shortcode}: existing_place_id는 정수여야 합니다 {existing}")
        lat, lng = pick(google, "latitude"), pick(google, "longitude")
        return (place_id, text_or_none(pick(google, "country_code")), existing, text_or_none(pick(google, "name"), 255),
                text_or_none(pick(google, "category"), 100), text_or_none(pick(google, "address"), 255),
                None if lat is None else f"{float(lat):.10f}", None if lng is None else f"{float(lng):.10f}")
    api = fetched.get(place_id)
    if api is None:
        raise SystemExit(f"{shortcode}: {place_id}의 Places API 값이 --google 파일에 없습니다(fetch_google_places.py로 받아 주세요).")
    if api["id"] != place_id:
        raise SystemExit(f"{shortcode}: {place_id}를 Places API가 {api['id']}로 돌려줬습니다. seed의 장소 ID를 바꾼 뒤 다시 만드세요.")
    name = api["name"]
    if not api["establishment"] or pick(google, "address_place"):
        name = text_or_none(pick(google, "name"))
        print(f"알림: {shortcode} {place_id}는 가게가 아닌 장소(유형 {api['types']})라 seed-data가 적은 가게 이름({name})을 씁니다.")
    country = api["country"]
    if not (isinstance(country, str) and len(country) == 2):
        raise SystemExit(f"{shortcode}: {place_id}의 나라를 Places API에서 읽지 못했습니다 {country}")
    return (place_id, country, None, text_or_none(name, 255), text_or_none(api["category"], 100), text_or_none(api["address"], 255),
            f"{float(api['latitude']):.10f}", f"{float(api['longitude']):.10f}")


def google_row(shortcode, wrong, google, fetched):
    """옳은 장소가 Google에만 있는 짝. 앱처럼 카카오 주소, 전화번호, 영업시간, 메뉴는 넣지 않는다."""
    place_id, country, existing, name, category, address, lat, lng = google_values(shortcode, google, fetched)
    return (shortcode, wrong, "GOOGLE", place_id, country, existing, name, category, address, None, lat, lng, None, None, None, None)


def relink_row(item, fetched):
    shortcode = pick(item, "shortcode")
    wrong = pick(item, "wrongPlaceId", "placeId", "wrong_place_id")
    if not isinstance(shortcode, str) or type(wrong) is not int:
        raise SystemExit(f"shortcode와 잘못 붙은 placeId가 필요합니다: {item}")
    correct = pick(item, "correct", "correctPlace", "correct_place")
    google = pick(item, "correct_google", "correctGoogle")
    if correct and google:
        raise SystemExit(f"{shortcode}: correct와 correct_google이 함께 있습니다.")
    if google:
        return google_row(shortcode, wrong, google, fetched)
    if not correct:
        return (shortcode, wrong) + (None,) * 14
    kakao_id = str(pick(correct, "kakao_place_id", "kakaoPlaceId"))
    if not kakao_id.isdigit():
        raise SystemExit(f"{shortcode}: 옳은 장소의 kakao_place_id가 틀렸습니다 {kakao_id}")
    name = pick(correct, "name")
    hours, menus = info_json({"kakao_place_id": kakao_id, "name": name,
                              "opening_hours": pick(correct, "opening_hours", "openingHours"), "menus": pick(correct, "menus")})
    road = text_or_none(pick(correct, "road_address", "roadAddress"))
    land = text_or_none(pick(correct, "address", "land_lot_address", "landLotAddress")) or road
    lat, lng = pick(correct, "latitude", "y"), pick(correct, "longitude", "x")
    return (shortcode, wrong, "KAKAO", kakao_id, "KR", None, name, text_or_none(pick(correct, "category", "category_name"), 100),
            land, road, None if lat is None else f"{float(lat):.10f}", None if lng is None else f"{float(lng):.10f}",
            text_or_none(pick(correct, "telephone", "phone"), 30), hours, menus, photo_key(kakao_id))


def add_row(item, fetched):
    """붙일 칸 한 줄. 장소 키는 'KAKAO:<카카오 ID>'나 'GOOGLE:<장소 ID>'다. Google 장소는 place에 google_place_id가 있거나
    item의 google 칸으로 받는다."""
    shortcode, order, place = pick(item, "shortcode"), pick(item, "order", "ord"), pick(item, "place")
    google = pick(item, "google", "correct_google") or (place if isinstance(place, dict) and pick(place, "google_place_id") else None)
    if place is None and google is None:
        return None
    if not isinstance(shortcode, str) or type(order) is not int or order < 1:
        raise SystemExit(f"붙이기에는 shortcode와 1 이상의 order가 필요합니다: {shortcode} {order}")
    if google:
        place_id, country, existing, name, category, address, lat, lng = google_values(shortcode, google, fetched)
        if name is None or address is None or lat is None or lng is None or country is None:
            raise SystemExit(f"{shortcode} {order}칸: 붙일 Google 장소의 이름, 주소, 좌표, 나라가 필요합니다.")
        return (shortcode, order, f"GOOGLE:{place_id}", "GOOGLE", place_id, country, existing, name, category, address, None,
                lat, lng, None, None, None, None)
    kakao_id = str(pick(place, "kakao_place_id", "kakaoPlaceId"))
    name = text_or_none(pick(place, "name"))
    road = text_or_none(pick(place, "road_address", "roadAddress"))
    land = text_or_none(pick(place, "address", "land_lot_address", "landLotAddress")) or road
    lat, lng = pick(place, "latitude", "y"), pick(place, "longitude", "x")
    if not kakao_id.isdigit() or name is None or land is None or lat is None or lng is None:
        raise SystemExit(f"{shortcode} {order}칸: 붙일 장소의 카카오 ID, 이름, 주소, 좌표가 필요합니다.")
    hours, menus = info_json({"kakao_place_id": kakao_id, "name": name,
                              "opening_hours": pick(place, "opening_hours", "openingHours"), "menus": pick(place, "menus")})
    return (shortcode, order, f"KAKAO:{kakao_id}", "KAKAO", kakao_id, "KR", None, name,
            text_or_none(pick(place, "category", "category_name"), 100), land, road, f"{float(lat):.10f}", f"{float(lng):.10f}",
            text_or_none(pick(place, "telephone", "phone"), 30), hours, menus, photo_key(kakao_id))


def slot_key(entry, shortcode):
    """칸의 붙일 장소를 'KAKAO:<카카오 ID>'나 'GOOGLE:<장소 ID>'로 돌려준다. 붙일 장소가 없으면 None이다."""
    kakao_id, google_id = entry.get("add_kakao_id"), entry.get("add_google_id")
    if kakao_id is not None and google_id is not None:
        raise SystemExit(f"{shortcode} {entry.get('position')}칸: add_kakao_id와 add_google_id가 함께 있습니다.")
    if kakao_id is not None:
        if not str(kakao_id).isdigit():
            raise SystemExit(f"{shortcode} {entry.get('position')}칸: add_kakao_id가 틀렸습니다 {kakao_id}")
        return f"KAKAO:{kakao_id}"
    return None if google_id is None else f"GOOGLE:{google_id}"


def list_rows(lists, adds):
    """붙일 칸이 있는 게시물의 칸 순서를 (shortcode, position, link_id, add_key) 줄로 바꾼다. 장소가 없는 칸은 넘긴다."""
    add_keys = {}
    for row in adds:
        add_keys.setdefault(row[0], []).append(row[2])
    rows = []
    for item in lists:
        shortcode, entries = pick(item, "shortcode"), pick(item, "list") or []
        listed = [key for key in (slot_key(e, shortcode) for e in entries) if key]
        if not listed and add_keys.get(shortcode):
            # 2026-11-29: Google 칸에 add_google_id 가 빠진 lists 를 건너뛰어 칸 순서가 빠졌고, 넣기 확인 assert_add_order 에서야 멈췄다.
            raise SystemExit(f"{shortcode}: adds 에 붙일 장소가 {len(add_keys[shortcode])}곳 있는데 lists 에 add_kakao_id 나 add_google_id 칸이 없습니다.")
        if not listed:
            continue
        positions = [e.get("position") for e in entries]
        if not isinstance(shortcode, str) or any(type(x) is not int or x < 1 for x in positions) or len(set(positions)) != len(positions):
            raise SystemExit(f"{shortcode}: 칸 순서에는 shortcode와 겹치지 않는 1 이상의 position이 필요합니다.")
        if sorted(listed) != sorted(add_keys.get(shortcode, [])):
            raise SystemExit(f"{shortcode}: lists의 붙일 칸과 adds의 장소가 다릅니다 {sorted(listed)} {sorted(add_keys.get(shortcode, []))}")
        for e in entries:
            link_id, key = e.get("link_id"), slot_key(e, shortcode)
            if link_id is not None and key is not None:
                raise SystemExit(f"{shortcode} {e['position']}칸: link_id와 붙일 장소가 함께 있습니다.")
            if link_id is not None and type(link_id) is not int:
                raise SystemExit(f"{shortcode} {e['position']}칸: link_id는 정수여야 합니다 {link_id}")
            if link_id is not None or key is not None:
                rows.append((shortcode, e["position"], link_id, key))
    # 2026-11-29: 같은 연결을 두 칸에 적은 lists(DdohxcOhAoi 캐널시티 하카타)가 넣기 확인의 rl_order 고유 키에서야 멈췄다.
    seen = [row[2] for row in rows if row[2] is not None]
    twice = sorted({x for x in seen if seen.count(x) > 1})
    if twice:
        raise SystemExit(f"lists 에 같은 연결이 두 칸 이상 있습니다(연결 하나는 한 칸에만 둡니다): {twice}")
    return rows


def build_sql(data, fetched, fix, target="yeogidam", stage="yeogidam_migration"):
    """seed 결과(data)로 (확인 부분 SQL, 전체 SQL)을 만든다. 노트북과 서버의 넣기 문지기(server/gate.py)가 함께 쓴다."""
    items = data if isinstance(data, list) else pick(data, "items", "pairs", "links", "relinks")
    rows = [relink_row(item, fetched) for item in items]
    add_items = [] if isinstance(data, list) else (data.get("adds") or [])
    if not rows and not add_items:
        raise SystemExit("바꿀 짝도 붙일 칸도 없습니다.")
    adds = [row for row in (add_row(item, fetched) for item in add_items) if row is not None]
    for index in ((0, 1), (0, 2)):
        keys = [tuple(row[i] for i in index) for row in adds]
        if len(keys) != len(set(keys)):
            raise SystemExit(f"붙이기에 같은 게시물의 같은 칸이나 같은 장소가 두 번 있습니다: {index}")
    orders = list_rows([] if isinstance(data, list) else (data.get("lists") or []), adds)
    part = sections()

    def fill(text):
        return text.replace("{{TARGET}}", target).replace("{{STAGE}}", stage)

    def values(table):
        return ",\n".join("(" + ", ".join(quote(v) for v in row) + ")" for row in table)

    add_sql = ("INSERT INTO rl_add (shortcode, ord, add_key, add_provider, add_external_id, add_country, expected_place_id, name, "
               "category, land_lot_address, road_address, latitude, longitude, telephone, opening_hours, menus, thumbnail_key)\nVALUES\n"
               + values(adds) + ";") if adds else ""
    list_sql = ("INSERT INTO rl_order (shortcode, position, link_id, add_key)\nVALUES\n" + values(orders) + ";") if orders else ""
    head_part = fill(part["head"])
    if rows:
        head_part = head_part.replace("{{RELINK_ROWS}}", values(rows))
    else:
        # 빠진 칸만 붙이는 회차(2026-12-11): 바꿀 짝이 없으면 rl_input INSERT를 통째로 빼고 rl_input, rl_target은 빈 표로 둔다.
        head_part, n = re.subn(r"INSERT INTO rl_input \([^;]*?\{\{RELINK_ROWS\}\};\n?", "", head_part, flags=re.S)
        if n != 1:
            raise SystemExit("rl_input INSERT 문을 찾지 못했습니다.")
    head = (f"SET NAMES utf8mb4 COLLATE {COLLATION};\n"
            f"SET @fix = {quote(fix)};\n"
            + head_part.replace("{{ADD_ROWS}}", add_sql).replace("{{LIST_ROWS}}", list_sql))
    sql = head + fill(part["begin"]) + fill(part["apply"]) + fill(part["tail"])
    found = sum(1 for r in rows if r[2] is not None)
    google = sum(1 for r in rows if r[2] == "GOOGLE")
    print(f"연결 바꾸기: 짝 {len(rows)}개(옳은 장소를 찾은 짝 {found}, 그 가운데 Google {google}, 못 찾은 짝 {len(rows) - found}), "
          f"fix {fix}")
    if add_items:
        print(f"새로 붙이기: 칸 {len(adds)}개(장소가 없어 넘긴 칸 {len(add_items) - len(adds)}개), "
              f"게시물 {len({row[0] for row in adds})}개")
    if orders:
        print(f"칸 순서대로 다시 넣기: 게시물 {len({row[0] for row in orders})}개, 칸 {len(orders)}개")
    return head, sql


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True, help="seed-data가 만든 옳은 장소 파일(JSON, items 목록이나 목록 자체)")
    parser.add_argument("--fix", required=True, help="mg_fix_backup에 남길 이름(한 번만 쓴다, 예: relink_20261109)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    parser.add_argument("--rehearsal", action="store_true", help="로컬 리허설 DB에 돌린다")
    parser.add_argument("--google", help="fetch_google_places.py가 만든 Places API 값 파일(correct_google 짝이 있을 때)")
    args = parser.parse_args()

    data = json.load(open(args.file, encoding="utf-8"))
    fetched = json.load(open(args.google, encoding="utf-8"))["places"] if args.google else {}
    head, sql = build_sql(data, fetched, args.fix, args.target, args.stage)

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
