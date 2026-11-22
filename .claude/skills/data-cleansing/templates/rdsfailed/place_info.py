"""실패 게시물 다시 뽑기: 붙인 카카오 장소의 영업시간과 메뉴를 data/place_info_<회차>.json 에 쓴다(seed-data rds1122/place_info.py 본보기).
열마다 카카오맵 상세(kakao.jsonl, seed scripts/kakaomap_place_info.py 출력)를 먼저 쓰고, 카카오맵에 없는 칸만 파싱한 캡션 값으로 채운다(2026-11-09 정콩 결정).
임시 휴업 같은 안내가 붙은 곳은 영업시간을 캡션으로도 채우지 않는다. 최종 장소는 review_decisions_auto_<회차>.json 과 review_decisions_<회차>.json 에서 읽는다.
카카오맵 가격이 캡션과 자릿수만 다르면 넣기 전에 작업자에게 묻고, 고치기로 정한 값은 round.json rdsfailed.price_fix 에 적는다."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
RF = rc.CFG.get("rdsfailed", {})
DATA = rc.RDSFAILED / "data"
NUM = {1: "한", 2: "두", 3: "세", 4: "네", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉", 10: "열"}
def count_word(n):
    if n in NUM: return NUM[n] + " 개"
    return f"{n}개"
K = {}
for l in (HERE / "kakao.jsonl").read_text().splitlines():
    x = json.loads(l); K[x["kakao_place_id"]] = x
parsed = {(x["code"], p["order"]): p for c in RF["parsed_chunks"] for x in json.load(open(DATA / "parsed" / f"{c}.json")) for p in x["places"]}
final = {}
for f in (f"review_decisions_auto_{rc.RDS_SUFFIX}.json", f"review_decisions_{rc.RDS_SUFFIX}.json"):
    if not (DATA / f).exists(): continue
    for d in json.load(open(DATA / f)):
        if d["decision"] in ("keep", "replace") and d["kakao_place_id"]: final[(d["code"], d["order"])] = d
NOTE = json.load(open(HERE / "place_info_notes.json")) if (HERE / "place_info_notes.json").exists() else {}
# 작업자 결정으로 고치는 카카오맵 가격(round.json rdsfailed.price_fix: [{"code", "order", "name", "from", "to"}], 2026-11-22 수미골 물곰찌개처럼 0 하나가 빠진 값)
PRICE_FIX = {}
for x in RF.get("price_fix", []):
    PRICE_FIX.setdefault((x["code"], x["order"]), {})[x["name"]] = (x["from"], x["to"])
out = []
for (code, order), d in sorted(final.items()):
    k = K[d["kakao_place_id"]]; p = parsed[(code, order)]
    assert k["status"] == "ok" and k["kakao_status"] == "Y", (code, order, k["status"])
    url = f"https://place.map.kakao.com/{d['kakao_place_id']}"
    notice = "notice" in (k.get("flags") or [])
    parts = []
    if k.get("opening_hours"):
        hours = k["opening_hours"]
        src = "기본 영업시간" if k.get("hours_source") == "기본 영업시간" else "이번 주 일정"
        parts.append(f"영업시간은 카카오맵 상세({url})의 {src}을 적었다.")
    elif notice:
        hours = None
        parts.append(f"카카오맵 상세({url})에 「임시 휴업 (방문 전 업체에 확인해주세요)」 안내가 붙어 있어 영업시간은 카카오맵에서도 캡션에서도 채우지 않았다.")
    elif p.get("opening_hours"):
        hours = p["opening_hours"]
        parts.append(f"카카오맵 상세({url})에 영업시간이 없어 게시물 캡션 값을 적었다.")
    else:
        hours = None
        parts.append(f"카카오맵 상세({url})와 게시물 어디에도 요일이 있는 영업시간이 없어 비웠다.")
    if k.get("menus"):
        menus = k["menus"]
        fix = PRICE_FIX.get((code, order), {})
        if fix:
            names = {m["name"] for m in menus}
            assert set(fix) <= names, set(fix) - names
            menus = [{**m, "price": fix[m["name"]][1]} if m["name"] in fix and m["price"] == fix[m["name"]][0] else m for m in menus]
            assert all(m["price"] == fix[m["name"]][1] for m in menus if m["name"] in fix)
        parts.append(f"메뉴는 카카오맵에 글자로 등록된 {count_word(len(menus))}를 카카오맵 순서와 가격 그대로 적었다.")
    elif p.get("menus"):
        menus = p["menus"]
        parts.append(f"카카오맵에 글자로 등록된 메뉴가 없어 게시물 캡션의 메뉴 {count_word(len(menus))}를 적었다.")
    else:
        menus = None
        parts.append("카카오맵에 글자로 등록된 메뉴가 없고 게시물에도 메뉴가 없어 비웠다.")
    if p.get("opening_hours") and k.get("opening_hours"):
        parts.append("캡션의 영업시간은 카카오맵 값이 있어 쓰지 않았다.")
    if p.get("opening_hours_text") and not hours:
        parts.append(f"캡션의 요일 없는 시간(「{p['opening_hours_text'][:40]}」)은 2026-11-09 사용자 결정대로 쓰지 않았다.")
    if NOTE.get(f"{code}|{order}"): parts.append(NOTE[f"{code}|{order}"])
    out.append({"code": code, "order": order, "opening_hours": hours, "menus": menus, "reason": " ".join(parts)})
(DATA / f"place_info_{rc.RDS_SUFFIX}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
print(len(out), "hours", sum(1 for x in out if x["opening_hours"]), "menus", sum(1 for x in out if x["menus"]),
      "hours_caption", sum(1 for x in out if x["opening_hours"] and "캡션 값" in x["reason"]), "menus_caption", sum(1 for x in out if x["menus"] and "캡션의 메뉴" in x["reason"]))
