"""운영 DB의 실사용자 공유 이력을 작성자(인스타 계정)별로 모은다. 공유된 장소 주소를 zone.json 접두로 core/outer/other 로 나눈다.
2026-11-09 에 Supabase 운영 프로젝트와 개발 프로젝트가 삭제되어 더 돌지 않는다. 같은 공유 이력은 운영 RDS 에 있으므로 data-migration 에 운영 조회를 부탁한다(정콩 승인 뒤 읽기 전용).
사용: set -a; source .env.local; set +a; python3 scripts/shared_authors.py --zone seoul
결과: data/shared_authors-<날짜>.csv (handle, shares, sharers, core, outer, other, no_place, first_share, last_share)
장소 지역은 요청이 가리키는 캐시(reel_extraction_places)의 첫 장소, 없으면 요청 자신의 reel_places 첫 장소 주소로 본다.
처리에 실패해 장소가 없는 공유는 no_place 로 센다. 시드 계정의 행은 뺀다.
"""
import json, os, csv, datetime, urllib.request, urllib.parse, collections
from zonelib import ctx_from_args
ctx, a = ctx_from_args(need_round=False)
URL = os.environ.get("SUPABASE_URL", "https://hbbrgudsbvnwuylxqlta.supabase.co"); KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
SEED = ctx.zone["seed_user_id"]; A = ctx.zone.get("address", {})
CORE = tuple(p for p in [A.get("unified_prefix"), A.get("core_legacy_prefix")] if p)
OUTER = tuple(p for p in [A.get("outer_legacy_prefix"), *(A.get("outer_legacy_prefixes") or [])] if p)

def get(path, params):
    out, off = [], 0
    while True:
        q = urllib.parse.urlencode({**params, "limit": 1000, "offset": off}, safe="(),.")
        req = urllib.request.Request(f"{URL}/rest/v1/{path}?{q}", headers={"apikey": KEY, "Authorization": f"Bearer {KEY}"})
        rows = json.load(urllib.request.urlopen(req, timeout=60)); out += rows
        if len(rows) < 1000: return out
        off += 1000

def by_ids(path, select, col, ids):
    rows, ids = [], sorted(set(i for i in ids if i))
    for i in range(0, len(ids), 80): rows += get(path, {"select": select, col: f"in.({','.join(ids[i:i+80])})"})
    return rows

reels = get("reels", {"select": "id,user_id,created_at,extraction_id,instagram_author_username", "user_id": f"neq.{SEED}", "instagram_author_username": "not.is.null"})
first = {}   # extraction_id 또는 reel_id → (position, place_id)
for r in by_ids("reel_extraction_places", "extraction_id,position,place_id", "extraction_id", [x["extraction_id"] for x in reels]):
    if r["extraction_id"] not in first or r["position"] < first[r["extraction_id"]][0]: first[r["extraction_id"]] = (r["position"], r["place_id"])
for r in by_ids("reel_places", "reel_id,position,place_id", "reel_id", [x["id"] for x in reels]):
    if r["reel_id"] not in first or r["position"] < first[r["reel_id"]][0]: first[r["reel_id"]] = (r["position"], r["place_id"])
addr = {p["id"]: ctx.norm_addr(p.get("road_address") or p.get("address")) for p in by_ids("places", "id,road_address,address", "id", [v[1] for v in first.values()])}

agg = collections.defaultdict(lambda: {"shares": 0, "sharers": set(), "core": 0, "outer": 0, "other": 0, "no_place": 0, "first": "9999", "last": ""})
for x in reels:
    h = x["instagram_author_username"].lower(); g = agg[h]
    hit = first.get(x["extraction_id"]) or first.get(x["id"]); ad = addr.get(hit[1]) if hit else None
    g["shares"] += 1; g["sharers"].add(x["user_id"]); d = x["created_at"][:10]; g["first"] = min(g["first"], d); g["last"] = max(g["last"], d)
    g["no_place" if not ad else "core" if ad.startswith(CORE) else "outer" if OUTER and ad.startswith(OUTER) else "other"] += 1
rows = sorted(agg.items(), key=lambda kv: (-(kv[1]["core"] + kv[1]["outer"]), -kv[1]["shares"], kv[0]))
out = ctx.data / f"shared_authors-{datetime.date.today().isoformat()}.csv"; out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["handle", "shares", "sharers", "core", "outer", "other", "no_place", "first_share", "last_share"])
    for h, g in rows: w.writerow([h, g["shares"], len(g["sharers"]), g["core"], g["outer"], g["other"], g["no_place"], g["first"], g["last"]])
zone_hits = sum(1 for _, g in rows if g["core"] + g["outer"] > 0)
print(f"공유 {len(reels)}건, 작성자 {len(rows)}명, zone 장소 공유 이력 {zone_hits}명, 장소 없는 공유만 있는 {sum(1 for _, g in rows if g['shares'] == g['no_place'])}명 → {out}")
