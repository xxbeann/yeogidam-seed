"""seed_data.json 조립 → rounds/<round>/ 에 seed_data.json, reels.csv, places.csv, reel_places.csv, REVIEW_recommended.md
사용: python3 scripts/build_seed.py --zone gwangju --round 04-tierC [--all-categories]
규칙: 확정(picked) 장소만, 장소 0곳인 게시물 제외, zone.json 의 food_only 가 true 면 카카오 카테고리 "음식점" 만(--all-categories 로 해제).
확정 결과에 by_address(같은 이름 키를 주소마다 따로 정한 것)가 있으면 게시물 캡션 주소에 맞는 것을 쓴다.
썸네일: cover.jpg 우선. description 은 파이프라인의 og:description 형식으로 조립.
검토 권장 목록은 data/reviewed_place_ids.json 에 있는 ID 를 자동 제외한다.
"""
import json, csv, datetime, re
from zonelib import ctx_from_args, place_key
from addrlib import pick_for
def extra(ap): ap.add_argument("--all-categories", action="store_true")
ctx, a = ctx_from_args(extra)
FOOD_ONLY = ctx.zone.get("food_only", True) and not a.all_categories
SEED_USER = ctx.zone["seed_user_id"]
posts = ctx.load_posts()
for p in posts.values(): p["author"] = p["handle"]
merged = json.load(open(ctx.d("post_places_merged"))); resolved = ctx.load_resolved()
MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
def og_desc(p):
    d = datetime.datetime.fromtimestamp(p["taken_at"]); cap = (p.get("caption") or "").strip()
    return f"{p.get('like_count') or 0:,} likes, 0 comments - {p['author']} - {MONTHS[d.month-1]} {d.day}, {d.year}: \"{cap}\"."
import seed_guard
OLD = seed_guard.old_thumbs(ctx.round_dir / "seed_data.json")
def thumb(code, mt):
    d = ctx.media / code
    for name in ["cover.jpg"] + (["0.jpg"] if mt == 1 else ["slide_00.jpg"] if mt == 8 else ["f01.jpg"]):
        if (d / name).exists(): return str((d / name).relative_to(ctx.zone_dir))   # zone 디렉터리 기준 상대 경로
    return OLD.get(code)   # 이미 넣은 글은 사진 원본을 지웠어도 앞서 적은 경로를 쓴다
DUP = set(json.load(open(ctx.d("dup_drop")))) if ctx.d("dup_drop").exists() else set()
CLOSED = set(json.load(open(ctx.data / "closed_place_ids.json"))) if (ctx.data / "closed_place_ids.json").exists() else set()   # 폐업으로 확인한 장소(카카오에는 아직 남아 있어도 붙이지 않는다)
places, reels = {}, []
for sc, pls in merged.items():
    if sc in DUP: continue
    p = posts.get(sc)
    if not p: continue
    ids = []
    for pl in pls:
        r = resolved.get(place_key(pl["search_name"], pl.get("region"))); pk = pick_for(r, pl.get("address_raw"))   # 주소가 다른 게시물끼리 나눠 정한 결과가 있으면 이 게시물 주소 것
        if not pk: continue
        if FOOD_ONLY and not (pk.get("category") or "").startswith("음식점"): continue
        kid = pk["kakao_place_id"]
        if kid in CLOSED: continue
        if kid not in ids: ids.append(kid)
        if kid not in places:
            places[kid] = {k: pk[k] for k in ("kakao_place_id","name","category","road_address","address","latitude","longitude","telephone")}
            places[kid]["source_address"] = (r.get("addresses") or [None])[0]; places[kid]["thumbnail_file"] = thumb(sc, p["media_type"])
    t = thumb(sc, p["media_type"])
    if not ids or not t: continue
    reels.append({"shortcode": sc, "canonical_url": f"https://www.instagram.com/{'reel' if p['media_type']==2 else 'p'}/{sc}/", "author_username": p["author"],
                  "description": og_desc(p), "thumbnail_file": t, "kakao_place_ids": ids, "taken_at": p["taken_at"], "media_type": p["media_type"]})
