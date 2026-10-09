"""보류(unsure) 묶음을 카카오맵 웹으로 다시 판정한 결과(seed/zones/_review/unsure_decisions_*.json)를 반영할 목록으로 바꾸고 시드 파일을 고친다.
사용: KAKAO_REST_API_KEY=... python3 scripts/apply_unsure_review.py --zone gwangju [--write]
판정: keep, human 은 그대로 둔다. replace 는 묶음의 게시물을 그 장소로 바꾸고, drop 은 연결을 빼며, split 은 per_post 에 적힌 게시물만
그 값(카카오 ID, drop, keep)대로 바꾼다. skip_posts.json 과 같은 게시물의 다른 가게 주소가 붙은 경우는 빼는 규칙은 apply_region_fix.py 와 같다.
쓰는 것: rounds/*/seed_data.json 과 csv 3종, region_terms 가 있는 zone 은 kakao_resolved.json 의 "이름 | 지역" 키,
data/region_audit/unsure_changes.json 과 unsure_new_places.json(fix_place_links.mjs --changes unsure_changes.json --places unsure_new_places.json 이 읽는다).
"""
import json, os, re, glob, csv, datetime, time, collections, urllib.request, urllib.parse
from zonelib import ctx_from_args, place_key
from kakaomap_web import detail as web_detail
def extra(ap): ap.add_argument("--write", action="store_true")
ctx, a = ctx_from_args(extra, need_round=False)
KEY = os.environ.get("KAKAO_REST_API_KEY"); AUD = ctx.data / "region_audit"
def rest(path, **q):
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?" + urllib.parse.urlencode(q), headers={"Authorization": f"KakaoAK {KEY}"})
    try: j = json.load(urllib.request.urlopen(req, timeout=20)); time.sleep(0.25); return j.get("documents") or []
    except Exception: return []
def place_details(pid):
    d = web_detail(pid)
    if not d or not d.get("lat"): return None
    lat, lng = float(d["lat"]), float(d["lon"]); ad = rest("geo/coord2address.json", x=lng, y=lat)
    return {"kakao_place_id": str(pid), "name": d["name"], "category": d.get("category"),
            "road_address": ((ad[0].get("road_address") or {}).get("address_name") if ad else None) or d.get("road_address"),
            "address": ((ad[0].get("address") or {}).get("address_name") if ad else None) or d.get("jibun"), "latitude": lat, "longitude": lng, "telephone": d.get("tel")}

mm = {o["key"]: o for o in json.load(open(sorted(glob.glob(str(ctx.data / "region_mismatch-*.json")))[-1]))}
dec = [d for f in sorted(glob.glob(str(ctx.zone_dir.parent / "_review" / "unsure_decisions_*.json"))) for d in json.load(open(f)) if d.get("zone") == ctx.zone_id]
SKIP = {(s["key"], s["shortcode"]) for s in (json.load(open(AUD / "skip_posts.json")) if (AUD / "skip_posts.json").exists() else [])}
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)")
res0 = ctx.load_resolved(); post_keys = collections.defaultdict(set)
for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
    for sc, pls in json.load(open(f)).items():
        for pl in pls: post_keys[sc].add(place_key(pl["search_name"], pl.get("region")))
def misattached(sc, key, addr):
    m = STREET.search(addr or "")
    if not m: return False
    tok = f"{m.group(1)} {m.group(2)}"
    return any(k != key and (res0.get(k) or {}).get("picked") and tok in f"{res0[k]['picked'].get('road_address') or ''} {res0[k]['picked'].get('address') or ''}" for k in post_keys.get(sc, ()))

st = collections.Counter(d["decision"] for d in dec); changes, new_places, bad = [], {}, []
FOOD_ONLY = ctx.zone.get("food_only", True)   # 바꿀 장소가 음식점이 아니면 연결을 빼는 것으로 바꾼다(시드에는 음식점만 넣는다)
for d in dec:
    if d["decision"] not in ("replace", "drop", "split"): continue
    o = mm.get(d["key"]); g = o and next((g for g in o["mismatch_groups"] if g["post_region"] == d["post_region"]), None)
    if not g: bad.append(f"{d['key']} / {d['post_region']}: 묶음 없음"); continue
    targets = []   # (게시물, 새 카카오 ID 또는 None)
    if d["decision"] == "split":
        pp = d.get("per_post") or {}
        targets = [(p, None if str(pp[p["shortcode"]]) == "drop" else str(pp[p["shortcode"]])) for p in g["posts"] if p["shortcode"] in pp and str(pp[p["shortcode"]]) != "keep"]
    else:
        new = str(d.get("kakao_place_id") or "") if d["decision"] == "replace" else None
        if d["decision"] == "replace" and not new: bad.append(f"{d['key']}: replace 인데 ID 없음"); continue
        targets = [(p, new) for p in g["posts"]]
    for p, new in targets:
        if (d["key"], p["shortcode"]) in SKIP or misattached(p["shortcode"], d["key"], p.get("address_raw")): continue
        if new == o["picked"]["kakao_place_id"]: continue
        if new and new not in new_places:
            det = place_details(new)
            if not det: bad.append(f"{d['key']}: 상세를 못 받은 ID {new}"); continue
            new_places[new] = det
        if new and FOOD_ONLY and not (new_places[new].get("category") or "").startswith("음식점"): new = None
        changes.append({"shortcode": p["shortcode"], "round": p.get("loaded_round"), "linked": p.get("linked_to_picked"), "key": d["key"], "post_region": d["post_region"],
                        "region_key": ctx.region_of(p.get("address_raw"), p.get("hint")), "old_kakao_place_id": o["picked"]["kakao_place_id"], "new_kakao_place_id": new,
                        "address_raw": p.get("address_raw"), "decision": "replace" if new else "drop", "reason": d.get("reason")})
