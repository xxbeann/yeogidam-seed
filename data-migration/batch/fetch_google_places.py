"""seed-data 연결 감사 파일의 correct_google 장소를 Places API (New) Place Details로 다시 받아, 앱이 넣는 Google 장소와 같은 꼴로
적는다(2026-11-19 정콩 결정). 이름은 한국어로 요청한 displayName, 주소는 formattedAddress, 나라는 addressComponents의 country,
업종은 앱의 GooglePlaceCategory 대응표로 바꾼 카카오 업종 경로다(be-dev GooglePlaceCandidateFinder와 같다). 앱처럼 regionCode에
장소의 나라(seed의 country_code)를 넣어 주소에 나라 이름이 붙지 않게 하고, 앱이 받지 않는 전화번호와 영업시간은 받지 않는다.

사용(data-migration/에서):
  python3 batch/fetch_google_places.py --file ../seed/zones/_linkaudit/wrong_links_20261119.json \\
      --out work/link_audit_1119/google_places_20261119.json

키는 local.env나 환경 변수의 GOOGLE_PLACES_API_KEY에서 읽고, 찍거나 파일에 적지 않는다. 운영에 이미 있는 장소(existing_place_id)는
부르지 않는다. 결과 파일은 make_relink.py의 --google 옵션으로 넘긴다.
부를 때마다 월 사용량 장부(seed/google_usage.json)에 센다. 남은 몫보다 많이 불러야 하면 시작하지 않고 멈추고(2026-12-26 정콩 결정),
끝나면 장부를 커밋하고 push한다.
"""
import argparse
import datetime as dt
import fcntl
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "seed", "scripts"))
import google_usage  # noqa: E402  시드와 배치 작업이 함께 쓰는 월 사용량 장부(seed/google_usage.json)
import run_sql  # noqa: E402

ENDPOINT = "https://places.googleapis.com/v1/places/"
# 앱의 Text Search 필드(places.id, places.displayName 등)를 Place Details 꼴로 받는다.
FIELD_MASK = "id,displayName,formattedAddress,location,primaryType,types,addressComponents"
LANGUAGE_CODE = "ko"
# 운영 앱과 프로젝트의 분당 한도를 나눠 쓰므로 1분에 45번 아래로 부른다(2026-12-26). seed/scripts/reco_google.py가 zone마다 적는 마지막
# 호출 시각(~/.cache/yeogidam-reco*/google.last)도 함께 보고 간격을 둔다.
GAP_SECONDS = 1.4
LAST_CALL = os.path.join(os.path.expanduser("~"), ".cache", "yeogidam-reco", "google.last")
RETRY_AFTER_SECONDS = 65


