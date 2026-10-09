"""여러 지점을 한 게시물에서 소개했는데 지점 정정(apply_region_fix.py)이 연결 하나만 바꿔서 빠진 지점을 되살린다.
같은 게시물에 같은 검색 이름이 여러 번 나오면(전 지점 소개, 지점 모음) 시드에는 옛 장소 연결 하나만 있었고, 지역 묶음마다 내린
replace, drop 이 그 연결 하나를 두고 겹쳐서 첫 묶음만 반영되었다. 그래서 옛 장소가 맞던 언급의 지점과 두 번째 묶음의 지점이 빠졌다.
되살리는 것: 옛 장소(언급 가운데 하나의 도로명과 번지, 시군구, 동이 옛 장소 주소와 맞을 때), 정정의 replace 대상, 카카오맵 웹 1차와 2차의 match 대상.
사용: KAKAO_REST_API_KEY=... python3 scripts/fix_multi_branch.py --zone gwangju [--write]
쓰는 것: rounds/*/seed_data.json 과 csv 3종(맨 뒤에 덧붙임), data/region_audit/multi_changes.json 과 multi_new_places.json
(add_place_links.mjs --changes multi_changes.json --places multi_new_places.json --log multi_fix_log.json 이 읽는다).
"""
import json, os, re, glob, csv, datetime, time, collections, urllib.request, urllib.parse
from zonelib import ctx_from_args, in_region
from kakaomap_web import detail as web_detail
def extra(ap): ap.add_argument("--write", action="store_true")
ctx, a = ctx_from_args(extra, need_round=False)
KEY = os.environ.get("KAKAO_REST_API_KEY"); AUD = ctx.data / "region_audit"
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)")
DONG = re.compile(r"([가-힣0-9]+(?:동|읍|면|가))(?=\s|$|\d)")
def rest(path, **q):
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?" + urllib.parse.urlencode(q), headers={"Authorization": f"KakaoAK {KEY}"})
    try: j = json.load(urllib.request.urlopen(req, timeout=20)); time.sleep(0.25); return j.get("documents") or []
    except Exception: return []
def district(addr):
    toks = (addr or "").split()
    return next((t for t in toks[1:] if t.endswith(("구", "군"))), None) or next((t for t in toks[1:] if t.endswith("시")), None)
def mention_is_old(m, op):
    """언급 하나가 옛 장소를 말하는지: 도로명과 번지가 같거나, 옛 장소의 시군구 또는 동(세 글자 이상)이 언급의 주소나 힌트에 있다."""
    addr = m.get("address_raw") or m.get("address") or ""
    text = f"{addr} {m.get('hint') or ''}".strip()
    if not text: return False
    opaddr = f"{op.get('road_address') or ''} {op.get('address') or ''}"
    s = STREET.search(addr)
    if s and f"{s.group(1)} {s.group(2)}" in opaddr: return True
    dist = district(op.get("road_address") or op.get("address"))
    if dist and in_region(text, dist): return True
    return any(d in text for d in set(DONG.findall(op.get("address") or "")) if len(d) >= 3)

ch = json.load(open(AUD / "changes.json"))
by_post = collections.defaultdict(list)
for c in ch: by_post[(c["shortcode"], c["key"])].append(c)
mm = {o["key"]: o for o in json.load(open(sorted(glob.glob(str(ctx.data / "region_mismatch-*.json")))[-1]))}
parse = {}
for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
    for sc, pls in json.load(open(f)).items(): parse.setdefault(sc, pls)
rounds = {}
for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")):
    for r in json.load(open(f))["reels"]: rounds[r["shortcode"]] = (f.split("/")[-2], r["kakao_place_ids"])
wm = {(d["key"], d["post_region"]): str(d["kakao_place_id"]) for P in ("web", "web2") for f in glob.glob(str(AUD / f"{P}_decisions_*.json")) for d in json.load(open(f)) if d["decision"] == "match"}
known = {}   # 장소 상세: 정정, 웹 1차, 2차의 새 장소 기록과 옛 장소(확정 기록)
for f in ("new_places.json", "web_new_places.json", "web2_new_places.json", "unsure_new_places.json"):
    if (AUD / f).exists(): known.update(json.load(open(AUD / f)))
