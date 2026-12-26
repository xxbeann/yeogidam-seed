"""적재한 게시물에서 파싱은 했지만 카카오 장소를 정하지 못한 가게 이름을 카카오맵 웹으로 다시 찾는다(빠진 가게 되살리기).
처음 확정은 카카오 검색 API 로만 찾아서 새 가게, 글자 인식 오타, 긴 이름, 지점명이 붙은 이름을 많이 놓쳤다.
검색어: 이름 + 지역, 이름, 지점명과 일반어를 뗀 이름, 캡션 주소의 도로명과 번지, 동과 지번. 음식점 분류만 후보로 받는다.
이름 비교와 검색어는 이름에 붙은 지역 낱말(정읍, 첨단, 해운대 같은)을 뗀 꼴도 쓴다. 처음에는 "허브원 정읍"이 "허브원"과 겹치지 않는다고 봐서
광주 50개, 부산 72개 이름 묶음을 판정에서 빠뜨렸다(2026-10-10, unres2_batch_NN.json 으로 다시 판정).
바로 정하는 경우: 이름(지점명을 뗀 이름)이 같은 음식점 후보가 캡션의 도로명과 번지 또는 지번까지 같을 때만. 나머지 이름 겹치는 후보가 있는 묶음은
서브에이전트가 판정한다(unres_batch_NN.json → unres_decisions_NN.json).
2026-12-25 부터 카카오맵 웹 검색이 막혀 후보는 찾지 못한다. 지금은 못 찾은 이름과 검색어를 unres_screen.json 에 적고 끝내며, 앞서 찾은 후보와 판정 파일은 고치지 않는다.
찾는 일은 카카오맵 화면에서 한다(zones/_reco/SCREEN.md).
사용: python3 scripts/unresolved_web_candidates.py --zone gwangju → data/region_audit/unres_screen.json
"""
import json, glob, re, math, collections
from zonelib import ctx_from_args, place_key
search = lambda q: []   # 카카오맵 웹 검색은 2026-12-25 부터 막혔다(reco_resolve.py 와 같음)
from addrlib import CITIES
ctx, a = ctx_from_args(need_round=False)
AUD = ctx.data / "region_audit"; AUD.mkdir(exist_ok=True)
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)")
LOT = re.compile(r"([가-힣0-9]+(?:동|가|리|읍|면))\s+(산?\d+(?:-\d+)?)")
GENERIC = {"식당", "맛집", "카페", "본점", "직영점", "분점", "본관", "신관", "점"}
AREA = CITIES | set(ctx.zone.get("area_terms") or []) | set(ctx.zone.get("region_terms") or []) | {"광주", "부산", "서울"}
def strip_area(name):   # "허브원 정읍", "첨단 쿠우쿠우" 처럼 이름에 붙은 지역 낱말을 뗀다(다 지역 낱말이면 그대로 둔다)
    toks = [t for t in (name or "").split() if not (t in AREA or (len(t) >= 3 and t[:-1] in AREA and t[-1] in "시군구동"))]
    return " ".join(toks) or name
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
def norm(s): return re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
def core(name):   # 지역 낱말, 일반어, 지점명을 뗀 가게 이름
    toks = [t for t in strip_area(name).split() if t not in GENERIC]
    if len(toks) > 1 and BRANCH.search(toks[-1]): toks = toks[:-1]
    c = norm(" ".join(toks))
    return BRANCH.sub("", c) if len(toks) == 1 and len(BRANCH.sub("", c)) >= 2 else c
def variants(name):
    out = [name] + ([strip_area(name)] if strip_area(name) != name else [])
    toks = [t for t in name.split() if t not in GENERIC]
    if len(toks) > 1 and BRANCH.search(toks[-1]): out.append(" ".join(toks[:-1]))
    if len(toks) > 1: out += [t for t in toks if len(t) >= 2 and not BRANCH.search(t)][:2]
    return list(dict.fromkeys(v for v in out if len(norm(v)) >= 2))[:4]

res = ctx.load_resolved(); posts = ctx.load_posts()
parse = {}
for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
    for sc, pls in json.load(open(f)).items(): parse.setdefault(sc, pls)
seeded = {}
for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")):
    sd = json.load(open(f)); pl = {p["kakao_place_id"]: p["name"] for p in sd["places"]}
    for r in sd["reels"]: seeded[r["shortcode"]] = (f.split("/")[-2], [pl.get(k) for k in r["kakao_place_ids"]], r["kakao_place_ids"])
groups = collections.OrderedDict()
for sc, (rid, linked_names, linked_ids) in seeded.items():
    for p in parse.get(sc, []):
        if p.get("relevant") is False: continue
        rk = ctx.region_of(p.get("address_raw"), p.get("hint"))
        e = res.get(place_key(p["search_name"], rk)) or res.get(p["search_name"]) or {}
        if e.get("picked") or (e.get("method") or "").startswith("dropped"): continue
        g = groups.setdefault((p["search_name"], rk or ""), {"name": p["search_name"], "region": rk or "", "posts": []})
        g["posts"].append({"shortcode": sc, "round": rid, "address": p.get("address_raw"), "hint": p.get("hint"), "linked_now": [n for n in linked_names if n][:12],
                           "linked_ids": linked_ids, "caption": ((posts.get(sc) or {}).get("caption") or "")[:300]})
