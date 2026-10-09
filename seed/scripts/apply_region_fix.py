"""region_mismatch 판정(data/region_audit/decisions_*.json)을 시드 파일과 확정 기록에 반영하고, 운영 DB 에 넘길 변경 목록을 만든다.
사용: KAKAO_REST_API_KEY=... python3 scripts/apply_region_fix.py --zone gwangju [--write]
  --write 없이 돌리면 바뀔 내용만 센다.
판정: keep, unsure 는 그대로 둔다. data/region_audit/skip_posts.json 의 (key, shortcode)는 묶음 판정에서 뺀다. replace 는 그 묶음 게시물의 확정 장소를 후보로 바꾸고, drop 은 그 게시물에서 확정 장소를 뺀다.
바꾸는 것: rounds/*/seed_data.json 과 csv 3종(적재된 게시물만), region_terms 가 있는 zone 은 kakao_resolved.json 에 "이름 | 지역" 키,
data/region_audit/changes.json(운영 DB 반영용, scripts/fix_place_links.mjs 가 읽는다), new_places.json(새로 붙는 장소의 좌표 등).
"""
import json, os, re, glob, csv, datetime, time, collections, urllib.request, urllib.parse
from zonelib import ctx_from_args, place_key
def extra(ap): ap.add_argument("--write", action="store_true")
ctx, a = ctx_from_args(extra, need_round=False)
KEY = os.environ.get("KAKAO_REST_API_KEY")
AUD = ctx.data / "region_audit"
mm = {o["key"]: o for o in json.load(open(sorted(glob.glob(str(ctx.data / "region_mismatch-*.json")))[-1]))}
decisions = [d for f in sorted(glob.glob(str(AUD / "decisions_*.json"))) for d in json.load(open(f))]
SKIP = {(s["key"], s["shortcode"]) for s in (json.load(open(AUD / "skip_posts.json")) if (AUD / "skip_posts.json").exists() else [])}   # 묶음 판정과 다른 지점을 말하는 게시물
st = collections.Counter(d["decision"] for d in decisions)

# 목록 게시물에서 다른 가게의 주소가 붙은 경우(주소 뒤바뀜)는 지역이 어긋나 보여도 확정이 맞다. 같은 게시물에 나온 다른 가게의
# 확정 주소에 이 장소의 캡션 주소(도로명+번지)가 그대로 있으면 묶음 판정을 적용하지 않는다.
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)")
res0 = ctx.load_resolved(); post_keys = collections.defaultdict(set)
for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
    for sc, pls in json.load(open(f)).items():
        for pl in pls: post_keys[sc].add(place_key(pl["search_name"], pl.get("region")))
def misattached(sc, key, addr):
    m = STREET.search(addr or "")
    if not m: return False
    tok = f"{m.group(1)} {m.group(2)}"
    for k in post_keys.get(sc, ()):
        pk = (res0.get(k) or {}).get("picked")
        if k != key and pk and tok in f"{pk.get('road_address') or ''} {pk.get('address') or ''}": return True
    return False

def kakao_detail(pid, name, addr):
    for q in [f"{name} {addr or ''}".strip(), name]:
        req = urllib.request.Request("https://dapi.kakao.com/v2/local/search/keyword.json?" + urllib.parse.urlencode({"query": q, "size": 15}), headers={"Authorization": f"KakaoAK {KEY}"})
        try: docs = json.load(urllib.request.urlopen(req, timeout=20))["documents"]
        except Exception: docs = []
        time.sleep(0.3)
        for d in docs:
            if d["id"] == str(pid):
                return {"kakao_place_id": d["id"], "name": d["place_name"], "category": d.get("category_name"), "road_address": d.get("road_address_name") or None,
                        "address": d.get("address_name") or None, "latitude": float(d["y"]), "longitude": float(d["x"]), "telephone": d.get("phone") or None}
    return None

