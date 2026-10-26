"""실사용자 공유가 실패한 게시물(zones/_usershare)의 장소 후보를 카카오로 확정한다. 시드의 kakao_resolve.py 규칙을 전국용으로 옮겼다.
게시물이 전국에 흩어져 있어 zone 의 중심 좌표와 권역 대신, 게시물마다 캡션 주소, 위치 태그 좌표, 캡션의 지역 낱말을 쓴다.
게시물마다 따로 정하고 게시물끼리 확정 결과를 나눠 쓰지 않는다(시드의 by_address 와 같은 뜻).
바로 확정(auto)하는 것: 캡션 도로명과 번지(또는 동과 지번)가 같고 이름이 겹치는 음식점(address_exact, 주소만 같고 이름이 다르면
  address_exact_other_name 으로 감사), 캡션 전화번호가 같은 음식점(phone),
  캡션 주소에서 300m, 500m 안이거나 가게 이름이 겹치는 위치 태그에서 300m 안의 이름이 겹치는 음식점(caption_address_N, location_tag_300),
  카카오맵 웹에서 같은 조건을 만족하는 음식점(web:address, web:near).
감사(Opus)로 넘기는 것: 지역 낱말 안에 이름이 겹치는 음식점이 하나뿐(region_unique, web:region_unique), 지역 단서 없이 전국에 하나뿐(national_unique),
  같은 이름 후보가 여럿(multi), 캡션 주소에서 먼 후보만 있음(far), 후보 없음(none). 가장 가까운 곳을 고르지 않는다.
입력: data/parsed/chunk_*.json(캡션 파싱), data/parsed_media/<code>.json(이미지 판독, 있으면 그 게시물은 이것을 쓴다), data/posts/usershare.json(위치 태그)
쓰는 것: data/resolved.json, data/review_batch_NN.json(감사 대상), data/audit_auto.json(바로 확정한 것, 감사가 전수로 다시 본다)
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/usershare_resolve.py [--batch 25]
"""
import argparse, glob, json, os, pathlib, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import addrlib
from kakaomap_web import search as web_search, detail as web_detail

ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / os.environ.get("USERSHARE_ZONE", "_usershare")   # 다른 목록은 USERSHARE_ZONE=_userpartial 처럼 zone 을 바꿔 돌린다
DATA = ROOT / "data"
KEY = os.environ.get("KAKAO_REST_API_KEY"); assert KEY, "KAKAO_REST_API_KEY 필요"
GUARD_M = 500
CACHE_F = DATA / "kakao_api_cache.json"
_cache = json.load(open(CACHE_F)) if CACHE_F.exists() else {}

def api(path, **params):   # 실패하면 세 번까지 다시 묻는다. 결과는 파일 캐시에 남긴다
    q = urllib.parse.urlencode(params); k = f"{path}?{q}"
    if k in _cache: return _cache[k]
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?{q}", headers={"Authorization": f"KakaoAK {KEY}"})
    for i in range(3):
        try:
            docs = json.load(urllib.request.urlopen(req, timeout=15)).get("documents", []); time.sleep(0.2); _cache[k] = docs; return docs
        except Exception: time.sleep(1.5 * (i + 1))
    return []

# 이름 비교는 kakao_resolve.py 와 같다
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
def nnorm(s): return re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
def core_name(name):
    toks = (name or "").split()
    if len(toks) > 1 and BRANCH.search(toks[-1]): toks = toks[:-1]
    c = nnorm(" ".join(toks))
    return BRANCH.sub("", c) if len(toks) == 1 and len(BRANCH.sub("", c)) >= 2 else c
def name_match(query, cand_name):
    q, c = core_name(query), nnorm(cand_name)
    return len(q) >= 2 and (q in c or core_name(cand_name) in nnorm(query))
def name_variants(k):
    v = [k, re.sub(r"\s*(본점|직영점|\d?호점|[가-힣A-Za-z0-9]+점)$", "", k).strip(), k.replace(" ", "")]
    return [x for x in dict.fromkeys(v) if x]
