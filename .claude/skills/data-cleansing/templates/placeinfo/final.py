"""영업시간과 메뉴 채우기 마지막 단계: combined.json(감사 반영 뒤)을 data-migration 에 넘길 파일로 쓴다(seed-data pd14/final.py 본보기).
대상 가운데 연결 감사에서 잘못 붙었다고 본 연결에만 이어진 장소는 빼서 excludedPlaces 에 적고, 나머지는 모르는 값을 null 로 담는다.
쓰는 곳: seed/zones/_placeinfo/place_info_<날짜>.json(캡션 원문은 넣지 않는다). 설명 글은 round.json placeinfo.scope, method, rules 로 바꾼다.
"""
import datetime, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
PI = rc.CFG.get("placeinfo", {})
AUDIT_NO = rc.CFG.get("linkaudit", {}).get("audit_no", "")
OUT = rc.PLACEINFO / rc.PLACE_INFO_NAME
WRONG = rc.LINKAUDIT / rc.WRONG_NAME
SRC = rc.WORK_PD
DAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
HM = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")

def check_hours(h):   # #610 형식과 11-07 표기 규칙(24:00 은 닫는 시각에만, 같은 시각 금지, 요일 한 번씩, 요일 순서)
    if h is None: return
    assert isinstance(h, list) and h, "opening_hours 는 요일 목록이거나 null"
    days = [x["dayOfWeek"] for x in h]
    assert len(days) == len(set(days)) and all(d in DAYS for d in days) and days == sorted(days, key=DAYS.index), f"요일 {days}"
    for x in h:
        assert set(x) == {"dayOfWeek", "periods"} and isinstance(x["periods"], list)
        for pr in x["periods"]:
            assert set(pr) == {"opensAt", "closesAt"} and HM.fullmatch(pr["opensAt"]) and (HM.fullmatch(pr["closesAt"]) or pr["closesAt"] == "24:00"), pr
            assert pr["opensAt"] != pr["closesAt"], pr

def check_menus(m):
    if m is None: return
    assert isinstance(m, list) and m, "menus 는 메뉴 목록이거나 null"
    for x in m:
        assert set(x) == {"name", "price"} and isinstance(x["name"], str) and x["name"].strip(), x
        assert x["price"] is None or (type(x["price"]) is int and 0 <= x["price"] <= 2_147_483_647), x

mg = json.load(open(HERE / "combined.json"))
CAPTION_N = len(json.load(open(HERE / "signal_media.json"))["signal_media"])
# 이번 연결 감사에서 잘못 붙었다고 본 연결(바꾸거나 빼는 연결)에만 이어진 장소는 뺀다(data-migration 부탁, 2026-11-13 부터)
wrong = {(x["media_id"], x["wrong_place_id"]): x for x in json.load(open(WRONG))["items"]}
P = {x["placeId"]: x for x in json.load(open(SRC / "places.json"))["places"]}
excluded = []
for pid, x in sorted(P.items()):
    links = [(mid, pid) for mid in x["mediaIds"]]
    if links and all(k in wrong for k in links):
        excluded.append({"placeId": pid, "kakaoPlaceId": x["kakaoPlaceId"], "name": x["name"],
                         "reason": " ".join(f"게시물 {wrong[k]['shortcode']} 에 붙은 연결({wrong[k]['link_id']})을 연결 감사 {AUDIT_NO}차에서 " + ("옳은 가게로 바꾼다" if wrong[k]["correct"] else (f"뺀다(옳은 가게 {wrong[k]['already_linked']['name']}가 같은 게시물에 이미 붙어 있음)" if wrong[k]["already_linked"] else "뺀다")) + "." for k in links)})
skip = {x["placeId"] for x in excluded}
places = []
kept_existing = []
for r in mg["places"]:
    if r["placeId"] in skip: continue
    for col, miss in (("opening_hours", "openingHoursMissing"), ("menus", "menusMissing")):   # 4차부터 data-migration 이 빈 칸을 알려 줘서, 운영에 값이 있는 칸은 비워 둔다
        if not P[r["placeId"]][miss] and r[col] is not None:
            kept_existing.append((r["placeId"], col)); r = {**r, col: None, "evidence": {**r["evidence"], col: None}}
    check_hours(r["opening_hours"]); check_menus(r["menus"])
    places.append({"placeId": r["placeId"], "kakaoPlaceId": r["kakaoPlaceId"], "opening_hours": r["opening_hours"], "menus": r["menus"],
                   "evidence": r["evidence"], "opening_hours_text": r["opening_hours_text"]})
