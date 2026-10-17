"""zones/_userpartial(운영 Supabase 가 장소를 일부만 찾은 실사용자 게시물)의 결과를 시드 파일과 같은 꼴로 묶는다.
게시물마다 kakao_place_ids 에 Supabase 가 찾은 장소와 시드 규칙으로 새로 찾은 장소를 게시물 순서대로 모두 넣는다.
Supabase 가 찾은 장소는 감사가 틀렸다고 봐도 바꾸지 않고 disputed 에 감사가 고른 장소와 이유를 적는다(사용자가 숫자를 보고 정한다).
새로 찾은 장소는 new_place_ids, 끝내 못 찾은 가게는 unresolved_places 에 이유(reason_code, reason)와 함께 적는다.
인스타에서 열리지 않은 게시물은 다시 분석하지 못해 Supabase 장소만 두고 reanalyzed: false 로 적는다.
입력: supabase_found.tsv, data/compare.json(userpartial_compare.py), data/check_decisions_*.json(감사), data/supabase_places.json, data/resolved.json, data/posts/usershare.json
쓰는 것: zones/_userpartial/seed_data.json (시드 회차가 아니어서 시드 집계와 Supabase 동기화 스크립트는 읽지 않는다. data-migration 이 따로 읽는다)
KAKAO_REST_API_KEY 가 있으면 카카오맵 웹에서 온 장소(지번에 시도가 없고 도로명에 층이 붙음)를 검색 API 꼴로 맞춘다(시드 파일과 같은 꼴).
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/userpartial_build.py
"""
import collections, glob, json, os, pathlib, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kakaomap_web import detail as web_detail

ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / "_userpartial"
DATA = ROOT / "data"
REASONS = {"not_on_kakao": "카카오맵에 없음", "closed": "폐업", "not_food": "카카오 분류가 음식점이 아님", "ambiguous_branch": "같은 이름 지점이 여럿인데 가를 단서가 없음",
           "unreadable": "게시물에서 상호를 확실히 읽을 수 없음", "not_a_store": "가게 이름이 아님", "not_in_post": "게시물에 없는 가게", "no_decision": "감사 판정 없음",
           "different_place": "감사가 다른 카카오 장소를 맞다고 봄", "overseas": "해외 게시물인데 국내의 같은 이름 가게가 붙음",
           "popup": "기간 한정 팝업이나 행사 게시물이라 시드 규칙에서 뺌"}
sb_rows = [l.split("\t") for l in (ROOT / "supabase_found.tsv").read_text().splitlines()[1:] if l.strip()]
SB = {r[0]: list(dict.fromkeys(x for x in r[1].split(",") if x)) for r in sb_rows}
ALSO_FAILED = {r[0] for r in sb_rows if len(r) > 2 and r[2].strip() == "Y"}
SBD = json.load(open(DATA / "supabase_places.json"))
compare = json.load(open(DATA / "compare.json"))
resolved = json.load(open(DATA / "resolved.json"))
posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json"))}
decisions = {}
for f in sorted(glob.glob(str(DATA / "check_decisions_*.json"))):
    for d in json.load(open(f)): decisions[d["key"]] = d

KEY = os.environ.get("KAKAO_REST_API_KEY")
CACHE_F = DATA / "kakao_api_cache.json"
_cache = json.load(open(CACHE_F)) if CACHE_F.exists() else {}
SIDO = ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주")
def api_doc(pid, name, lat, lon):   # 검색 API 에서 같은 장소 번호를 찾는다(usershare_resolve.py 와 같은 캐시 파일)
    if not KEY: return None
    k = "search/keyword.json?" + urllib.parse.urlencode({"query": name, "x": lon, "y": lat, "radius": 300, "size": 15, "sort": "accuracy"})
    if k not in _cache:
        try:
            req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{k}", headers={"Authorization": f"KakaoAK {KEY}"})
            _cache[k] = json.load(urllib.request.urlopen(req, timeout=15)).get("documents", []); time.sleep(0.2)
        except Exception: return None
    return next((d for d in _cache[k] if str(d["id"]) == pid), None)
