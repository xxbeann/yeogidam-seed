"""되살리지 못한 drop 묶음을 카카오맵 웹에서 한 번 더 찾는다(2차). 1차(kakaomap_web_candidates.py)는 "검색 이름 + 구"만 써서,
긴 이름("한우일번지식육식당 규이치 상무점")이나 여러 도시에 있는 구("남구")에서 있는 가게도 놓쳤다.
2차 검색어: 캡션 주소의 도로명+번지, 동+지번(그 주소에 있는 가게 전부), 짧은 이름(일반어 뺀 낱말) + 동 또는 도시와 구.
사용: python3 scripts/kakaomap_web_candidates2.py --zone gwangju → data/region_audit/web2_candidates.json, web2_batch_NN.json
대상: 1차에서 match 가 아닌 drop 묶음(후보 없음, none, unsure). 판정은 서브에이전트가 하고(web2_decisions_NN.json), 반영은 apply_web_recovery.py --prefix web2.
"""
import json, glob, re, math, collections
from zonelib import ctx_from_args
from kakaomap_web import search
ctx, a = ctx_from_args(need_round=False)
AUD = ctx.data / "region_audit"
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)")
DONG = re.compile(r"([가-힣0-9]+(?:동|가|리|읍|면))\s+(산?\d+(?:-\d+)?)")
CITY = re.compile(r"^(서울|부산|대구|인천|광주|대전|울산|세종|제주|경기|강원|충북|충남|전북|전남|경북|경남)")
GENERIC = {"식당", "식육식당", "본점", "직영점", "맛집", "카페", "본관", "신관", "분점", "점"}
def short_names(k):
    toks = [t for t in re.split(r"\s+", k) if t]
    out = [k]   # 순서를 고정한다(집합을 쓰면 실행마다 검색어가 달라진다)
    core = [t for t in toks if t not in GENERIC and not re.fullmatch(r".+(점|지점)$", t)]
    if core: out.append(" ".join(core))
    for t in core:
        if len(t) >= 2: out.append(t)
    m = re.match(r"(.+?)(식당|식육식당|본점|직영점)$", k.replace(" ", ""))
    if m: out.append(m.group(1))
    return [n for n in dict.fromkeys(out) if len(n) >= 2][:4]
def norm(s): return re.sub(r"[\s()\[\]·.,&x×X+\-]", "", (s or "").lower())

web1 = {(o["key"], o["post_region"]): o for o in json.load(open(AUD / "web_candidates.json"))}
dec1 = {(d["key"], d["post_region"]): d["decision"] for f in glob.glob(str(AUD / "web_decisions_*.json")) for d in json.load(open(f))}
targets = [o for g, o in web1.items() if dec1.get(g) != "match"]
out = []
for i, o in enumerate(targets, 1):
    key = o["key"]; tok = o["post_region"].split()[-1]; queries = []
    for p in o["posts"][:4]:
        ad = p.get("address_raw") or ""
        m = STREET.search(ad)
        if m: queries.append(f"{m.group(1)} {m.group(2)}")
        d = DONG.search(ad)
        if d: queries.append(f"{d.group(1)} {d.group(2)}")
        city = (CITY.match(ad) or [None])[0] if CITY.match(ad) else None
        for n in short_names(key)[1:3]:
            if d: queries.append(f"{n} {d.group(1)}")
            if city: queries.append(f"{n} {city} {tok}")
    queries = list(dict.fromkeys(queries))[:8]
    seen, cands = {o["old_picked"]["kakao_place_id"]}, []
    nk = norm(key); names = [norm(n) for n in short_names(key)]
    for q in queries:
        for c in search(q):
            if c["kakao_place_id"] in seen: continue
            seen.add(c["kakao_place_id"])
            cn = norm(c["name"])
            c["name_hit"] = any(n and (n in cn or cn in n) for n in names)
            c["query"] = q
            cands.append(c)
    # 이름이 겹치는 후보를 앞에, 그다음 주소 검색으로 나온 그 자리 가게들
    cands.sort(key=lambda c: (not c["name_hit"],))
    out.append({**{k: o[k] for k in ("key", "post_region", "drop_reason", "old_picked", "posts")}, "queries": queries, "web_candidates": cands[:10],
                "first_round": dec1.get((o["key"], o["post_region"]), "no_candidates")})
    if i % 25 == 0: print(f"  {i}/{len(targets)}", flush=True)
json.dump(out, open(AUD / "web2_candidates.json", "w"), ensure_ascii=False, indent=1)
def short(a_): return (a_ or "").replace("전남광주통합특별시 ", "광주통합 ")
todo = out   # 후보가 없는 묶음도 넣는다(서브에이전트가 kakaomap_web.py 로 다른 이름을 더 찾아본다)
n = max(1, math.ceil(len(todo) / 45)); size = math.ceil(len(todo) / n)
for k in range(n):
    part = todo[k * size:(k + 1) * size]
    if not part: continue
    json.dump([{"key": o["key"], "post_region": o["post_region"], "old_picked": f"{o['old_picked']['name']} | {short(o['old_picked']['road_address'] or o['old_picked']['address'])}",
                "drop_reason": o["drop_reason"], "first_round": o["first_round"], "searched": o["queries"], "posts": [{"sc": p["shortcode"], "addr": p["address_raw"], "hint": p["hint"], "cap": (p.get("caption") or "")[:170]} for p in o["posts"][:4]],
                "candidates": [f"{c['kakao_place_id']} {c['name']} | {short(c['road_address'] or c['address'])} | {(c['category'] or '').split(' > ')[-1]}{' | 이름 일치' if c['name_hit'] else ''}" for c in o["web_candidates"]]}
               for o in part], open(AUD / f"web2_batch_{k:02d}.json", "w"), ensure_ascii=False, indent=0)
print(f"{ctx.zone_id}: 2차 대상 {len(out)}, 후보가 있는 묶음 {sum(1 for o in out if o['web_candidates'])}(이름 일치 후보가 있는 묶음 {sum(1 for o in out if any(c['name_hit'] for c in o['web_candidates']))}) → web2_batch {n}개")