uncached = {e["shortcode"] for f in ("db_fix_log.json", "nonfood_fix_log.json", "unsure_fix_log.json") if (AUD / f).exists() for e in json.load(open(AUD / f)) if e.get("uncached")}
CLOSED = set(json.load(open(ctx.data / "closed_place_ids.json"))) if (ctx.data / "closed_place_ids.json").exists() else set()
FOOD_ONLY = ctx.zone.get("food_only", True)
def place(kid, op=None):
    if kid in known: return known[kid]
    if op and op.get("kakao_place_id") == kid and op.get("latitude"): known[kid] = {k: op.get(k) for k in ("kakao_place_id", "name", "category", "road_address", "address", "latitude", "longitude", "telephone")}; return known[kid]
    d = web_detail(kid)
    if not d or not d.get("lat"): return None
    lat, lng = float(d["lat"]), float(d["lon"]); ad = rest("geo/coord2address.json", x=lng, y=lat)
    known[kid] = {"kakao_place_id": kid, "name": d["name"], "category": d.get("category"), "latitude": lat, "longitude": lng, "telephone": d.get("tel"),
                  "road_address": ((ad[0].get("road_address") or {}).get("address_name") if ad else None) or d.get("road_address"),
                  "address": ((ad[0].get("address") or {}).get("address_name") if ad else None) or d.get("jibun")}
    return known[kid]

changes, bad = [], []
for (sc, key), cs in by_post.items():
    mentions = [p for p in parse.get(sc, []) if p["search_name"] == key]
    if len(mentions) < 2 or sc not in rounds: continue
    rid, have = rounds[sc]; op = mm[key]["picked"]
    want = []
    old_ok = [m for m in mentions if mention_is_old(m, op)]
    if old_ok: want.append((op["kakao_place_id"], "옛 장소가 맞는 언급", old_ok[0].get("address_raw") or old_ok[0].get("hint")))
    for c in cs:
        t = c.get("new_kakao_place_id") if c["decision"] == "replace" else wm.get((key, c["post_region"]))
        if t: want.append((str(t), f"{c['post_region']} {c['decision']}", c.get("address_raw")))
    for kid, why, ad in dict((w[0], w) for w in want).values():
        if kid in have or kid in CLOSED: continue
        pl = place(kid, op)
        if not pl: bad.append(f"{sc} {key}: 상세를 못 받은 ID {kid}"); continue
        if FOOD_ONLY and not (pl.get("category") or "").startswith("음식점"): continue
        changes.append({"shortcode": sc, "round": rid, "key": key, "post_region": why, "new_kakao_place_id": kid, "position": None,
                        "uncached": sc in uncached, "address_raw": ad, "added": True, "reason": why})
print(f"{ctx.zone_id}: 여러 지점 게시물에서 빠진 지점 {len(changes)}곳(게시물 {len({c['shortcode'] for c in changes})}) | 반영 못 함 {len(bad)}")
for c in changes: print(f"  {c['shortcode']} {c['key']} + {c['new_kakao_place_id']} {known[c['new_kakao_place_id']]['name']} ({c['reason']})")
for b in bad: print("  반영 못 함:", b)
if not a.write: raise SystemExit

by_round = collections.defaultdict(list)
for c in changes: by_round[c["round"]].append(c)
for rid, cs in by_round.items():
    R = ctx.zone_dir / "rounds" / rid; sd = json.load(open(R / "seed_data.json"))
    reels = {r["shortcode"]: r for r in sd["reels"]}; places = {p["kakao_place_id"]: p for p in sd["places"]}
    for c in cs:
        r = reels[c["shortcode"]]
        if c["new_kakao_place_id"] not in r["kakao_place_ids"]: r["kakao_place_ids"].append(c["new_kakao_place_id"])
        if c["new_kakao_place_id"] not in places:
            places[c["new_kakao_place_id"]] = {**known[c["new_kakao_place_id"]], "source_address": c["address_raw"], "thumbnail_file": r["thumbnail_file"]}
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
json.dump(changes, open(AUD / "multi_changes.json", "w"), ensure_ascii=False, indent=1)
json.dump({c["new_kakao_place_id"]: known[c["new_kakao_place_id"]] for c in changes}, open(AUD / "multi_new_places.json", "w"), ensure_ascii=False, indent=1)
print(f"회차 파일 { {k: len(v) for k, v in by_round.items()} } → {AUD.name}/multi_changes.json")