s = {"hours_kakao": sum(1 for x in places if x["evidence"]["opening_hours"] and x["evidence"]["opening_hours"].startswith("https://place.map.kakao.com/")),
     "menus_kakao": sum(1 for x in places if x["evidence"]["menus"] and x["evidence"]["menus"].startswith("https://place.map.kakao.com/")),
     "either": sum(1 for x in places if x["opening_hours"] or x["menus"]), "hours_text_only": sum(1 for x in places if x["opening_hours_text"] and not x["opening_hours"])}
s["hours_caption"] = sum(1 for x in places if x["opening_hours"]) - s["hours_kakao"]; s["menus_caption"] = sum(1 for x in places if x["menus"]) - s["menus_kakao"]
DEFAULT_SCOPE = (f"운영 places 중 지난 회차 대상 뒤의 KAKAO 장소로, 지우지 않은 추출 성공 공유가 붙어 있고 영업시간이나 메뉴가 NULL 인 곳(data-migration 내보내기 {len(P)}곳). "
                 "Google 장소는 data-migration 도구가 KAKAO 장소만 받아 대상에서 빠졌다. 연결 감사에서 잘못 붙었다고 본 연결에만 이어진 장소는 places 에서 빼서 excludedPlaces 에 적었다.")
DEFAULT_METHOD = ("열마다 카카오맵 상세 값을 먼저 쓰고 카카오맵에 없는 칸만 연결 게시물 캡션 값으로 채웠다(2026-11-09 정콩 결정). 카카오맵 상세는 장소 화면 JSON 을 2초 간격으로 한 번씩 받아 "
                  "페어 스킬 yeogidam-place-details 1~3번 규칙과 메뉴판 자리 항목, 안내 문장 거르기로 읽었고(seed scripts/kakaomap_place_info.py), 캡션은 시간이나 가격 단서가 있는 CAPTION_N개를 Sonnet 이 읽었다.")
DEFAULT_RULES = ["evidence 에는 열마다 카카오맵 상세 주소나 게시물 shortcode 를 적었다.",
                 "카카오에 장소가 없거나(404) 장소 화면이 아닌 곳(지하철역), 임시 휴업 같은 안내가 붙은 곳은 그 열을 캡션으로도 채우지 않았다.",
                 "캡션에서 요일도 매주 쉬는 요일도 없이 시간만 적힌 영업시간은 opening_hours 를 null 로 두고 원문을 opening_hours_text 에 남겼다(2026-11-09 정콩 결정).",
                 "한 장소에 캡션 값이 있는 게시물이 여럿이면 인스타 게시 시각이 가장 늦은 게시물 값을 썼다.",
                 "opening_hours_text 와 evidence 는 기록용이고, 운영에는 opening_hours 와 menus 가 NULL 일 때만 넣는다.",
                 f"excludedPlaces 는 연결 감사 {AUDIT_NO}차(zones/_linkaudit/{rc.WRONG_NAME})에서 바꾸거나 빼는 연결에만 이어진 장소라 운영에 넣지 않는다.",
                 "data-migration 이 openingHoursMissing 이나 menusMissing 을 false 로 준 칸은 운영에 값이 있어서 카카오맵 값이 있어도 null 로 둔다."]
doc = {"version": 1,
       "createdAt": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec="seconds"),
       "scope": PI.get("scope") or DEFAULT_SCOPE,
       "method": PI.get("method") or DEFAULT_METHOD,
       "rules": PI.get("rules") or DEFAULT_RULES,
       "counts": {"places": len(places), "opening_hours": s["hours_kakao"] + s["hours_caption"], "opening_hours_from_kakao": s["hours_kakao"], "opening_hours_from_caption": s["hours_caption"],
                  "menus": s["menus_kakao"] + s["menus_caption"], "menus_from_kakao": s["menus_kakao"], "menus_from_caption": s["menus_caption"], "either": s["either"],
                  "opening_hours_text_only": s["hours_text_only"], "excluded": len(excluded)},
       "excludedPlaces": excluded,
       "places": places}
doc["method"] = doc["method"].replace("CAPTION_N", str(CAPTION_N))
OUT.parent.mkdir(parents=True, exist_ok=True)
head = json.dumps({k: v for k, v in doc.items() if k != "places"}, ensure_ascii=False, indent=1)[:-2]   # 장소는 한 줄에 한 곳(diff 와 크기)
OUT.write_text(head + ",\n \"places\": [\n" + ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in places) + "\n ]\n}\n")
assert json.load(open(OUT))["places"] == places
print("wrote", OUT, doc["counts"]); print("kept existing", kept_existing)
