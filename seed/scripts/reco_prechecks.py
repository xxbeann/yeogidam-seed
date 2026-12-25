"""rounds/reco-1224 의 적재 전 점검(RUNBOOK 5). 걸린 연결을 data/prechecks.json 에 모은다. 판정한 것은 data/precheck_keep.json(["code:order", ...])에 적으면 다시 뽑지 않는다.
- addr: 캡션 주소 좌표에서 300m 넘게 떨어졌거나 주소 좌표를 못 구한 연결(location_tag_check.py, addr_distance_check.py 와 같은 기준)
- tag: 가게 이름이 담긴 위치 태그에서 300m 넘게 떨어진 연결, 가게 하나짜리 글에서 태그가 글의 가게 이름인데 다른 이름의 장소가 멀리 붙은 연결
- moved: 검색 API 좌표와 카카오맵 상세 좌표가 200m 넘게 다른 장소    - count: 글이 말한 곳 수보다 붙은 장소가 크게 적은 글
- form: 영업시간과 메뉴 형식, 좌표 범위, 없는 장소 번호    사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/reco_prechecks.py
"""
from reco_env import KEYD, RR, RZ
import collections, concurrent.futures as cf, glob, json, pathlib, re
import addrlib
from addrlib import CITIES, addr_token, coords, dist_m
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"
AREA = re.compile(r"(South Korea|Korea|대한민국|특별시|광역시|특별자치|신도시|[시군구동읍면리가]$|해수욕장|해변|해안|역$|공원|시장$|거리$|마을$|섬$|산$|호수|저수지|계곡|강$|천$|대학교?$|백화점|아울렛|터미널|공항|항$|포구|전망대|캠퍼스|상가$)", re.I)
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
norm = lambda s: re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
def core(name):
    t = (name or "").split()
    if len(t) > 1 and BRANCH.search(t[-1]): t = t[:-1]
    return BRANCH.sub("", norm(" ".join(t))) if len(t) == 1 else norm(" ".join(t))
def is_area(t): n = norm(t); return bool(AREA.search(t.strip())) or not re.search(r"[가-힣]", t) or n in CITIES or any(n == norm(c) + x for c in CITIES for x in ("", "시", "군", "구"))
def mentions(tag, name): tn, cn = norm(tag), core(name); return len(cn) >= 2 and (cn in tn or (len(tn) >= 3 and tn in cn))
S = json.load(open(D.parent / "rounds" / RR / "seed_data.json")); pl = {p["kakao_place_id"]: p for p in S["places"]}; pl.update({g["google_place_id"]: {**g, "kakao_place_id": g["google_place_id"]} for g in S.get("google_places") or []}); reel = {r["shortcode"]: r for r in S["reels"]}
F = json.load(open(D / "final.json")); cell = {f"{c}:{r['order']}": r for c, v in json.load(open(D / "resolved.json")).items() for r in v}
js = lambda n: json.load(open(D / n)) if (D / n).exists() else {}
for k, x in js("app_cells.json").items(): cell[k] = {"name_as_written": x["name"], "address_raw": None if x["overseas"] else x["addr"], "hint": x["hint"]}   # 되살린 칸
for n in ("google_final.json", "app_extra.json"): F.update({k: v for k, v in js(n).items() if v["id"] and not (F.get(k) or {}).get("id")})
for r in S["reels"]: r["kakao_place_ids"] = r["kakao_place_ids"] + (r.get("google_place_ids") or [])   # 여기서부터는 Google 장소도 함께 본다
KR = lambda p: 33 < p["latitude"] < 38.7 and 124.5 < p["longitude"] < 131.9
posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}; keep = set(json.load(open(D / "precheck_keep.json"))) if (D / "precheck_keep.json").exists() else set()
P = {e["code"]: e for f in sorted(glob.glob(str(D / "parsed" / "chunk_*.json"))) for e in json.load(open(f))}
for f in glob.glob(str(D / "parsed_media" / "*.json")): e = json.load(open(f)); P[e["code"]] = {**P.get(e["code"], {}), **e}
det = {}
for l in open(D / "details.jsonl"): x = json.loads(l); det[x["kakao_place_id"]] = x
out, st = [], collections.Counter()
def row(kind, k, p, why, **kw):
    c = k.split(":")[0]; r = cell.get(k) or {}; st[kind] += 1
    out.append({"kind": kind, "k": k, "url": f"https://www.instagram.com/p/{c}/", "name": r.get("name_as_written") or F.get(k, {}).get("name"), "address_raw": r.get("address_raw"), "hint": r.get("hint"), "by": F.get(k, {}).get("by"), "linked": {"id": p["kakao_place_id"], "name": p["name"], "address": p.get("road_address") or p.get("address"), "category": p.get("category")}, "why": why, **kw})
