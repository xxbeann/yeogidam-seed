"""뺀 글 재검토 결과(data/recheck_out_*.json)를 data/parsed 에 반영한다. 지도나 이름을 댓글, DM 으로만 주는 글은 사용자 결정(2026-11-09)대로 되살리지 않고, 2026-12-25 에 끝나는 행사도 뺀다.
사용 (seed/ 에서): python3 scripts/reco_merge_recheck.py 2 3 4 5
"""
from reco_env import KEYD, RR, RZ
import glob, json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"
SKIP = {"DhFmJHxAVWy", "DhMWpbKSFeU", "Dg1Nbq7PIuJ", "DhPkwwTIzNN", "Dg1VQRIIyok", "DgeqlzEoyg4"}
fix = {}
for i in sys.argv[1:]:
    f = D / f"recheck_out_{i}.json"
    if not f.exists(): print("없음", f.name); continue
    for e in json.load(open(f)):
        if e["code"] not in SKIP: fix[e["code"]] = e
n = 0
for f in sorted(glob.glob(str(D / "parsed" / "chunk_*.json"))):
    d = json.load(open(f)); new = [fix.get(e["code"], e) for e in d]
    if new != d: n += sum(a != b for a, b in zip(d, new)); json.dump(new, open(f, "w"), ensure_ascii=False, indent=1)
print(f"되살린 글 {len(fix)}(새로 바뀐 {n}) / 장소 {sum(len(e['places']) for e in fix.values())} / 사진 필요 {sum(bool(e['need_media']) for e in fix.values())}", [c for c, e in fix.items() if e["need_media"]])
