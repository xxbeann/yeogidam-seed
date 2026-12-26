"""zones/_reco 의 최종 판정(data/final.json)으로 회차 폴더를 만든다: rounds/reco-1224/ 의 seed_data.json, reels.csv, places.csv, reel_places.csv(RUNBOOK 5).
build_seed.py 와 같은 꼴이고 다른 점은 셋이다. 장소 종류를 가리지 않고(사용자 결정), 장소에 카카오맵 상세에서 읽은 영업시간과 메뉴를 함께 적고(카카오맵에 없는 칸은 data/caption_info.json 의 캡션 값), 캡션 원문을 description 에 둔다(_rdsfailed, _expo 와 같다).
장소 값은 카카오 검색 API 후보를 쓰고, 화면이나 감사에서 온 곳은 kakao_form.py 로 검색 API 꼴에 맞춘다. 폐업 목록과 상세에서 없어진 곳, 표지가 없는 글, 장소가 없는 글은 뺀다.
data/drop_posts.json({"code": 까닭})의 글은 넣지 않는다. 적재일 전에 끝난 행사는 넣지 않는다: data/event_ends.json(글의 캡션에 적힌 끝나는 날)의 글과 data/event_periods.json(카카오 행사 기간, reco_event_periods.py)의 행사 장소.
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/reco_build.py [적재일 YYYY-MM-DD, 없으면 오늘]
"""
from reco_env import KEYD, RR, RZ
import collections, csv, datetime, glob, json, os, pathlib, re, sys
import kakao_form
assert os.environ.get("KAKAO_REST_API_KEY"), "KAKAO_REST_API_KEY 필요"
Z = pathlib.Path(__file__).resolve().parent.parent / "zones"; D = Z / RZ / "data"; M = Z / RZ / "media"; R = Z / RZ / "rounds" / RR; R.mkdir(parents=True, exist_ok=True)
META = json.load(open(Z / RZ / "round_meta.json")) if (Z / RZ / "round_meta.json").exists() else {}   # 회차마다 다른 설명
SIDO = re.compile(r"^(서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)")
F = json.load(open(D / "final.json")); Rz = json.load(open(D / "resolved.json")); posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}
drop = json.load(open(D / "drop_posts.json")) if (D / "drop_posts.json").exists() else {}
DAY = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat(); js = lambda n: json.load(open(D / n)) if (D / n).exists() else {}
drop = {**drop, **{c: f"행사가 {e} 에 끝남" for c, e in js("event_ends.json").items() if e < DAY}}; ended = {i for i, x in js("event_periods.json").items() if x["end"] < DAY and (x["category"][-1:] == ["이벤트"] or "이슈" in x["category"])}
cell = {(c, r["order"]): r for c, v in Rz.items() for r in v}; view = {}
for v in Rz.values():
    for r in v:
        for x in [r.get("picked")] + (r.get("candidates") or []):
            if x and (str(x["kakao_place_id"]) not in view or (view[str(x["kakao_place_id"])].get("via") != "api" and x.get("via") == "api")): view[str(x["kakao_place_id"])] = x
det = {}
for l in open(D / "details.jsonl"): x = json.loads(l); det[x["kakao_place_id"]] = x
closed = set()
for f in glob.glob(str(Z / "*" / "data" / "closed_place_ids.json")): c = json.load(open(f)); closed |= {str(x["kakao_place_id"] if isinstance(x, dict) else x) for x in (c if isinstance(c, list) else c.get("ids") or list(c))}
CI = json.load(open(D / "caption_info.json"))["places"] if (D / "caption_info.json").exists() else {}   # 카카오맵에 없는 영업시간과 메뉴를 캡션에서 읽은 값(2026-12-26 사용자 결정, reco_caption_info.py)
PF = {(x["kakao_place_id"], x["menu"], x["wrong"]): x["price"] for x in (json.load(open(D / "price_fixes.json"))["fixes"] if (D / "price_fixes.json").exists() else [])}   # 카카오맵에 잘못 적힌 메뉴 가격(2026-12-26 사용자 결정)
kakao_form.use_cache(D / "kakao_api_cache.json")
def place(i):
    d, v = det[i], view.get(i)
    if v and v.get("via") == "api" and SIDO.match(v.get("address") or ""): p = {k: v.get(k) for k in ("kakao_place_id", "name", "category", "road_address", "address", "latitude", "longitude", "telephone")}
    else:
        cat = " > ".join(dict.fromkeys((d.get("category") or [])[1:])) or None   # 상세의 category 는 [맨 끝 분류, 큰 분류, 중간, 작은] 순서다. 앱은 첫 낱말로 지도 아이콘을 정한다
        p = kakao_form.api_form({"kakao_place_id": i, "name": d["name"], "category": (v or {}).get("category") or cat, "road_address": (v or {}).get("road_address") or d.get("road"), "address": d.get("jibun"), "latitude": d["lat"], "longitude": d["lon"], "telephone": (v or {}).get("telephone")})
    p["kakao_place_id"] = i; p["name"] = p["name"].strip(); p["address"] = (p.get("address") or "").strip() or None
    return {**p, "latitude": float(p["latitude"]), "longitude": float(p["longitude"])}
