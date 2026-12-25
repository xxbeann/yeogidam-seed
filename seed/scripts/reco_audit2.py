"""zones/_reco 2차 감사 묶음: 1차에서 바뀐 칸, 확신이 medium 이나 low 인 칸, 같은 장소인데 글마다 판정이 엇갈린 칸, 일부러 섞었던 칸, 나머지 가운데 무작위 5%(묶음 022 부터는 12%)를 다른 모델이 1차 판정을 모른 채 다시 본다(2026-12-25).
본체 대신 딸린 시설(관리동, 매점, 특실)이 붙은 칸이 많아, 카카오 API 로 이름이 똑같은 곳을 다시 찾아 후보에 더한다. 1차 감사가 까닭에 적은 장소 번호도 상세를 읽어 후보에 섞는다. 1차 판정은 싣지 않는다.
쓰는 것: data/audit2/in_NNN.md, in_NNN.json, data/audit2/reason.json(왜 뽑혔는지, 감사에게 보이지 않음)
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/reco_audit2.py [--chars 90000]
"""
from reco_env import KEYD, RR, RZ
import argparse, glob, json, os, pathlib, random, re, sys
ap = argparse.ArgumentParser(); ap.add_argument("--chars", type=int, default=90000); a = ap.parse_args()
os.environ["USERSHARE_ZONE"] = RZ; os.environ["USERSHARE_ALL_TYPES"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); sys.argv = [sys.argv[0]]
import addrlib, kakaomap_place_info as K, usershare_resolve as U
Z = U.ROOT; D = U.DATA; A1 = D / "audit"; A2 = D / "audit2"; A2.mkdir(exist_ok=True); random.seed(20261225)
S = {p["code"]: p for f in glob.glob(str(D / "chunks" / "*.json")) for p in json.load(open(f))}
R = {(c, r["order"]): r for c, v in json.load(open(D / "resolved.json")).items() for r in v}
KF = KEYD / "key.json"; traps = json.load(open(KF)) if KF.exists() else {}
done = set()
for f in glob.glob(str(A2 / "in_*.json")): done |= {(x["code"], x["order"]) for x in json.load(open(f))}
pick = {}; OV = json.load(open(D / "final_overrides.json")) if (D / "final_overrides.json").exists() else {}   # 본 세션이 이미 정한 칸은 마지막 확인(in_fill)에서 다시 본다
# 같은 장소를 두고 글마다 판정이 엇갈리면(한쪽은 맞음, 다른 쪽은 틀림) 맞다고 한 칸도 다시 본다. 묶음이 달라 감사끼리 서로 모르기 때문이다
ALL = [(f, x) for f in sorted(glob.glob(str(A1 / "out_*.json"))) for x in json.load(open(f))]; good, bad = set(), set()
for f, x in ALL:
    r = R.get((x["code"], x["order"])); pid = str(((r or {}).get("picked") or {}).get("kakao_place_id"))
    if r and r.get("picked") and f"{x['code']}:{x['order']}" not in traps: (good if x["v"] == "ok" else bad).add(pid)
split = good & bad
for f in sorted(glob.glob(str(A1 / "out_*.json"))):
    for x in json.load(open(f)):
        k = (x["code"], x["order"])
        if k in done or k not in R or f"{k[0]}:{k[1]}" in OV: continue
        t = f"{k[0]}:{k[1]}" in traps
        why = "섞은 칸" if t else "바뀜" if x["v"] != "ok" else "확신 낮음" if x["sure"] != "high" else "엇갈림" if str(((R[k].get("picked") or {}).get("kakao_place_id"))) in split else "무작위" if random.random() < (0.12 if int(pathlib.Path(f).stem[4:]) >= 22 else 0.05) else None   # 022 부터는 섞은 칸이 17개뿐이라 무작위로 다시 보는 비율을 올린다
        if why: pick[k] = (why, x)
def screen_view(pid):
    s = (K.fetch(str(pid), D / "panel3").get("summary") or {}); q = s.get("address") or {}; p = s.get("point") or {}; c = s.get("category") or {}
    return s.get("name") and {"kakao_place_id": str(pid), "name": s["name"], "category": " > ".join(x for x in (c.get("name1"), c.get("name2"), c.get("name3")) if x), "road_address": q.get("road"), "address": q.get("jibun"), "telephone": ((s.get("phone_numbers") or [{}])[0] or {}).get("tel"), "status": s.get("status")}
