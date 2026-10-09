"""카카오맵 웹 검색으로 찾은 지점(data/region_audit/web_decisions_*.json 의 match)을, 지점 정정 때 연결을 뺀 게시물에 다시 붙인다.
사용: KAKAO_REST_API_KEY=... python3 scripts/apply_web_recovery.py --zone gwangju [--write] [--prefix web2]
--prefix web2 는 2차(kakaomap_web_candidates2.py)를 반영한다. web2_candidates.json, web2_decisions_*.json, web2_skip_posts.json 을 읽고 web2_changes.json, web2_new_places.json 을 쓴다.
판정은 match(묶음의 게시물을 모두 그 장소로)와 split(per_post 에 적힌 게시물만 그 장소로)만 반영하고, closed_place_ids.json 의 폐업 장소는 붙이지 않는다.
연결을 뺀 게시물 말고도, 적재했지만 옛 장소가 음식점이 아니라 처음부터 붙지 않았던 게시물은 맨 뒤에 덧붙이고(position 없음),
같은 게시물의 다른 가게 주소 때문에 정정에서 빠져 옛 장소가 남아 있는 게시물은 {prefix}_replace_changes.json(fix_place_links.mjs 가 읽는다)으로 바꾼다.
region_terms 가 있는 zone 은 match 묶음의 모든 게시물(적재 안 한 게시물 포함)의 "이름 | 지역" 키를 새 장소로 확정한다(split 묶음은 한 키에 담을 수 없어 두지 않는다).
대상은 운영 DB 에서 실제로 연결을 뺀 게시물(db_fix_log.json 의 drop)이다. 빠졌던 자리(position)에 새 장소를 넣고, 시드 파일에서
장소가 다 빠져 사라졌던 게시물은 정정 전 seed_data(git 커밋 bcf0ec3 의 부모)에서 되살린다.
쓰는 것: rounds/*/seed_data.json 과 csv 3종, region_terms 가 있는 zone 은 kakao_resolved.json 의 "이름 | 지역" 키,
data/region_audit/web_changes.json(scripts/add_place_links.mjs 가 읽는다), web_new_places.json(위경도, 주소).
"""
import json, os, glob, csv, datetime, time, subprocess, collections, urllib.request, urllib.parse
from zonelib import ctx_from_args, place_key
from kakaomap_web import detail as web_detail
def extra(ap): ap.add_argument("--write", action="store_true"); ap.add_argument("--prefix", default="web")
ctx, a = ctx_from_args(extra, need_round=False)
KEY = os.environ.get("KAKAO_REST_API_KEY"); AUD = ctx.data / "region_audit"; FIX_COMMIT = "bcf0ec3"; P = a.prefix
def rest(path, **q):
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?" + urllib.parse.urlencode(q), headers={"Authorization": f"KakaoAK {KEY}"})
    try: j = json.load(urllib.request.urlopen(req, timeout=20)); time.sleep(0.25); return j.get("documents") or []
    except Exception: return []
def details(c):
    """웹 후보 → 위경도와 검색 API 꼴 주소. 웹 상세(위경도)를 먼저 쓰고, 없으면 내부 좌표(WCONGNAMUL)를 바꾼다."""
    d = web_detail(c["kakao_place_id"])
    if d and d.get("lat"): lat, lng = float(d["lat"]), float(d["lon"])
    else:
        t = rest("geo/transcoord.json", x=c.get("wx"), y=c.get("wy"), input_coord="WCONGNAMUL", output_coord="WGS84")
        if not t: return None
        lng, lat = float(t[0]["x"]), float(t[0]["y"])
    if not d and not c.get("name"): return None
    if d:
        c = {**c, "name": c.get("name") or d.get("name"), "category": c.get("category") or d.get("category"), "road_address": c.get("road_address") or d.get("road_address"),
             "address": c.get("address") or d.get("jibun"), "tel": c.get("tel") or d.get("tel")}
    ad = rest("geo/coord2address.json", x=lng, y=lat)
    road = (ad[0].get("road_address") or {}).get("address_name") if ad else None
    jibun = (ad[0].get("address") or {}).get("address_name") if ad else None
    return {"kakao_place_id": c["kakao_place_id"], "name": c["name"], "category": c["category"] or None, "road_address": road or c["road_address"],
            "address": jibun or c["address"], "latitude": lat, "longitude": lng, "telephone": c.get("tel")}

