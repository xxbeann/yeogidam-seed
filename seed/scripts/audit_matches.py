"""이번 회차 이름 중 약한 확정을 감사 대상으로 추린다(이미 감사한 항목 제외). 셋으로 나눠 audit_targets{suffix}_a/b/c.json 도 만든다.
사용: python3 scripts/audit_matches.py --zone gwangju --round 04-tierC
관문: 이름 2-gram 유사도 < 0.5 / 권역 충돌(캡션은 지역인데 확정 주소가 권역 밖) / 지역 불일치(키의 지역과 확정 주소의 시, 군, 구가 다름) / 주소 정합이 아닌 확정 중 유사도 < 0.7
"""
import json, re, collections
from zonelib import ctx_from_args, place_key, in_region as same_region   # in_region 은 아래에서 권역 안 여부 변수로 쓰고 있다
ctx, a = ctx_from_args()
Z = ctx.zone; A = Z.get("address", {}); UNIFIED = A.get("unified_prefix"); LEGACY = tuple(p for p in [A.get("core_legacy_prefix"), A.get("outer_legacy_prefix"), *(A.get("outer_legacy_prefixes") or [])] if p)
CONFLICT = re.compile(Z["region_conflict_terms"]) if Z.get("region_conflict_terms") else None
def norm(s): return re.sub(r"[\s\-·.,()\[\]'\"!?]", "", (s or "").lower())
def bigrams(s): return {s[i:i+2] for i in range(len(s)-1)} if len(s) > 1 else {s}
def sim(a, b): A_, B_ = bigrams(norm(a)), bigrams(norm(b)); return len(A_ & B_) / max(1, min(len(A_), len(B_)))
res = ctx.load_resolved(); names = {place_key(r["search_name"], r.get("region")) for r in json.load(open(ctx.d("place_registry")))}
OK_METHODS = ("core_unique", "outer_unique", "gwangju_unique", "jeonnam_unique", "addr_radius_300", "addr_radius_500", "address_multi_nearest", "reuse") + tuple(f"city{Z.get('radius_city_m', 8000)}_{x}" for x in ("unique", "exact"))
targets, stats = [], collections.Counter()
for k in names:
    e = res.get(k)
    if not e: continue
    p = e.get("picked"); m = (e.get("method") or "none").split(":")[0]; stats[m] += 1
    if not p or e.get("audit"): continue
    s = max([sim(k, p["name"])] + [sim(n, p["name"]) for n in e.get("names", [])])
    addr = p.get("address") or ""; ev = " ".join(e.get("addresses", []) + e.get("hints", []))
    in_region = (UNIFIED and addr.startswith(UNIFIED)) or addr.startswith(LEGACY)
    region_conflict = bool(CONFLICT and CONFLICT.search(ev)) and not in_region
    reasons = []
    if s < 0.5: reasons.append(f"name_sim={s:.2f}")
    if region_conflict: reasons.append("region_conflict")
    if e.get("region") and not same_region(addr, e["region"]): reasons.append(f"region_miss={e['region']}")
    if m != "address_exact" and not (m in OK_METHODS and s >= 0.7): reasons.append(f"weak_method={e['method']}")
    if reasons:
        targets.append({"search_name": k, "names": e.get("names"), "addresses": e.get("addresses"), "hints": e.get("hints"), "posts": e.get("posts"),
                        "picked": {kk: p.get(kk) for kk in ("kakao_place_id", "name", "category", "road_address", "address")}, "method": e.get("method"), "reasons": reasons,
                        "candidates": [{kk: c.get(kk) for kk in ("kakao_place_id", "name", "category", "road_address", "address", "dist_m")} for c in e.get("candidates", [])[:5]]})
json.dump(targets, open(ctx.d("audit_targets"), "w"), ensure_ascii=False, indent=1)
n = (len(targets) + 2) // 3
for i in range(3): json.dump(targets[i*n:(i+1)*n], open(ctx.data / f"audit_targets{ctx.suffix}_{chr(97+i)}.json", "w"), ensure_ascii=False, indent=1)
print(f"이름 {len(names)} 확정 {sum(1 for k in names if res.get(k, {}).get('picked'))} 감사 대상 {len(targets)} (a/b/c {n},{n},{len(targets)-2*n}) {dict(stats)}")
