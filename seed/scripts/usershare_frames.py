"""zones/_usershare 영상 게시물의 판독용 프레임을 뽑는다(fetch_media.py 와 같은 방식). mp4 는 저장하지 않고 URL 에서 바로 뽑는다.
영상 게시물은 앞 90초에서 2초마다 최대 45장(f01.jpg ...), 캐러셀의 영상 칸은 앞 30초에서 3초마다 최대 10장(slide_NN_f01.jpg ...)이다.
시드의 fetch_media.py 처럼 앞 24초만 뽑았더니 상호가 23.5초, 57초에 나오는 영상을 놓칠 뻔해서(2026-10-16) 끝까지 뽑는다.
서명 URL 은 받은 뒤 하루쯤 지나면 만료되므로 usershare_fetch.py 직후에 돌린다.
사용 (seed/ 에서): python3 scripts/usershare_frames.py [--only CODE ...]
"""
import argparse, json, os, pathlib, subprocess, time
ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / os.environ.get("USERSHARE_ZONE", "_usershare")   # 다른 목록은 USERSHARE_ZONE=_userpartial 처럼 zone 을 바꿔 돌린다
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ap = argparse.ArgumentParser(); ap.add_argument("--only", nargs="*"); a = ap.parse_args()
def frames(url, outdir, prefix, n, every, secs):
    if list(outdir.glob(f"{prefix}f*.jpg")): return True
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-user_agent", UA, "-i", url, "-t", str(secs), "-vf", f"fps=1/{every},scale=720:-2", "-frames:v", str(n),
                        str(outdir / f"{prefix}f%02d.jpg")], capture_output=True, timeout=180)
    time.sleep(0.6)
    return r.returncode == 0 and bool(list(outdir.glob(f"{prefix}f*.jpg")))
ok = fail = 0
for p in json.load(open(ROOT / "data" / "posts" / "usershare.json")):
    if a.only and p["code"] not in a.only: continue
    d = ROOT / "media" / p["code"]; d.mkdir(parents=True, exist_ok=True)
    jobs = [(p.get("video_url"), "", 45, 2, 90)] if p["media_type"] == 2 else []
    jobs += [(s.get("video_url"), f"slide_{k:02d}_", 10, 3, 30) for k, s in enumerate(p.get("carousel") or []) if s.get("video_url")]
    for url, prefix, n, every, secs in jobs:
        if not url: continue
        try:
            if frames(url, d, prefix, n, every, secs): ok += 1
            else: fail += 1; print("FAIL", p["code"], prefix or "video", flush=True)
        except Exception as e: fail += 1; print("ERR", p["code"], e, flush=True)
print(f"프레임 완료 {ok} / 실패 {fail}")