R = ctx.round_dir; seed_guard.check(R / "seed_data.json", len(reels))
json.dump({"seed_user_id": SEED_USER, "zone": ctx.zone_id, "round": ctx.round_id, "places": list(places.values()), "reels": reels}, open(R / "seed_data.json", "w"), ensure_ascii=False, indent=1)
with open(R / "reels.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["shortcode","canonical_url","author_username","taken_at","media_type","thumbnail_file","place_count"])
    for r in reels: w.writerow([r["shortcode"], r["canonical_url"], r["author_username"], datetime.date.fromtimestamp(r["taken_at"]), r["media_type"], r["thumbnail_file"], len(r["kakao_place_ids"])])
with open(R / "places.csv", "w", newline="") as f:
    cols = ["kakao_place_id","name","category","road_address","address","latitude","longitude","telephone","source_address","thumbnail_file"]
    w = csv.writer(f); w.writerow(cols); [w.writerow([p[k] for k in cols]) for p in places.values()]
with open(R / "reel_places.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["shortcode","kakao_place_id","position"])
    for r in reels:
        for i, k in enumerate(r["kakao_place_ids"]): w.writerow([r["shortcode"], k, i])
# 검토 권장
meta = {}
for k, r in resolved.items():
    pk = r.get("picked")
    if not pk: continue
    m = meta.setdefault(pk["kakao_place_id"], {"methods": set(), "names": set(), "posts": set(), "audit": set()})
    m["methods"].add((r.get("method") or "").split(":")[0]); m["names"].update(r.get("names") or [k]); m["posts"].update(r.get("posts") or [])
    if r.get("audit"): m["audit"].add(r["audit"])
def norm(x): return re.sub(r"[\s\-·.,()\[\]'\"!?]", "", (x or "").lower())
def bg(x): return {x[i:i+2] for i in range(len(x)-1)} if len(x) > 1 else {x}
def sim(a_, b_): A_, B_ = bg(norm(a_)), bg(norm(b_)); return len(A_ & B_) / max(1, min(len(A_), len(B_)))
rv_path = ctx.data / "reviewed_place_ids.json"; REVIEWED = json.load(open(rv_path)) if rv_path.exists() else {}
rec = []
for p in places.values():
    m = meta.get(p["kakao_place_id"])
    if not m or p["kakao_place_id"] in REVIEWED: continue
    best = max([sim(n, p["name"]) for n in m["names"]] or [0]); why = []
    if m["audit"] & {"replace", "rescue"}: why.append("감사에서 교체")
    if best < 0.6: why.append(f"이름 불일치({best:.1f})")
    if re.search(r"주차장|정문|후문|입구|운동장|별관|매표소|경내", p["name"]): why.append("부속 시설 이름")
    if why: rec.append((p, m, why))
with open(R / "REVIEW_recommended.md", "w") as f:
    f.write(f"# 검토 권장 {len(rec)}곳 ({ctx.zone_id} / {ctx.round_id})\n\n전체 목록 대신 여기만 봐도 되는 항목이다. 틀렸으면 카카오ID를 알려 주면 뺀다. 앞선 회차에서 검토한 {len(REVIEWED)}곳은 자동으로 제외했다(data/reviewed_place_ids.json). 검토가 끝나면 scripts/mark_reviewed.py 로 ID를 남기고 이 md는 지운다.\n\n|카카오ID|카카오 이름|캡션 표기|주소|카테고리|사유|게시물 수|\n|---|---|---|---|---|---|---|\n")
    for p, m, why in sorted(rec, key=lambda x: x[0]["name"]):
        f.write(f"|{p['kakao_place_id']}|{p['name']}|{', '.join(sorted(m['names']))[:60]}|{p['road_address'] or p['address']}|{(p['category'] or '').split(' > ')[-1]}|{'; '.join(why)}|{len(m['posts'])}|\n")
print(f"reels {len(reels)}, places {len(places)}, links {sum(len(r['kakao_place_ids']) for r in reels)}, 중복제외 {len(DUP)}, 검토 권장 {len(rec)} → {R}")
