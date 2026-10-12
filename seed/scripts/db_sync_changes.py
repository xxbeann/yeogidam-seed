"""db_seed_diff.mjs 가 센 차이(zones/_review/db_sync_diff.json)를 운영 DB 반영 스크립트가 읽는 변경 목록으로 바꾼다.
게시물마다 빼야 할 장소와 붙여야 할 장소를 짝지어 바꾸기(replace, 자리를 지킨다)로 만들고, 남는 것은 빼기(drop)와 덧붙이기(add)로 둔다.
시드 파일에 없는 시드 계정 게시물은 붙은 장소를 모두 뺀다(장소가 다 빠지면 fix_place_links.mjs 가 캐시를 끈다).
쓰는 것(zone 마다 data/region_audit/): sync_changes.json(fix_place_links.mjs), sync_add_changes.json(add_place_links.mjs), sync_new_places.json(운영 DB 에 없는 장소).
사용: python3 scripts/db_sync_changes.py
그 다음(zone 마다, 각 단계는 --dry-run 을 먼저 본다):
  node scripts/fix_place_links.mjs --zone <zone> --changes sync_changes.json --places sync_new_places.json --log sync_fix_log.json
  node scripts/add_place_links.mjs --zone <zone> --changes sync_add_changes.json --places sync_new_places.json --log sync_add_fix_log.json
"""
import json, glob, collections, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
diff = json.load(open(ROOT / "zones" / "_review" / "db_sync_diff.json"))
places = {}
for f in glob.glob(str(ROOT / "zones" / "*" / "rounds" / "*" / "seed_data.json")):
    for p in json.load(open(f))["places"]: places[str(p["kakao_place_id"])] = p
zone_of = {}   # 시드 파일에서 빠진 게시물은 파싱 기록이 있는 zone 으로 둔다(로그를 zone 폴더에 남기려는 것뿐)
for f in glob.glob(str(ROOT / "zones" / "*" / "data" / "post_places_merged*.json")):
    z = f.split("/zones/")[1].split("/")[0]
    for sc in json.load(open(f)): zone_of.setdefault(sc, z)
import subprocess
TOP = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
def ever_seeded(sc):   # 시드 파일에 한 번이라도 있었던 게시물인가(2026-08-19 에 따로 넣은 옛 시드 게시물 6개처럼 시드 파일에 원래 없던 행은 건드리지 않는다)
    out = subprocess.run(["git", "-C", TOP, "log", "--format=%h", "-S", sc, "--", "seed/zones"], capture_output=True, text=True).stdout
    return bool(out.strip())
fix, add, st = collections.defaultdict(list), collections.defaultdict(list), collections.Counter()
for r in diff["reels"]:
    if not r["in_file"] and not ever_seeded(r["shortcode"]):
        st["시드 파일에 원래 없던 게시물(그대로 둠)"] += 1; continue
    z = r["zone"] or zone_of.get(r["shortcode"], "gwangju")
    drop, new = list(r["drop"]), list(r["add"])
    base = {"shortcode": r["shortcode"], "round": None, "key": "", "post_region": "", "linked": True, "address_raw": None,
            "reason": "시드 파일(seed 커밋 기준)과 운영 DB 의 시드 계정 연결을 맞춘다(db_seed_diff.mjs)." if r["in_file"] else "시드 파일에서 빠진 게시물이라 운영 DB 의 시드 계정 연결을 모두 뺀다."}
    while drop and new:
        fix[z].append({**base, "old_kakao_place_id": drop.pop(0), "new_kakao_place_id": new.pop(0), "decision": "replace"}); st["replace"] += 1
    for k in drop: fix[z].append({**base, "old_kakao_place_id": k, "new_kakao_place_id": None, "decision": "drop"}); st["drop"] += 1
    for k in new:
        add[z].append({**base, "new_kakao_place_id": k, "position": None, "uncached": not r["cacheable"], "added": True}); st["add"] += 1
    if r["in_file"] and r["want"] and not r["cacheable"] and not r["add"]: st["캐시가 꺼졌는데 붙일 장소가 없음"] += 1
missing = {x["kakao_place_id"] for x in diff["places_missing_in_db"]}
new_places = {k: {kk: places[k].get(kk) for kk in ("kakao_place_id", "name", "category", "road_address", "address", "latitude", "longitude", "telephone")} for k in missing if k in places}
for z in set(fix) | set(add):
    A = ROOT / "zones" / z / "data" / "region_audit"; A.mkdir(parents=True, exist_ok=True)
    json.dump(fix[z], open(A / "sync_changes.json", "w"), ensure_ascii=False, indent=1)
    json.dump(add[z], open(A / "sync_add_changes.json", "w"), ensure_ascii=False, indent=1)
    json.dump(new_places, open(A / "sync_new_places.json", "w"), ensure_ascii=False, indent=1)
    print(f"{z}: 바꾸기 {sum(1 for c in fix[z] if c['decision'] == 'replace')}, 빼기 {sum(1 for c in fix[z] if c['decision'] == 'drop')}, 덧붙이기 {len(add[z])}")
print(dict(st), "| 운영 DB 에 넣을 장소", len(new_places), "/", len(missing))
