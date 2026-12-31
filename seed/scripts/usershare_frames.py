"""zones/_usershare 영상 게시물의 판독용 프레임을 뽑는다(fetch_media.py 와 같은 방식). mp4 는 저장하지 않고 URL 에서 바로 뽑는다.
영상 게시물은 2초마다(f01.jpg ...), 캐러셀의 영상 칸은 3초마다(slide_NN_f01.jpg ...) 처음부터 끝까지 뽑는다. 100장이 넘으면 f100.jpg 처럼 이어진다.
앞 24초만 뽑다가 상호가 23.5초, 57초에 나오는 영상을 놓칠 뻔해 90초(캐러셀 30초)로 늘렸고(2026-10-16), 143초 영상의 뒤쪽 가게 네 곳을 못 봐서 길이 제한을 없앴다(2026-12-31 사용자 결정).
뽑은 장수가 영상 길이에 모자라면(받다가 끊김) 뽑은 것을 버리고 FAIL 로 알린다. 다시 돌리면 처음부터 뽑는다.
서명 URL 은 받은 뒤 하루쯤 지나면 만료되므로 usershare_fetch.py 직후에 돌린다.
사용 (seed/ 에서): python3 scripts/usershare_frames.py [--only CODE ...]
"""
import argparse, json, os, pathlib, re, subprocess, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / os.environ.get("USERSHARE_ZONE", "_usershare")   # 다른 목록은 USERSHARE_ZONE=_userpartial 처럼 zone 을 바꿔 돌린다
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ap = argparse.ArgumentParser(); ap.add_argument("--only", nargs="*"); a = ap.parse_args()
def frames(url, outdir, prefix, every):   # (영상 길이 초, 까닭). 까닭이 비어 있으면 끝까지 뽑은 것이다
    if list(outdir.glob(f"{prefix}f*.jpg")): return 0, ""
    with tempfile.TemporaryDirectory(dir=outdir, prefix=".frames_") as t:   # 다 뽑은 뒤에만 옮겨, 끊긴 것이 뽑은 것으로 남지 않게 한다
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y", "-user_agent", UA, "-i", url, "-vf", f"fps=1/{every},scale=720:-2",
                            f"{t}/{prefix}f%02d.jpg"], capture_output=True, text=True, errors="replace", timeout=900)
        got = list(pathlib.Path(t).glob("*.jpg")); m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr); time.sleep(0.6)
        secs = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0
        if r.returncode or not got: return secs, "뽑지 못함"
        if len(got) < int(secs / every) - 1: return secs, f"중간에 끊김({len(got)}장, {secs:.0f}초 영상)"
        for f in got: f.replace(outdir / f.name)
    return secs, ""
ok = fail = 0; long = []
for p in json.load(open(ROOT / "data" / "posts" / "usershare.json")):
    if a.only and p["code"] not in a.only: continue
    d = ROOT / "media" / p["code"]; d.mkdir(parents=True, exist_ok=True)
    jobs = [(p.get("video_url"), "", 2)] if p["media_type"] == 2 else []
    jobs += [(s.get("video_url"), f"slide_{k:02d}_", 3) for k, s in enumerate(p.get("carousel") or []) if s.get("video_url")]
    for url, prefix, every in jobs:
        if not url: continue
        try:
            secs, why = frames(url, d, prefix, every)
            if why: fail += 1; print("FAIL", p["code"], prefix or "video", why, flush=True)
            else: ok += 1; secs > 90 and long.append(f"{p['code']} {prefix or 'video'} {secs:.0f}초")
        except Exception as e: fail += 1; print("ERR", p["code"], prefix or "video", type(e).__name__, flush=True)   # 서명 주소가 찍히지 않게 예외 내용은 찍지 않는다
print(f"프레임 완료 {ok} / 실패 {fail}" + (f" / 90초가 넘는 영상 {len(long)}: {', '.join(long)}" if long else ""))
