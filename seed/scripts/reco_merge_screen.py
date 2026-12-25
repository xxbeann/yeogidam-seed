"""카카오맵 화면에서 읽은 결과(data/screen/found_NN.jsonl)를 카카오 후보가 없던 칸에 붙인다. 화면의 장소 번호로 상세(kakaomap_place_info.fetch, 2초 간격)를 읽어 좌표와 분류까지 채운다.
이름이 겹치고 캡션 주소의 도로명과 번지가 같은 곳이 하나면 screen:address 로 제안하고, 지역 안에 이름이 겹치는 곳이 하나면 screen:region 으로 제안한다. 나머지는 후보로만 둔다. 모두 감사가 다시 본다.
reco_resolve.py 를 돌린 뒤 이 스크립트를 돌린다(resolved.json 을 고친다). 사용 (seed/ 에서): python3 scripts/reco_merge_screen.py
"""
from reco_env import KEYD, RR, RZ
import glob, json, os, pathlib, re, sys
os.environ["USERSHARE_ZONE"] = RZ; os.environ["USERSHARE_ALL_TYPES"] = "1"; os.environ.setdefault("KAKAO_REST_API_KEY", "x")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); sys.argv = [sys.argv[0], "none"]
import addrlib, kakaomap_place_info as K, usershare_resolve as U
src = open(pathlib.Path(__file__).with_name("reco_kakao_screen.py")).read(); ns = {"re": __import__("re"), "addrlib": addrlib, "U": U}
exec(src[src.index("def query(p):"):src.index('if a.cmd == "list":')], ns); query, query2, EVENT = ns["query"], ns["query2"], ns["EVENT"]   # 목록을 만들 때와 같은 검색어
D = U.DATA; F = {}
for f in sorted(glob.glob(str(D / "screen" / "found_*.jsonl"))):
    for l in open(f):
        if l.strip(): x = json.loads(l); F[x["q"]] = x["rows"]
R = json.load(open(D / "resolved.json")); done = {"칸": 0, "화면 결과 있음": 0, "주소 일치": 0, "지역에 하나": 0, "후보만": 0, "아직 안 찾음": 0}
def view(pid):
    s = (K.fetch(str(pid), D / "panel3").get("summary") or {}); a = s.get("address") or {}; p = s.get("point") or {}; c = s.get("category") or {}
    if not s.get("name") or not p.get("lat"): return None
    return {"kakao_place_id": str(pid), "name": s["name"], "category": " > ".join(x for x in (c.get("name1"), c.get("name2"), c.get("name3")) if x), "road_address": a.get("road"), "address": " ".join(x for x in ((a.get("road") or "").split(" ")[:2] if a.get("jibun") else []) ) + (" " if a.get("jibun") else "") + (a.get("jibun") or ""),
            "latitude": float(p["lat"]), "longitude": float(p["lon"]), "telephone": ((s.get("phone_numbers") or [{}])[0] or {}).get("tel"), "status": s.get("status"), "via": "screen"}
for code, rows in R.items():
    for r in rows:
        if r.get("picked") or r["method"].split("+")[0].replace("naver:", "") not in ("none", "far", "one_outside_region"): continue
        done["칸"] += 1; q = query(r)
        if q not in F: done["아직 안 찾음"] += 1; continue
        if not F[q] and F.get(query2(r)): q = query2(r)   # 첫 검색이 비었으면 다른 꼴로 찾은 결과를 쓴다
        if EVENT.search(r["search_name"]) and r.get("hint"):   # 팝업과 축제는 열리는 곳(힌트의 백화점, 광장)을 후보에 더한다
            for d in U.api("search/keyword.json", query=re.sub(r"\s*(지하\s*)?\d+층.*$|\s*B\d.*$", "", r["hint"]), size=5, sort="accuracy"):
                v = U.view(d); v["name_match"] = False
                if v["kakao_place_id"] not in {c["kakao_place_id"] for c in r["candidates"]}: r["candidates"].append(v)
        tk = (addrlib.addr_token(r["address_raw"])[1] or "").replace(" ", "") if r.get("address_raw") else ""   # 이름이 겹치거나 주소가 같은 줄만 상세를 읽는다
        V = [v for v in (view(x[2]) for x in F[q][:5] if str(x[2]).isdigit() and len(str(x[2])) >= 5 and (U.name_match(r["search_name"], x[0]) or (tk and tk in (x[1] or "").replace(" ", "")))) if v]
        if not V: r["method"] = r["method"].split("+")[0] + "+screen_none"; continue
        done["화면 결과 있음"] += 1; tok = addrlib.addr_token(r["address_raw"])[1] if r.get("address_raw") else None; strong, soft = U.region_words(r.get("address_raw"), r.get("hint"))
        for v in V: v["name_match"] = U.name_match(r["search_name"], v["name"])
        have = {c["kakao_place_id"] for c in V}; r["candidates"] = V + [c for c in r["candidates"] if c["kakao_place_id"] not in have]
        same = [v for v in V if tok and tok.replace(" ", "") in U.addr_of(v).replace(" ", "")]; near = [v for v in V if v["name_match"] and (strong or soft) and U.in_region(v, strong, soft)]
        if len([v for v in same if v["name_match"]]) == 1: r.update(picked=[v for v in same if v["name_match"]][0], method="screen:address"); done["주소 일치"] += 1
        elif not tok and len(near) == 1: r.update(picked=near[0], method="screen:region"); done["지역에 하나"] += 1
        else: r["method"] = r["method"].split("+")[0] + "+screen_candidates"; done["후보만"] += 1
json.dump(R, open(D / "resolved.json", "w"), ensure_ascii=False); print(done)
