"""장소 후보 → 카카오 확정. zone.json 의 중심 좌표·주소 규칙을 쓴다.
사용: KAKAO_REST_API_KEY=... python3 scripts/kakao_resolve.py --zone gwangju --round 04-tierC
병렬: --shard 0/4 … --shard 3/4 를 동시에 돌린 뒤 --merge-shards 로 합친다(이름 2천 개면 한 프로세스로 3시간, 4개면 50분).
순서: 주소 도로명+번지 정합 → (지역이 있으면 그 지역 후보로 좁힘) → 핵심 권역 유일 → 외곽 권역 유일 → 주소 좌표 반경 300/500 재검색 → 중심 반경 상호 변형 검색 → 미확정
키는 "이름 | 지역"(지역이 없으면 이름만). 이미 확정된 키는 건너뛰고, 띄어쓰기와 기호만 다른 키나 그 지역으로 확정된 옛 이름만 키는 확정 결과를 재사용한다.
오매칭을 줄이는 규칙(2026-10-10, 앱 파이프라인 KakaoPlaceSearcher 와 지점 정정에서 배운 것):
- food_only zone 은 카카오 분류가 "음식점"으로 시작하는 후보만 본다(같은 이름의 공방, 꽃집, 아파트를 고르지 않는다).
- 유일 후보, 반경 검색 후보는 이름(지점명을 뗀 이름)이 겹쳐야 고른다(같은 건물의 다른 가게, 이름이 비슷한 다른 업종을 거른다).
- 같은 이름 후보가 여럿인데 주소 단서로 하나를 못 고르면 가장 가까운 곳을 고르지 않고 미확정(method: multi:...)으로 둔다.
  미확정은 카카오맵 화면 검색(zones/_reco/SCREEN.md)과 감사에서 다시 본다.
- 주소 좌표 반경 검색은 정확도순으로 받는다(거리순은 같은 건물의 다른 가게가 앞에 온다).
- 검색 API 로 못 정한 이름은 미확정으로 두고 찾은 후보를 남긴다. 카카오맵 웹 검색은 2026-12-25 부터 막혀 부르지 않는다. 부르면 오류가 나서
  검색 API 로 찾은 후보까지 버렸다(2026-12-26 에 끔). 예전 결과의 web:address, web:region_unique 는 막히기 전에 웹에서 정한 것이다.
캡션 주소를 지키는 규칙(2026-10-10, 주소 거리 점검에서 배운 것):
- 캡션에 주소가 있으면 이름으로 고르는 단계(core_unique, outer_unique, city 반경, web:region_unique)는 그 주소에서 500m(zone.json 의
  address_guard_m) 안의 후보만 받는다. 멀면 미확정(method: far:...)으로 둔다. 광주 북구 하서로 372 의 명품한우 게시물에 해남의
  대동명품한우가 붙은 일을 막는다.
- 같은 이름 키에 서로 500m 넘게 떨어진 주소가 섞여 있으면 주소마다 따로 정해 by_address 에 두고, build_seed 가 게시물 주소에 맞는 것을 쓴다.
  송정역 게시물 주소로 고른 모토이시 송정점이 수완지구 게시물에도 붙은 일을 막는다.
"""
import json, os, re, time, math, glob, urllib.request, urllib.parse
from zonelib import ctx_from_args, place_key, in_region
from kakaomap_web import detail as web_detail
def extra(ap):
    ap.add_argument("--shard", help="i/n: 등록부를 n 조각으로 나눠 i 번째만 조회하고 data/kakao_resolved.shard_i_n.json 에 쓴다(병렬 실행용)")
    ap.add_argument("--merge-shards", action="store_true", help="shard 파일들을 kakao_resolved.json 에 합치고 지운다")
    ap.add_argument("--retry-unresolved", action="store_true", help="이미 조회했지만 미확정인 이름도 다시 조회한다(기본은 건너뜀)")
ctx, a = ctx_from_args(extra)
if a.merge_shards:
    out = ctx.load_resolved(); added = 0
    for f in sorted(glob.glob(str(ctx.data / "kakao_resolved.shard_*.json"))):
        for k, v in json.load(open(f)).items():
            if not out.get(k, {}).get("picked"): out[k] = v; added += 1
        os.remove(f)
    ctx.save_resolved(out); print(f"shard 병합 {added} → 파일 전체 {len(out)}"); raise SystemExit