FOOD_ONLY = os.environ.get("USERSHARE_ALL_TYPES") != "1"   # 1 이면 앱 2.0.0 처럼 장소 유형을 가리지 않고 찾는다(2026-10-26 _rdsfailed). appstd_resolve.py 는 import 뒤 False 로 바꾼다(2026-10-19)
def is_food(c): return not FOOD_ONLY or (c.get("category") or "").startswith("음식점")
SUB = re.compile(r"(주차장|화장실|정문|후문|입구(?!역)|출구|매표소|안내소|관리사무소|정류장|승강장|ATM|충전소|흡연|주차타워)")   # appstd_resolve.py 의 doubt 와 같은 막이
def inside_doubt(search_name, pk):   # 유형을 가리지 않으면 큰 장소 이름으로 그 안이나 옆의 가게가 잡히므로(롯데월드몰 → 버거집 롯데월드몰점) 바로 확정하지 않는다
    name, q = nnorm(pk["name"]), nnorm(core_name(search_name))
    if SUB.search(pk["name"]) and not SUB.search(search_name): return "sub_facility"
    if q and re.fullmatch(".+" + re.escape(q) + r"\d*호?점", name): return "store_inside"
    return None
def view(d):
    return {"kakao_place_id": str(d["id"]), "name": d["place_name"], "category": d.get("category_name"), "road_address": d.get("road_address_name") or None,
            "address": d.get("address_name") or None, "latitude": float(d["y"]), "longitude": float(d["x"]), "telephone": d.get("phone") or None, "via": "api"}
def web_view(pid):   # 카카오맵 웹 상세 → 검색 API 와 같은 꼴
    d = web_detail(pid)
    if not d or not d.get("lat"): return None
    return {"kakao_place_id": str(pid), "name": d["name"], "category": d.get("category"), "road_address": d.get("road_address"), "address": d.get("jibun"),
            "latitude": float(d["lat"]), "longitude": float(d["lon"]), "telephone": d.get("tel"), "status": d.get("status"), "via": "web"}
def digits(s): return re.sub(r"\D", "", s or "")
def addr_of(c): return f"{c.get('road_address') or ''} {c.get('address') or ''}"

SIDO = ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주")
NOT_REGION = re.compile(r"(입구|출구|역|거리|공원|해수욕장|시장|맛집|카페|근처|신도시|대학교|대학|본점|지점)$")
def region_words(*texts):   # 캡션 주소와 힌트의 지역 낱말: 시도와 시, 군, 구는 strong, 그 밖의 동네 낱말(동, 읍, 면, 리, 가, 접미사 없는 이름)은 soft
    strong, soft = [], []
    for t in texts:
        for w in re.split(r"[\s,()/·.\-~]+", t or ""):
            w = re.sub(r"(특별시|광역시|특별자치시|특별자치도)$", "", w)
            if not re.fullmatch(r"[가-힣0-9]{2,}", w) or NOT_REGION.search(w): continue   # 건대입구, 서울대입구역, 범계로데오거리는 지역 낱말이 아니다
            if w in SIDO or re.fullmatch(r"[가-힣]{1,4}(시|군|구)", w): strong.append(w)
            elif re.fullmatch(r"[가-힣]+", w): soft.append(w)
    return list(dict.fromkeys(strong)), list(dict.fromkeys(soft))
def in_region(c, strong, soft):
    full = addr_of(c); toks = [t for t in re.split(r"\s+", full) if t]
    def hit(w): return (w in full) if w in SIDO else any(t == w or t.startswith(w) for t in toks)
    if strong and not all(hit(w) for w in strong): return False
    return True if not soft else any(hit(w) for w in soft)

def anchors_for(p, post):
    out = []
    if p.get("address_raw"):
        c = addrlib.coords(p["address_raw"])
        if c: out.append(("caption_address", c[0], c[1]))
    loc = post.get("location") or {}
    if loc.get("lat") and loc.get("name") and (p.get("from") == "location_tag" or name_match(p["search_name"], loc["name"]) or name_match(loc["name"], p["search_name"])):
        out.append(("location_tag", float(loc["lat"]), float(loc["lng"])))
    return out
