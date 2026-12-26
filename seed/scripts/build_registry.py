"""parsed_chunks{suffix}/ + parsed_media{suffix}/ → place_registry{suffix}.json (search_name + 지역 단위 병합) + post_places_merged{suffix}.json
해외 글(overseas: true)과 해외 장소 칸은 카카오로 찾으면 국내의 같은 이름 가게에 붙으므로 두 파일에 넣지 않고 overseas{suffix}.json 에 목록만 남긴다(2026-12-26). build_seed.py 는 Google 장소를 쓰지 못해 회차에도 들어가지 않는다.
지역은 게시물 자체의 address_raw, hint 에서 뽑은 시, 군, 구 토큰(zone.json 의 region_terms)이고, 없으면 빈 지역 항목에 모인다. 같은 이름이라도 지역이 다르면 다른 항목이다.
사용: python3 scripts/build_registry.py --zone gwangju --round 04-tierC
"""
import json, glob, collections
from zonelib import ctx_from_args, place_key
def extra(ap): ap.add_argument("--drop-low-media", action="store_true", help="이미지 판독(OCR) 결과 중 confidence low 인 장소는 제외한다(깨진 글자로 엉뚱한 가게가 잡히는 것 방지)")
ctx, a = ctx_from_args(extra)
reg = collections.OrderedDict(); merged = {}
entries = []
for f in sorted(glob.glob(str(ctx.ddir("parsed_chunks") / "*.json"))): entries += json.load(open(f))
by_code = {d["code"]: d for d in entries}
for f in sorted(glob.glob(str(ctx.ddir("parsed_media") / "*.json"))):
    m = json.load(open(f)); base = by_code.get(m["code"])
    if a.drop_low_media: m["places"] = [pl for pl in (m.get("places") or []) if pl.get("confidence") != "low"]
    if not m.get("places"): continue
    if base is None: entries.append(m); by_code[m["code"]] = m; continue
    if m.get("overseas"): base["overseas"] = True
    base["relevant"] = True; start = len(base.get("places") or [])
    base["places"] = (base.get("places") or []) + [{**pl, "order": start + i} for i, pl in enumerate(sorted(m["places"], key=lambda x: x.get("order", 0)))]
overseas = []
for d in entries:
    sc = d["code"]
    if not d.get("relevant") or not d.get("places"): continue
    away = [p for p in d["places"] if d.get("overseas") or p.get("overseas")]; home = [p for p in d["places"] if p not in away]
    if away: overseas.append({"code": sc, "url": f"https://www.instagram.com/p/{sc}/", "places": away, **({"mixed": True} if home else {})})
    if not home: continue
    merged[sc] = []
    for p in sorted(home, key=lambda x: x.get("order", 0)):
        k = (p.get("search_name") or p.get("name_as_written") or "").strip()
        if not k: continue
        r = ctx.region_of(p.get("address_raw"), p.get("hint"))
        e = reg.setdefault(place_key(k, r), {"search_name": k, "region": r, "names": set(), "addresses": set(), "hints": set(), "posts": []})
        e["names"].add((p.get("name_as_written") or k).strip())
        if p.get("address_raw"): e["addresses"].add(ctx.norm_addr(p["address_raw"]))
        if p.get("hint"): e["hints"].add(p["hint"].strip())
        e["posts"].append(sc)
        merged[sc].append({"search_name": k, "region": r, "name_src": p.get("name_as_written"), "address_raw": ctx.norm_addr(p.get("address_raw")), "hint": p.get("hint"), "order": p.get("order", 0), "from": p.get("from"), "confidence": p.get("confidence")})
out = [{**e, "names": sorted(e["names"]), "addresses": sorted(e["addresses"]), "hints": sorted(e["hints"])} for e in reg.values()]
json.dump(out, open(ctx.d("place_registry"), "w"), ensure_ascii=False, indent=1)
json.dump(merged, open(ctx.d("post_places_merged"), "w"), ensure_ascii=False, indent=1)
if overseas or ctx.d("overseas").exists(): json.dump(overseas, open(ctx.d("overseas"), "w"), ensure_ascii=False, indent=1)
if overseas: print(f"해외 글 {len(overseas)}개({sum(len(o['places']) for o in overseas)}칸)는 카카오로 찾지 않고 {ctx.d('overseas').name} 에 목록만 남긴다")
print(f"게시물 {len(merged)}개 → 고유 장소 후보 {len(out)}개 → {ctx.d('place_registry').name}")
