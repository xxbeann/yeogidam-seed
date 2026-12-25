"""실사용자 공유가 실패한 게시물(zones/_usershare)의 확정 결과를 시드 파일과 같은 꼴로 묶는다.
바로 확정(auto)한 장소와 감사 판정(data/review_decisions_*.json 의 keep, replace)을 쓰고, none 이거나 판정이 없는 장소는 뺀다.
앱 2.0.0 기준으로 더한 음식점이 아닌 장소(appstd.py, data/appstd_resolved.json 과 data/appstd_decisions*.json)도 게시물 순서 자리에 끼워 넣는다(2026-10-19).
장소가 하나도 남지 않은 게시물, 음식점이 없거나 해외인 게시물, 인스타에서 열리지 않은 게시물은 excluded.json 에 이유와 함께 적는다.
쓰는 것: zones/_usershare/seed_data.json(시드 seed_data.json 과 같은 꼴, data-migration 이 따로 읽는다), zones/_usershare/excluded.json
시드 회차(zones/*/rounds/*)가 아니어서 시드 집계와 Supabase 동기화 스크립트는 이 파일을 읽지 않는다.
카카오맵 웹에서 온 장소는 검색 API 꼴(시도부터 쓴 지번, 층을 뺀 도로명)로 맞춘다(kakao_form.py, KAKAO_REST_API_KEY 필요, 2026-10-17).
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/usershare_build.py
운영 RDS 실패 게시물(zones/_rdsfailed, 2026-10-26)은 USERSHARE_ZONE=_rdsfailed USERSHARE_ALL_TYPES=1 로 돌린다. targets.tsv 에 media_id 와 group 칸이 있으면 결과에도 적는다.
같은 zone 에 회차를 이어 붙이면(2026-10-29) targets.tsv 의 round 칸을 게시물마다 결과의 round 로 적는다.
파싱한 장소 항목에 opening_hours, menus 키가 있거나 data/place_info_*.json 판정이 있으면(2026-11-07 회차부터, Flyway V6) 장소 항목에 두 키를 옮긴다.
판정 파일 값을 먼저 쓰고, 형식은 조회 API PR #610 꼴(요일 MONDAY~SUNDAY, 시각 HH:mm, 메뉴 이름과 원 단위 정수 가격)인지 검사한다. 두 키가 없는 지난 회차 장소에는 키를 만들지 않는다.
data/google_decisions_*.json(2026-11-19-2 부터)은 카카오에 없는 장소(해외 장소 등)를 Google 장소로 붙이는 판정이다. decision attach 면 게시물을 성공으로 두고 reel 에 google_place_ids 를,
파일 맨 위 google_places 에 장소(google_place_id, name, local_name, country_code, address, latitude, longitude, category, existing_place_id, address_place, source, note)를 적는다. round 칸이 있으면 reel 의 round 를 그 값으로 쓴다.
카카오로 확정한 칸과 Google 로 붙인 칸이 섞인 게시물은 두 목록을 모두 적고, place_order 에 KAKAO:<id>, GOOGLE:<id> 를 칸 순서대로 적는다(2026-12-26). 판정의 order 는 파싱과 같은 칸 번호(0부터)로 적고, 한 칸에 둘이 함께 붙어 있으면 멈춘다.
decision none 이면 reason 으로 제외 이유를 바꾸고, 카카오로 확정한 칸이 있으면 빼지 않고 카카오 장소만 붙인다.
전시회 데모 시드(zones/_expo, 2026-11-19)는 USERSHARE_ZONE=_expo USERSHARE_ALL_TYPES=1 로 돌린다. targets.tsv 머리 줄에 media_id 가 없고 round 칸만 있으면 round 만 옮기고,
status 가 SEED 인 게시물(실사용자 실패 게시물이 아님)에는 app_failure_reason 을 적지 않는다.
"""
import glob, json, os, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kakaomap_web import detail as web_detail
import kakao_form
import appstd

ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / os.environ.get("USERSHARE_ZONE", "_usershare")
ALL_TYPES = os.environ.get("USERSHARE_ALL_TYPES") == "1"   # 앱 2.0.0 처럼 장소 유형을 가리지 않은 결과(제외 이유 문구만 다르다)
ROUND, NOTE = {"_rdsfailed": ("2026-10-26", "운영 RDS 에서 실패 상태인 실사용자 공유 게시물을 앱 2.0.0 기준(장소 유형 제한 없음)으로 추출한 결과. 시드 회차가 아니며 data-migration 이 따로 읽는다."),
               "_expo": ("2026-11-19", "2026-11-20 우형 전시회 데모용 시드. 잠실 최근 2주 릴스(expo-jamsil-1119), 서울 계정 레지스트리의 최근 2주 조회수 상위 릴스(expo-top-1119), 서울 밖 지역 릴스(expo-region-1119)를 앱 2.0.0 기준(장소 유형 제한 없음)으로 추출한 결과. 시드 회차가 아니며 data-migration 이 사용자 확인 뒤 Bean Google 계정에 붙인다.")}.get(
    ROOT.name, ("2026-10-16", "실사용자 공유가 실패한 게시물을 시드 규칙으로 추출한 결과. 시드 회차가 아니며 data-migration 이 따로 읽는다."))