def dists(c, anchors): return {k: round(addrlib.dist_m(c["latitude"], c["longitude"], la, lo)) for k, la, lo in anchors}
def near_any(c, anchors, lim=GUARD_M): return not anchors or any(v <= lim for v in dists(c, anchors).values())

def resolve(p, post):
    name = p["search_name"]; addr = p.get("address_raw"); phone = digits(p.get("phone"))
    anchors = anchors_for(p, post); strong, soft = region_words(addr, p.get("hint"))
    cands = {}
    def add(docs):
        for d in docs:
            v = view(d)
            if is_food(v): cands.setdefault(v["kakao_place_id"], v)
    for q in name_variants(name): add(api("search/keyword.json", query=q, size=15, sort="accuracy"))
    if strong or soft: add(api("search/keyword.json", query=f"{name} {' '.join((strong + soft)[:2])}", size=15, sort="accuracy"))
    for _, la, lo in anchors:
        for r in (300, 500): add(api("search/keyword.json", query=name, x=lo, y=la, radius=r, size=15, sort="accuracy"))
    C = list(cands.values())
    for c in C: c["name_match"] = name_match(name, c["name"]); c["dist_m"] = dists(c, anchors)
    M = [c for c in C if c["name_match"]]
    res = {"anchors": [{"kind": k, "lat": la, "lng": lo} for k, la, lo in anchors], "region_strong": strong, "region_soft": soft}
    def done(c, how, auto): return {**res, "picked": c, "method": how, "auto": auto, "candidates": C}
    tok = addrlib.addr_token(addr)[1].replace(" ", "") if addr and addrlib.addr_token(addr)[1] else None
    if tok:   # kakao_resolve 의 address_exact 와 같다: 이름으로 찾은 음식점 가운데 캡션 주소가 같은 곳이 하나면 고르고, 여럿이면 이름이 겹치는 하나만
        at = [c for c in C if tok in addr_of(c).replace(" ", "")]
        if len(at) == 1: return done(at[0], "address_exact", True) if at[0]["name_match"] else done(at[0], "address_exact_other_name", False)   # 이름이 다르면(간판을 바꾼 가게일 수도, 같은 건물의 다른 가게일 수도 있다) 감사로
        atn = [c for c in at if c["name_match"]]
        if len(atn) == 1: return done(atn[0], "address_exact_name", True)
    if phone and len(phone) >= 9:
        ph = [c for c in M if digits(c.get("telephone")) == phone]
        if len(ph) == 1: return done(ph[0], "phone", True)
    for kind, _, _ in anchors:
        for r in ((300, 500) if kind == "caption_address" else (300,)):
            near = sorted([c for c in M if c["dist_m"][kind] <= r], key=lambda c: c["dist_m"][kind])
            if near: return done(near[0], f"{kind}_{r}", True)
    far = bool(anchors) and bool(M) and not any(near_any(c, anchors) for c in M)
    R = [c for c in M if in_region(c, strong, soft)] if (strong or soft) else []
    if len(R) == 1 and near_any(R[0], anchors): return done(R[0], "region_unique", False)
    if not (strong or soft) and not anchors and len(M) == 1: return done(M[0], "national_unique", False)
    # 검색 API 에 없는 가게: 카카오맵 웹 검색
    W = {}
    for q in [name] + ([f"{name} {(strong + soft)[0]}"] if strong or soft else []):
        for c in web_search(q):
            if is_food(c) and name_match(name, c["name"]) and c["kakao_place_id"] not in cands: W.setdefault(c["kakao_place_id"], c)
    if tok:
        wa = [k for k, c in W.items() if tok in addr_of(c).replace(" ", "")]
        if len(wa) == 1:
            v = web_view(wa[0])
            if v: v["name_match"] = True; v["dist_m"] = dists(v, anchors); C.append(v); return done(v, "web:address", True)
    wv = [v for v in (web_view(k) for k in list(W)[:6]) if v]
    for v in wv: v["name_match"] = True; v["dist_m"] = dists(v, anchors); C.append(v)
    for kind, _, _ in anchors:
        near = sorted([v for v in wv if v["dist_m"][kind] <= (500 if kind == "caption_address" else 300)], key=lambda v: v["dist_m"][kind])
        if near: return done(near[0], f"web:near_{kind}", True)
    wr = [v for v in wv if in_region(v, strong, soft)] if (strong or soft) else []
    if len(wr) == 1 and near_any(wr[0], anchors): return done(wr[0], "web:region_unique", False)
    how = "far" if far or (anchors and wv and not any(near_any(v, anchors) for v in wv)) else ("multi" if len(M) + len(wv) > 1 else ("one_outside_region" if M or wv else "none"))
    return {**res, "picked": None, "method": how, "auto": False, "candidates": C}

