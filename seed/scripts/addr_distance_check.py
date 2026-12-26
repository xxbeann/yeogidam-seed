"""캡션에 적힌 주소에서 멀리 떨어진 장소가 붙은 연결을 뽑는다(같은 이름의 다른 가게나 다른 지점이 붙었을 가능성).
처음 확정은 캡션 주소에 맞는 가게를 검색 API 에서 못 찾으면 권역 안에 같은 이름의 음식점이 하나뿐일 때 그곳을 골랐고, 이름이 같은 게시물들은
그중 한 게시물의 주소로 고른 장소를 함께 썼다. 그래서 해남의 대동명품한우가 광주 북구 명품한우 게시물에, 모토이시 송정점이 수완지구 게시물에 붙었다(2026-10-10).
캡션 주소(도로명과 번지, 없으면 동과 지번)를 좌표로 바꿔 붙은 장소와의 거리를 재고, 300m 넘게 떨어졌거나 주소 좌표를 못 구한 연결을 모은다.
카카오맵 웹 후보는 2026-12-25 부터 검색이 막혀 붙이지 않고(candidates 가 빔), 판정할 때 검색어(addrcheck.json 의 queries)로 카카오맵 화면에서 찾는다(zones/_reco/SCREEN.md). 이미지로 다시 읽은 목록 게시물(listaudit_fixes.json)은 파싱 결과의 이름과 주소 짝이 틀릴 수 있어서 빼고,
앞서 판정에서 keep 으로 둔 연결(addrcheck_review_*.json)도 다시 뽑지 않는다.
사용: KAKAO_REST_API_KEY=... python3 scripts/addr_distance_check.py --zone gwangju → data/region_audit/addrcheck.json, addrcheck_batch_NN.json
판정(서브에이전트) → addrcheck_review_NN.json → addrcheck_fixes.json → apply_manual_fixes.py --spec addrcheck_fixes.json
"""
import json, os, re, math, glob, collections
from zonelib import ctx_from_args, place_key
web_search = lambda q: []   # 카카오맵 웹 검색은 2026-12-25 부터 막혔다(reco_resolve.py 와 같음)
from addrlib import addr_token, coords, save_cache, dist_m, pick_for, CITY_TOK
ctx, a = ctx_from_args(need_round=False)
assert os.environ.get("KAKAO_REST_API_KEY"), "KAKAO_REST_API_KEY 필요"
AUD = ctx.data / "region_audit"; AUD.mkdir(exist_ok=True)
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
def norm(s): return re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
AREA_WORDS = set(ctx.zone.get("area_terms") or []) | set(ctx.zone.get("region_terms") or []) | {"광주", "부산", "서울", "경기", "전남", "전북", "경남", "경북"}
def core(name):   # 지점명과 지역 이름을 뗀 가게 이름
    toks = [t for t in (name or "").split() if t not in AREA_WORDS] or (name or "").split()
    if len(toks) > 1 and BRANCH.search(toks[-1]): toks = toks[:-1]
    c = norm(" ".join(toks))
    return BRANCH.sub("", c) if len(toks) == 1 and len(BRANCH.sub("", c)) >= 2 else c
def name_hit(q, cand): c1, c2 = core(q), core(cand); return len(c1) >= 2 and len(c2) >= 2 and (c1 in norm(cand) or c2 in norm(q))

skip = {x["shortcode"] for x in json.load(open(AUD / "listaudit_fixes.json"))} if (AUD / "listaudit_fixes.json").exists() else set()
kept = {(x["shortcode"], str(x["old"])) for f in glob.glob(str(AUD / "addrcheck_review_*.json")) for x in json.load(open(f)) if x.get("decision") == "keep"}
res = ctx.load_resolved(); posts = ctx.load_posts(); parse = {}
for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
    for sc, pls in json.load(open(f)).items(): parse.setdefault(sc, pls)
