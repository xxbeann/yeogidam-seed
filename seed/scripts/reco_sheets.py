"""zones/_reco 의 판독할 게시물(data/need_media.txt)마다 슬라이드 네 장, 영상 프레임 여섯 장을 한 장으로 붙인 시트를 만든다(판독 토큰을 줄이려고).
쓰는 것: media/<code>/sheet_NN.jpg(슬라이드는 왼쪽 위부터 오른쪽, 아래 순서), data/media_in/batch_NN.json(서브에이전트에 나눠 줄 묶음)
사용 (seed/ 에서): python3 scripts/reco_sheets.py [--per 45]
"""
from reco_env import KEYD, RR, RZ
import argparse, concurrent.futures as cf, json, pathlib, subprocess
ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ
ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=45); ap.add_argument("--codes", default="need_media.txt"); ap.add_argument("--start", type=int, default=0, help="묶음 번호를 이어서 매길 때 첫 번호"); a = ap.parse_args()
posts = {p["code"]: p for p in json.load(open(ROOT / "data/posts/usershare.json"))}
codes = (ROOT / "data" / a.codes).read_text().split()
def tile(files, out, cols, rows, w, h):
    n = len(files); args = sum((["-i", str(f)] for f in files), [])
    fc = "".join(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:white,setsar=1[v{i}];" for i in range(n))
    if n == 1: fc = fc.rstrip(";").replace("[v0]", "[o]")
    else: fc += "".join(f"[v{i}]" for i in range(n)) + f"xstack=inputs={n}:layout=" + "|".join(f"{(i % cols) * w}_{(i // cols) * h}" for i in range(n)) + ":fill=white[o]"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", fc, "-map", "[o]", "-frames:v", "1", "-q:v", "4", str(out)], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-200:])
def one(c):
    d = ROOT / "media" / c
    if posts[c]["media_type"] == 2: files = sorted(d.glob("f[0-9]*.jpg")); g, spec = 6, (3, 2, 480, 854)
    else: files = sorted(d.glob("slide_[0-9][0-9].jpg")) or [d / "cover.jpg"]; g, spec = 4, (2, 2, 720, 900)
    if not files: return c, 0, "파일 없음"
    try:
        for i in range(0, len(files), g):
            o = d / f"sheet_{i // g:02d}.jpg"
            if not o.exists(): tile(files[i:i + g], o, *spec)
        return c, -(-len(files) // g), None
    except Exception as e: return c, 0, str(e)
res = list(cf.ThreadPoolExecutor(6).map(one, codes)); bad = [r for r in res if r[2]]
batches, cur, n = [], [], 0
for c, k, e in res:
    if e: continue
    if n + k > a.per and cur: batches.append(cur); cur, n = [], 0
    cur.append(c); n += k
if cur: batches.append(cur)
src = {}
for f in sorted((ROOT / "data/chunks").glob("chunk_*.json")):
    for p in json.load(open(f)): src[p["code"]] = p
par = {e["code"]: e for f in sorted((ROOT / "data/parsed").glob("chunk_*.json")) for e in json.load(open(f))}
(ROOT / "data/media_in").mkdir(exist_ok=True)
for i, b in enumerate(batches):
    json.dump([{**{k: src[c][k] for k in ("code", "handle", "date", "media_type", "carousel_count", "caption", "location", "usertags")}, "expected": par[c].get("expected"), "overseas": par[c]["overseas"], "caption_places": par[c]["places"],
                "sheets": [f"zones/{RZ}/media/{c}/{x.name}" for x in sorted((ROOT / "media" / c).glob("sheet_*.jpg"))]} for c in b], open(ROOT / f"data/media_in/batch_{i + a.start:02d}.json", "w"), ensure_ascii=False, indent=0)
print(f"게시물 {len(codes)} / 시트 {sum(r[1] for r in res)} / 실패 {len(bad)} {bad[:5]} / 묶음 {len(batches)}")
