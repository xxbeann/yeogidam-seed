"""실사용자 공유 결과(zones/_usershare, zones/_userpartial)에서 앱 2.0.0 기준으로 빠진 장소를 카카오로 확정한다(2026-10-19 사용자 결정).
앱 2.0.0 은 음식점, 관광지, 숙소, 쇼핑몰, 행사장 등 장소 유형을 가리지 않고 저장하므로(2026-Yeogidam be-dev GeminiPlaceNameExtractor),
실사용자 공유 결과도 게시물이 방문하거나 추천하거나 소개한 장소를 유형과 상관없이 넣는다. 시드 계정 회차는 지금처럼 먹고 마시는 가게만 넣는다.
확정 규칙은 usershare_resolve.py 의 resolve() 를 음식점 거름만 끄고 그대로 쓴다(이름이 겹치고 캡션 주소나 전화가 같거나 캡션 주소 500m 안이면 바로 확정,
지역 안에 하나뿐이거나 여럿이면 감사). 음식점 거름이 없으면 같은 이름의 주차장, 화장실, 정문 같은 하위 시설이 먼저 잡히므로,
고른 장소 이름에 검색 이름에 없는 하위 시설 낱말이 붙거나, 큰 장소 이름 뒤에 지점처럼 붙은 가게이거나(롯데월드몰 → 버거집 롯데월드몰점),
서브에이전트가 적은 장소 유형과 카카오 분류가 어긋나면 바로 확정하지 않고 감사로 넘긴다.
입력: data/appstd_found.json(서브에이전트가 게시물마다 빠진 장소를 적은 것: code, missing[name_as_written, search_name, type, address_raw, hint, phone, from, evidence, after_kakao_place_id])
쓰는 것: data/appstd_resolved.json(게시물별 행, 순서 키 order 는 1000 부터), data/appstd_review.json(감사 대상)
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/appstd_resolve.py --zone _usershare
"""
import argparse, json, os, pathlib, re, sys
ap = argparse.ArgumentParser(); ap.add_argument("--zone", required=True, choices=["_usershare", "_userpartial"]); a = ap.parse_args()
os.environ["USERSHARE_ZONE"] = a.zone
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import addrlib
import usershare_resolve as ur
ur.FOOD_ONLY = False

DATA = ur.DATA
SUB = re.compile(r"(주차장|화장실|정문|후문|입구(?!역)|출구|매표소|안내소|관리사무소|정류장|승강장|ATM|충전소|흡연|주차타워)")   # 건대입구역점 같은 지점명은 하위 시설이 아니다
FACILITY = re.compile(r"(쇼핑몰|백화점|해변|해수욕장|공원|호수|하천|도서관|시장|주차장|주민센터|포토부스|사진관|서점|행사장|미술관|박물관|전시)")
FOODTYPE = re.compile(r"(음식점|식당|카페|술집|베이커리|빵|디저트|포차|주점|바$)")
def doubt(m, pk):   # 바로 확정해도 되는지 다시 본다. 음식점 거름이 없으면 큰 장소 이름으로 그 안이나 옆의 가게가 잡힌다(롯데월드몰 → 버거집 롯데월드몰점)
    name, q = ur.nnorm(pk["name"]), ur.nnorm(ur.core_name(m["search_name"]))
    if SUB.search(pk["name"]) and not SUB.search(m["search_name"]): return "sub_facility"
    if q and re.fullmatch(".+" + re.escape(q) + r"\d*호?점", name): return "store_inside"
    cat, t = pk.get("category") or "", m.get("type") or ""
    if FACILITY.search(t) and not FOODTYPE.search(t) and cat.startswith("음식점"): return "type_mismatch"
    if FOODTYPE.search(t) and not FACILITY.search(t) and not cat.startswith("음식점"): return "type_mismatch"
    return None
posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json"))}
found = json.load(open(DATA / "appstd_found.json"))
resolved, review = {}, []
for e in found:
    code = e["code"]; rows = []
    for k, m in enumerate(e.get("missing") or []):
        p = {"search_name": m["search_name"], "address_raw": m.get("address_raw"), "hint": m.get("hint"), "phone": m.get("phone"), "from": m.get("from")}
        try: r = ur.resolve(p, posts.get(code, {}))
        except Exception as ex: r = {"picked": None, "method": f"error:{ex}", "auto": False, "candidates": []}
        pk = r.get("picked")
        why = doubt(m, pk) if r.get("auto") and pk else None
        if why: r["auto"] = False; r["method"] += "+" + why
        r["candidates"] = sorted(r.get("candidates") or [], key=lambda c: (not c.get("name_match"), min((c.get("dist_m") or {}).values() or [10**8])))[:8]
        row = {"order": 1000 + k, **{f: m.get(f) for f in ("name_as_written", "search_name", "type", "address_raw", "hint", "phone", "from", "evidence", "after_kakao_place_id", "confidence")}, **r}
        rows.append(row)
        print(("OK  " if row["auto"] else "REV ") + f"{code} {m['search_name']} ({m.get('type')}) -> " + (f"{pk['name']} [{row['method']}] {pk.get('category')} | {pk.get('road_address') or pk.get('address')}" if pk else f"[{row['method']}] 후보 {len(row['candidates'])}"), flush=True)
        if not row["auto"]:
            review.append({"key": f"{code}#{row['order']}", "code": code, "order": row["order"], "url": f"https://www.instagram.com/p/{code}/", "caption": (posts.get(code, {}).get("caption") or "")[:1500],
                           "place": {f: m.get(f) for f in ("name_as_written", "search_name", "type", "address_raw", "hint", "phone", "from", "evidence")},
                           "proposed": row["picked"], "method": row["method"], "candidates": row["candidates"], "anchors": row.get("anchors")})
    if rows: resolved[code] = rows
json.dump(ur._cache, open(ur.CACHE_F, "w"), ensure_ascii=False); addrlib.save_cache()
json.dump(resolved, open(DATA / "appstd_resolved.json", "w"), ensure_ascii=False, indent=1)
json.dump(review, open(DATA / "appstd_review.json", "w"), ensure_ascii=False, indent=1)
n = sum(len(v) for v in resolved.values()); auto = sum(1 for v in resolved.values() for r in v if r["auto"])
print(f"게시물 {len(resolved)} / 빠진 장소 {n} / 바로 확정 {auto} / 감사 {len(review)}")