DATA = ROOT / "data"
kakao_form.use_cache(DATA / "kakao_api_cache.json")
HEAD = (ROOT / "targets.tsv").read_text().splitlines()[0].split("\t")
targets = [l.split("\t") for l in (ROOT / "targets.tsv").read_text().splitlines()[1:] if l.strip()]
posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json"))}
parsed = {}
for f in sorted(glob.glob(str(DATA / "parsed" / "chunk_*.json"))):
    for e in json.load(open(f)): parsed[e["code"]] = e
for f in sorted(glob.glob(str(DATA / "parsed_media" / "*.json"))):
    e = json.load(open(f)); code = e.get("code") or e.get("shortcode") or pathlib.Path(f).stem; parsed[code] = {**parsed.get(code, {}), **e}
resolved = json.load(open(DATA / "resolved.json"))
decisions = {}
for f in sorted(glob.glob(str(DATA / "review_decisions_*.json"))):
    for d in json.load(open(f)): decisions[(d["code"], d["order"])] = d
unavailable = {u["shortcode"]: u for u in json.load(open(DATA / "unavailable.json"))}
gdec = {}
for f in sorted(glob.glob(str(DATA / "google_decisions_*.json"))):
    for d in json.load(open(f)): gdec[d["code"]] = d
adds, add_missed = appstd.load(DATA)   # 앱 2.0.0 기준으로 더한 장소(appstd_resolve.py, 2026-10-19)
infos = {}   # 감사가 캡션과 영상을 합쳐 정한 영업시간과 메뉴(2026-11-07)
for f in sorted(glob.glob(str(DATA / "place_info_*.json"))):
    for d in json.load(open(f)): infos[(d["code"], d["order"])] = d
DAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
CLOCK = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")   # #610 표기(2026-11-07 정콩 결정): 24:00 은 closesAt 에만, 24시간 영업은 00:00~24:00, closesAt 이 opensAt 보다 이르면 다음 날 닫음

def place_info(code, order):   # 판정 파일 값, 없으면 파싱한 장소 항목 값. 두 키가 모두 없으면 None
    src = infos.get((code, order)) or next((x for x in (parsed.get(code) or {}).get("places", []) if x.get("order") == order), None)
    if not src or ("opening_hours" not in src and "menus" not in src): return None
    hours, menus = src.get("opening_hours"), src.get("menus")
    where = f"{code} order {order}"
    if hours is not None:
        if not isinstance(hours, list) or not hours: raise SystemExit(f"{where}: opening_hours 는 요일 목록이거나 null 이어야 함")
        days = [d.get("dayOfWeek") for d in hours]
        if any(d not in DAYS for d in days) or len(set(days)) != len(days): raise SystemExit(f"{where}: 요일 이름이 틀렸거나 겹침 {days}")
        for d in hours:
            if not isinstance(d.get("periods"), list): raise SystemExit(f"{where}: {d['dayOfWeek']} 의 periods 는 목록이어야 함(휴무는 [])")
            for p in d["periods"]:
                o, c = p.get("opensAt") or "", p.get("closesAt") or ""
                if not (CLOCK.fullmatch(o) and (CLOCK.fullmatch(c) or c == "24:00")) or o == c: raise SystemExit(f"{where}: 시각은 HH:mm(24:00 은 closesAt 에만)이고 여는 시각과 닫는 시각이 달라야 함 {p}")
        hours = sorted(hours, key=lambda d: DAYS.index(d["dayOfWeek"]))
    if menus is not None:
        if not isinstance(menus, list) or not menus: raise SystemExit(f"{where}: menus 는 메뉴 목록이거나 null 이어야 함")
        for m in menus:
            if not (isinstance(m.get("name"), str) and m["name"].strip()) or not (m.get("price") is None or (type(m["price"]) is int and m["price"] >= 0)): raise SystemExit(f"{where}: 메뉴는 이름과 0 이상의 정수 가격(모르면 null)이어야 함 {m}")
        menus = [{"name": m["name"].strip(), "price": m.get("price")} for m in menus]
    return {"opening_hours": hours, "menus": menus}