KEY = os.environ.get("KAKAO_REST_API_KEY"); assert KEY, "KAKAO_REST_API_KEY 필요"
Z = ctx.zone; CENTER = (Z["center"]["lat"], Z["center"]["lng"]); RADIUS_CITY = Z.get("radius_city_m", 8000)
A = Z.get("address", {}); UNIFIED = A.get("unified_prefix"); CORE = tuple(A.get("core_districts") or []); CORE_LEGACY = A.get("core_legacy_prefix")
OUTER_LEGACY = tuple(A.get("outer_legacy_prefixes") or ([A["outer_legacy_prefix"]] if A.get("outer_legacy_prefix") else []))  # 외곽 접두는 여러 개 가능(부산: 경남·울산)
VARIANT_PATS = Z.get("name_variant_patterns") or [r"\s*(본점|직영점|\d?호점|점)$"]
FOOD_ONLY = Z.get("food_only", True)
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
import addrlib
GUARD_M = Z.get("address_guard_m", 500)   # 캡션 주소가 있으면 그 주소에서 이만큼 안의 후보만 이름으로 고른다
_anchor = {}
def anchors(entry):   # 게시물 주소들의 좌표(못 구한 주소는 뺀다)
    key = tuple(entry.get("addresses") or [])
    if key not in _anchor: _anchor[key] = [c for c in (addrlib.coords(x) for x in key) if c]
    return _anchor[key]
def near_caption(entry, c):   # 주소 좌표가 없으면 막지 않는다
    an = anchors(entry)
    return not an or any(addrlib.dist_m(float(c["latitude"]), float(c["longitude"]), x[0], x[1]) <= GUARD_M for x in an)
def address_groups(entry):   # 주소 낱말이 다르고 서로 GUARD_M 넘게 떨어진 주소가 둘 이상이면 {낱말: 주소}(게시물 주소마다 따로 정한다)
    groups = {}
    for x in entry.get("addresses") or []:
        tok = addrlib.addr_token(x)[1]
        if tok and tok not in groups: groups[tok] = x
    if len(groups) < 2: return {}
    pts = [c for c in (addrlib.coords(x) for x in groups.values()) if c]
    if len(pts) < 2 or max(addrlib.dist_m(p[0], p[1], q[0], q[1]) for p in pts for q in pts) <= GUARD_M: return {}
    return groups
def nnorm(s): return re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
def core_name(name):   # 지점명을 뗀 이름
    toks = (name or "").split()
    if len(toks) > 1 and BRANCH.search(toks[-1]): toks = toks[:-1]
    c = nnorm(" ".join(toks))
    return BRANCH.sub("", c) if len(toks) == 1 and len(BRANCH.sub("", c)) >= 2 else c
def name_match(query, cand_name):   # 검색 이름과 후보 이름이 같은 가게 이름을 담는가
    q, c = core_name(query), nnorm(cand_name)
    return len(q) >= 2 and (q in c or core_name(cand_name) in nnorm(query))
def food(cands): return [c for c in cands if not FOOD_ONLY or (c.get("category") or "").startswith("음식점")]
def web_view(pid):   # 카카오맵 웹 상세 → 검색 API 와 같은 꼴(주소는 좌표로 다시 받아 맞춘다)
    d = web_detail(pid)
    if not d or not d.get("lat"): return None
    lat, lng = float(d["lat"]), float(d["lon"])
    ad = api("geo/coord2address.json", x=lng, y=lat); time.sleep(0.25)
    return {"kakao_place_id": str(pid), "name": d["name"], "category": d.get("category"), "latitude": lat, "longitude": lng, "telephone": d.get("tel"),
            "road_address": ((ad[0].get("road_address") or {}).get("address_name") if ad else None) or d.get("road_address"),
            "address": ((ad[0].get("address") or {}).get("address_name") if ad else None) or d.get("jibun"), "dist_m": round(dist_m(lat, lng))}
web_search = lambda q: []   # 2026-12-25 부터 막혔다(reco_resolve.py 와 같음). 남은 이름은 카카오맵 화면으로 찾는다
def web_fallback(entry, region):
    k = entry["search_name"]; tokens = [t for t in (street_token(x) for x in entry.get("addresses", [])) if t]
    queries = ([f"{v} {region.split()[-1]}" for v in name_variants(k)] if region else []) + name_variants(k)[:2] + [re.sub(r"(\d)", r" \1", t, count=1) for t in tokens]
    seen, hits = set(), []
    for q in list(dict.fromkeys(queries))[:6]:
        for c in web_search(q):
            if c["kakao_place_id"] in seen: continue
            seen.add(c["kakao_place_id"])
            if (FOOD_ONLY and not (c.get("category") or "").startswith("음식점")) or not name_match(k, c["name"]): continue
            addrs = f"{c.get('road_address') or ''}{c.get('address') or ''}".replace(" ", "")
            hits.append((c, any(t in addrs for t in tokens), not region or in_region(f"{c.get('road_address') or ''} {c.get('address') or ''}", region)))
    sure = {c["kakao_place_id"] for c, ah, _ in hits if ah}
    if len(sure) == 1: v = web_view(sure.pop()); return (v, "web:address") if v else (None, None)
    inreg = {c["kakao_place_id"] for c, _, rh in hits if rh}
    if region and len(inreg) == 1:
        v = web_view(inreg.pop())
        if v and near_caption(entry, v): return v, "web:region_unique"
        return (None, "far:web:region_unique") if v else (None, None)
    return None, ("web:multi" if hits else None)