def api_form(p):   # 카카오맵 웹에서 온 장소를 검색 API 꼴로 맞추고, API 에 없으면 지번 앞에 도로명의 시도와 시군구만 붙인다
    if not p.get("address") or p["address"].startswith(SIDO): return p
    d = api_doc(p["kakao_place_id"], p["name"], p["latitude"], p["longitude"])
    if d: return {**p, "name": d["place_name"], "category": d.get("category_name") or p.get("category"), "road_address": d.get("road_address_name") or None,
                  "address": d.get("address_name") or None, "latitude": float(d["y"]), "longitude": float(d["x"]), "telephone": d.get("phone") or p.get("telephone")}
    region = [t for t in (p.get("road_address") or "").split()[:3] if t in SIDO or re.search(r"(시|도|군|구)$", t)]
    return {**p, "address": " ".join(region + [p["address"]]) if region else p["address"]}
def media_file(code):
    d = ROOT / "media" / code
    for n in ("cover.jpg", "0.jpg", "slide_00.jpg"):
        if (d / n).exists(): return f"media/{code}/{n}"
    return None
def place_detail(code, pid, source_address):   # 시드 후보 → Supabase 장소 상세 → 카카오맵 웹 상세 순서로 찾는다
    for row in resolved.get(code, []):
        for c in [row.get("picked")] + (row.get("candidates") or []):
            if c and str(c["kakao_place_id"]) == pid:
                return api_form({"kakao_place_id": pid, "name": c["name"], "category": c.get("category"), "road_address": c.get("road_address"), "address": c.get("address"),
                                 "latitude": c["latitude"], "longitude": c["longitude"], "telephone": c.get("telephone"), "source_address": source_address, "thumbnail_file": media_file(code)})
    d = SBD.get(pid) or web_detail(pid)
    if not d or not d.get("lat"): raise SystemExit(f"카카오 장소 {pid} 를 찾지 못함({code})")
    return api_form({"kakao_place_id": pid, "name": d["name"], "category": d.get("category"), "road_address": d.get("road_address"), "address": d.get("jibun"),
                     "latitude": float(d["lat"]), "longitude": float(d["lon"]), "telephone": d.get("tel"), "source_address": source_address, "thumbnail_file": media_file(code)})
def sb_name(pid): return (SBD.get(pid) or {}).get("name")

