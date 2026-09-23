"""회차 게시물의 대표 이미지(cover.jpg)를 받는다. 영상=커버, 캐러셀=첫 슬라이드, 사진=원본. PNG/WebP 는 JPEG 로 변환.
사용: python3 scripts/fetch_thumbs.py --zone gwangju --round 04-tierC
"""
import json, time, urllib.request, subprocess
from zonelib import ctx_from_args
ctx, a = ctx_from_args()
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
def to_jpeg(path):
    if path.read_bytes()[:3] == b"\xff\xd8\xff": return
    tmp = path.with_suffix(".tmp.jpg"); r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-q:v", "3", str(tmp)], capture_output=True)
    if r.returncode == 0 and tmp.exists(): tmp.replace(path)
posts = {}
for f in (ctx.data / "posts").glob("*.json"):
    for p in json.load(open(f)): posts[p["code"]] = p
codes = list(json.load(open(ctx.d("codes"))).keys())
ok = skip = fail = 0
for i, c in enumerate(codes, 1):
    p = posts.get(c); out = ctx.media / c; out.mkdir(parents=True, exist_ok=True); dst = out / "cover.jpg"
    if dst.exists() and dst.stat().st_size > 0: skip += 1; continue
    url = p.get("image_url") if p["media_type"] != 8 else ((p.get("carousel") or [{}])[0].get("image_url") or p.get("image_url"))
    if not url: fail += 1; continue
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r: dst.write_bytes(r.read())
        to_jpeg(dst); ok += 1; time.sleep(0.3)
    except Exception as e:
        fail += 1; print("ERR", c, str(e)[:80], flush=True)
    if i % 200 == 0: print(f"[{i}/{len(codes)}] ok={ok} skip={skip} fail={fail}", flush=True)
print(f"DONE ok={ok} skip={skip} fail={fail}")