use = [(k, v["id"]) for k, v in F.items() if v["id"] in pl and k.split(":")[0] in reel and v["id"] in reel[k.split(":")[0]]["kakao_place_ids"]]
# 주소
U = dict(use); todo = [k for k, i in use if KR(pl[i]) and (cell.get(k) or {}).get("address_raw") and addr_token(cell[k]["address_raw"])[0]]
def geo(k):
    r = cell[k]; a = next((x for x in r.get("anchors") or [] if x["kind"] == "caption_address"), None)
    if a: return k, [a["lat"], a["lng"]]
    c = coords(r["address_raw"], pl[U[k]].get("road_address") or pl[U[k]].get("address")); return k, c and c[:2]
with cf.ThreadPoolExecutor(6) as ex: G = dict(ex.map(geo, todo))
addrlib.save_cache()
for k in todo:
    if k in keep: continue
    p = pl[U[k]]; tok = addr_token(cell[k]["address_raw"])[1]; st["주소 있는 연결"] += 1
    if tok in (addr_token(p.get("road_address"))[1], addr_token(p.get("address"))[1]) and (not G[k] or dist_m(*G[k], p["latitude"], p["longitude"]) < 1500): continue
    d = round(dist_m(*G[k], p["latitude"], p["longitude"])) if G[k] else None
    if d is not None and d <= 300: continue
    row("addr", k, p, "캡션 주소 좌표 없음" if d is None else f"캡션 주소에서 {d}m", d=d)
# 위치 태그
for c, r in reel.items():
    loc = (posts[c].get("location") or {}); t = (loc.get("name") or "").strip()
    if not t or loc.get("lat") is None or is_area(t): continue
    st["가게 이름 태그"] += 1; ks = [k for k, i in use if k.split(":")[0] == c] if len(r["kakao_place_ids"]) == 1 else None
    names = [x.get("search_name") or x.get("name_as_written") for x in P.get(c, {}).get("places") or []]
    for i in r["kakao_place_ids"]:
        p = pl[i]; d = dist_m(float(loc["lat"]), float(loc["lng"]), p["latitude"], p["longitude"]); k = next((k for k in F if k.startswith(c + ":") and F[k]["id"] == i), c + ":0")
        if d <= 300 or k in keep: continue
        if mentions(t, p["name"]): row("tag", k, p, f"태그 「{t}」에서 {round(d)}m", d=round(d))
        elif ks is not None and any(mentions(t, n) for n in names) and not mentions(t, p["name"]): row("tag", k, p, f"태그 「{t}」가 글의 가게 이름인데 {round(d)}m 떨어진 다른 이름", d=round(d))
# 옮긴 주소
for i, p in pl.items():
    if i not in det: continue
    d = dist_m(p["latitude"], p["longitude"], det[i]["lat"], det[i]["lon"])
    if d > 200: row("moved", next(k for k, v in use if v == i), p, f"상세 좌표와 {round(d)}m 다름, 상세 주소 {det[i]['disp']}", d=round(d))
# 칸 수
for c, r in reel.items():
    n = P.get(c, {}).get("expected") or 0; m = len(r["kakao_place_ids"]); cells = len([1 for k in F if k.startswith(c + ":")]) if n >= 5 else 0
    if n >= 5 and m < n * 0.7 and f"{c}:count" not in keep: st["count"] += 1; out.append({"kind": "count", "k": f"{c}:count", "url": f"https://www.instagram.com/p/{c}/", "expected": n, "cells": cells, "linked_n": m, "empty": [cell[k]["name_as_written"] + "/" + str(F[k]["why"])[:40] for k in F if k.startswith(c + ":") and not F[k]["id"] and k in cell][:40]})
# 형식
DAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"); CL = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d"); bad = []
for i, p in pl.items():
    if i not in det: continue   # Google 장소의 값은 data-migration 이 Places API 에서 받아 확인한다
    if not (33 < p["latitude"] < 39 and 124 < p["longitude"] < 132.5): bad.append((i, "좌표"))
    if not p["name"] or not p["category"] or not (p["address"] or p["road_address"]): bad.append((i, "빈 값"))
    for x in p["opening_hours"] or []:
        if x["dayOfWeek"] not in DAYS or any(not CL.fullmatch(q["opensAt"]) or not (CL.fullmatch(q["closesAt"]) or q["closesAt"] == "24:00") or q["opensAt"] == q["closesAt"] for q in x["periods"]): bad.append((i, "영업시간"))
    if p["opening_hours"] and len({x["dayOfWeek"] for x in p["opening_hours"]}) != len(p["opening_hours"]): bad.append((i, "요일 겹침"))
    for m in p["menus"] or []:
        if not (m.get("name") or "").strip() or not (m["price"] is None or (type(m["price"]) is int and m["price"] >= 0)): bad.append((i, "메뉴"))
for r in S["reels"]:
    if any(i not in pl for i in r["kakao_place_ids"]) or len(set(r["kakao_place_ids"])) != len(r["kakao_place_ids"]): bad.append((r["shortcode"], "장소 번호"))
json.dump(out, open(D / "prechecks.json", "w"), ensure_ascii=False, indent=1); print(dict(st), "/ 형식 오류", len(bad), bad[:10])