print(f"{ctx.zone_id}: 못 찾은 이름 묶음 {len(groups)}개(게시물 연결 {sum(len(g['posts']) for g in groups.values())})", flush=True)

out, auto = [], []
for i, g in enumerate(groups.values(), 1):
    qs = []
    for v in variants(g["name"]):
        if g["region"]: qs.append(f"{v} {g['region'].split()[-1]}")
        qs.append(v)
    for p in g["posts"][:3]:
        ad = p.get("address") or ""
        m = STREET.search(ad); l = LOT.search(ad)
        if m: qs.append(f"{m.group(1)} {m.group(2)}")
        if l: qs.append(f"{l.group(1)} {l.group(2)}")
    qs = list(dict.fromkeys(qs))[:6]
    cands, seen = [], set()
    for q in qs:
        for c in search(q):
            if c["kakao_place_id"] in seen or not (c.get("category") or "").startswith("음식점"): continue
            seen.add(c["kakao_place_id"])
            c["name_hit"] = bool(core(g["name"])) and (core(g["name"]) in norm(c["name"]) or core(c["name"]) == core(g["name"]))
            addrs = f"{c.get('road_address') or ''} {c.get('address') or ''}"
            c["addr_hit"] = any((STREET.search(p.get("address") or "") and " ".join(STREET.search(p["address"]).groups()) in addrs) or
                                (LOT.search(p.get("address") or "") and " ".join(LOT.search(p["address"]).groups()) in addrs) for p in g["posts"])
            c["query"] = q; cands.append(c)
    cands.sort(key=lambda c: (not (c["name_hit"] and c["addr_hit"]), not c["name_hit"], not c["addr_hit"]))
    g["candidates"] = cands[:8]; g["queries"] = qs
    sure = [c for c in cands if c["name_hit"] and c["addr_hit"]]
    if len({c["kakao_place_id"] for c in sure}) == 1:
        g["auto"] = sure[0]["kakao_place_id"]
        for p in g["posts"]:
            if sure[0]["kakao_place_id"] not in p["linked_ids"]:
                auto.append({"shortcode": p["shortcode"], "op": "add", "new": sure[0]["kakao_place_id"], "key": g["name"],
                             "reason": f"파싱했지만 처음 확정에서 못 찾은 {g['name']}을 카카오맵 웹에서 이름과 캡션 주소가 같은 {sure[0]['name']}({sure[0].get('road_address') or sure[0].get('address')})로 찾아 덧붙인다."})
    out.append(g)
    if i % 50 == 0: print(f"  {i}/{len(groups)}", flush=True)
if not any(g["candidates"] for g in out):   # 웹 검색이 꺼져 있으면 화면에서 찾을 목록만 남긴다
    json.dump([{k: g[k] for k in ("name", "region", "queries", "posts")} for g in out], open(AUD / "unres_screen.json", "w"), ensure_ascii=False, indent=1)
    print(f"{ctx.zone_id}: 카카오맵 화면에서 찾을 이름 {len(out)}개 → unres_screen.json"); raise SystemExit
json.dump(out, open(AUD / "unres_candidates.json", "w"), ensure_ascii=False, indent=1)
json.dump(auto, open(AUD / "unres_auto.json", "w"), ensure_ascii=False, indent=1)
todo = [g for g in out if not g.get("auto") and any(c["name_hit"] for c in g["candidates"])]
for f in glob.glob(str(AUD / "unres_batch_*.json")): __import__("os").remove(f)
n = max(1, math.ceil(len(todo) / 45)) if todo else 0; size = math.ceil(len(todo) / n) if n else 0
for k in range(n):
    json.dump([{"name": g["name"], "region": g["region"], "posts": [{x: p[x] for x in ("shortcode", "address", "hint", "linked_now", "caption")} for p in g["posts"][:4]],
                "candidates": [f"{c['kakao_place_id']} {c['name']} | {c.get('road_address') or c.get('address')} | {(c.get('category') or '').split(' > ')[-1]}{' | 이름 겹침' if c['name_hit'] else ''}{' | 주소 같음' if c['addr_hit'] else ''}" for c in g["candidates"]]}
               for g in todo[k * size:(k + 1) * size]], open(AUD / f"unres_batch_{k:02d}.json", "w"), ensure_ascii=False, indent=0)
print(f"{ctx.zone_id}: 바로 정함 {sum(1 for g in out if g.get('auto'))}묶음(덧붙일 연결 {len(auto)}) | 판정할 묶음 {len(todo)} → unres_batch {n}개 | 이름 겹치는 후보 없음 {sum(1 for g in out if not g.get('auto') and not any(c['name_hit'] for c in g['candidates']))}")