reels, places, warn = [], {}, []
for code, sbids in SB.items():
    cmp = compare[code]; post = posts.get(code) or {}
    entries, unresolved, disputed = [], [], []   # entries: (게시물 순서, 카카오 장소 번호, 출처)
    src_addr = {}
    if cmp["reanalyzed"]:
        for r in cmp["rows"]:
            d = decisions.get(f"{code}#{r['order']}"); label = r.get("name_as_written") or r["search_name"]
            if r["supabase_pick"]:
                entries.append((r["order"], r["supabase_pick"], "supabase")); src_addr[r["supabase_pick"]] = r.get("address_raw")
                if r["kind"] == "same" and not (d and d.get("supabase_ok") is False): continue   # 같다고 본 것은 다시 보기(check_batch_same)에서 틀렸다고 할 때만 적는다
                if d is None: warn.append(f"{code}#{r['order']} 감사 판정 없음({r['kind']})"); continue
                if d.get("supabase_ok") is False:
                    disputed.append({"supabase_place_id": r["supabase_pick"], "supabase_name": sb_name(r["supabase_pick"]), "post_place": label,
                                     "suggested_kakao_place_id": str(d["kakao_place_id"]) if d.get("kakao_place_id") else None, "suggested_name": d.get("name"),
                                     "reason_code": "different_place" if d.get("kakao_place_id") else d.get("none_reason"), "reason": d.get("reason")})
                continue
            if d is None and r["kind"] == "new_auto": entries.append((r["order"], r["seed_pick"], "new")); src_addr[r["seed_pick"]] = r.get("address_raw"); warn.append(f"{code}#{r['order']} 감사 없이 바로 확정을 씀"); continue
            if d is None: unresolved.append({"name": label, "reason_code": "no_decision", "reason": REASONS["no_decision"]}); warn.append(f"{code}#{r['order']} 감사 판정 없음"); continue
            if d.get("kakao_place_id"): pid = str(d["kakao_place_id"]); entries.append((r["order"], pid, "new")); src_addr.setdefault(pid, r.get("address_raw"))
            else: unresolved.append({"name": label, "reason_code": d.get("none_reason") or "unknown", "reason": d.get("reason")})
        last = -1.0; order_of = {e[1]: e[0] for e in entries}
        for j, pid in enumerate(sbids):   # 짝지어지지 않은 Supabase 장소는 Supabase 순서에서 바로 앞 장소 뒤에 둔다
            if pid in order_of and pid not in cmp["supabase_unmatched"]: last = order_of[pid]; continue
            if pid not in cmp["supabase_unmatched"]: continue
            last += 0.01; entries.append((last, pid, "supabase"))
            d = decisions.get(f"{code}#sb{pid}")
            if d is None: warn.append(f"{code}#sb{pid} 감사 판정 없음")
            elif d.get("supabase_ok") is False:
                sid = str(d["kakao_place_id"]) if d.get("kakao_place_id") and str(d["kakao_place_id"]) != pid else None
                disputed.append({"supabase_place_id": pid, "supabase_name": sb_name(pid), "post_place": None, "suggested_kakao_place_id": sid, "suggested_name": d.get("name") if sid else None,
                                 "reason_code": "different_place" if sid else (d.get("none_reason") or "not_in_post"), "reason": d.get("reason")})
    else:
        entries = [(k, pid, "supabase") for k, pid in enumerate(sbids)]
    entries.sort(key=lambda e: e[0])
    ids = list(dict.fromkeys(e[1] for e in entries))
    new_ids = [pid for pid in dict.fromkeys(e[1] for e in entries if e[2] == "new") if pid not in sbids]
    for pid in ids:
        if pid not in places: places[pid] = place_detail(code, pid, src_addr.get(pid))
    for pid in new_ids:
        p = places[pid]
        if not (p.get("category") or "").startswith("음식점"): warn.append(f"{code} 새 장소 {pid} {p['name']} 분류 {p.get('category')}")
    mt = post.get("media_type")
    reels.append({"shortcode": code, "canonical_url": f"https://www.instagram.com/{'reel' if mt == 2 else 'p'}/{code}/", "author_username": post.get("handle"),
                  "description": post.get("caption"), "thumbnail_file": media_file(code), "kakao_place_ids": ids, "supabase_place_ids": sbids, "new_place_ids": new_ids,
                  "unresolved_places": unresolved, "disputed": disputed, "taken_at": post.get("taken_at"), "media_type": mt,
                  "reanalyzed": cmp["reanalyzed"], "also_failed_attempt": code in ALSO_FAILED})
out = {"seed_user_id": None, "zone": "_userpartial", "round": "2026-10-17",
       "note": "운영 Supabase 가 장소를 일부만 찾은 실사용자 게시물을 시드 규칙으로 다시 분석한 결과. kakao_place_ids 는 Supabase 가 찾은 장소와 새로 찾은 장소(new_place_ids)를 게시물 순서대로 모두 담는다. 시드 회차가 아니며 data-migration 이 따로 읽는다.",
       "places": list(places.values()), "reels": reels}
json.dump(out, open(ROOT / "seed_data.json", "w"), ensure_ascii=False, indent=1)
json.dump(_cache, open(CACHE_F, "w"), ensure_ascii=False)
for w in warn: print("주의", w)
n_new = sum(len(r["new_place_ids"]) for r in reels); n_un = collections.Counter(u["reason_code"] for r in reels for u in r["unresolved_places"])
print(f"게시물 {len(reels)}(다시 분석 {sum(r['reanalyzed'] for r in reels)}) / Supabase 장소 {sum(len(r['supabase_place_ids']) for r in reels)} / 새로 찾은 장소 {n_new}"
      f"(게시물 {sum(1 for r in reels if r['new_place_ids'])}개) / 못 찾은 가게 {sum(n_un.values())} {dict(n_un)} / Supabase 장소 이견 {sum(len(r['disputed']) for r in reels)}"
      f" / 모든 장소가 채워진 게시물 {sum(1 for r in reels if r['reanalyzed'] and not r['unresolved_places'])} / 장소 {len(places)}")
