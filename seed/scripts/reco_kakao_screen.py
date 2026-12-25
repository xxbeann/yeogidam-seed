"""카카오 API 로 못 찾은 장소를 카카오맵 화면에서 찾기 위한 목록을 만들고, 화면에서 읽은 결과를 모은다(2026-12-25 사용자 결정: 카카오 API, 카카오맵 화면, 네이버 순서).
  python3 scripts/reco_kakao_screen.py list [--size 120]   → data/screen/todo_NN.tsv(번호, 검색어, 이름, 주소나 지역). 같은 검색어는 한 번만 넣고 이미 읽은 것은 뺀다
  python3 scripts/reco_kakao_screen.py check NN             → data/screen/found_NN.jsonl 이 목록과 맞는지 검사한다
결과 한 줄: {"id": 번호, "q": 검색어, "rows": [[이름, 주소, 카카오 장소 번호], ...]}  결과가 없으면 rows 는 [] 이다.
"""
from reco_env import KEYD, RR, RZ
import argparse, glob, json, os, pathlib, re, sys
os.environ["USERSHARE_ZONE"] = RZ; os.environ["USERSHARE_ALL_TYPES"] = "1"; os.environ.setdefault("KAKAO_REST_API_KEY", "x")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import addrlib, usershare_resolve as U
ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("n", nargs="?"); ap.add_argument("--size", type=int, default=120); a = ap.parse_args()
S = U.DATA / "screen"; S.mkdir(exist_ok=True)
def query(p):   # 이름 + 도로명(번지 뺌), 주소가 없으면 이름 + 동이나 구, 역
    name = p["search_name"]; m, tok = addrlib.addr_token(p["address_raw"]) if p.get("address_raw") else (None, None)
    if tok: return f"{name} {tok.split()[0]}"
    st = re.findall(r"[가-힣0-9]{2,}역(?![가-힣])", p.get("hint") or ""); strong, soft = U.region_words(p.get("address_raw"), p.get("hint"))
    r = (soft or st or [w for w in strong if w not in U.SIDO] or strong or [""])[-1 if not soft else 0]
    return f"{name} {r}".strip()
EVENT = re.compile(r"팝업|축제|페스티벌|페스타|마켓|전시|展|행사|콘서트|불꽃|카운트다운|미디어|빌리지 |점등|트리")
BADW = re.compile(r"^(남부|북부|서부|동부|중부|인근|근처|중심|일대|주변|공영|시내|전국)$")
def query2(p):   # 첫 검색이 비었을 때: 지점명을 뗀 이름 + 시, 군, 구(없으면 역이나 동). 지역이 아닌 낱말은 쓰지 않는다
    name = p["search_name"]; core = U.BRANCH.sub("", name).strip() if len(name.split()) > 1 else name; core = core or name
    strong, soft = U.region_words(p.get("address_raw"), p.get("hint")); st = re.findall(r"[가-힣0-9]{2,}역(?![가-힣])", p.get("hint") or "")
    r = [w for w in strong if w not in U.SIDO][-1:] or [w for w in soft if not BADW.match(w)][:1] or st[:1] or strong[:1]
    return " ".join([core] + r)
if a.cmd == "list":
    last = {}
    for l in open(U.DATA / "resolve_cache.jsonl"):
        k, s, r = json.loads(l); last[k] = r
    known = set()   # 같은 검색어는 다시 찾지 않는다
    for f in glob.glob(str(S / "found_*.jsonl")): known |= {json.loads(l)["q"] for l in open(f) if l.strip()}
    P = U.load_parsed(); Q = {}
    for k, r in last.items():
        code, o, _ = k.split(":"); e = P.get(code) or {}
        if r.get("picked") or r["method"].split("+")[0].replace("naver:", "") not in ("none", "far", "one_outside_region") or not e.get("relevant") or e.get("overseas"): continue
        p = next((x for x in e["places"] if x.get("order", 0) == int(o)), None)
        if p and p.get("search_name") and not p.get("overseas"): q = query(p); Q.setdefault(q, p)
    L = [(q, p) for q, p in Q.items() if q not in known]
    for f in glob.glob(str(S / "todo_[0-8]*.tsv")): os.remove(f)   # 90번대는 감사 뒤 손으로 만든 목록
    n0 = max([int(pathlib.Path(f).stem[6:]) for f in glob.glob(str(S / "found_[0-8]*.jsonl"))] or [-1]) + 1   # 번호는 읽은 묶음 다음부터
    for i in range(0, len(L), a.size):
        with open(S / f"todo_{n0 + i // a.size:02d}.tsv", "w") as f:
            f.write("id\tquery\tname\taddress_or_region\n")
            for j, (q, p) in enumerate(L[i:i + a.size], i): f.write(f"{j}\t{q}\t{p['search_name']}\t{p.get('address_raw') or p.get('hint') or ''}\n".replace("\n", " ").rstrip() + "\n")
    print(f"화면에서 찾을 검색어 {len(L)}(이미 읽음 {len(known)}) / 묶음 {n0}~{n0 + (len(L) - 1) // a.size}")
elif a.cmd == "retry":   # 비었던 검색어를 다른 꼴로 한 번 더
    F = {}
    for f in glob.glob(str(S / "found_*.jsonl")):
        for l in open(f):
            if l.strip(): x = json.loads(l); F[x["q"]] = x["rows"]
    R = json.load(open(U.DATA / "resolved.json")); Q = {}
    for code, rows in R.items():
        for p in rows:
            if p.get("picked") or p["method"].split("+")[0].replace("naver:", "") not in ("none", "far", "one_outside_region"): continue
            q, q2 = query(p), query2(p)
            if F.get(q) or EVENT.search(p["search_name"]) or q2 in F or q2 == q: continue
            Q.setdefault(q2, p)
    n = 60; L = list(Q.items())
    for i in range(0, len(L), a.size):
        with open(S / f"todo_{n + i // a.size:02d}.tsv", "w") as f:
            f.write("id\tquery\tname\taddress_or_region\n"); [f.write(f"{6000 + j}\t{q}\t{p['search_name']}\t{p.get('address_raw') or p.get('hint') or ''}".replace("\n", " ") + "\n") for j, (q, p) in enumerate(L[i:i + a.size], i)]
    print(f"다시 찾을 검색어 {len(L)} / 묶음 {n}~{n + (len(L) - 1) // a.size}")
else:
    todo = [l.split("\t") for l in open(S / f"todo_{a.n}.tsv").read().splitlines()[1:]]; got = {}
    for l in open(S / f"found_{a.n}.jsonl"):
        if l.strip(): x = json.loads(l); got[str(x["id"])] = x
    bad = [t[0] for t in todo if t[0] not in got or got[t[0]]["q"] != t[1]]; odd = [i for i, x in got.items() for r in x["rows"] if len(r) != 3 or not re.fullmatch(r"\d{5,}", str(r[2]))]
    print(f"목록 {len(todo)} / 읽음 {len(got)} / 빠지거나 검색어가 다름 {len(bad)} {bad[:8]} / 장소 번호 이상 {odd[:5]} / 결과 있음 {sum(bool(x['rows']) for x in got.values())}")
