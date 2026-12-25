"""추천이 겹친 계정 55개의 최근 30일 글(브라우저에서 내려받은 JSON {계정: [게시물]})을 zones/_reco 의 입력으로 옮긴다(2026-12-24 정콩 결정).
이미 시드에 있거나 회원이 공유해 운영에 있는 게시물은 다시 추출하지 않도록 빼고 data/skipped.json 에 이유와 함께 적는다. 같은 글이 공동 작성으로 두 계정에 나오면 한 번만 둔다.
쓰는 것: targets.tsv(shortcode, status, failure_reason, round), data/posts/usershare.json(서명 URL 이 있어 git 제외), data/chunks/chunk_NN.json(캡션 파싱 입력), data/accounts.tsv
그 뒤는 usershare_resolve.py, usershare_build.py 를 USERSHARE_ZONE=_reco USERSHARE_ALL_TYPES=1 로 돌린다.
사용 (seed/ 에서): python3 scripts/reco_prepare.py --bundle ~/Downloads/xxx.json --round reco-1224 [--size 60]
"""
from reco_env import KEYD, RR, RZ
import argparse, csv, datetime, glob, json, pathlib, shutil
SEED = pathlib.Path(__file__).resolve().parent.parent; ROOT = SEED / "zones" / RZ; DATA = ROOT / "data"
ap = argparse.ArgumentParser(); ap.add_argument("--bundle", required=True); ap.add_argument("--round", required=True); ap.add_argument("--size", type=int, default=60)
ap.add_argument("--shares", default=str(SEED.parent / "data-migration/work/seedplan_1224/shares_by_post.tsv")); a = ap.parse_args()
bundle = json.load(open(pathlib.Path(a.bundle).expanduser()))
seeded = set()
for f in glob.glob(str(SEED / "zones" / "*" / "rounds" / "*" / "seed_data.json")) + glob.glob(str(SEED / "zones" / "_*" / "seed_data.json")):
    if f"/{RZ}/" not in f: seeded |= {r["shortcode"] for r in json.load(open(f))["reels"]}
for f in glob.glob(str(SEED / "zones" / "_reco*" / "targets.tsv")):   # 앞선 2차 시드 회차가 이미 읽은 글(장소가 없어 뺀 글까지)
    if f"/{RZ}/" not in f: seeded |= {l.split("\t")[0] for l in open(f).read().splitlines()[1:]}
shared = {r["shortcode"] for r in csv.DictReader(open(a.shares), delimiter="\t")}
posts, skipped, acc = {}, [], []
for h, arr in bundle.items():
    n = {"seed": 0, "shared": 0, "dup": 0, "use": 0}
    for p in sorted(arr, key=lambda p: -p["taken_at"]):
        c = p["code"]
        why = "dup" if c in posts else "seed" if c in seeded else "shared" if c in shared else None
        n[why or "use"] += 1
        if why: skipped.append({"shortcode": c, "handle": h, "why": why}); continue
        posts[c] = {**p, "handle": p.get("owner") or h, "from_account": h}
    acc.append([h, len(arr), n["use"], n["shared"], n["seed"], n["dup"]])
rows = list(posts.values())
(DATA / "posts").mkdir(parents=True, exist_ok=True)
json.dump(rows, open(DATA / "posts" / "usershare.json", "w"), ensure_ascii=False)
json.dump(skipped, open(DATA / "skipped.json", "w"), ensure_ascii=False, indent=1)
json.dump([], open(DATA / "unavailable.json", "w"))
with open(ROOT / "targets.tsv", "w") as f:
    f.write("shortcode\tstatus\tfailure_reason\tround\n"); [f.write(f"{p['code']}\tSEED\t\t{a.round}\n") for p in rows]
with open(DATA / "accounts.tsv", "w") as f:
    f.write("handle\tposts_30d\tto_extract\talready_shared\talready_seeded\tduplicate\n"); [f.write("\t".join(map(str, r)) + "\n") for r in acc]
out = DATA / "chunks"
if out.exists(): shutil.rmtree(out)
out.mkdir(parents=True)
slim = [{"code": p["code"], "handle": p["handle"], "date": datetime.date.fromtimestamp(p["taken_at"]).isoformat(), "media_type": p["media_type"], "carousel_count": len(p.get("carousel") or []),
         "caption": p.get("caption"), "location": p.get("location"), "usertags": p.get("usertags"), "coauthors": p.get("coauthors")} for p in rows]
for i in range(0, len(slim), a.size): json.dump(slim[i:i + a.size], open(out / f"chunk_{i // a.size:02d}.json", "w"), ensure_ascii=False, indent=0)
cap = sum(len(p["caption"] or "") for p in slim)
print(f"받은 글 {sum(r[1] for r in acc)} / 추출할 글 {len(rows)} / 뺀 글 {len(skipped)} / 청크 {-(-len(slim) // a.size)} / 캡션 글자 {cap}")
