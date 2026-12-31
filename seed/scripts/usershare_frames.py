"""zones/_usershare 영상 게시물의 판독용 프레임을 뽑는다(fetch_media.py 와 같은 방식). mp4 는 저장하지 않고 URL 에서 바로 뽑는다.
영상 게시물은 2초마다(f01.jpg ...), 캐러셀의 영상 칸은 3초마다(slide_NN_f01.jpg ...) 처음부터 끝까지 뽑는다. 100장이 넘으면 이름 순서로 읽어도 섞이지 않게 모두 세 자리(f001.jpg ...)로 적고,
150장이 넘는 긴 영상(5분쯤부터)은 읽는 쪽이 감당하게 처음부터 끝까지 고르게 150장만 남기고 간격을 알린다.
앞 24초만 뽑다가 상호가 23.5초, 57초에 나오는 영상을 놓칠 뻔해 90초(캐러셀 30초)로 늘렸고(2026-10-16), 143초 영상의 뒤쪽 가게 네 곳을 못 봐서 길이 제한을 없앴다(2026-12-31 사용자 결정).
받다가 끊기면 한 번 더 받아 더 많이 받은 쪽을 남기고, 끝까지 뽑지 못한 글은 media/<code>/frames.json 에 까닭을 적어 FAIL 로 알린다(frame_state.py). 다시 돌리면 FAIL 이던 영상만 다시 받는다. FAIL 이 있으면 종료 코드 1 이다.
서명 URL 은 받은 뒤 하루쯤 지나면 만료되므로 usershare_fetch.py 직후에 돌린다. 만료됐으면 usershare_fetch.py --only 로 주소부터 다시 받는다.
사용 (seed/ 에서): python3 scripts/usershare_frames.py [--only CODE ...]
"""
import argparse, json, os, pathlib, shutil, subprocess, sys, tempfile, time
import frame_state as fs
ZONE = os.environ.get("USERSHARE_ZONE", "_usershare"); ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / ZONE   # 다른 목록은 USERSHARE_ZONE=_userpartial 처럼 zone 을 바꿔 돌린다
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
MOST = 150   # 영상 하나에서 남기는 장수
ap = argparse.ArgumentParser(); ap.add_argument("--only", nargs="*"); a = ap.parse_args()
if not shutil.which("ffmpeg"): raise SystemExit("ffmpeg 가 없다(setup.md)")
def grab(url, out, every):   # (뽑은 파일, 끊겼는지). 소리가 화면보다 긴 영상이 있어 길이와 장수를 견주지 않고, 받기가 끊겼다는 ffmpeg 의 말로 판정한다(2026-12-31 콜드 리뷰)
    out.mkdir()
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-user_agent", UA, "-rw_timeout", "30000000", "-i", url, "-vf", f"fps=1/{every}:eof_action=pass,scale=720:-2", str(out / "%05d.jpg")],
                           capture_output=True, text=True, errors="replace", timeout=300)
        err = r.stderr.lower(); cut = r.returncode != 0 or "partial file" in err or "ends prematurely" in err
    except subprocess.TimeoutExpired: cut = True
    time.sleep(0.6); return sorted(out.glob("*.jpg")), cut
def frames(url, d, prefix, every, e):   # 새 기록을 돌려준다
    have = fs.taken(d, prefix); raw = e["raw"] if e and have else len(have)
    with tempfile.TemporaryDirectory(dir=d, prefix=".frames_") as t:   # 다 받은 뒤에 옮긴다
        got, cut = grab(url, pathlib.Path(t) / "1", every)
        if cut or not got: time.sleep(2); again = grab(url, pathlib.Path(t) / "2", every); got, cut = again if again[0] and not again[1] else max((got, cut), again, key=lambda x: len(x[0]))
        whole = bool(got) and not cut
        if whole or len(got) > raw:   # 끊긴 것이 이미 있는 것보다 적으면 바꾸지 않는다
            n = len(got); keep = got if n <= MOST else [got[round(i * (n - 1) / (MOST - 1))] for i in range(MOST)]; w = max(2, len(str(len(keep))))
            for f in have: f.unlink()
            for i, f in enumerate(keep, 1): f.replace(d / f"{prefix}f{i:0{w}d}.jpg")
            have = keep; raw = n
    return {"problem": "" if whole else f"끝까지 뽑지 못함({len(have)}장만 있음)" if have else "장면 없음", "secs": max(raw - 1, 0) * every,
            "every": every if raw <= MOST else round((raw - 1) * every / (MOST - 1), 1), "n": len(have), "raw": raw}
ok = fail = 0; long = []
for p in json.load(open(ROOT / "data" / "posts" / "usershare.json")):
    if a.only and p["code"] not in a.only: continue
    d = ROOT / "media" / p["code"]; d.mkdir(parents=True, exist_ok=True); st = fs.load(d)
    for prefix, url, every in fs.videos(p):
        k = fs.name(prefix); why = fs.problem(d, prefix, every, st)
        try:
            if why and url:
                e = st.get(k); st[k] = {**(e or {"secs": 0, "every": every, "n": 0, "raw": len(fs.taken(d, prefix))}), "problem": "뽑다가 멈춤"}; fs.save(d, st)   # 도중에 꺼지면 이 기록이 남아 다시 받는다
                st[k] = frames(url, d, prefix, every, e); why = st[k]["problem"]; fs.save(d, st)
            elif why: why += ", 영상 주소 없음"
        except Exception as e: why = type(e).__name__   # 서명 주소가 찍히지 않게 예외 내용은 찍지 않는다
        e = st.get(k) or {}
        if why: fail += 1; print("FAIL", ZONE, p["code"], k, why, flush=True)
        else: ok += 1; e.get("secs", 0) > 90 and long.append(f"{p['code']} {k} {e['secs']}초" + (f"(간격 {e['every']}초)" if e["every"] > every else ""))
print(f"프레임 완료 {ok} / 실패 {fail}" + (f" / 90초가 넘는 영상 {len(long)}: {', '.join(long)}" if long else ""))
sys.exit(1 if fail else 0)