GF = js("google_final.json"); AC = js("app_cells.json"); GC = {**{x["id"]: x for v in js("google_cache.json").values() for x in v}, **js("google_details.json")}   # 해외 칸, 카카오에 없는 국내 칸, 앱 기준으로 되살린 칸(번호 100 부터)
sys.path.insert(0, str(Z.parent.parent / "data-migration" / "batch")); sys.path.insert(0, str(Z.parent.parent / "data-migration")); from fetch_google_places import kakao_category
GN = js("google/names.json")   # 거리, 동네, 도시처럼 가게가 아닌 Google 장소의 한국어 이름(넣기 도구가 seed 의 name 을 그대로 쓴다, decisions.md 「해외 장소」)
def gplace(i, g, c):   # _rdsfailed 의 google_places 와 같은 꼴. 운영에 넣는 값은 data-migration 이 Places API 에서 다시 받는다
    x = GC[i]; nm = (x.get("displayName") or {}).get("text"); area = not {"establishment", "point_of_interest"} & set(x.get("types") or [])
    if area and i not in GN and not re.search(r"[가-힣]", nm or ""): raise SystemExit(f"한국어 이름을 google/names.json 에 적어야 하는 지역 장소 {c} {i} {nm}")
    return {"google_place_id": i, "name": GN[i] if area and i in GN else nm, "local_name": g.get("local") or (nm if area and i in GN and nm != GN[i] else None), "country_code": g.get("country"), "address": x.get("formattedAddress"), "latitude": x["location"]["latitude"], "longitude": x["location"]["longitude"], "category": kakao_category(x.get("primaryType"), x.get("types") or []), "existing_place_id": None, "address_place": False, "source": "Places API 텍스트 검색(2026-12-25), 두 번 감사", "note": g.get("missing"), "thumbnail_file": f"media/{c}/cover.jpg"}
by = collections.defaultdict(list)
for k, v in F.items(): c, o = k.rsplit(":", 1); by[c].append((int(o), {**v, "provider": "KAKAO"} if v["id"] or not (GF.get(k) or {}).get("id") else GF[k]))
for k, v in GF.items():
    c, o = k.split(":", 1); m = o.startswith("m:"); n = 90 if m else int(o)   # 감사가 찾은 빠진 해외 장소는 글의 칸 뒤
    if k not in F: by[c].append((n, {"provider": "GOOGLE", **v, "name": v.get("missing") or (AC.get(k) or {}).get("name") or v.get("name")}))