def load_parsed():
    out = {}
    for f in sorted(glob.glob(str(DATA / "parsed" / "chunk_*.json"))):
        for e in json.load(open(f)): out[e["code"]] = e
    for f in sorted(glob.glob(str(DATA / "parsed_media" / "*.json"))):
        e = json.load(open(f)); code = e.get("code") or e.get("shortcode") or pathlib.Path(f).stem
        out[code] = {**out.get(code, {}), **e, "code": code, "media_read_done": True}
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--batch", type=int, default=25); a = ap.parse_args()
    posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json"))}
    parsed = load_parsed()
    resolved, review, audit = {}, [], []
    for code, e in parsed.items():
        if not e.get("relevant") or not e.get("places"): continue
        rows = []
        for p in sorted(e["places"], key=lambda x: x.get("order", 0)):
            if not p.get("search_name"): continue
            try: r = resolve(p, posts.get(code, {}))
            except Exception as ex: r = {"picked": None, "method": f"error:{ex}", "auto": False, "candidates": []}
            why = inside_doubt(p["search_name"], r["picked"]) if not FOOD_ONLY and r.get("auto") and r.get("picked") else None
            if why: r = {**r, "auto": False, "method": f"{r['method']}+{why}"}
            r["candidates"] = sorted(r["candidates"], key=lambda c: (not c.get("name_match"), min((c.get("dist_m") or {}).values() or [10**8])))[:8]
            row = {"order": p.get("order", 0), "name_as_written": p.get("name_as_written"), "search_name": p["search_name"], "address_raw": p.get("address_raw"),
                   "hint": p.get("hint"), "phone": p.get("phone"), "from": p.get("from"), "confidence": p.get("confidence"), **r}
            rows.append(row)
            pk = row["picked"]
            print(("OK  " if row["auto"] else "REV ") + f"{code} {p['search_name']} -> " + (f"{pk['name']} [{row['method']}] {pk.get('road_address') or pk.get('address')}" if pk else f"[{row['method']}] 후보 {len(row['candidates'])}"), flush=True)
            item = {"code": code, "order": row["order"], "url": f"https://www.instagram.com/p/{code}/", "caption": (posts.get(code, {}).get("caption") or "")[:1500],
                    "location_tag": posts.get(code, {}).get("location"), "place": {k: row[k] for k in ("name_as_written", "search_name", "address_raw", "hint", "phone", "from", "confidence")},
                    "proposed": row["picked"], "method": row["method"], "candidates": row["candidates"], "anchors": row.get("anchors")}
            (audit if row["auto"] else review).append(item)
        resolved[code] = rows
    json.dump(_cache, open(CACHE_F, "w"), ensure_ascii=False); addrlib.save_cache()
    json.dump(resolved, open(DATA / "resolved.json", "w"), ensure_ascii=False, indent=1)
    for f in glob.glob(str(DATA / "review_batch_*.json")): os.remove(f)
    for i in range(0, len(review), a.batch):
        json.dump(review[i:i + a.batch], open(DATA / f"review_batch_{i // a.batch:02d}.json", "w"), ensure_ascii=False, indent=1)
    json.dump(audit, open(DATA / "audit_auto.json", "w"), ensure_ascii=False, indent=1)   # 바로 확정한 것도 감사가 모두 다시 본다(대상이 적어 표본 대신 전수)
    n = sum(len(v) for v in resolved.values()); auto = sum(1 for v in resolved.values() for r in v if r["auto"])
    print(f"게시물 {len(resolved)} / 장소 {n} / 바로 확정 {auto} / 감사 {len(review)} → review_batch {(len(review) + a.batch - 1) // a.batch}개")
