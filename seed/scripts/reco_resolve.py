"""zones/_reco 의 장소 후보를 카카오로 확정한다. 확정 규칙은 usershare_resolve.py 의 resolve() 를 그대로 쓰고, 양이 많아(장소 수천 곳) 두 번에 나눠 돌린다.
1차: 검색 API 만으로 여러 갈래로 나눠 돌린다. 2차: 바로 확정하지 못한 장소를 네이버 지역 검색(공식 API)과 맞춰 본다. 카카오 후보와 네이버 결과가 이름과 주소(도로명과 번지, 또는 60m 안)가 같으면 확정하고(naver: 로 시작하는 method), 아니면 감사로 넘긴다.
역 이름만 있는 장소는 역 좌표에서 1.2km 안의 후보만 본다. 카카오맵 웹 검색은 2026-12-25 부터 막혀 쓰지 않는다(kakaomap_web.py).
해외 게시물(parsed 의 overseas)은 카카오에 없으므로 묻지 않고 data/overseas.json 에 적는다. 끝난 장소는 data/resolve_cache.jsonl 에 줄마다 남겨 멈췄다가 이어서 돌린다.
쓰는 것: data/resolved.json, data/review_batch_NN.json(감사 대상), data/audit_auto.json(바로 확정한 것)
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/reco_resolve.py [--batch 40] [--workers 6] [--stage1]
"""
from reco_env import KEYD, RR, RZ
import argparse, concurrent.futures as cf, glob, hashlib, json, os, sys, threading, time
os.environ["USERSHARE_ZONE"] = RZ; os.environ["USERSHARE_ALL_TYPES"] = "1"
import re
import naver_search as N
import usershare_resolve as U
import addrlib
ap = argparse.ArgumentParser(); ap.add_argument("--batch", type=int, default=40); ap.add_argument("--workers", type=int, default=6); ap.add_argument("--stage1", action="store_true"); a = ap.parse_args()
DATA = U.DATA; LOG = DATA / "resolve_cache.jsonl"
posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json"))}
parsed = U.load_parsed()
done = {}
if LOG.exists():
    for l in open(LOG):
        k, stage, r = json.loads(l)
        if k not in done or stage >= done[k][0]: done[k] = (stage, r)
jobs, overseas = [], []
for code, e in parsed.items():
    if not e.get("relevant") or not e.get("places"): continue
    if e.get("overseas"): overseas.append({"code": code, "places": e["places"]}); continue
    ab = [p for p in e["places"] if p.get("overseas")]   # 국내와 해외가 섞인 글은 해외 장소만 떼어 구글에서 찾는다
    if ab: overseas.append({"code": code, "places": ab, "mixed": True})
    for p in e["places"]:
        if p.get("overseas"): continue
        k = f"{code}:{p.get('order', 0)}:" + hashlib.md5(json.dumps([p.get(x) for x in ("search_name", "address_raw", "hint", "phone", "from")], ensure_ascii=False).encode()).hexdigest()[:8]
        jobs.append((k, code, p))
lock = threading.Lock(); log = open(LOG, "a")
def run(j, stage):
    k, code, p = j
    try: r = U.resolve(p, posts.get(code, {}))
    except Exception as ex: return k, {"picked": None, "method": f"error:{type(ex).__name__}:{ex}", "auto": False, "candidates": []}
    why = U.inside_doubt(p["search_name"], r["picked"]) if r.get("auto") and r.get("picked") else None
    if why: r = {**r, "auto": False, "method": f"{r['method']}+{why}"}
    r["candidates"] = sorted(r["candidates"], key=lambda c: (not c.get("name_match"), min((c.get("dist_m") or {}).values() or [10**8])))[:6]
    with lock: done[k] = (stage, r); log.write(json.dumps([k, stage, r], ensure_ascii=False) + "\n"); log.flush()
    return k, r
todo = [j for j in jobs if j[0] not in done]; print(f"장소 {len(jobs)} / 1차 할 것 {len(todo)} / 해외 게시물 {len(overseas)}", flush=True)
U.web_search = lambda q: []
with cf.ThreadPoolExecutor(a.workers) as ex:
    for i, _ in enumerate(ex.map(lambda j: run(j, 1), todo), 1):
        if i % 300 == 0: print("1차", i, flush=True)
json.dump(U._cache, open(U.CACHE_F, "w"), ensure_ascii=False); addrlib.save_cache()
def stations(text):   # 힌트의 역 이름 → 좌표
    out = []
    for w in re.findall(r"[가-힣0-9]{2,}역(?![가-힣])", text or ""):
        d = [x for x in U.api("search/keyword.json", query=w, category_group_code="SW8", size=5) if x["place_name"].startswith(w)]
        if d: out.append((float(d[0]["y"]), float(d[0]["x"])))
    return out
