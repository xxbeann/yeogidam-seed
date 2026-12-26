"""회차마다 쌓이는 판정 파일(data/review_decisions_*.json, google_decisions_*.json, place_info_*.json)과 파싱 묶음을 회차 순서로 읽는다. usershare_build.py, usershare_resolve.py, failed_posts.py 가 함께 쓴다.
이름 순서로 읽으면 다시 공유된 게시물에서 지난 회차 판정이 새 판정을 이겼다(2026-12-26 에 고침). 지금은 날짜와 같은 날 차수(-2, -3)로 줄을 세우고, 뒤 회차가 이긴다.
- 새 파일 이름에는 해를 넣는다: review_decisions_20270103.json, 바로 확정한 칸은 review_decisions_auto_20270103.json, 같은 날 두 번째 회차는 review_decisions_20270103-2.json.
- 2026-12-26 까지의 파일은 월일만 있어(review_decisions_1226.json) 2026년으로 읽고, 이름은 바꾸지 않는다. zone 의 첫 회차가 2026년 10월이라 1~9월로 읽히는 이름은 해를 빠뜨린 것으로 보고 멈춘다.
- 같은 회차에서는 손 판정이 바로 확정한 칸(auto)의 판정을 이긴다(회차 폴더의 rdsfailed/place_info.py 와 같다).
- 날짜가 없는 이름(00, auto, zz_nonfood)은 zone 의 첫 회차 것으로 보고 이름 순서로 읽는다.
게시물을 다시 읽은 회차보다 앞선 판정은 쓰지 않는다. 다시 읽으면 칸 번호가 달라져서 앞 회차 판정이 다른 칸에 붙을 수 있다.
"""
import glob, json, pathlib, re

DATED = re.compile(r"(?:^|_)(20\d\d)?(0[1-9]|1[0-2])([0-2]\d|3[01])(?:-(\d+))?(?=_|$)")

def round_rank(name):   # 회차 이름 2026-12-26-2 → (20261226, 2). 날짜 꼴이 아니면 None
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)(?:-(\d+))?", name or "")
    return (int(m[1] + m[2] + m[3]), int(m[4] or 1)) if m else None

def file_rank(path):   # 판정 파일 이름 → (날짜, 차수). 날짜가 없으면 None
    m = DATED.search(pathlib.Path(path).stem)
    if not m: return None
    if not m[1] and int(m[2]) < 10: raise SystemExit(f"{pathlib.Path(path).name}: 이름에 해가 없어 2026년 {int(m[2])}월로 읽혀 지난 회차에 진다. 해를 넣은 이름(예: 20270103)으로 바꾼다.")
    return int((m[1] or "2026") + m[2] + m[3]), int(m[4] or 1)

def ordered(data, kind, first):   # [(차례, 경로)], 뒤에 있는 파일이 이긴다. first 는 zone 의 첫 회차 이름
    base = round_rank(first) or (0, 1)
    rows = [(file_rank(f), pathlib.Path(f)) for f in glob.glob(str(pathlib.Path(data) / f"{kind}_*.json"))]
    return [(r or base, f) for r, f in sorted(rows, key=lambda x: (x[0] or base, bool(x[0]) and "_auto" not in x[1].stem, x[1].name))]

def read(data, kind, key, first, latest=None):   # 판정마다 {key(판정): 판정}. latest 는 {shortcode: 마지막으로 다시 읽은 회차의 차례}
    out = {}
    for rank, f in ordered(data, kind, first):
        for d in json.load(open(f)):
            if rank >= (latest or {}).get(d["code"], (0, 0)): out[key(d)] = d
    return out

def load_parsed(data):   # 묶음 번호 순서(chunk_99 다음이 chunk_100)로 읽고 사진 판독을 덮는다. 두 묶음에 든 글은 다시 공유되어 새로 읽은 것이라, 앞 회차의 사진 판독을 쓰지 않는다
    out, times = {}, {}
    for f in sorted(glob.glob(str(pathlib.Path(data) / "parsed" / "chunk_*.json")), key=lambda f: (int(m[1]) if (m := re.search(r"(\d+)\.json$", f)) else -1, f)):
        for e in json.load(open(f)): out[e["code"]] = e; times[e["code"]] = times.get(e["code"], 0) + 1
    for f in sorted(glob.glob(str(pathlib.Path(data) / "parsed_media" / "*.json"))):
        e = json.load(open(f)); code = e.get("code") or e.get("shortcode") or pathlib.Path(f).stem
        if times.get(code, 0) < 2: out[code] = {**out.get(code, {}), **e, "code": code, "media_read_done": True}
    return out
