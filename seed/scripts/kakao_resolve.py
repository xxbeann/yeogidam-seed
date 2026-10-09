"""장소 후보 → 카카오 확정. zone.json 의 중심 좌표·주소 규칙을 쓴다.
사용: KAKAO_REST_API_KEY=... python3 scripts/kakao_resolve.py --zone gwangju --round 04-tierC
병렬: --shard 0/4 … --shard 3/4 를 동시에 돌린 뒤 --merge-shards 로 합친다(이름 2천 개면 한 프로세스로 3시간, 4개면 50분).
순서: 주소 도로명+번지 정합 → (지역이 있으면 그 지역 후보로 좁힘) → 핵심 권역 유일 → 외곽 권역 유일 → 주소 좌표 반경 300/500 재검색 → 중심 반경 상호 변형 검색 → 미확정
키는 "이름 | 지역"(지역이 없으면 이름만). 이미 확정된 키는 건너뛰고, 띄어쓰기와 기호만 다른 키나 그 지역으로 확정된 옛 이름만 키는 확정 결과를 재사용한다.
"""
import json, os, re, time, math, glob, urllib.request, urllib.parse
from zonelib import ctx_from_args, place_key, in_region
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
    k = entry["search_name"]; region = entry.get("region") or ""
    docs = api("search/keyword.json", query=k, size=15, sort="accuracy"); time.sleep(0.3)
    cands = [view(d) for d in docs]
    tokens = [t for t in (street_token(x) for x in entry.get("addresses", [])) if t]
    if tokens:
        m = [c for c in cands if any(t in ((c["road_address"] or "") + (c["address"] or "")).replace(" ", "") for t in tokens)]
        if len(m) == 1: return m[0], "address_exact", cands
        if len(m) > 1: return sorted(m, key=lambda c: c["dist_m"])[0], "address_multi_nearest", cands
    pool = cands
    if region:   # 게시물이 지역을 말했으면 그 지역 지점만 본다. 상위 15개에 없으면 지역 이름을 붙여 한 번 더 찾는다
        pool = [c for c in cands if in_region(c["address"], region)]
        if not pool:
            docs = api("search/keyword.json", query=f"{k} {region}", size=15, sort="accuracy"); time.sleep(0.3)
            pool = [c for c in map(view, docs) if in_region(c["address"], region)]; cands += pool
        if not pool: region = ""; pool = cands   # 그 지역 지점이 카카오에 없으면 예전처럼 전체를 본다(감사의 region_miss 가 잡는다)
    g = [c for c in pool if is_core(c)]
    if len(g) == 1: return g[0], "core_unique", cands
    j = [c for c in pool if is_outer(c)]
    if not g and len(j) == 1: return j[0], "outer_unique", cands
    for addr in entry.get("addresses", []):
        c0 = addr_coords(addr)
        if not c0: continue
        for name in name_variants(k):
            for radius in (300, 500):
                docs = api("search/keyword.json", query=name, x=c0[1], y=c0[0], radius=radius, sort="distance", size=15); time.sleep(0.25)
                near = [view(d, c0) for d in docs if dist_m(float(d["y"]), float(d["x"]), c0) <= radius]
                if near: return near[0], f"addr_radius_{radius}:{name}", cands
    for name in name_variants(k):
        docs = api("search/keyword.json", query=name, x=CENTER[1], y=CENTER[0], radius=RADIUS_CITY, sort="distance", size=15); time.sleep(0.25)
        c2 = [c for c in map(view, docs) if not region or in_region(c["address"], region)]
        if len(c2) == 1: return c2[0], f"city{RADIUS_CITY}_unique:{name}", cands + c2
        exact = [x for x in c2 if x["name"].replace(" ", "").startswith(name.replace(" ", ""))]
        if len(exact) == 1: return exact[0], f"city{RADIUS_CITY}_exact:{name}", cands + c2
        if len(exact) > 1: return sorted(exact, key=lambda x: x["dist_m"])[0], f"city{RADIUS_CITY}_nearest:{name}", cands + c2
    return None, None, cands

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
    print(("OK  " if pick else "REV ") + f"{k} -> " + (f"{pick['name']} [{how}] {pick['road_address'] or pick['address']}" if pick else f"{len(cands)} cands"), flush=True)
    if done % 25 == 0: save()
save()
names = {place_key(e["search_name"], e.get("region")) for e in reg}
print(f"이번 회차 이름 {len(names)} / 확정 {sum(1 for k in names if out.get(k, {}).get('picked'))} / 새로 조회 {done} / 재사용 {reused} / 파일 전체 {len(out)}")
