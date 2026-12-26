"""Google 장소의 두 감사(data/google/out_N, out2_N, dom_out_N, dom_out2_N, app 은 app_out_N, app_out2_N)를 합친다. 같으면 정하고, 다르면 data/google/conflict.json 에 모아 본 세션이 정해 data/google/overrides.json({"code:order": {"id", "why"}})에 적는다.
둘 가운데 하나라도 low 이면 비운다(틀린 핀이 빈칸보다 나쁘다). 빠진 곳(missing)은 두 감사가 모두 찾았거나 하나가 high 로 찾은 것만 넣는다.
쓰는 것: data/google_final.json({"code:order": {id, name, country, by}})   사용 (seed/ 에서): python3 scripts/reco_google_merge.py"""
from reco_env import KEYD, RR, RZ
import collections, glob, json, pathlib, re
G = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data" / "google"; O = json.load(open(G / "overrides.json")) if (G / "overrides.json").exists() else {}
n = lambda s: re.sub(r"[\W_]", "", (s or "").lower())
def load(p):
    r = {}
    for f in sorted(glob.glob(str(G / p)), key=lambda f: int(re.search(r"(\d+)\.json$", f).group(1))):   # 번호 순서로 읽어 다시 감사한 칸은 뒤 묶음의 판정을 쓴다
        for x in json.load(open(f)): r[f"{x['code']}:{x['order']}" if x.get("order") is not None else f"{x['code']}:m:{x['id'] or n(x.get('missing'))}"] = x
    return r
F, J, c = {}, [], collections.Counter()
for a, b in (("out_[0-9]*.json", "out2_*.json"), ("dom_out_*.json", "dom_out2_*.json"), ("app_out_*.json", "app_out2_*.json")):
    one, two = load(a), load(b); ready = {x.split(":")[0] for x in two}
    for k in sorted(set(one) | set(two)):
        x, y = one.get(k), two.get(k)
        if k in O: F[k] = {"provider": O[k].get("provider") or ("KAKAO" if (O[k]["id"] or "").isdigit() else "GOOGLE"), "id": O[k]["id"], "name": (x or y or {}).get("name"), "country": (x or y or {}).get("country"), "by": "정함", "why": O[k]["why"]}; c["정함"] += 1; continue
        if ":m:" in k:
            v = x or y
            if v["id"] and (x and y or v["sure"] == "high"): F[k] = {"id": v["id"], "name": v.get("name"), "country": v.get("country"), "by": "빠진 곳", "missing": v.get("missing")}; c["빠진 곳"] += 1
            elif v["id"]: J.append((k, x, y))
            continue
        if not y or not x: c["2차 기다림" if x else "1차 없음"] += 1; continue
        if x["id"] == y["id"]: F[k] = {"id": None if "low" in (x["sure"], y["sure"]) else x["id"], "name": x.get("name"), "country": x.get("country"), "by": "두 감사가 같음", "provider": x.get("provider") or "GOOGLE"}; c["같음"] += 1
        else: J.append((k, x, y))
json.dump(F, open(G.parent / "google_final.json", "w"), ensure_ascii=False, indent=1); json.dump([{"k": k, "one": x, "two": y} for k, x, y in J], open(G / "conflict.json", "w"), ensure_ascii=False, indent=1)
print(dict(c), "/ 붙인 칸", sum(bool(v["id"]) for v in F.values()), "/ 엇갈림", len(J)); s = lambda v: v and (v["id"] and v["id"][:12], v.get("name"), v["sure"], v["why"][:110])
for k, x, y in J: print(k, (x or y).get("missing") or "", "\n   1차", s(x), "\n   2차", s(y))
