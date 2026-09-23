"""피드 번들(브라우저에서 내려받은 JSON) → data/posts/{handle}.json 갱신 + data/chunks{suffix}/chunk_NN.json 생성.
사용: python3 scripts/make_chunks.py --zone gwangju --round 04-tierC --bundle ~/Downloads/xxx.json --since 2025-09-28 [--refresh-since 2026-09-21]
  --since        신규(백필) 계정의 게시물 하한 날짜(보통 12개월 전)
  --refresh-since 이미 적재된 계정의 증분 하한 날짜(마지막 수집일). 주면 그 계정들은 이 날짜 이후 새 게시물만 처리한다.
  --only-round-accounts 번들에 여러 회차 계정이 섞여 있을 때 round.json 의 accounts 에 있는 계정만 자른다(한 번에 채집해 회차별로 나눌 때).
이미 시드된 shortcode(rounds/*/seed_data.json)와 이전 회차에 파싱된 shortcode는 제외한다.
"""
import json, datetime, pathlib, glob, shutil
from zonelib import ctx_from_args
def extra(ap):
    ap.add_argument("--bundle", required=True); ap.add_argument("--since", required=True); ap.add_argument("--refresh-since"); ap.add_argument("--chunk-size", type=int, default=90); ap.add_argument("--only-round-accounts", action="store_true")
ctx, a = ctx_from_args(extra)
b = json.load(open(pathlib.Path(a.bundle).expanduser()))
if a.only_round_accounts:
    keep = set(ctx.round.get("accounts") or []); b = {h: v for h, v in b.items() if h in keep}
since = datetime.datetime.fromisoformat(a.since).timestamp()
rsince = datetime.datetime.fromisoformat(a.refresh_since).timestamp() if a.refresh_since else None
seeded, parsed_before = set(), set()
for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")): seeded |= {r["shortcode"] for r in json.load(open(f))["reels"]}
for f in glob.glob(str(ctx.data / "parsed_chunks*" / "*.json")): parsed_before |= {e["code"] for e in json.load(open(f))}
(ctx.data / "posts").mkdir(parents=True, exist_ok=True)
rows, per = [], {}
for h, posts in b.items():
    pf = ctx.data / "posts" / f"{h}.json"; old = json.load(open(pf)) if pf.exists() else []
    known = {p["code"] for p in old}
    is_refresh = bool(rsince) and pf.exists()
    cut = rsince if is_refresh else since
    new = [p for p in posts if p["taken_at"] >= cut and p["code"] not in known]
    json.dump(old + new, open(pf, "w"), ensure_ascii=False)
    sel = [p for p in (new if is_refresh else [p for p in posts if p["taken_at"] >= cut]) if p["code"] not in seeded and p["code"] not in parsed_before]
    per[h] = len(sel)
    for p in sel:
        rows.append({"code": p["code"], "handle": h, "date": datetime.date.fromtimestamp(p["taken_at"]).isoformat(), "media_type": p["media_type"],
                     "carousel_count": len(p["carousel"] or []) if p.get("carousel") else 0, "caption": p.get("caption"), "location": p.get("location"),
                     "usertags": p.get("usertags"), "coauthors": p.get("coauthors")})
rows.sort(key=lambda r: (r["handle"], r["date"]))
out = ctx.ddir("chunks"); 
if out.exists(): shutil.rmtree(out)
out.mkdir(parents=True)
N = a.chunk_size
for i in range(0, len(rows), N): json.dump(rows[i:i+N], open(out / f"chunk_{i//N:02d}.json", "w"), ensure_ascii=False, indent=0)
json.dump({r["code"]: None for r in rows}, open(ctx.d("codes"), "w"))
shutil.copy(pathlib.Path(a.bundle).expanduser(), ctx.data / f"feed-bundle{ctx.suffix}.json")
print(f"처리 대상 {len(rows)}개 게시물 → {out.name}/ 청크 {(len(rows)+N-1)//N}개 | 계정별 {per}")
