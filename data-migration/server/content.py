"""클라우드가 서버로 보내는 「넣을 내용」의 형식. 클라우드(batch/cloud_run.py)가 만들고 서버(gate.py)가 다시 검사한다.

내용은 「이 게시물에 이 장소」라는 값뿐이고 SQL 은 없다. 여기에 적지 않은 칸, 다른 자료형, 너무 긴 글자, 제어 문자, SQL 틀의
자리표시({{ }})가 하나라도 있으면 통째로 거절한다. 값이 SQL 로 바뀌는 곳은 서버에 깔린 make_batch.py, make_relink.py,
make_place_info.py 뿐이다.

  fill        실패 게시물에 장소 붙이기      {"posts": [...], "places": [카카오 장소], "google_places": [...], "google_api": {...}}
  relink      성공 게시물 연결 고치기        {"items": [바꿈과 뺌], "adds": [빠진 칸], "lists": [칸 순서], "google_api": {...}}
  place_info  비어 있는 영업시간과 메뉴      {"places": [...]}
"""
import math
import re

SHORTCODE = re.compile(r"[A-Za-z0-9_-]{5,20}")
KAKAO = re.compile(r"[0-9]{1,20}")
GOOGLE = re.compile(r"[A-Za-z0-9_-]{10,250}")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
ROUND = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}(?:-[2-9])?")
UTC = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}")
COUNTRY = re.compile(r"[A-Z]{2}")
DAY = re.compile(r"(?:MON|TUES|WEDNES|THURS|FRI|SATUR|SUN)DAY")
CLOCK = re.compile(r"[0-2][0-9]:[0-5][0-9]")
ORDER = re.compile(r"(?:KAKAO:[0-9]{1,20}|GOOGLE:[A-Za-z0-9_-]{10,250})")
MAX_ID = 2 ** 53
MAX_LIST = 2000


class Rejected(Exception):
    """내용이 정한 형식과 다르다."""


def bad(where, why):
    raise Rejected(f"{where}: {why}")


def matches(pattern):
    def check(v, where):
        if type(v) is not str or not pattern.fullmatch(v):
            bad(where, "정한 꼴이 아닙니다")
    return check


def text(limit):
    def check(v, where):
        if type(v) is not str or len(v) > limit:
            bad(where, f"{limit}자 이하의 글자여야 합니다")
        if any(ord(c) < 32 or 127 <= ord(c) < 160 or 0xD800 <= ord(c) < 0xE000 or c in "\u2028\u2029" for c in v):
            bad(where, "줄바꿈이나 제어 문자가 있습니다")
        if "{{" in v or "}}" in v:
            bad(where, "자리표시 글자가 있습니다")
    return check


def caption(v, where):
    """게시물 본문. 본문에는 줄바꿈이 있으므로 줄바꿈과 탭만 더 받는다. 운영에 캡션이 비어 있을 때만 채워진다."""
    if type(v) is not str or len(v) > 5000:
        bad(where, "5000자 이하의 글자여야 합니다")
    text(5000)(v.translate({9: " ", 10: " ", 0x2028: " ", 0x2029: " "}), where)


def whole(low, high):
    def check(v, where):
        if type(v) is not int or not low <= v <= high:
            bad(where, f"{low} 이상 {high} 이하의 정수여야 합니다")
    return check


def number(low, high):
    def check(v, where):
        if type(v) not in (int, float) or not math.isfinite(v) or not low <= v <= high:
            bad(where, "범위 안의 숫자여야 합니다")
    return check


def boolean(v, where):
    if type(v) is not bool:
        bad(where, "참이나 거짓이어야 합니다")


def many(check, limit=MAX_LIST):
    def run(v, where):
        if type(v) is not list or len(v) > limit:
            bad(where, f"{limit}개 이하의 목록이어야 합니다")
        for i, x in enumerate(v):
            check(x, f"{where}[{i}]")
    return run


def record(must, may=()):
    """must 의 칸은 있어야 하고 null 이면 안 된다. may 의 칸은 없거나 null 이어도 된다. 다른 칸이 있으면 거절한다."""
    may = dict(may)

    def check(v, where):
        if type(v) is not dict:
            bad(where, "칸이 있는 묶음이어야 합니다")
        extra = [k for k in v if k not in must and k not in may]
        if extra:
            bad(where, f"모르는 칸 {len(extra)}개가 있습니다")
        for k, c in must.items():
            if v.get(k) is None:
                bad(f"{where}.{k}", "값이 없습니다")
            c(v[k], f"{where}.{k}")
        for k, c in may.items():
            if v.get(k) is not None:
                c(v[k], f"{where}.{k}")
    return check


def by_google_id(check):
    def run(v, where):
        if type(v) is not dict or len(v) > MAX_LIST:
            bad(where, "장소 ID 로 찾는 묶음이어야 합니다")
        for i, (k, x) in enumerate(v.items()):
            matches(GOOGLE)(k, f"{where}[{i}] ID")
            check(x, f"{where}[{i}]")
    return run


