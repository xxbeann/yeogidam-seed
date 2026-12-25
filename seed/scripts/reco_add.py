"""이미 준비한 zones/_reco 입력에 다시 받은 계정의 새 글만 덧붙인다(2026-12-25, 멈춤 조건이 틀려 일부 계정이 30일치를 다 받지 못한 일의 뒤처리).
있던 글과 묶음 번호는 그대로 두고, 새 글은 chunk 번호를 이어서 만든다. feed-bundle-1224.json 의 그 계정 목록도 합친 것으로 바꾼다.
사용 (seed/ 에서): python3 scripts/reco_add.py --bundle <json> --round reco-1224
"""
from reco_env import KEYD, RR, RZ
import argparse, csv, datetime, glob, json, pathlib
SEED = pathlib.Path(__file__).resolve().parent.parent; ROOT = SEED / "zones" / RZ; DATA = ROOT / "data"
ap = argparse.ArgumentParser(); ap.add_argument("--bundle", required=True); ap.add_argument("--round", required=True); ap.add_argument("--size", type=int, default=60); a = ap.parse_args()
new = json.load(open(pathlib.Path(a.bundle).expanduser())); B = next(iter(sorted(DATA.glob("feed-bundle-1*.json")))); full = json.load(open(B))
rows = json.load(open(DATA / "posts" / "usershare.json")); skipped = json.load(open(DATA / "skipped.json")); have = {p["code"] for p in rows}
seeded = set()
for f in glob.glob(str(SEED / "zones" / "*" / "rounds" / "*" / "seed_data.json")) + glob.glob(str(SEED / "zones" / "_*" / "seed_data.json")):
    if f"/{RZ}/" not in f: seeded |= {r["shortcode"] for r in json.load(open(f))["reels"]}
for f in glob.glob(str(SEED / "zones" / "_reco*" / "targets.tsv")):   # 앞선 2차 시드 회차가 이미 읽은 글(장소가 없어 뺀 글까지)
    if f"/{RZ}/" not in f: seeded |= {l.split("\t")[0] for l in open(f).read().splitlines()[1:]}
shared = {r["shortcode"] for r in csv.DictReader(open(SEED.parent / "data-migration/work/seedplan_1224/shares_by_post.tsv"), delimiter="\t")}
add = []
for h, arr in new.items():
    old = {p["code"] for p in full.get(h, [])}; more = [p for p in arr if p["code"] not in old]; full.setdefault(h, []).extend(more)
    for p in sorted(more, key=lambda p: -p["taken_at"]):
        c = p["code"]; why = "dup" if c in have else "seed" if c in seeded else "shared" if c in shared else None
        if why: skipped.append({"shortcode": c, "handle": h, "why": why}); continue
        have.add(c); add.append({**p, "handle": p.get("owner") or h, "from_account": h})
rows += add
json.dump(full, open(B, "w"), ensure_ascii=False); json.dump(rows, open(DATA / "posts" / "usershare.json", "w"), ensure_ascii=False); json.dump(skipped, open(DATA / "skipped.json", "w"), ensure_ascii=False, indent=1)
with open(ROOT / "targets.tsv", "a") as f: [f.write(f"{p['code']}\tSEED\t\t{a.round}\n") for p in add]
used = {r["code"]: r["from_account"] for r in rows}; sk = {}
for s in skipped: sk.setdefault(s["handle"], []).append(s["why"])
with open(DATA / "accounts.tsv", "w") as f:
    f.write("handle\tposts_30d\tto_extract\talready_shared\talready_seeded\tduplicate\n")
    for h, arr in full.items():
        w = sk.get(h, []); f.write(f"{h}\t{len(arr)}\t{sum(v == h for v in used.values())}\t{w.count('shared')}\t{w.count('seed')}\t{w.count('dup')}\n")
n0 = len(glob.glob(str(DATA / "chunks" / "chunk_*.json")))
slim = [{"code": p["code"], "handle": p["handle"], "date": datetime.date.fromtimestamp(p["taken_at"]).isoformat(), "media_type": p["media_type"], "carousel_count": len(p.get("carousel") or []),
         "caption": p.get("caption"), "location": p.get("location"), "usertags": p.get("usertags"), "coauthors": p.get("coauthors")} for p in add]
for i in range(0, len(slim), a.size): json.dump(slim[i:i + a.size], open(DATA / "chunks" / f"chunk_{n0 + i // a.size:02d}.json", "w"), ensure_ascii=False, indent=0)
print(f"새 글 {len(add)} / 전체 받은 글 {sum(map(len, full.values()))} / 추출할 글 {len(rows)} / 뺀 글 {len(skipped)} / 새 묶음 {n0}~{n0 + (len(slim) - 1) // a.size if slim else '-'}")
for h in new: print(h, len(full[h]), datetime.datetime.fromtimestamp(min(p["taken_at"] for p in full[h] if not p.get("pinned"))).strftime("%m-%d"))
