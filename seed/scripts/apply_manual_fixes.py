"""게시물마다 확인한 장소 정정(바꾸기, 빼기, 덧붙이기)을 시드 파일에 반영하고 운영 DB 반영 목록을 만든다.
골든셋 검증처럼 사람이나 다른 세션이 원본을 보고 확인한 결과를 넣을 때 쓴다.
사용: KAKAO_REST_API_KEY=... python3 scripts/apply_manual_fixes.py --zone gwangju --spec golden_fixes.json [--write]
spec(data/region_audit/ 아래 JSON 배열): {"shortcode", "op": "replace|drop|add", "old": 카카오ID(replace, drop), "new": 카카오ID(replace, add), "reason"}
쓰는 것: rounds/*/seed_data.json 과 csv 3종, data/region_audit/<이름>_changes.json(바꾸기와 빼기, fix_place_links.mjs 가 읽는다),
<이름>_add_changes.json(덧붙이기, add_place_links.mjs 가 읽는다), <이름>_new_places.json. <이름>은 spec 파일 이름에서 _fixes.json 을 뺀 것이다.
kakao_resolved.json 은 고치지 않는다(이름 키는 다른 게시물도 쓰므로 게시물 하나의 정정을 키에 옮기지 않는다).
장소가 다 빠져 시드 파일에서 사라진 게시물에 add 를 하면, git 기록에서 그 게시물이 마지막으로 있던 회차 파일의 줄을 찾아 되살린다.
"""
import json, os, glob, csv, datetime, time, collections, subprocess, urllib.request, urllib.parse
from zonelib import ctx_from_args
from kakaomap_web import detail as web_detail
def extra(ap): ap.add_argument("--spec", required=True); ap.add_argument("--write", action="store_true")
ctx, a = ctx_from_args(extra, need_round=False)
KEY = os.environ.get("KAKAO_REST_API_KEY"); AUD = ctx.data / "region_audit"; NAME = a.spec.replace("_fixes.json", "").replace(".json", "")
def rest(path, **q):
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?" + urllib.parse.urlencode(q), headers={"Authorization": f"KakaoAK {KEY}"})
    try: j = json.load(urllib.request.urlopen(req, timeout=20)); time.sleep(0.25); return j.get("documents") or []
    except Exception: return []
def details(pid):
    d = web_detail(pid)
    if not d or not d.get("lat"): return None
    lat, lng = float(d["lat"]), float(d["lon"]); ad = rest("geo/coord2address.json", x=lng, y=lat)
    return {"kakao_place_id": str(pid), "name": d["name"], "category": d.get("category"), "latitude": lat, "longitude": lng, "telephone": d.get("tel"),
            "road_address": ((ad[0].get("road_address") or {}).get("address_name") if ad else None) or d.get("road_address"),
            "address": ((ad[0].get("address") or {}).get("address_name") if ad else None) or d.get("jibun")}

spec = json.load(open(AUD / a.spec))
restored = {}   # 시드 파일에서 빠졌다가 되살릴 게시물 → (회차, 옛 줄)
def from_history(sc):   # 게시물이 빠진 커밋의 바로 앞 판에서 그 줄을 찾는다
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    for f in sorted(glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json"))):
        rel = os.path.relpath(f, top)
        for h in subprocess.run(["git", "-C", top, "log", "--format=%h", "-S", sc, "--", rel], capture_output=True, text=True).stdout.split():
            old = subprocess.run(["git", "-C", top, "show", f"{h}^:{rel}"], capture_output=True, text=True)
            if old.returncode: continue
            r = next((x for x in json.loads(old.stdout)["reels"] if x["shortcode"] == sc), None)
            if r: restored[sc] = (f.split("/")[-2], r); return True
    return False
where = {}   # 게시물 → 회차
for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")):
    for r in json.load(open(f))["reels"]: where[r["shortcode"]] = (f.split("/")[-2], r["kakao_place_ids"])
FOOD_ONLY = ctx.zone.get("food_only", True)
new_places, changes, adds, bad = {}, [], [], []
for s in spec:
    sc, op = s["shortcode"], s["op"]
    if sc not in where and op == "add" and from_history(sc): where[sc] = (restored[sc][0], [])
    if sc not in where: bad.append(f"{sc}: 시드 회차에 없음"); continue
    rid, ids = where[sc]
    old, new = str(s.get("old") or ""), str(s.get("new") or "")
    if op in ("replace", "drop") and old not in ids: bad.append(f"{sc}: 옛 장소 {old} 가 연결되어 있지 않음"); continue
    if op in ("replace", "add"):
        if new not in new_places:
            det = details(new)
            if not det: bad.append(f"{sc}: 상세를 못 받은 ID {new}"); continue
            new_places[new] = det
        if FOOD_ONLY and not (new_places[new].get("category") or "").startswith("음식점"): bad.append(f"{sc}: {new} 는 음식점이 아님"); continue
    base = {"shortcode": sc, "round": rid, "key": s.get("key") or "", "post_region": "", "reason": s.get("reason")}
    if op == "add":
        if new in ids: continue
        adds.append({**base, "new_kakao_place_id": new, "position": None, "uncached": False, "added": True, "address_raw": None})
    else:
        changes.append({**base, "linked": True, "old_kakao_place_id": old, "new_kakao_place_id": new or None, "decision": op, "address_raw": None})
print(f"{ctx.zone_id}: 바꾸기 {sum(1 for c in changes if c['decision'] == 'replace')}, 빼기 {sum(1 for c in changes if c['decision'] == 'drop')}, 덧붙이기 {len(adds)}, 새 장소 후보 {len(new_places)} | 반영 못 함 {len(bad)}")
for b in bad: print("  반영 못 함:", b)
if not a.write: raise SystemExit

by_round = collections.defaultdict(list)
for c in changes + adds: by_round[c["round"]].append(c)
for rid, cs in by_round.items():
    R = ctx.zone_dir / "rounds" / rid; sd = json.load(open(R / "seed_data.json"))
    reels = {r["shortcode"]: r for r in sd["reels"]}; places = {p["kakao_place_id"]: p for p in sd["places"]}
    for c in sorted(cs, key=lambda x: x.get("added", False)):   # 바꾸기와 빼기를 먼저, 덧붙이기는 맨 뒤에
        if c["shortcode"] not in reels:   # 되살리는 게시물
            r = {**restored[c["shortcode"]][1], "kakao_place_ids": []}; sd["reels"].append(r); reels[c["shortcode"]] = r; c["restored"] = True
        r = reels[c["shortcode"]]; ids = r["kakao_place_ids"]; new = c["new_kakao_place_id"]
        if c.get("added"):
            if new not in ids: ids.append(new)
        elif c["old_kakao_place_id"] in ids:
            if new and new not in ids: ids[ids.index(c["old_kakao_place_id"])] = new
            else: ids.remove(c["old_kakao_place_id"])
        if new and new not in places: places[new] = {**new_places[new], "source_address": None, "thumbnail_file": r["thumbnail_file"]}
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
json.dump(changes, open(AUD / f"{NAME}_changes.json", "w"), ensure_ascii=False, indent=1)
json.dump(adds, open(AUD / f"{NAME}_add_changes.json", "w"), ensure_ascii=False, indent=1)
json.dump(new_places, open(AUD / f"{NAME}_new_places.json", "w"), ensure_ascii=False, indent=1)
print(f"회차 파일 { {k: len(v) for k, v in by_round.items()} } → {AUD.name}/{NAME}_changes.json, {NAME}_add_changes.json")