def place_view(pid, cands):   # 후보에 있으면 그 값을, 없으면 카카오맵 웹 상세를 쓴다
    for c in cands:
        if c["kakao_place_id"] == str(pid): return c
    d = web_detail(pid)
    if not d or not d.get("lat"): raise SystemExit(f"카카오 장소 {pid} 를 찾지 못함")
    return {"kakao_place_id": str(pid), "name": d["name"], "category": d.get("category"), "road_address": d.get("road_address"), "address": d.get("jibun"),
            "latitude": float(d["lat"]), "longitude": float(d["lon"]), "telephone": d.get("tel")}
import seed_guard
OLD = seed_guard.old_thumbs(ROOT / "seed_data.json")
def media_file(code):
    d = ROOT / "media" / code
    for n in ("cover.jpg", "0.jpg", "slide_00.jpg"):
        if (d / n).exists(): return f"media/{code}/{n}"
    return OLD.get(code)   # 이미 넣은 글은 사진 원본을 지웠어도 앞서 적은 경로를 쓴다

reels, places, excluded, google_places = [], {}, [], {}
def kakao_cells(code):   # 카카오로 확정한 칸 [(order, 장소 번호)]과 붙이지 못한 칸 [(order, 이름과 까닭)]. 장소 값은 places 에 더한다
    cells, missed = [], []
    for row in resolved.get(code, []):
        d = decisions.get((code, row["order"]))
        if row["auto"] and row["picked"] and not (d and d["decision"] in ("replace", "none")): pick = row["picked"]
        elif d and d["decision"] == "keep" and row["picked"]: pick = row["picked"]
        elif d and d["decision"] == "replace" and d.get("kakao_place_id"): pick = place_view(d["kakao_place_id"], row["candidates"])
        else: missed.append((row["order"], f"{row['search_name']}({(d or {}).get('decision') or row['method']})")); continue
        pid = str(pick["kakao_place_id"])
        if pid in [i for _, i in cells]: continue
        cells.append((row["order"], pid))
        if pid not in places:
            places[pid] = kakao_form.api_form({"kakao_place_id": pid, "name": pick["name"], "category": pick.get("category"), "road_address": pick.get("road_address"), "address": pick.get("address"),
                                               "latitude": pick["latitude"], "longitude": pick["longitude"], "telephone": pick.get("telephone"), "source_address": row.get("address_raw"),
                                               "thumbnail_file": media_file(code)})
        info = place_info(code, row["order"])
        for k, v in (info or {}).items():   # 같은 장소가 앞 게시물에서 값을 받았으면 그 값을 둔다
            if places[pid].get(k) is None: places[pid][k] = v
    return cells, missed