def api(path, **params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?{q}", headers={"Authorization": f"KakaoAK {KEY}"})
    with urllib.request.urlopen(req, timeout=15) as r: return json.load(r).get("documents", [])
def dist_m(lat, lng, ref=CENTER):
    dy = (lat - ref[0]) * 111320; dx = (lng - ref[1]) * 111320 * math.cos(math.radians(ref[0])); return (dx*dx + dy*dy) ** 0.5
def view(d, ref=CENTER):
    return {"kakao_place_id": d["id"], "name": d["place_name"], "category": d.get("category_name"), "road_address": d.get("road_address_name") or None,
            "address": d.get("address_name") or None, "latitude": float(d["y"]), "longitude": float(d["x"]), "telephone": d.get("phone") or None, "dist_m": round(dist_m(float(d["y"]), float(d["x"]), ref))}
def is_core(c):
    a = c["address"] or ""
    if CORE_LEGACY and a.startswith(CORE_LEGACY): return True
    if UNIFIED and a.startswith(UNIFIED):
        parts = a.split(); return len(parts) > 1 and parts[1] in CORE
    return False
def is_outer(c):
    a = c["address"] or ""
    if OUTER_LEGACY and a.startswith(OUTER_LEGACY): return True
    return bool(UNIFIED) and a.startswith(UNIFIED) and not is_core(c)
def street_token(addr):
    m = re.search(r"([가-힣A-Za-z0-9]+(?:로|길)\s*\d+(?:-\d+)?)", addr or ""); return m.group(1).replace(" ", "") if m else None
def addr_coords(addr):
    docs = api("search/address.json", query=re.sub(r"\s*\d*층.*$", "", addr).strip(), size=1); time.sleep(0.25)
    return (float(docs[0]["y"]), float(docs[0]["x"])) if docs else None
def name_variants(k):
    v = [k]
    for pat in VARIANT_PATS:
        b = re.sub(pat, "", k).strip()
        if b and b not in v: v.append(b)
    ns = k.replace(" ", "")
    if ns not in v: v.append(ns)
    return v
def resolve(entry):
    pick, how, cands = resolve_api(entry)
    if pick: return pick, how, cands
    wpick, whow = web_fallback(entry, entry.get("region") or "")
    if wpick: return wpick, whow, cands
    return None, how or whow, cands
def resolve_api(entry):
    k = entry["search_name"]; region = entry.get("region") or ""
    docs = api("search/keyword.json", query=k, size=15, sort="accuracy"); time.sleep(0.3)
    cands = food([view(d) for d in docs])
    tokens = [t for t in (street_token(x) for x in entry.get("addresses", [])) if t]
    if tokens:
        m = [c for c in cands if any(t in ((c["road_address"] or "") + (c["address"] or "")).replace(" ", "") for t in tokens)]
        if len(m) == 1: return m[0], "address_exact", cands
        if len(m) > 1:   # 같은 주소에 가게가 여럿이면 이름이 겹치는 하나만 고른다(가까운 곳을 고르지 않는다)
            mn = [c for c in m if name_match(k, c["name"])]
            if len(mn) == 1: return mn[0], "address_exact_name", cands
            return None, "multi:address", cands
    pool = cands
    if region:   # 게시물이 지역을 말했으면 그 지역 지점만 본다. 상위 15개에 없으면 지역 이름을 붙여 한 번 더 찾는다
        pool = [c for c in cands if in_region(c["address"], region)]
        if not pool:
            docs = api("search/keyword.json", query=f"{k} {region}", size=15, sort="accuracy"); time.sleep(0.3)
            pool = [c for c in food(map(view, docs)) if in_region(c["address"], region)]; cands += pool
        if not pool: region = ""; pool = cands   # 그 지역 지점이 카카오에 없으면 예전처럼 전체를 본다(감사의 region_miss 가 잡는다)
    far = None   # 이름으로는 하나뿐이지만 캡션 주소에서 먼 후보(같은 이름의 다른 지점이나 다른 가게일 수 있어 고르지 않는다)
    g = [c for c in pool if is_core(c)]
    if len(g) == 1 and name_match(k, g[0]["name"]):
        if near_caption(entry, g[0]): return g[0], "core_unique", cands
        far = "core_unique"
    j = [c for c in pool if is_outer(c)]
    if not g and len(j) == 1 and name_match(k, j[0]["name"]):
        if near_caption(entry, j[0]): return j[0], "outer_unique", cands
        far = "outer_unique"
    for addr in entry.get("addresses", []):
        c0 = addr_coords(addr)
        if not c0: continue
        for name in name_variants(k):
            for radius in (300, 500):
                docs = api("search/keyword.json", query=name, x=c0[1], y=c0[0], radius=radius, sort="accuracy", size=15); time.sleep(0.25)
                near = [c for c in food(view(d, c0) for d in docs) if c["dist_m"] <= radius and name_match(name, c["name"])]
                if near: return near[0], f"addr_radius_{radius}:{name}", cands
    for name in name_variants(k):
        docs = api("search/keyword.json", query=name, x=CENTER[1], y=CENTER[0], radius=RADIUS_CITY, sort="distance", size=15); time.sleep(0.25)
        c2 = [c for c in food(map(view, docs)) if not region or in_region(c["address"], region)]
        if len(c2) == 1 and name_match(name, c2[0]["name"]):
            if near_caption(entry, c2[0]): return c2[0], f"city{RADIUS_CITY}_unique:{name}", cands + c2
            far = far or f"city{RADIUS_CITY}_unique"; continue
        exact = [x for x in c2 if x["name"].replace(" ", "").startswith(name.replace(" ", ""))]
        if len(exact) == 1:
            if near_caption(entry, exact[0]): return exact[0], f"city{RADIUS_CITY}_exact:{name}", cands + c2
            far = far or f"city{RADIUS_CITY}_exact"; continue
        if len(exact) > 1: return None, f"multi:city{RADIUS_CITY}:{name}", cands + c2   # 같은 이름 지점이 여럿이면 가까운 곳을 고르지 않는다
    return None, (f"far:{far}" if far else None), cands

reg = json.load(open(ctx.d("place_registry"))); out = ctx.load_resolved()
shard_file = None; mine = {}
if a.shard:
    si, sn = map(int, a.shard.split("/")); reg = [e for i, e in enumerate(reg) if i % sn == si]
    shard_file = ctx.data / f"kakao_resolved.shard_{si}_{sn}.json"
    if shard_file.exists(): mine = json.load(open(shard_file)); out.update({k: v for k, v in mine.items() if k not in out})
def save():
    if shard_file: json.dump(mine, open(shard_file, "w"), ensure_ascii=False, indent=1)
    else: ctx.save_resolved(out)
def nk(x): return re.sub(r"[\s\-·.,()\[\]'\"!?]", "", (x or "").lower())
norm_index = {}
for k0, v0 in out.items():
    if v0.get("picked"): norm_index.setdefault(nk(k0), k0)
reused = done = 0
for e in reg:
    k = place_key(e["search_name"], e.get("region"))
    if k in out and out[k].get("picked"): continue
    if k in out and (out[k].get("method") or "").startswith("dropped:"): continue
    if k in out and "method" in out[k] and not out[k].get("picked") and not a.retry_unresolved: continue  # 이미 조회한 미확정 이름
    src = norm_index.get(nk(k))
    if not src and e.get("region"):   # 지역을 붙이기 전의 옛 키(이름만)가 이미 그 지역 지점으로 확정돼 있으면 다시 조회하지 않는다
        s0 = norm_index.get(nk(e["search_name"]))
        if s0 and in_region(out[s0]["picked"].get("address"), e["region"]): src = s0
    if src and src != k and not e.get("addresses"):
        out[k] = mine[k] = {**e, "picked": out[src]["picked"], "method": f"reuse:{src}", "candidates": out[src].get("candidates", [])[:6]}; reused += 1; continue
    try: pick, how, cands = resolve(e)
    except Exception as ex: pick, how, cands = None, f"error:{ex}", []
    out[k] = mine[k] = {**e, "picked": pick, "method": how, "candidates": sorted(cands, key=lambda c: c["dist_m"])[:6]}; done += 1
    groups = address_groups(e)   # 같은 이름 키의 게시물 주소가 서로 멀면 한 게시물 주소로 고른 장소를 다른 게시물에 나눠 쓰지 않는다(build_seed 가 by_address 를 쓴다)
    if groups:
        out[k]["by_address"] = {}
        for tok, x in groups.items():
            try: p2, h2, _ = resolve({**e, "addresses": [x]})
            except Exception as ex: p2, h2 = None, f"error:{ex}"
            out[k]["by_address"][tok] = {"picked": p2, "method": h2}
    print(("OK  " if pick else "REV ") + f"{k} -> " + (f"{pick['name']} [{how}] {pick['road_address'] or pick['address']}" if pick else f"{len(cands)} cands"), flush=True)
    if done % 25 == 0: save()
save()
names = {place_key(e["search_name"], e.get("region")) for e in reg}
print(f"이번 회차 이름 {len(names)} / 확정 {sum(1 for k in names if out.get(k, {}).get('picked'))} / 새로 조회 {done} / 재사용 {reused} / 파일 전체 {len(out)}")
