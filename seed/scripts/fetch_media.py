"""needs_media 게시물의 판독용 이미지를 만든다. mp4 는 저장하지 않고 URL 에서 바로 프레임을 뽑는다.
사용: python3 scripts/fetch_media.py --zone gwangju --round 04-tierC [--list data/needs_media_x.json]
  photo(1) → 0.jpg / carousel(8) → slide_NN.jpg (+영상 슬라이드 프레임) / video(2) → cover.jpg + f01..f12.jpg (2초 간격)
"""
import json, time, subprocess, urllib.request
from zonelib import ctx_from_args
def extra(ap): ap.add_argument("--list")
ctx, a = ctx_from_args(extra)
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
def fetch(url, path):
    if path.exists() and path.stat().st_size > 0: return
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r: path.write_bytes(r.read())
    time.sleep(0.6)
def frames(url, outdir, prefix, n=12, every=2, secs=24):
    if list(outdir.glob(f"{prefix}f*.jpg")): return
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-user_agent", UA, "-i", url, "-t", str(secs), "-vf", f"fps=1/{every},scale=720:-2", "-frames:v", str(n), str(outdir / f"{prefix}f%02d.jpg")], check=False, timeout=120)
    time.sleep(0.6)
targets = json.load(open(a.list if a.list else ctx.d("needs_media")))
posts = {}
for f in (ctx.data / "posts").glob("*.json"):
    for p in json.load(open(f)): posts[p["code"]] = p
ok = fail = 0
for i, t in enumerate(targets, 1):
    p = posts.get(t["code"])
    if not p: continue
    out = ctx.media / p["code"]; out.mkdir(parents=True, exist_ok=True)
    try:
        if p["media_type"] == 1 and p.get("image_url"): fetch(p["image_url"], out / "0.jpg")
        elif p["media_type"] == 8:
            for k, s in enumerate(p.get("carousel") or []):
                if s.get("image_url"): fetch(s["image_url"], out / f"slide_{k:02d}.jpg")
                if s.get("video_url"): frames(s["video_url"], out, f"slide_{k:02d}_", n=6, every=3, secs=18)
        elif p["media_type"] == 2:
            if p.get("image_url"): fetch(p["image_url"], out / "cover.jpg")
            if p.get("video_url"): frames(p["video_url"], out, "")
        ok += 1
    except Exception as e:
        fail += 1; print("ERR", p["code"], e, flush=True)
    if i % 20 == 0: print(f"[{i}/{len(targets)}]", flush=True)
print(f"DONE ok={ok} fail={fail}")