def confirm(j):   # 네이버와 맞춰 본 결과(1차 결과를 고쳐 돌려준다)
    k, code, p = j; r = dict(done[k][1]); name = p["search_name"]; addr = p.get("address_raw"); C = list(r.get("candidates") or [])
    strong, soft = U.region_words(addr, p.get("hint")); st = stations(f"{p.get('hint') or ''} {addr or ''}")
    tok = addrlib.addr_token(addr)[1].replace(" ", "") if addr and addrlib.addr_token(addr)[1] else None
    narrow = bool(tok or soft or st or any(w not in U.SIDO for w in strong))
    q = " ".join([name] + (strong + soft)[:3] + (re.findall(r"[가-힣0-9]{2,}역(?![가-힣])", p.get("hint") or "")[:1] if not soft else []))
    def nv(x):   # 응답을 받지 못한 것(None)을 결과 없음으로 넘기지 않는다
        v = N.local(x)
        if v is None: raise RuntimeError("네이버 응답 없음")
        return v
    rows = nv(q)
    if not rows and strong + soft: rows = nv(f"{name} {(strong + soft)[-1]}")
    near_st = lambda la, lo: not st or any(addrlib.dist_m(la, lo, a_, b_) <= 1200 for a_, b_ in st)
    R = [x for x in rows if x["lat"] and U.name_match(name, x["name"]) and (tok in U.addr_of(x).replace(" ", "") if tok else U.in_region(x, strong, soft) and near_st(x["lat"], x["lng"]))]
    uniq = {(addrlib.addr_token(x["road_address"] or x["address"])[1] or x["address"]): x for x in R}
    r["naver"] = [{y: x[y] for y in ("name", "category", "road_address", "address", "telephone")} for x in (list(uniq.values()) or rows)[:3]]
    if len(uniq) != 1: return r
    x = next(iter(uniq.values())); nt = (addrlib.addr_token(x["road_address"])[1] or "").replace(" ", "")
    same = lambda c: (nt and nt in U.addr_of(c).replace(" ", "")) or addrlib.dist_m(c["latitude"], c["longitude"], x["lat"], x["lng"]) <= 60
    hit = [c for c in C if c.get("name_match") and same(c)]
    if not hit:
        for d in U.api("search/keyword.json", query=x["name"], x=x["lng"], y=x["lat"], radius=150, size=15, sort="accuracy"):
            c = U.view(d); c["name_match"] = U.name_match(name, c["name"])
            if same(c) and (c["name_match"] or U.name_match(x["name"], c["name"])): hit.append(c)
        C += [c for c in hit if c["kakao_place_id"] not in {y["kakao_place_id"] for y in C}]
    ids = {c["kakao_place_id"]: c for c in hit}
    if len(ids) > 1: e = {i: c for i, c in ids.items() if U.nnorm(c["name"]) in (U.nnorm(name), U.nnorm(x["name"]))}; ids = e if len(e) == 1 else ids
    r["candidates"] = C[:8]
    if len(ids) != 1: return r
    c = next(iter(ids.values())); why = U.inside_doubt(name, c)
    return {**r, "picked": c, "method": f"naver:{r['method']}" + (f"+{why}" if why else ""), "auto": bool(narrow and c.get("name_match") and not why)}
fails = []
def run2(j):
    try: r = confirm(j)
    except SystemExit: raise
    except Exception as ex: fails.append((j[0], f"{type(ex).__name__}: {ex}")); return   # 저장하지 않아 다음 실행에서 다시 묻는다
    with lock: done[j[0]] = (2, r); log.write(json.dumps([j[0], 2, r], ensure_ascii=False) + "\n"); log.flush()
if not a.stage1:
    todo = [j for j in jobs if j[0] in done and done[j[0]][0] == 1 and not done[j[0]][1].get("auto")]; print("2차 할 것", len(todo), flush=True)
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for i, _ in enumerate(ex.map(run2, todo), 1):
            if i % 500 == 0: print("2차", i, "실패", len(fails), flush=True)
    print("2차 실패", len(fails), fails[:5], flush=True)
    json.dump(U._cache, open(U.CACHE_F, "w"), ensure_ascii=False); addrlib.save_cache()
resolved, review, audit, meth = {}, [], [], {}
for k, code, p in jobs:
    r = done.get(k, (0, {"picked": None, "method": "error", "auto": False, "candidates": []}))[1]
    row = {"order": p.get("order", 0), **{x: p.get(x) for x in ("name_as_written", "search_name", "address_raw", "hint", "phone", "from", "confidence")}, **r}
    resolved.setdefault(code, []).append(row); meth[r["method"]] = meth.get(r["method"], 0) + 1
    slim = lambda c: c and {x: c.get(x) for x in ("kakao_place_id", "name", "category", "road_address", "address", "telephone", "dist_m", "status") if c.get(x)}
    cap = posts.get(code, {}).get("caption") or ""; at = cap.find(p.get("name_as_written") or "\0"); s = max(0, at - 250) if at >= 0 else 0
    item = {"code": code, "order": row["order"], "caption_near": cap[s:s + 700], "location_tag": (posts.get(code, {}).get("location") or {}).get("name"), "place": {x: row[x] for x in ("name_as_written", "search_name", "address_raw", "hint", "phone", "from", "confidence")},
            "proposed": slim(row["picked"]), "method": row["method"], "candidates": [slim(c) for c in row["candidates"]], "naver": row.get("naver")}
    (audit if row["auto"] else review).append(item)
json.dump(resolved, open(DATA / "resolved.json", "w"), ensure_ascii=False); json.dump(overseas, open(DATA / "overseas.json", "w"), ensure_ascii=False, indent=1)
for f in glob.glob(str(DATA / "review_batch_*.json")): os.remove(f)
for i in range(0, len(review), a.batch): json.dump(review[i:i + a.batch], open(DATA / f"review_batch_{i // a.batch:02d}.json", "w"), ensure_ascii=False, indent=0)
json.dump(audit, open(DATA / "audit_auto.json", "w"), ensure_ascii=False, indent=0)
print(f"게시물 {len(resolved)} / 장소 {len(jobs)} / 바로 확정 {len(audit)} / 감사 {len(review)}"); print(sorted(meth.items(), key=lambda x: -x[1]))