rows, st = [], collections.Counter()
for f in sorted(glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json"))):
    sd = json.load(open(f)); pl = {p["kakao_place_id"]: p for p in sd["places"]}
    for r in sd["reels"]:
        if r["shortcode"] in skip: continue
        for x in parse.get(r["shortcode"], []):
            ad = x.get("address_raw") or ""; m, tok = addr_token(ad)
            if not m: continue
            rk = ctx.region_of(x.get("address_raw"), x.get("hint"))
            e = res.get(place_key(x["search_name"], rk)) or res.get(x["search_name"]) or {}
            pk = pick_for(e, ad); kid = pk.get("kakao_place_id") if isinstance(pk, dict) else pk
            if not kid or kid not in r["kakao_place_ids"] or kid not in pl or (r["shortcode"], kid) in kept: continue
            st["주소 있는 연결"] += 1
            p = pl[kid]; road = p.get("road_address") or ""
            if tok in (addr_token(road)[1], addr_token(p.get("address") or "")[1]): continue
            c = coords(ad, road or p.get("address"), wcong=True)
            d = round(dist_m(c[0], c[1], float(p["latitude"]), float(p["longitude"]))) if c and p.get("latitude") is not None else None
            if d is not None and d <= 300: st["주소 낱말은 다르지만 300m 안"] += 1; continue
            st["주소 좌표 없음" if d is None else "300m 넘음"] += 1
            rows.append({"shortcode": r["shortcode"], "round": f.split("/")[-2], "name": x["search_name"], "caption_address": ad, "street": tok,
                         "caption_coords": c, "distance_m": d, "method": e.get("method"),
                         "linked": {"kakao_place_id": kid, "name": p["name"], "address": road or p.get("address"), "category": p.get("category"), "telephone": p.get("telephone")},
                         "other_links": [pl[k]["name"] for k in r["kakao_place_ids"] if k != kid and k in pl][:12],
                         "caption": ((posts.get(r["shortcode"]) or {}).get("caption") or "")[:500]})
save_cache()
print(f"{ctx.zone_id}: {dict(st)} → 판정할 연결 {len(rows)}", flush=True)

units = collections.OrderedDict()
for r in rows:
    u = units.setdefault((r["name"], r["street"], r["linked"]["kakao_place_id"]), {k: r[k] for k in ("name", "caption_address", "street", "caption_coords", "distance_m", "method", "linked")})
    u.setdefault("posts", []).append({k: r[k] for k in ("shortcode", "round", "other_links", "caption")})
for i, u in enumerate(units.values(), 1):
    c = u["caption_coords"]; words = u["caption_address"].split()
    dong = next((t for t in words if re.search(r"[동읍면가]$", t)), "")
    gu = next((t for t in words if re.search(r"[구군시]$", t) and not CITY_TOK.fullmatch(t)), "")
    qs = list(dict.fromkeys(q.strip() for q in (f"{u['name']} {gu or dong}", u["name"], core(u["name"]) if core(u["name"]) != norm(u["name"]) else "", u["street"]) if q and len(norm(q)) >= 2))
    cands, seen = [], set()
    for q in qs:
        for cd in web_search(q):
            if cd["kakao_place_id"] in seen or not (cd.get("category") or "").startswith("음식점"): continue
            seen.add(cd["kakao_place_id"])
            near = round(math.hypot(float(cd["wx"]) - c[2], float(cd["wy"]) - c[3]) / 2.5) if c and c[2] is not None and cd.get("wx") else None
            addrs = f"{cd.get('road_address') or ''} {cd.get('address') or ''}"
            cands.append({**cd, "name_hit": name_hit(u["name"], cd["name"]), "addr_hit": u["street"] in addrs, "from_caption_m": near})
    cands.sort(key=lambda x: (not (x["name_hit"] and x["addr_hit"]), not x["name_hit"], x["from_caption_m"] if x["from_caption_m"] is not None else 9e9))
    def label(x):
        far = "" if x["from_caption_m"] is None else f" | 캡션 주소에서 {x['from_caption_m']}m"
        return (f"{x['kakao_place_id']} {x['name']} | {x.get('road_address') or x.get('address')} | {(x.get('category') or '').split(' > ')[-1]}"
                f"{' | 이름 겹침' if x['name_hit'] else ''}{' | 주소 같음' if x['addr_hit'] else ''}{far}{' | ' + x['tel'] if x.get('tel') else ''}")
    u["candidates"] = [label(x) for x in cands[:8]]
    u["queries"] = qs
    if i % 25 == 0: print(f"  후보 {i}/{len(units)}", flush=True)
out = list(units.values())
json.dump(out, open(AUD / "addrcheck.json", "w"), ensure_ascii=False, indent=1)
for g in glob.glob(str(AUD / "addrcheck_batch_*.json")): os.remove(g)
n = max(1, math.ceil(len(out) / 45)) if out else 0; size = math.ceil(len(out) / n) if n else 0
for k in range(n):
    json.dump([{x: u[x] for x in ("name", "caption_address", "distance_m", "method", "linked", "posts", "queries", "candidates")} for u in out[k * size:(k + 1) * size]],
              open(AUD / f"addrcheck_batch_{k:02d}.json", "w"), ensure_ascii=False, indent=1)
print(f"{ctx.zone_id}: 판정 묶음 {len(out)}(게시물 {len({p['shortcode'] for u in out for p in u['posts']})}) → addrcheck_batch {n}개")