def wait_turn():
    os.makedirs(os.path.dirname(LAST_CALL), exist_ok=True)
    with open(LAST_CALL, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        last = 0.0
        for path in glob.glob(os.path.join(os.path.dirname(os.path.dirname(LAST_CALL)), "yeogidam-reco*", "google.last")):
            with open(path, encoding="utf-8") as other:
                last = max(last, float(other.read() or 0))
        wait = GAP_SECONDS - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        f.seek(0)
        f.truncate()
        f.write(str(time.time()))


RESTAURANT = "음식점"

# be-dev GooglePlaceCategory.KAKAO_CATEGORIES와 같은 표다. 앱의 표가 바뀌면 같이 고친다.
KAKAO_CATEGORIES = {
    "cafe": "음식점 > 카페",
    "coffee_shop": "음식점 > 카페",
    "tea_house": "음식점 > 카페",
    "bakery": "음식점 > 간식",
    "dessert_shop": "음식점 > 간식",
    "dessert_restaurant": "음식점 > 간식",
    "ice_cream_shop": "음식점 > 간식",
    "confectionery": "음식점 > 간식",
    "donut_shop": "음식점 > 간식",
    "chocolate_shop": "음식점 > 간식",
    "korean_restaurant": "음식점 > 한식",
    "japanese_restaurant": "음식점 > 일식",
    "sushi_restaurant": "음식점 > 일식",
    "ramen_restaurant": "음식점 > 일식",
    "chinese_restaurant": "음식점 > 중식",
    "italian_restaurant": "음식점 > 양식",
    "french_restaurant": "음식점 > 양식",
    "american_restaurant": "음식점 > 양식",
    "spanish_restaurant": "음식점 > 양식",
    "pizza_restaurant": "음식점 > 양식",
    "steak_house": "음식점 > 양식",
    "hamburger_restaurant": "음식점 > 양식",
    "bar": "음식점 > 술집",
    "pub": "음식점 > 술집",
    "wine_bar": "음식점 > 술집",
    "tourist_attraction": "관광명소",
    "historical_landmark": "관광명소",
    "museum": "문화,예술 > 문화시설 > 박물관",
    "art_gallery": "문화,예술 > 문화시설 > 미술관",
    "park": "여행 > 공원",
    "amusement_park": "여행 > 테마파크",
    "aquarium": "여행 > 아쿠아리움",
    "zoo": "여행 > 동물원",
    "lodging": "여행 > 숙박",
    "hotel": "여행 > 숙박 > 호텔",
    "shopping_mall": "가정,생활 > 복합쇼핑몰",
    "department_store": "가정,생활 > 백화점",
}


def is_restaurant(place_type):
    return place_type is not None and (place_type == "restaurant" or place_type.endswith("_restaurant"))


def kakao_category(primary_type, types):
    """앱의 GooglePlaceCategory.toKakaoCategory와 같다. 대표 유형을 먼저 보고, 대응표에 없는 음식점이면 「음식점」이다."""
    if primary_type in KAKAO_CATEGORIES:
        return KAKAO_CATEGORIES[primary_type]
    if is_restaurant(primary_type):
        return RESTAURANT
    for place_type in types:
        if place_type in KAKAO_CATEGORIES:
            return KAKAO_CATEGORIES[place_type]
    if any(is_restaurant(place_type) for place_type in types):
        return RESTAURANT
    return None


def country(document):
    for component in document.get("addressComponents", []):
        if "country" in component.get("types", []):
            return component.get("shortText")
    return None


def plain_address(address, country_code):
    """주소 끝에 붙는 나라 코드를 뗀다. 2026-12-26부터 「…, 506-0025 JP」처럼 오는 때가 있는데, 앞서 넣은 장소에는 없는 표기다."""
    return re.sub(rf",?\s+{re.escape(country_code)}$", "", address) if address and country_code else address


def place_details(place_id, region_code, key):
    # 앱의 Text Search처럼 regionCode에 장소의 나라를 넣는다. 넣지 않으면 formattedAddress에 「일본」 같은 나라 이름이 붙는다.
    query = urllib.parse.urlencode({"languageCode": LANGUAGE_CODE, "regionCode": region_code})
    url = ENDPOINT + urllib.parse.quote(place_id, safe="") + "?" + query
    request = urllib.request.Request(url, headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELD_MASK})
    for last in (False, False, True):
        wait_turn()
        google_usage.take("details")   # 다시 부르는 요청도 구글이 세므로 부를 때마다 적는다. 월 한도에 닿으면 멈춘다
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 429 and not last:
                print(f"{place_id}: 분당 한도에 걸려 {RETRY_AFTER_SECONDS}초 쉽니다.")
                time.sleep(RETRY_AFTER_SECONDS)
                continue
            raise SystemExit(f"{place_id}: Places API {error.code} {error.read().decode('utf-8', 'replace')[:300]}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True,
                        help="seed-data 연결 감사 파일(items의 correct_google)이나 회차 seed_data.json(google_places)")
    parser.add_argument("--out", required=True, help="결과 JSON(권한 600)")
    args = parser.parse_args()

    key = os.environ.get("GOOGLE_PLACES_API_KEY") or run_sql._ENV.get("GOOGLE_PLACES_API_KEY")
    if not key:
        raise SystemExit("local.env에 GOOGLE_PLACES_API_KEY를 적어 주세요.")
    data = json.load(open(args.file, encoding="utf-8"))
    # 연결 감사 파일은 짝마다 correct_google을, 실패 게시물 회차 파일은 맨 위 google_places 목록을 쓴다.
    targets = [(item["shortcode"], item["correct_google"]) for item in data.get("items") or [] if item.get("correct_google")]
    targets += [(google.get("source_shortcode") or "seed", google) for google in data.get("google_places") or []]
    # 연결 감사의 빠진 칸(adds)은 place에 google_place_id가 있거나 google 칸으로 Google 장소를 적는다.
    for item in data.get("adds") or []:
        place = item.get("place")
        google = item.get("google") or (place if isinstance(place, dict) and place.get("google_place_id") else None)
        if google:
            targets.append((item["shortcode"], google))
    # 월 한도 같은 까닭으로 도중에 멈춘 결과 파일이 있으면 받은 곳은 다시 부르지 않고 이어서 받는다.
    places = {}
    if os.path.exists(args.out):
        saved = json.load(open(args.out, encoding="utf-8"))
        if saved.get("incomplete"):
            places = saved["places"]
            print(f"도중에 멈춘 결과 {len(places)}곳을 이어서 받습니다.")
    need = {google["google_place_id"] for _, google in targets if google.get("existing_place_id") is None} - set(places)
    stop = google_usage.why_not(google_usage.load(), "details", len(need)) if need else ""
    if stop:
        raise SystemExit(f"{stop}. 부르지 않고 멈춥니다. 정콩과 한도를 다시 정합니다.")
    try:
        fetch_all(targets, places, key)
    except (SystemExit, KeyboardInterrupt, OSError):
        if places:
            write_result(args, places, incomplete=True)
            print(f"도중에 멈춰 받은 {len(places)}곳만 {args.out}에 적었습니다. 같은 명령을 다시 돌리면 이어서 받습니다.")
        raise
    write_result(args, places)
    print(f"\n{len(places)}곳을 {args.out}에 적었습니다. 사용량 장부(seed/google_usage.json)를 커밋하고 push합니다.")