# 1) 판정 → 게시물 단위 변경
changes, new_places, missing, swapped = [], {}, [], 0
for d in decisions:
    if d["decision"] not in ("replace", "drop"): continue
    o = mm.get(d["key"])
    if not o: missing.append(d["key"]); continue
    g = next((g for g in o["mismatch_groups"] if g["post_region"] == d["post_region"]), None)
    if not g: missing.append(f"{d['key']} / {d['post_region']}"); continue
    new = None
    if d["decision"] == "replace":
        new = str(d.get("kakao_place_id") or "")
        cand = next((c for c in g["region_candidates"] if c["kakao_place_id"] == new), None)
        if not cand: missing.append(f"{d['key']} / 후보에 없는 ID {new}"); continue
        if new not in new_places:
            det = kakao_detail(new, cand["name"], cand.get("road_address") or cand.get("address"))
            if not det: missing.append(f"{d['key']} / 좌표를 못 찾은 ID {new}"); continue
            new_places[new] = det
    for p in g["posts"]:
        if (d["key"], p["shortcode"]) in SKIP: continue
        if misattached(p["shortcode"], d["key"], p.get("address_raw")): swapped += 1; continue
        changes.append({"shortcode": p["shortcode"], "round": p.get("loaded_round"), "linked": p.get("linked_to_picked"), "key": d["key"], "post_region": d["post_region"],
                        "region_key": ctx.region_of(p.get("address_raw"), p.get("hint")), "old_kakao_place_id": o["picked"]["kakao_place_id"], "new_kakao_place_id": new,
                        "address_raw": p.get("address_raw"), "decision": d["decision"], "reason": d.get("reason")})
print(f"{ctx.zone_id}: 판정 {dict(st)} | 바꿀 게시물 {len(changes)}(적재되어 확정 장소에 연결된 것 {sum(1 for c in changes if c['linked'])}) | 새 장소 {len(new_places)} | 반영 못 한 판정 {len(missing)} | 다른 가게 주소가 붙어 뺀 게시물 {swapped}")
for m in missing[:10]: print("  반영 못 함:", m)
if not a.write: raise SystemExit

# 2) 확정 기록: region_terms 가 있는 zone 만 "이름 | 지역" 키를 남긴다(다음 회차부터 그 지역 게시물은 이 키를 쓴다)
res = ctx.load_resolved(); added = 0
if ctx.zone.get("region_terms"):
    for c in changes:
        if not c["region_key"]: continue
        k = place_key(c["key"], c["region_key"])
        if k in res and "method" in res[k]: continue   # 이미 지역 키로 조회한 것(새 파이프라인 확정, 행운분식처럼 손으로 고친 것)은 그대로 둔다
        res[k] = {"search_name": c["key"], "region": c["region_key"], "names": [c["key"]], "addresses": [c["address_raw"]] if c["address_raw"] else [], "hints": [], "posts": [c["shortcode"]],
                  "picked": new_places[c["new_kakao_place_id"]] if c["decision"] == "replace" else None,
                  "method": f"region_fix:{c['decision']}" if c["decision"] == "replace" else "dropped:region_fix", "candidates": []}
        added += 1
    ctx.save_resolved(res)

# 3) 회차 파일: 적재된 게시물의 장소 목록을 고친다
by_round = collections.defaultdict(list)
for c in changes:
    if c["round"] and c["linked"]: by_round[c["round"]].append(c)
touched = collections.Counter()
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
            places[new] = {**{k: new_places[new][k] for k in ("kakao_place_id", "name", "category", "road_address", "address", "latitude", "longitude", "telephone")},
                           "source_address": c["address_raw"], "thumbnail_file": r["thumbnail_file"]}
        touched[rid] += 1
    sd["reels"] = [r for r in sd["reels"] if r["kakao_place_ids"]]
    used = {k for r in sd["reels"] for k in r["kakao_place_ids"]}
    sd["places"] = [p for k, p in places.items() if k in used]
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
json.dump([c for c in changes if c["round"] and c["linked"]], open(AUD / "changes.json", "w"), ensure_ascii=False, indent=1)
json.dump(new_places, open(AUD / "new_places.json", "w"), ensure_ascii=False, indent=1)
print(f"확정 기록 지역 키 {added}개 추가, 회차 파일 수정 {dict(touched)} → {AUD.name}/changes.json")
