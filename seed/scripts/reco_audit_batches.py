"""zones/_reco 의 장소를 글 단위로 모두 감사하기 위한 묶음을 만든다(2026-12-25 사용자 지시: 운영에 들어갈 데이터라 감사를 철저하게).
런북 4단계의 감사(약한 매칭만 고르고 주소가 같은 확정은 30건 표본)를 넓혀, 자동으로 확정한 칸도 빠짐없이 본다. 글 전체와 같은 글의 다른 가게를 함께 보여 지역이 어긋난 것을 드러낸다.
카카오맵 화면 검색을 기다리는 칸이 있는 글은 --all 을 주기 전까지 넣지 않는다. 이미 묶음에 든 글은 칸의 제안이 바뀌지 않았으면 다시 넣지 않는다.
감사가 제대로 보는지 재려고 묶음마다 자동 확정 칸 네다섯 개의 제안을 일부러 틀린 장소(같은 이름의 다른 지점, 같은 글의 다른 가게)로 바꿔 넣고 저장소 밖(reco_env.KEYD, _reco 는 ~/.cache/yeogidam-reco/)의 key.json 에 적는다.
바꾼 칸의 판정은 쓰지 않고 2차 감사에서 옳은 제안으로 다시 본다. 잡은 비율은 reco_score.py 로 센다.
쓰는 것: data/audit/in_NNN.md(감사가 읽는 글), data/audit/in_NNN.json(칸 목록, 검사용)
사용 (seed/ 에서): python3 scripts/reco_audit_batches.py [--chars 100000] [--all]
"""
from reco_env import KEYD, RR, RZ
import argparse, glob, hashlib, json, pathlib, random
Z = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ; D = Z / "data"; A = D / "audit"; A.mkdir(exist_ok=True)
ap = argparse.ArgumentParser(); ap.add_argument("--chars", type=int, default=100000); ap.add_argument("--all", action="store_true"); a = ap.parse_args()
R = json.load(open(D / "resolved.json")); S = {p["code"]: p for f in glob.glob(str(D / "chunks" / "*.json")) for p in json.load(open(f))}
WAIT = ("none", "far", "one_outside_region")
fp = lambda r: hashlib.md5(json.dumps([r["order"], r["search_name"], r.get("address_raw"), r.get("hint"), (r.get("picked") or {}).get("kakao_place_id"), [c["kakao_place_id"] for c in r["candidates"]]], ensure_ascii=False).encode()).hexdigest()[:10]
seen = {}
nums = [int(pathlib.Path(f).stem[3:]) for f in glob.glob(str(A / "in_*.json"))]
for f in sorted(glob.glob(str(A / "in_*.json"))):
    for x in json.load(open(f)): seen[(x["code"], x["order"])] = x["fp"]
def c1(c, mark=""):
    d = c.get("dist_m") or {}; ad = c.get("road_address") or ""; jb = c.get("address") or ""
    return f"{mark}{c['kakao_place_id']} {c['name']} | {c.get('category') or '-'} | {ad}{' (' + jb + ')' if jb else ''}" + (f" | {c['telephone']}" if c.get("telephone") else "") + ("".join(f" | {k} {v}m" for k, v in d.items()))
TF = KEYD / "key.json"; traps = json.load(open(TF)) if TF.exists() else {}; random.seed(1225 + len(traps))
def trap(code, rows):   # 자동 확정 칸의 제안을 틀린 장소로
    c = [r for r in rows if r["auto"] and r.get("picked")]
    if not c: return rows
    r = random.choice(c); ok = r["picked"]["kakao_place_id"]
    wrong = [x for x in r["candidates"] if x["kakao_place_id"] != ok and x.get("name_match") and (x.get("road_address") or "")[:12] != (r["picked"].get("road_address") or "")[:12]] or [x["picked"] for x in rows if x is not r and x.get("picked") and x["picked"]["kakao_place_id"] != ok]
    if not wrong: return rows
    w = dict(random.choice(wrong[:4])); w.pop("dist_m", None); traps[f"{code}:{r['order']}"] = {"true": ok, "shown": w["kakao_place_id"], "batch": n}
    return [{**x, "picked": w, "method": "naver:region_unique" if x is r else x["method"]} if x is r else x for x in rows]
