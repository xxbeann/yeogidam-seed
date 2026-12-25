"""감사가 끝난 뒤 놓친 칸을 한 번 더 찾는다(2026-12-25). 후보만 뽑고 고르는 일은 사람이 하며, 고른 것은 data/final_overrides.json 에 적는다.
2차 시드에서 빈칸 531개 가운데 92개를 이 방법으로 채웠다. 이름이 조금 다르면(그로브 파스타바와 그로브, CASETiFY 와 케이스티파이) 이름 검색에 안 나오지만 주소로 찾으면 나온다.
- empty: 빈칸의 주소(글의 주소, 없으면 감사가 까닭에 적은 네이버 주소) 60m 안에서 이름이 겹치는 곳 → data/leftover_empty.json
- short: 주소 단서가 없는 빈칸을 「카페, 본점」 같은 말을 뗀 이름과 지역으로 다시 찾음 → data/leftover_short.json
- tenant: 백화점, 쇼핑몰, 공원 본체에 붙은 칸 가운데 그 안에 같은 이름의 매장이나 행사가 따로 등록된 곳 → data/leftover_tenant.json
- same: 이름과 주소가 같은데 번호가 다르거나, 같은 구 안에서 같은 이름이 갈리거나, 1차 감사와 다른 번호로 덮은 칸(통일하다 엉뚱한 칸까지 덮은 사고를 잡는다) → 화면 출력
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/reco_leftovers.py empty|short|tenant|same"""
from reco_env import KEYD, RR, RZ
import collections, concurrent.futures as cf, glob, json, pathlib, re, sys
import addrlib
from addrlib import LOT, STREET, addr_token, norm_addr
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; S = json.load(open(D.parent / "rounds" / RR / "seed_data.json")); pl = {p["kakao_place_id"]: p for p in S["places"]}
F = json.load(open(D / "final.json")); cell = {f"{c}:{r['order']}": r for c, v in json.load(open(D / "resolved.json")).items() for r in v}
load = lambda d: {f"{x['code']}:{x['order']}": x for f in glob.glob(str(D / d / "out_*.json")) for x in json.load(open(f))}; one, two = load("audit"), load("audit2")
norm = lambda s: re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower()); bg = lambda x: {x[i:i + 2] for i in range(len(x) - 1)} if len(x) > 1 else {x}; ov = lambda a, b: len(bg(a) & bg(b)) / max(1, min(len(bg(a)), len(bg(b))))
view = lambda d: (d["id"], d["place_name"], d["road_address_name"] or d["address_name"], d["category_name"].split(" > ")[-1])
why = lambda k: ((one.get(k) or {}).get("why") or "")
CITY = re.compile(r"(?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)[가-힣]*|[가-힣]{2,4}(?:시|군|구)(?![가-힣])")
DROP = re.compile(r"(카페|커피|베이커리|레스토랑|로스터스|로스터리|플래그십|스토어|팝업|스튜디오|식당|cafe|coffee|bakery|bar|&|본점|직영점)", re.I); VENUE = re.compile(r"백화점|쇼핑몰|아울렛|광장|공원|문화시설|전시관|시장|상가|여객터미널|호텔|콘도|테마파크")
def kw(q, **k): return addrlib._rest("search/keyword.json", query=q, size=15, **k) or []
def near(tok, y, x, m=60): return [p for q in [kw(tok, x=x, y=y, radius=150)] + [addrlib._rest("search/category.json", category_group_code=c, x=x, y=y, radius=m, size=15, sort="distance") or [] for c in ("FD6", "CE7", "CT1", "AT4", "AD5")] for p in q]
def empty(k):
    r = cell[k]; n = bg(norm(r["name_as_written"])) | bg(norm(r["search_name"])); own = addr_token(r.get("address_raw") or "")[1]; s = norm_addr(" ".join(((a.get(k) or {}).get("why") or "") for a in (one, two)))
    toks = [own] if own else list(dict.fromkeys(f"{m.group(1)} {m.group(2)}" for m in list(STREET.finditer(s)) + list(LOT.finditer(s))))[:3]; heads = list(dict.fromkeys(CITY.findall(" ".join([r.get("address_raw") or "", r.get("hint") or "", s]))))[:3] + [""]; out = {}
    for t in toks:
        d = next((d for h in heads if (d := addrlib._rest("search/address.json", query=f"{h} {t}".strip(), size=1))), None)
        if d: out.update({p["id"]: view(p) for p in near(t, d[0]["y"], d[0]["x"]) if n & bg(norm(p["place_name"]))})
    return k, list(out.values())