def more(r, x):   # 이름이 똑같은 곳을 앞에 둔 후보 목록
    C = {}
    def add(c):
        if c: C.setdefault(str(c["kakao_place_id"]), c)
    add(r.get("picked")); [add(c) for c in r["candidates"]]
    name = r["search_name"]; raw = re.sub(r"[^0-9A-Za-z가-힣&. ]", " ", r["name_as_written"] or "").strip(); strong, soft = U.region_words(r.get("address_raw"), r.get("hint")); reg = " ".join((strong + soft)[:2])
    for q in dict.fromkeys([name, raw, U.BRANCH.sub("", name).strip(), f"{name} {reg}".strip()]):
        if len(U.nnorm(q)) < 2: continue
        for d in U.api("search/keyword.json", query=q, size=15, sort="accuracy"):
            v = U.view(d)
            if U.name_match(name, v["name"]) or U.nnorm(v["name"]) in U.nnorm(name): add(v)
    for pid in re.findall(r"(?<!\d)\d{6,10}(?!\d)", x.get("why") or ""):
        if pid not in C:
            try: add(screen_view(pid))
            except SystemExit: raise
            except Exception: pass
    tok = (addrlib.addr_token(r["address_raw"])[1] or "").replace(" ", "") if r.get("address_raw") else ""
    key = lambda c: (not (tok and tok in U.addr_of(c).replace(" ", "")), U.nnorm(c["name"]) not in (U.nnorm(name), U.nnorm(raw)), not U.in_region(c, strong, soft) if strong or soft else False, len(c["name"]))
    return sorted(C.values(), key=key)[:12]
line = lambda c: f"  후보 {c['kakao_place_id']} {c['name']} | {c.get('category') or '-'} | {c.get('road_address') or ''} ({c.get('address') or '-'})" + (f" | {c['telephone']}" if c.get("telephone") else "") + (f" | 상태 {c['status']}" if c.get("status") not in (None, "ok") else "")
by = {}
for (c, o), v in pick.items(): by.setdefault(c, []).append((o, v))
n = max([int(pathlib.Path(f).stem[3:]) for f in glob.glob(str(A2 / "in_*.json"))] or [-1]) + 1; first = n; cur, keys, size = [], [], 0; reason = json.load(open(A2 / "reason.json")) if (A2 / "reason.json").exists() else {}
def flush():
    global cur, keys, size, n
    if cur: (A2 / f"in_{n:03d}.md").write_text("".join(cur)); json.dump(keys, open(A2 / f"in_{n:03d}.json", "w"), ensure_ascii=False); n += 1; cur, keys, size = [], [], 0
for code, L in by.items():
    p = S[code]; loc = (p.get("location") or {}).get("name"); sh = len(list((Z / "media" / code).glob("sheet_*.jpg"))); cap = p.get("caption") or ""
    o = [f"### {code} | @{p['handle']} | {p['date']} | {'영상' if p['media_type'] == 2 else '사진 ' + str(p['carousel_count'] or 1) + '장'}" + (f" | 위치 태그: {loc}" if loc else "") + (f" | 시트 {sh}장" if sh else ""), cap[:6000], ""]
    others = [r for (c, od), r in R.items() if c == code and od not in {q for q, _ in L} and r.get("picked")]
    if others: o.append("같은 글의 다른 장소: " + ", ".join(f"{r['name_as_written']}({' '.join((r['picked'].get('road_address') or r['picked'].get('address') or '').split()[:3])})" for r in others[:12]))
    ks = []
    for od, (why, x) in sorted(L, key=lambda z: z[0]):
        r = R[(code, od)]; C = more(r, x)
        o.append(f"[{od}] {r['name_as_written']}" + (f" (검색 {r['search_name']})" if r["search_name"] != r["name_as_written"] else "") + f" | 주소: {r.get('address_raw') or '-'} | 힌트: {r.get('hint') or '-'}" + (f" | 전화: {r['phone']}" if r.get("phone") else ""))
        o += [line(c) for c in C] or ["  후보 없음"]
        for m in (r.get("naver") or [])[:3]: o.append(f"  네이버 {m['name']} | {m.get('category') or '-'} | {m.get('road_address') or '-'} ({m.get('address') or '-'})")
        ks.append({"code": code, "order": od, "ids": [str(c["kakao_place_id"]) for c in C]}); reason[f"{code}:{od}"] = why
    b = "\n".join(o) + "\n\n"
    if size + len(b) > a.chars: flush()
    cur.append(b); keys += ks; size += len(b)
flush(); json.dump(reason, open(A2 / "reason.json", "w"), ensure_ascii=False); json.dump(U._cache, open(U.CACHE_F, "w"), ensure_ascii=False)
import collections; print(f"2차 칸 {len(pick)} {dict(collections.Counter(v[0] for v in pick.values()))} / 글 {len(by)} / 묶음 {first:03d}~{n - 1:03d}")
