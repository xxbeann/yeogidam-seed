"""zones/_reco 게시물의 표지, 슬라이드, 영상 프레임을 받는다. 서명 URL 은 영상 하루, 사진 나흘쯤 지나면 만료된다. 이미 받은 것은 건너뛴다.
표지는 media/<code>/cover.jpg, 판독할 게시물(--only-file 의 코드 목록)은 캐러셀 칸 slide_NN.jpg 와 영상 프레임(fNN.jpg, slide_NN_fNN.jpg)까지 받는다.
사용 (seed/ 에서): python3 scripts/reco_media.py --covers | python3 scripts/reco_media.py --only-file codes.txt [--every 3 --secs 60]
"""
from reco_env import KEYD, RR, RZ
import argparse, concurrent.futures as cf, json, pathlib, subprocess, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ap = argparse.ArgumentParser(); ap.add_argument("--covers", action="store_true"); ap.add_argument("--only-file"); ap.add_argument("--every", type=int, default=3); ap.add_argument("--secs", type=int, default=60); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
posts = json.load(open(ROOT / "data" / "posts" / "usershare.json"))
if a.only_file: want = set(open(a.only_file).read().split()); posts = [p for p in posts if p["code"] in want]
def img(url, f):
    if f.exists() and f.stat().st_size > 0: return True
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read(); f.write_bytes(b); return True
        except Exception: time.sleep(1.5 * (i + 1))
    return False
def frames(url, d, prefix, every, secs):
    if list(d.glob(f"{prefix}f[0-9]*.jpg")): return True
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-user_agent", UA, "-i", url, "-t", str(secs), "-vf", f"fps=1/{every},scale=540:-2", "-q:v", "5", str(d / f"{prefix}f%02d.jpg")], capture_output=True, timeout=240)
    return r.returncode == 0 and bool(list(d.glob(f"{prefix}f[0-9]*.jpg")))
def one(p):
    d = ROOT / "media" / p["code"]; d.mkdir(parents=True, exist_ok=True); bad = []
    try:
        if p.get("image_url") and not img(p["image_url"], d / "cover.jpg"): bad.append("cover")
        if not a.covers:
            if p["media_type"] == 2 and p.get("video_url") and not frames(p["video_url"], d, "", a.every, a.secs): bad.append("video")
            for k, s in enumerate(p.get("carousel") or []):
                if s.get("image_url") and not img(s["image_url"], d / f"slide_{k:02d}.jpg"): bad.append(f"slide_{k:02d}")
                if s.get("video_url") and not frames(s["video_url"], d, f"slide_{k:02d}_", 3, 15): bad.append(f"slide_{k:02d}_video")
    except Exception as e: bad.append(type(e).__name__)
    return p["code"], bad
n = fail = 0
with cf.ThreadPoolExecutor(a.workers) as ex:
    for code, bad in ex.map(one, posts):
        n += 1
        if bad: fail += 1; print("FAIL", code, ",".join(bad), flush=True)
        if n % 500 == 0: print(n, flush=True)
print(f"끝 {n} / 실패 {fail}")
