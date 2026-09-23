"""재업로드 중복 감지: 캡션 앞 200자 + 대표 이미지 해시가 같은 게시물은 가장 오래된 것만 남긴다. 이미 시드된 shortcode 도 제외 목록에 넣는다.
사용: python3 scripts/find_dups.py --zone gwangju --round 04-tierC  → data/dup_drop{suffix}.json
"""
import json, collections, hashlib, glob
from zonelib import ctx_from_args
ctx, a = ctx_from_args()
posts = {}
for f in (ctx.data / "posts").glob("*.json"):
    for p in json.load(open(f)): posts[p["code"]] = p
merged = json.load(open(ctx.d("post_places_merged")))
seeded = set()
for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")):
    if ctx.round_dir.name in f: continue
    seeded |= {r["shortcode"] for r in json.load(open(f))["reels"]}
groups = collections.defaultdict(list)
for sc in merged:
    p = posts.get(sc)
    if not p: continue
    cover = ctx.media / sc / "cover.jpg"; h = hashlib.md5(cover.read_bytes()).hexdigest() if cover.exists() else None
    groups[(p.get("caption") or "")[:200] + "|" + (h or sc)].append((p["taken_at"], sc))
drop = {sc for v in groups.values() if len(v) > 1 for _, sc in sorted(v)[1:]} | (set(merged) & seeded)
json.dump(sorted(drop), open(ctx.d("dup_drop"), "w"))
print(f"재업로드 중복 {sum(len(v)-1 for v in groups.values() if len(v)>1)} + 기시드 {len(set(merged)&seeded)} → 제외 {len(drop)}")
