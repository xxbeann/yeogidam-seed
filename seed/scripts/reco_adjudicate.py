"""1차 감사(data/audit)와 2차 감사(data/audit2)를 합친다. 두 판정이 같으면 정하고, 엇갈리면 data/adjudicate.json 에 모아 본 세션이 사진과 상세까지 보고 정한다.
- 2차를 거치지 않은 칸(1차 맞음, 확신 high)은 1차 제안을 쓴다.
- 1차가 후보에 없어 비우며 까닭에 적은 장소 번호를 2차도 골랐으면 같은 판정으로 본다. 2차 확신이 low 이면 비운다(틀린 핀이 빈칸보다 나쁘다).
- 일부러 섞은 칸은 1차 판정을 쓰지 않고, 2차가 원래 제안을 골랐으면 정하고 아니면 엇갈림으로 둔다.
- data/final_overrides.json({"code:order": {"id": 번호 또는 null, "why": ...}})은 본 세션과 사용자가 정한 값이라 가장 먼저 쓴다.
- data/extra_places.json 은 감사가 찾은 빠진 곳이고 글의 마지막 칸 뒤에 붙인다.
쓰는 것: data/final.json({"code:order": {"id", "by", "why"}}), data/adjudicate.json   사용 (seed/ 에서): python3 scripts/reco_adjudicate.py
"""
import collections, glob, json, pathlib, re
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / "_reco" / "data"; KF = pathlib.Path.home() / ".cache" / "yeogidam-reco" / "key.json"
T = json.load(open(KF)); R = {f"{c}:{r['order']}": r for c, v in json.load(open(D / "resolved.json")).items() for r in v}
O = json.load(open(D / "final_overrides.json")) if (D / "final_overrides.json").exists() else {}
one = {f"{x['code']}:{x['order']}": x for f in sorted(glob.glob(str(D / "audit" / "out_*.json"))) for x in json.load(open(f))}
two = {f"{x['code']}:{x['order']}": x for f in sorted(glob.glob(str(D / "audit2" / "out_*.json"))) for x in json.load(open(f))}
asked = {f"{x['code']}:{x['order']}" for f in glob.glob(str(D / "audit2" / "in_*.json")) for x in json.load(open(f))}
S = lambda v: None if v in (None, "", "null") else str(v)
F, J, how = {}, [], collections.Counter()
for k, x in one.items():
    r = R.get(k)
    if not r: continue
    pk = S((r.get("picked") or {}).get("kakao_place_id")); a = {"ok": pk, "replace": S(x.get("id")), "none": None}[x["v"]]; y = two.get(k)
    def put(i, by, why=None): F[k] = {"id": i, "by": by, "why": why}; how[by] += 1
    if k in O: put(S(O[k]["id"]), "정함", O[k].get("why")); continue
    if k in T:
        if y is None: how["2차 기다림"] += 1; continue
        if S(y["id"]) == str(T[k]["true"]) and y["sure"] != "low": put(S(y["id"]), "섞은 칸(원래 제안과 2차가 같음)")
        else: J.append((k, "섞은 칸", str(T[k]["true"]), None, y))
        continue
    if y is None:
        if k in asked: how["2차 기다림"] += 1; continue
        if x["v"] == "ok" and x["sure"] == "high": put(a, "1차 high"); continue
        how["2차 필요"] += 1; continue
    b = S(y["id"])
    if a == b: put(None if y["sure"] == "low" and x["sure"] != "high" else b, "두 판정이 같음"); continue
    if a is None and b and b in re.findall(r"\d{6,}", x.get("why") or "") and y["sure"] != "low": put(b, "두 판정이 같음(1차 까닭의 번호)"); continue
    if y["sure"] == "low" and a is None: put(None, "비움(2차 low)"); continue
    J.append((k, "엇갈림", a, x, y))
# 같은 행사는 모든 글에서 같은 카카오 행사로 맞춘다(decisions.md 2026-11-09). 칸 이름이 행사 이름일 때만 바꾸고, 장소 이름(DDP, 광화문)이 적힌 칸은 그대로 둔다
EV = [(r"광화문\s*(광장\s*)?(크리스마스\s*)?마켓", "382215473"), (r"서울라이트\s*광화문|광화문\s*미디어\s*(아트|파사드)", "382327531"), (r"빛초롱", "672786381"), (r"서울라이트\s*(DDP|ddp|동대문)", "2023337616"), (r"로맨틱\s*한강", "1673945989"), (r"포켓몬\s*트리", "953664305")]
for k, v in F.items():
    if k not in R or k in O: continue
    for p, i in EV:
        if re.search(p, R[k]["name_as_written"]) and v["id"] != i: F[k] = {"id": i, "by": "행사 통일", "why": "같은 행사는 같은 번호로 맞춤"}; how["행사 통일"] += 1
for x in json.load(open(D / "extra_places.json")) if (D / "extra_places.json").exists() else []:   # 감사가 글에서 찾은 빠진 곳. 순서는 글의 마지막 칸 뒤
    n = max([int(k.split(":")[1]) for k in list(R) + list(F) if k.split(":")[0] == x["code"]] or [-1]) + 1; F[f"{x['code']}:{n}"] = {"id": x["id"], "by": "빠진 곳", "why": x["why"], "name": x["name_as_written"]}; how["빠진 곳"] += 1
json.dump(F, open(D / "final.json", "w"), ensure_ascii=False, indent=0)
json.dump([{"k": k, "kind": t, "first": a, "first_why": (x or {}).get("why"), "first_sure": (x or {}).get("sure"), "second": S(y["id"]), "second_sure": y["sure"], "second_why": y["why"], "name": R[k]["name_as_written"], "addr": R[k].get("address_raw") or R[k].get("hint")} for k, t, a, x, y in J], open(D / "adjudicate.json", "w"), ensure_ascii=False, indent=1)
print(f"정한 칸 {len(F)}(장소 있음 {sum(bool(v['id']) for v in F.values())}) / 본 세션이 볼 칸 {len(J)} /", dict(how))