print(f"{ctx.zone_id}: 보류 재판정 {dict(st)} | 바꿀 게시물 {len(changes)}(적재되어 연결된 것 {sum(1 for c in changes if c['linked'])}) | 새 장소 {len(new_places)} | 반영 못 함 {len(bad)}")
for b in bad[:10]: print("  반영 못 함:", b)
if not a.write: raise SystemExit

res = ctx.load_resolved(); upd = 0
if ctx.zone.get("region_terms"):
    for c in changes:
        if not c["region_key"]: continue
        k = place_key(c["key"], c["region_key"])
        if k in res and not (res[k].get("method") or "").startswith(("region_fix", "dropped:region_fix")): continue
        res[k] = {"search_name": c["key"], "region": c["region_key"], "names": [c["key"]], "addresses": [c["address_raw"]] if c["address_raw"] else [], "hints": [], "posts": [c["shortcode"]],
                  "picked": new_places[c["new_kakao_place_id"]] if c["new_kakao_place_id"] else None,
                  "method": "region_fix:web_review" if c["new_kakao_place_id"] else "dropped:region_fix", "candidates": []}
        upd += 1
    ctx.save_resolved(res)
by_round = collections.defaultdict(list); touched = collections.Counter()
for c in changes:
    if c["round"] and c["linked"]: by_round[c["round"]].append(c)
for rid, cs in by_round.items():
    R = ctx.zone_dir / "rounds" / rid; sd = json.load(open(R / "seed_data.json"))
    reels = {r["shortcode"]: r for r in sd["reels"]}; places = {p["kakao_place_id"]: p for p in sd["places"]}
    for c in cs:
        r = reels.get(c["shortcode"])
        if not r or c["old_kakao_place_id"] not in r["kakao_place_ids"]: continue
        ids = r["kakao_place_ids"]; i = ids.index(c["old_kakao_place_id"]); new = c["new_kakao_place_id"]
        if new and new not in ids: ids[i] = new
        else: ids.pop(i)
        if new and new not in places:
            places[new] = {**new_places[new], "source_address": c["address_raw"], "thumbnail_file": r["thumbnail_file"]}
        touched[rid] += 1
    sd["reels"] = [r for r in sd["reels"] if r["kakao_place_ids"]]
    used = {k for r in sd["reels"] for k in r["kakao_place_ids"]}; sd["places"] = [p for k, p in places.items() if k in used]
    json.dump(sd, open(R / "seed_data.json", "w"), ensure_ascii=False, indent=1)
    with open(R / "reels.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["shortcode", "canonical_url", "author_username", "taken_at", "media_type", "thumbnail_file", "place_count"])
        for r in sd["reels"]: w.writerow([r["shortcode"], r["canonical_url"], r["author_username"], datetime.date.fromtimestamp(r["taken_at"]), r["media_type"], r["thumbnail_file"], len(r["kakao_place_ids"])])
    with open(R / "places.csv", "w", newline="") as f:
        cols = ["kakao_place_id", "name", "category", "road_address", "address", "latitude", "longitude", "telephone", "source_address", "thumbnail_file"]
        w = csv.writer(f); w.writerow(cols); [w.writerow([p.get(k) for k in cols]) for p in sd["places"]]
    with open(R / "reel_places.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["shortcode", "kakao_place_id", "position"])
        for r in sd["reels"]:
            for i, k in enumerate(r["kakao_place_ids"]): w.writerow([r["shortcode"], k, i])
json.dump([c for c in changes if c["round"] and c["linked"]], open(AUD / "unsure_changes.json", "w"), ensure_ascii=False, indent=1)
json.dump(new_places, open(AUD / "unsure_new_places.json", "w"), ensure_ascii=False, indent=1)
print(f"확정 기록 지역 키 {upd}개, 회차 파일 {dict(touched)} → {AUD.name}/unsure_changes.json")