for k, v in js("app_extra.json").items(): c, o = k.rsplit(":", 1); by[c] = [x for x in by[c] if x[0] != int(o)] + [(int(o), v)]   # 카카오맵 웹에서 찾은 되살린 칸
BEFORE = {r["shortcode"] for r in json.load(open(R / "seed_data.json"))["reels"]} if (R / "seed_data.json").exists() else set()   # 이미 조립한 글은 표지 원본이 없어도 넣는다(운영에 넣은 회차의 사진 폴더는 2026-12-26 에 지웠다)
places, gplaces, reels, out = {}, {}, [], collections.Counter()
for c, p in posts.items():
    if c not in by: continue
    if c in drop: out["뺀 글"] += 1; continue
    ids, missed, order = [], [], []
    for o, v in sorted(by[c], key=lambda x: x[0]):
        i = v["id"]; r = cell.get((c, o)) or {}
        if i and v.get("provider") == "GOOGLE":
            if i not in GC: raise SystemExit(f"Google 후보에 없는 번호 {c}:{o} {i}")
            if f"GOOGLE:{i}" not in order: order.append(f"GOOGLE:{i}"); gplaces.setdefault(i, gplace(i, v, c))
            continue
        if i and i not in det: raise SystemExit(f"상세를 읽지 않은 장소 {c}:{o} {i}")
        if not i or i in closed or i in ended or not det[i]["found"]: missed.append(r.get("name_as_written") or v.get("name") or "?"); continue
        if i in ids: continue
        ids.append(i); order.append(f"KAKAO:{i}")
        if i not in places: places[i] = {**place(i), "source_address": r.get("address_raw"), "thumbnail_file": f"media/{c}/cover.jpg", **{k: det[i].get(k) or (CI.get(i) or {}).get(k) or None for k in ("opening_hours", "menus")}}
    if not order: out["장소 없음"] += 1; continue
    if not (M / c / "cover.jpg").exists() and c not in BEFORE: out["표지 없음"] += 1; continue
    mt = int(p["media_type"])
    reels.append({"shortcode": c, "canonical_url": f"https://www.instagram.com/{'reel' if mt == 2 else 'p'}/{c}/", "author_username": p.get("owner") or p["handle"], "description": p.get("caption"), "thumbnail_file": f"media/{c}/cover.jpg",
                  "kakao_place_ids": ids, **({"google_place_ids": [x[7:] for x in order if x.startswith("GOOGLE:")]} if len(order) > len(ids) else {}), **({"place_order": order} if ids and len(order) > len(ids) else {}), "taken_at": int(p["taken_at"]), "media_type": mt, "unresolved_places": missed})
kakao_form.save_cache()
ug = {i for r in reels for i in r.get("google_place_ids") or []}; gplaces = {k: v for k, v in gplaces.items() if k in ug}; used = {i for r in reels for i in r["kakao_place_ids"]}; places = {k: v for k, v in places.items() if k in used}
import seed_guard; seed_guard.check(R / "seed_data.json", len(reels))
for i, p in places.items(): p["menus"] = p["menus"] and [{**m, "price": PF.get((i, m["name"], m["price"]), m["price"])} for m in p["menus"]]
json.dump({"google_places": list(gplaces.values()), "seed_user_id": None, "zone": RZ, "round": RR, "note": META.get("note", "인스타 추천이 겹치고 회원이 공유한 적 있는 55계정의 최근 30일 글(2026-11-24 부터 12-24 까지). 장소 종류를 가리지 않는다."), "places": list(places.values()), "reels": reels}, open(R / "seed_data.json", "w"), ensure_ascii=False, indent=1)
with open(R / "reels.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["shortcode", "canonical_url", "author_username", "taken_at", "media_type", "thumbnail_file", "place_count"])
    for r in reels: w.writerow([r["shortcode"], r["canonical_url"], r["author_username"], datetime.date.fromtimestamp(r["taken_at"]), r["media_type"], r["thumbnail_file"], len(r["kakao_place_ids"]) + len(r.get("google_place_ids") or [])])
cols = ["kakao_place_id", "name", "category", "road_address", "address", "latitude", "longitude", "telephone", "source_address", "thumbnail_file"]
with open(R / "places.csv", "w", newline="") as f: w = csv.writer(f); w.writerow(cols); [w.writerow([p[k] for k in cols]) for p in places.values()]
with open(R / "reel_places.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["shortcode", "kakao_place_id", "position"])
    for r in reels: [w.writerow([r["shortcode"], k, i]) for i, k in enumerate(r["kakao_place_ids"])]
print(f"적재일 {DAY}, 끝난 행사 글 {sum(1 for w in drop.values() if '끝남' in str(w))}, 끝난 행사 장소 {len(ended)}"); print(f"게시물 {len(reels)} / 장소 {len(places)} / Google 장소 {len(gplaces)} / 연결 {sum(len(r['kakao_place_ids']) + len(r.get('google_place_ids') or []) for r in reels)} / 뺌 {dict(out)} / 영업시간 {sum(1 for p in places.values() if p['opening_hours'])}, 메뉴 {sum(1 for p in places.values() if p['menus'])}")
print("시도 없는 주소", [p["name"] for p in places.values() if not SIDO.match(p.get("address") or p.get("road_address") or "")][:20], "/ 종류 없음", sum(1 for p in places.values() if not p["category"]))