cands = {(o["key"], o["post_region"]): o for o in json.load(open(AUD / f"{P}_candidates.json"))}
dec = [d for f in sorted(glob.glob(str(AUD / f"{P}_decisions_*.json"))) for d in json.load(open(f))]
st = collections.Counter(d["decision"] for d in dec)
log = [e for e in json.load(open(AUD / "db_fix_log.json")) if e.get("decision") == "drop" and not e.get("error")]
by_group = collections.defaultdict(list)
for e in log: by_group[(e["key"], e["post_region"])].append(e)
mm = {o["key"]: o for o in json.load(open(sorted(glob.glob(str(ctx.data / "region_mismatch-*.json")))[-1]))}   # 묶음의 모든 게시물(적재 회차, 옛 장소 연결 여부)
cur = {r["shortcode"]: r["kakao_place_ids"] for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")) for r in json.load(open(f))["reels"]}   # 지금 시드 파일의 연결
changes, replaces, keyed, new_places, bad, nonfood = [], [], [], {}, [], 0
WSKIP = {(s["key"], s["shortcode"]) for s in (json.load(open(AUD / f"{P}_skip_posts.json")) if (AUD / f"{P}_skip_posts.json").exists() else [])}
CLOSED = set(json.load(open(ctx.data / "closed_place_ids.json"))) if (ctx.data / "closed_place_ids.json").exists() else set()
FOOD_ONLY = ctx.zone.get("food_only", True)   # 시드에는 음식점만 넣는다(build_seed 와 같은 규칙)
def place_of(g, kid):
    if kid not in new_places:
        c = next((c for c in g["web_candidates"] if c["kakao_place_id"] == kid), None) or {"kakao_place_id": kid}   # 서브에이전트가 도구로 찾은 ID 도 받는다
        det = details(c)
        if not det: return None
        new_places[kid] = det
    return new_places[kid]
for d in dec:
    if d["decision"] not in ("match", "split"): continue
    g = cands.get((d["key"], d["post_region"]))
    if not g: bad.append(f"{d['key']} / {d['post_region']}: 묶음 없음"); continue
    pp = {sc: str(v) for sc, v in (d.get("per_post") or {}).items()} if d["decision"] == "split" else None   # split 은 게시물마다 정한 ID 만 붙인다
    if pp is None and not d.get("kakao_place_id"): bad.append(f"{d['key']} / {d['post_region']}: ID 없음"); continue
    for e in by_group.get((d["key"], d["post_region"]), []):
        if (d["key"], e["shortcode"]) in WSKIP: continue
        kid = pp.get(e["shortcode"], "none") if pp is not None else str(d["kakao_place_id"])
        if kid in ("none", "keep", "") or kid in CLOSED: continue
        pl = place_of(g, kid)
        if not pl: bad.append(f"{d['key']}: 좌표 변환 실패 {kid}"); continue
        if FOOD_ONLY and not (pl.get("category") or "").startswith("음식점"): nonfood += 1; continue
        pos = next((p for pid, p in e["extraction_places"]["before"] if pid == e["old_place"]), 0)
        changes.append({"shortcode": e["shortcode"], "round": e["round"], "key": d["key"], "post_region": d["post_region"], "region_key": e.get("region_key") or "",
                        "new_kakao_place_id": kid, "position": pos, "uncached": bool(e.get("uncached")), "address_raw": e.get("address_raw")})
    mg = next((x for x in (mm.get(d["key"]) or {}).get("mismatch_groups", []) if x["post_region"] == d["post_region"]), None)
    dropped = {e["shortcode"] for e in by_group.get((d["key"], d["post_region"]), [])}
    for p in (mg["posts"] if mg else []):
        if (d["key"], p["shortcode"]) in WSKIP: continue
        kid = pp.get(p["shortcode"], "none") if pp is not None else str(d["kakao_place_id"])
        if kid in ("none", "keep", "") or kid in CLOSED: continue
        pl = place_of(g, kid)
        if not pl or (FOOD_ONLY and not (pl.get("category") or "").startswith("음식점")): continue
        rk = ctx.region_of(p.get("address_raw"), p.get("hint"))
        if pp is None and rk and not d.get("no_key"): keyed.append((place_key(d["key"], rk), kid))   # no_key: 옛 장소를 되살린 판정(파싱 지역이 다른 가게 것이라 키에 옮기지 않는다)
        if p["shortcode"] in dropped or not p.get("loaded_round"): continue
        base = {"shortcode": p["shortcode"], "round": p["loaded_round"], "key": d["key"], "post_region": d["post_region"], "region_key": rk or "", "new_kakao_place_id": kid, "address_raw": p.get("address_raw")}
        if kid in cur.get(p["shortcode"], []): continue   # 이미 붙어 있다(옛 장소를 되살린 판정에서 정정 때 빠지지 않았던 게시물 등)
        if p.get("linked_to_picked") and mm[d["key"]]["picked"]["kakao_place_id"] in cur.get(p["shortcode"], []):   # 같은 게시물의 다른 가게 주소가 붙어 정정에서 빠졌던 게시물: 옛 장소를 새 장소로 바꾼다
            replaces.append({**base, "linked": True, "old_kakao_place_id": mm[d["key"]]["picked"]["kakao_place_id"], "decision": "replace", "reason": d.get("reason")})
        else:   # 옛 장소가 음식점이 아니라 처음부터 붙지 않았거나, 여러 지점 게시물이라 다른 지점 정정이 옛 연결을 이미 바꾼 게시물: 맨 뒤에 덧붙인다
            changes.append({**base, "position": None, "uncached": False, "added": True})
print(f"{ctx.zone_id}: 웹 판정 {dict(st)} | 되살릴 게시물 {sum(1 for c in changes if not c.get('added'))}(캐시 재사용 되살림 {sum(1 for c in changes if c['uncached'])}) | 처음부터 안 붙어 덧붙일 게시물 {sum(1 for c in changes if c.get('added'))} | 옛 장소를 바꿀 게시물 {len(replaces)} | 새 장소 {len({c['new_kakao_place_id'] for c in changes + replaces})} | 반영 못 함 {len(bad)} | 음식점이 아니라 뺀 게시물 {nonfood}")
for c in replaces: print(f"  바꿀 게시물: {c['shortcode']} {c['key']} {c['old_kakao_place_id']} → {c['new_kakao_place_id']}")
for b in bad[:10]: print("  반영 못 함:", b)
if not a.write: raise SystemExit

res = ctx.load_resolved(); upd = 0
if ctx.zone.get("region_terms"):
    for k, kid in keyed:
        if k in res and (res[k].get("method") or "").startswith("dropped:region_fix"):
            res[k]["picked"] = new_places[kid]; res[k]["method"] = "region_fix:web" if P == "web" else f"region_fix:{P}"; upd += 1
    ctx.save_resolved(res)
touched = collections.Counter(); by_round = collections.defaultdict(list)
for c in changes + replaces: by_round[c["round"]].append(c)
for rid, cs in by_round.items():
    R = ctx.zone_dir / "rounds" / rid; sd = json.load(open(R / "seed_data.json"))
    rel = str((R / "seed_data.json").relative_to(ctx.zone_dir.parents[2]))
    old = json.loads(subprocess.run(["git", "show", f"{FIX_COMMIT}^:{rel}"], cwd=ctx.zone_dir.parents[2], capture_output=True, text=True).stdout or '{"reels": []}')
    old_reels = {r["shortcode"]: r for r in old["reels"]}
    reels = {r["shortcode"]: r for r in sd["reels"]}; places = {p["kakao_place_id"]: p for p in sd["places"]}
    for c in sorted(cs, key=lambda x: (x.get("position") is None, x.get("position") or 0)):
        r = reels.get(c["shortcode"])
        if not r:
            o = old_reels.get(c["shortcode"])
            if not o: continue
            r = {**o, "kakao_place_ids": []}; sd["reels"].append(r); reels[c["shortcode"]] = r
        ids = r["kakao_place_ids"]
        if c.get("old_kakao_place_id"):
            if c["old_kakao_place_id"] in ids:
                if c["new_kakao_place_id"] in ids: ids.remove(c["old_kakao_place_id"])
                else: ids[ids.index(c["old_kakao_place_id"])] = c["new_kakao_place_id"]
        elif c["new_kakao_place_id"] not in ids:
            ids.insert(len(ids) if c["position"] is None else min(c["position"], len(ids)), c["new_kakao_place_id"])
        if c["new_kakao_place_id"] not in places:
            places[c["new_kakao_place_id"]] = {**new_places[c["new_kakao_place_id"]], "source_address": c["address_raw"], "thumbnail_file": r["thumbnail_file"]}
        touched[rid] += 1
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
json.dump(changes, open(AUD / f"{P}_changes.json", "w"), ensure_ascii=False, indent=1)
if replaces: json.dump(replaces, open(AUD / f"{P}_replace_changes.json", "w"), ensure_ascii=False, indent=1)
json.dump({k: v for k, v in new_places.items() if any(c["new_kakao_place_id"] == k for c in changes + replaces)}, open(AUD / f"{P}_new_places.json", "w"), ensure_ascii=False, indent=1)
print(f"확정 기록 지역 키 {upd}개 갱신, 회차 파일 {dict(touched)} → {AUD.name}/{P}_changes.json")