def block(code, rows):
    p = S[code]; cap = p.get("caption") or ""; loc = (p.get("location") or {}).get("name")
    if len(cap) > 3500 and len(rows) <= 3: cap = cap[:3000] + " …(뒤 줄임)"
    sh = sorted((Z / "media" / code).glob("sheet_*.jpg"))
    o = [f"### {code} | @{p['handle']} | {p['date']} | {'영상' if p['media_type'] == 2 else '사진 ' + str(p['carousel_count'] or 1) + '장'}" + (f" | 위치 태그: {loc}" if loc else "") + (f" | 계정 태그: {', '.join([t for t in p['usertags'] if t][:12])}" if p.get("usertags") else "") + (f" | 시트 {len(sh)}장" if sh else ""), cap, ""]
    for r in rows:
        o.append(f"[{r['order']}] {r['name_as_written']}" + (f" (검색 {r['search_name']})" if r["search_name"] != r["name_as_written"] else "") + f" | 주소: {r.get('address_raw') or '-'} | 힌트: {r.get('hint') or '-'}" + (f" | 전화: {r['phone']}" if r.get("phone") else "") + f" | {r.get('from')} {r.get('confidence')}")
        pk = r.get("picked")
        o.append(("  제안 " + c1(pk) if pk else "  제안 없음") + f" | {'자동' if r['auto'] else '확인 필요'} {r['method']}")
        if not r["auto"]:
            for c in r["candidates"]:
                if not pk or c["kakao_place_id"] != pk["kakao_place_id"]: o.append("  후보 " + c1(c))
        for n in (r.get("naver") or [])[:3] if not r["auto"] else []: o.append(f"  네이버 {n['name']} | {n.get('category') or '-'} | {n.get('road_address') or '-'} ({n.get('address') or '-'})")
    return "\n".join(o) + "\n\n"
HOLD = {c for f in D.glob("need_media*.txt") for c in f.read_text().split() if not (D / "parsed_media" / f"{c}.json").exists()} if not a.all else set()   # 사진 판독을 기다리는 글
todo, wait = [], 0
for code, rows in R.items():
    if code in HOLD: wait += 1; continue
    if not a.all and any(not r.get("picked") and "+screen" not in r["method"] and r["method"].split("+")[0].replace("naver:", "") in WAIT for r in rows): wait += 1; continue
    if all(seen.get((code, r["order"])) == fp(r) for r in rows): continue
    todo.append((code, rows))
n = max(nums or [-1]) + 1; first = n; cur, keys, size = [], [], 0
def flush():
    global cur, keys, size, n
    if not cur: return
    (A / f"in_{n:03d}.md").write_text("".join(cur)); json.dump(keys, open(A / f"in_{n:03d}.json", "w"), ensure_ascii=False); n += 1; cur, keys, size = [], [], 0
cells = 0
for code, rows in todo:
    if size + len(block(code, rows)) > a.chars: flush()
    b = block(code, trap(code, rows) if random.random() < 0.075 else rows)
    cur.append(b); size += len(b); cells += len(rows); keys += [{"code": code, "order": r["order"], "fp": fp(r), "auto": bool(r["auto"]), "picked": (traps.get(f"{code}:{r['order']}") or {}).get("shown") or (r.get("picked") or {}).get("kakao_place_id"), "ids": [c["kakao_place_id"] for c in r["candidates"]]} for r in rows]
flush(); json.dump(traps, open(TF, "w"), ensure_ascii=False, indent=0); print(f"일부러 틀린 칸 {len(traps)} / 감사할 글 {len(todo)} / 칸 {cells} / 화면 검색을 기다리는 글 {wait} / 묶음 {first:03d}~{n - 1:03d}")