for code, status, reason, *rest in targets:
    extra = {"rds_media_id": int(rest[0]), "group": rest[5], **({"round": rest[6]} if len(rest) >= 7 else {})} if len(rest) >= 6 and "media_id" in HEAD else {}   # _rdsfailed: media_id, created_at, shares, members, reports, group, round
    if "media_id" not in HEAD and "round" in HEAD: extra = {"round": rest[HEAD.index("round") - 3]}   # _expo: round, likes, plays, source
    afr = {} if status == "SEED" else {"app_failure_reason": reason or status}
    ex = {"shortcode": code, "status": status, "failure_reason": reason or None, **extra}
    g = gdec.get(code)
    if g and g.get("round"): extra = {**extra, "round": g["round"]}; ex = {**ex, "round": g["round"]}
    if g and g["decision"] == "none" and not kakao_cells(code)[0]: excluded.append({**ex, "why": f"소개한 장소가 없음({g['reason']})"}); continue
    if g and g["decision"] == "attach":   # 카카오에 없는 장소를 Google 장소로 붙인 게시물(2026-11-19-2)
        cells, missed = kakao_cells(code); gcells = []
        if code in adds: raise SystemExit(f"{code}: appstd 로 더한 장소와 Google 장소가 섞인 글은 순서를 정할 수 없음")
        both = {o for o, _ in cells} & {x["order"] for x in g["places"]}
        if both: raise SystemExit(f"{code}: 칸 {sorted(both)} 에 카카오 장소와 Google 장소가 함께 붙음. 카카오가 틀렸으면 review_decisions 에 none 을, 맞으면 google_decisions 에서 칸을 뺀다")
        for x in sorted(g["places"], key=lambda x: x["order"]):
            gid = x["google_place_id"]
            if gid in [i for _, i in gcells]: continue
            gcells.append((x["order"], gid))
            if gid not in google_places:
                google_places[gid] = {k: x.get(k) for k in ("google_place_id", "name", "local_name", "country_code", "address", "latitude", "longitude", "category", "existing_place_id", "source", "note")}
                google_places[gid]["address_place"] = bool(x.get("address_place"))
                google_places[gid]["thumbnail_file"] = media_file(code)
        dropped = [x for x in g.get("dropped", []) if x.get("order") not in {o for o, _ in cells}]; unresolved = [x["name_in_post"] for x in dropped]; mixed = {}
        if cells:   # 카카오와 Google 이 섞인 글
            mixed = {"place_order": [f"{t}:{i}" for _, t, i in sorted([(o, "KAKAO", i) for o, i in cells] + [(o, "GOOGLE", i) for o, i in gcells], key=lambda t: t[0])]}
            seen = {x["order"] for x in g["places"]} | {x.get("order") for x in dropped}; unresolved += [m for o, m in missed if o not in seen]
        p = posts[code]
        reels.append({"shortcode": code, "canonical_url": f"https://www.instagram.com/{'reel' if p['media_type'] == 2 else 'p'}/{code}/", "author_username": p.get("handle"),
                      "description": p.get("caption"), "thumbnail_file": media_file(code), "kakao_place_ids": [i for _, i in cells], "google_place_ids": [i for _, i in gcells], **mixed, "taken_at": p.get("taken_at"),
                      "media_type": p["media_type"], **afr, "unresolved_places": unresolved, **extra})
        continue
    if code in unavailable: excluded.append({**ex, "why": unavailable[code]["why"]}); continue
    e = parsed.get(code)
    if not e: excluded.append({**ex, "why": "파싱 결과 없음"}); continue
    if (not e.get("relevant") or not e.get("places")) and code not in adds: excluded.append({**ex, "why": f"{'소개한 장소가 없음' if ALL_TYPES else '먹고 마시는 가게가 없음'}({e.get('skip_reason') or '장소 없음'})"}); continue
    cells, missed = kakao_cells(code); ids, missed = [i for _, i in cells], [m for _, m in missed]
    for x in adds.get(code, []):
        if x["kakao_place_id"] in places: continue
        pick = appstd.view(x) if x["candidate"] else place_view(x["kakao_place_id"], [])
        places[x["kakao_place_id"]] = kakao_form.api_form({**pick, "source_address": x["address_raw"], "thumbnail_file": media_file(code)})
    ids = appstd.insert(ids, adds.get(code, []))
    missed += [f"{m['name']}({m['reason_code']})" for m in add_missed.get(code, [])]
    if not ids: excluded.append({**ex, "why": "카카오에서 장소를 확정하지 못함: " + ", ".join(missed)}); continue
    p = posts[code]
    reels.append({"shortcode": code, "canonical_url": f"https://www.instagram.com/{'reel' if p['media_type'] == 2 else 'p'}/{code}/", "author_username": p.get("handle"),
                  "description": p.get("caption"), "thumbnail_file": media_file(code), "kakao_place_ids": ids, "taken_at": p.get("taken_at"), "media_type": p["media_type"],
                  **afr, "unresolved_places": missed, **extra})
out = ({"google_places": list(google_places.values())} if google_places else {}) | {"seed_user_id": None, "zone": ROOT.name, "round": ROUND, "note": NOTE, "places": list(places.values()), "reels": reels}
seed_guard.check(ROOT / "seed_data.json", len(out["reels"]))
json.dump(out, open(ROOT / "seed_data.json", "w"), ensure_ascii=False, indent=1)
json.dump(excluded, open(ROOT / "excluded.json", "w"), ensure_ascii=False, indent=1)
kakao_form.save_cache()
seeded = set()
for f in glob.glob(str(ROOT.parent / "*" / "rounds" / "*" / "seed_data.json")): seeded |= {str(x["kakao_place_id"]) for x in json.load(open(f))["places"]}
print(f"성공 {len(reels)} / 제외 {len(excluded)} / 장소 {len(places)}(시드에 없는 장소 {sum(1 for k in places if k not in seeded)}) / Google 장소 {len(google_places)}"
      f" / 영업시간 {sum(1 for p in places.values() if p.get('opening_hours'))}, 메뉴 {sum(1 for p in places.values() if p.get('menus'))}")