def short(k):
    r = cell[k]; h = [t for t in re.split(r"[\s,]+", r.get("hint") or r.get("address_raw") or "") if t]; nm = re.sub(r"\(.*?\)", "", r["name_as_written"]); t = nm.split(); s = DROP.sub(" ", nm).strip(); n = norm(s) or norm(nm); regs = [x for x in (re.sub(r"(역|동|시|군|구|읍|면|리)$", "", x) for x in h) if len(x) >= 2]
    if not h or not t: return k, []
    got = {d["id"]: d for q in dict.fromkeys([s, t[0], t[-1]]) if len(norm(q)) >= 2 for hh in dict.fromkeys([" ".join(h[-2:]), h[-1], h[0]]) for d in kw(f"{hh} {q}")}
    return k, [view(d) for d in got.values() if len(norm(DROP.sub(" ", d["place_name"]))) >= 2 and ov(n, norm(DROP.sub(" ", d["place_name"]))) >= 0.6 and any(x in d["address_name"] + d["road_address_name"] for x in regs)]
def tenant(k):
    p = pl[F[k]["id"]]; n = re.sub(r"\(.*?\)|팝업스토어|팝업|POP-?UP|STORE|#|스토어", "", cell[k]["name_as_written"], flags=re.I).strip()
    return k, [view(d) for d in kw(n, x=p["longitude"], y=p["latitude"], radius=400) if d["id"] != p["kakao_place_id"] and ov(norm(n), norm(d["place_name"])) >= 0.6] if n else []
mode = sys.argv[1]
if mode == "same":
    g = collections.defaultdict(lambda: collections.defaultdict(list)); h = collections.defaultdict(lambda: collections.defaultdict(list)); pid = lambda v: None if v in (None, "", "null") else str(v)
    for k, v in F.items():
        if k not in cell: continue
        t = addr_token(cell[k].get("address_raw") or "")[1]; nm = norm(cell[k]["name_as_written"])
        if t: g[(nm, t)][v["id"]].append(k)
        if v["id"] in pl: h[nm][v["id"]].append(k)
    for a, m in g.items():
        if len(m) > 1: print("같은 이름과 주소", a, {(pl.get(i) or {}).get("name"): ks for i, ks in m.items()})
    for nm, m in h.items():
        gu = collections.defaultdict(set); [gu[" ".join((pl[i].get("road_address") or pl[i].get("address") or "").split()[:2])].add(i) for i in m]
        for a, s in gu.items():
            if len(s) > 1: print("같은 구에서 갈림", nm, a, {(i, pl[i]["name"]): m[i][:3] for i in s})
    for k, x in one.items():
        a = {"ok": pid(((cell.get(k) or {}).get("picked") or {}).get("kakao_place_id")), "replace": pid(x.get("id")), "none": None}[x["v"]]; b = pid(two[k]["id"]) if k in two else None
        if a and x["sure"] == "high" and k in F and F[k]["id"] not in (a, b): print("1차 high 를 덮음", k, cell[k]["name_as_written"], a, "=>", F[k]["id"], (pl.get(F[k]["id"]) or {}).get("name"), F[k]["why"])
    sys.exit()
if mode == "tenant": todo = [k for k, v in F.items() if k in cell and v["id"] in pl and VENUE.search(pl[v["id"]]["category"] or "") and ov(norm(re.sub(r"팝업|스토어|매장", "", cell[k]["name_as_written"])), norm(pl[v["id"]]["name"])) < 0.6]
else: todo = [k for k, v in F.items() if not v["id"] and k in cell]
with cf.ThreadPoolExecutor(8) as ex: R = [x for x in ex.map({"empty": empty, "short": short, "tenant": tenant}[mode], todo) if x[1]]
json.dump([{"k": k, "name": cell[k]["name_as_written"], "addr": cell[k].get("address_raw") or cell[k].get("hint"), "now": (pl.get(F[k]["id"]) or {}).get("name"), "why": why(k), "found": f} for k, f in R], open(D / f"leftover_{mode}.json", "w"), ensure_ascii=False, indent=1); print(mode, "본 칸", len(todo), "/ 후보가 나온 칸", len(R))
