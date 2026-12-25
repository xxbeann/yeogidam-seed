"""앱 기준으로 다시 읽어도 장소가 없던 글의 시트를 모두 훑을 묶음을 만든다(APPIMG.md). 안쪽 사진이 다 받아진 글만 넣고, 이미 묶음에 든 글은 다시 넣지 않아 여러 번 나눠 돌릴 수 있다.
--final 을 주면 덜 받아진 글도 받은 만큼 넣는다. 쓰는 것: data/appimg/in_NN.md   사용 (seed/ 에서): python3 scripts/reco_app_img.py [--per 150(묶음마다 시트 수)] [--final]"""
from reco_env import KEYD, RR, RZ
import argparse, concurrent.futures as cf, glob, json, pathlib, re, subprocess
R = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ; D = R / "data"; M = R / "media"; I = D / "appimg"; I.mkdir(exist_ok=True)
ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=150); ap.add_argument("--final", action="store_true"); a = ap.parse_args(); posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}
src = open(R.parent.parent / "scripts" / "reco_sheets.py").read(); fn = src[src.index("def tile("):src.index("def one(")]; exec(fn)
A = {x["code"]: x for f in glob.glob(str(D / "appcheck" / "out_*.json")) for x in json.load(open(f))}; used = {l[2:].strip() for f in glob.glob(str(I / "in_*.md")) for l in open(f) if re.match(r"# [\w-]{8,14}$", l)}
def ready(c):
    p = posts[c]; d = M / c; n = len(p.get("carousel") or [])
    return p["media_type"] == 1 or (n and len(list(d.glob("slide_[0-9][0-9].jpg"))) >= n) or (p["media_type"] == 2 and any(d.glob("f[0-9]*.jpg")))
todo = [c for c in A if c not in used and (a.final or ready(c))]
def sheets(c):
    p = posts[c]; d = M / c
    if p["media_type"] == 2: files = sorted(d.glob("f[0-9]*.jpg")); g, spec = 6, (3, 2, 480, 854)
    else: files = sorted(d.glob("slide_[0-9][0-9].jpg")); g, spec = 4, (2, 2, 720, 900)
    if files:
        for i in range(0, len(files), g):
            o = d / f"sheet_{i // g:02d}.jpg"
            if not o.exists():
                try: tile(files[i:i + g], o, *spec)
                except Exception: pass
    return c, sorted(x.name for x in d.glob("sheet_*.jpg")) or ["cover.jpg"]
with cf.ThreadPoolExecutor(6) as ex: S = list(ex.map(sheets, todo))
n = len(glob.glob(str(I / "in_*.md"))); cur, size, made = "", 0, []
def flush():
    global cur, size, n
    if cur: (I / f"in_{n:02d}.md").write_text(cur); made.append((n, size)); n += 1; cur, size = "", 0
for c, s in S:
    if size and size + len(s) > a.per: flush()
    cap = re.sub(r"\s+", " ", posts[c].get("caption") or "")[:260]; cur += f"\n# {c}\n시트 {len(s)}장: zones/{RZ}/media/{c}/ {', '.join(s)}\n캡션 앞부분: {cap}\n"; size += len(s)
flush(); print("글", len(S), "시트", sum(len(s) for _, s in S), "묶음", made, "/ 아직 안 넣은 글", len([c for c in A if c not in used]) - len(S))