def fetch_all(targets, places, key):
    for label, google in targets:
        place_id = google["google_place_id"]
        if google.get("existing_place_id") is not None:
            print(f"{label} {place_id}: 운영 장소 {google['existing_place_id']}라 부르지 않습니다.")
            continue
        if place_id in places:
            continue
        region_code = google.get("country_code")
        if not (isinstance(region_code, str) and len(region_code) == 2):
            raise SystemExit(f"{label} {place_id}: 두 글자 country_code가 없습니다.")
        document = place_details(place_id, region_code, key)
        if country(document) != region_code:
            print(f"알림: {label} {place_id}는 seed 나라 {region_code}와 Places API 나라 {country(document)}가 다릅니다.")
        types = document.get("types", [])
        location = document.get("location") or {}
        places[place_id] = {
            "id": document.get("id"),
            "name": (document.get("displayName") or {}).get("text"),
            "nameLanguage": (document.get("displayName") or {}).get("languageCode"),
            "address": plain_address(document.get("formattedAddress"), country(document)),
            "latitude": location.get("latitude"),
            "longitude": location.get("longitude"),
            "country": country(document),
            "primaryType": document.get("primaryType"),
            "types": types,
            "category": kakao_category(document.get("primaryType"), types),
            # 앱은 지역 결과만 버리고 주소 장소는 받는다. 주소 장소는 이름이 주소라서 make_relink.py가 seed 이름을 쓴다.
            "establishment": "establishment" in types or "point_of_interest" in types,
        }
        print(f"{label} {place_id}: {places[place_id]['name']} | {places[place_id]['category']} | "
              f"{places[place_id]['country']} | {places[place_id]['primaryType']}")


def write_result(args, places, incomplete=False):
    result = {"fetchedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": args.file,
              "fieldMask": FIELD_MASK, "languageCode": LANGUAGE_CODE, "places": places}
    if incomplete:
        result["incomplete"] = True
    with open(os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