ID = whole(1, MAX_ID)
LAT, LNG = number(-90, 90), number(-180, 180)
HOURS = many(record({"dayOfWeek": matches(DAY), "periods": many(record({"opensAt": matches(CLOCK), "closesAt": matches(CLOCK)}), 10)}), 7)
MENUS = many(record({"name": text(255)}, {"price": whole(0, 2_147_483_647)}), 500)
INFO = {"opening_hours": HOURS, "menus": MENUS}
KAKAO_PLACE = record({"kakao_place_id": matches(KAKAO), "name": text(255), "latitude": LAT, "longitude": LNG},
                     {"category": text(255), "address": text(255), "road_address": text(255), "telephone": text(60), "photo": boolean, **INFO})
GOOGLE_PLACE = record({"google_place_id": matches(GOOGLE)},
                      {"existing_place_id": ID, "name": text(255), "category": text(255), "address": text(400),
                       "country_code": matches(COUNTRY), "latitude": LAT, "longitude": LNG, "address_place": boolean})
GOOGLE_API = by_google_id(record({"id": matches(GOOGLE), "name": text(255), "address": text(400), "country": matches(COUNTRY),
                                  "latitude": LAT, "longitude": LNG, "establishment": boolean},
                                 {"category": text(255), "types": many(text(80), 50)}))
FILL = record({"posts": many(record({"shortcode": matches(SHORTCODE), "rds_media_id": ID},
                                    {"kakao_place_ids": many(matches(KAKAO), 300), "google_place_ids": many(matches(GOOGLE), 300),
                                     "place_order": many(matches(ORDER), 300),
                                     "author_username": text(100), "description": caption})),
               "places": many(KAKAO_PLACE)},
              {"google_places": many(GOOGLE_PLACE), "google_api": GOOGLE_API})
RELINK = record({"items": many(record({"shortcode": matches(SHORTCODE), "wrong_place_id": ID, "media_id": ID, "remove": boolean},
                                      {"correct": KAKAO_PLACE, "correct_google": GOOGLE_PLACE})),
                 "adds": many(record({"shortcode": matches(SHORTCODE), "order": whole(1, 1000)}, {"place": KAKAO_PLACE, "google": GOOGLE_PLACE})),
                 "lists": many(record({"shortcode": matches(SHORTCODE),
                                       "list": many(record({"position": whole(1, 1000)},
                                                           {"link_id": ID, "add_kakao_id": matches(KAKAO), "add_google_id": matches(GOOGLE)}), 300)}))},
                {"google_api": GOOGLE_API})
PLACE_INFO = record({"places": many(record({"placeId": ID, "kakaoPlaceId": matches(KAKAO)}, INFO))})
CONTENT = record({"version": whole(1, 1), "round": matches(ROUND), "seed_commit": matches(COMMIT), "checked_until": matches(UTC),
                  "last_batch_id": ID},
                 {"report_media": many(ID, 200), "fill": FILL, "relink": RELINK, "place_info": PLACE_INFO})


def validate(content):
    CONTENT(content, "내용")
    fill, relink, info = (content.get(k) or {} for k in ("fill", "relink", "place_info"))
    if not (fill.get("posts") or relink.get("items") or relink.get("adds") or info.get("places")):
        bad("내용", "넣을 것이 없습니다")
    for i, p in enumerate(fill.get("posts", [])):
        if not (p.get("kakao_place_ids") or p.get("google_place_ids")):
            bad(f"내용.fill.posts[{i}]", "붙일 장소가 없습니다")
    for i, x in enumerate(relink.get("items", [])):
        found = [k for k in ("correct", "correct_google") if x.get(k)]
        # 옳은 장소가 비면 SQL 은 「빼기」로 읽는다. 값이 빠진 실수로 빼지 않도록 빼기는 remove 를 참으로 적은 것만 받는다.
        if len(found) != (0 if x["remove"] else 1):
            bad(f"내용.relink.items[{i}]", "바꿈은 옳은 장소 하나, 뺌은 remove 참이어야 합니다")
    for i, x in enumerate(relink.get("adds", [])):
        if bool(x.get("place")) == bool(x.get("google")):
            bad(f"내용.relink.adds[{i}]", "붙일 장소가 하나여야 합니다")
    return content


def photo_ids(content):
    """카카오 대표 사진을 쓸 장소 번호. S3 키는 서버가 번호로 만든다(글자로 된 키는 받지 않는다)."""
    fill, relink = (content.get(k) or {} for k in ("fill", "relink"))
    places = list(fill.get("places", [])) + [x.get("correct") for x in relink.get("items", [])] + [x.get("place") for x in relink.get("adds", [])]
    return {p["kakao_place_id"] for p in places if p and p.get("photo")}


def sizes(content):
    """한 번에 바꾸는 수. 확인 출력에 찍는다."""
    fill, relink, info = (content.get(k) or {} for k in ("fill", "relink", "place_info"))
    items = relink.get("items", [])
    return {"fillPosts": len(fill.get("posts", [])),
            "fillPlaces": sum(len(p.get("kakao_place_ids") or []) + len(p.get("google_place_ids") or []) for p in fill.get("posts", [])),
            "relinkChanges": sum(1 for x in items if not x["remove"]),
            "relinkRemovals": sum(1 for x in items if x["remove"]),
            "relinkAdds": len(relink.get("adds", [])),
            "placeInfo": len(info.get("places", [])),
            "photos": len(photo_ids(content))}
