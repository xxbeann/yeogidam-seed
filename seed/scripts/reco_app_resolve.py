"""앱 기준으로 다시 읽어 나온 칸(data/appcheck/out_*.json, data/appimg/dec_*.json)을 찾는다. 국내는 카카오 API(usershare_resolve.resolve) → 카카오맵 웹 화면(data/screen/todo_8N.tsv 를 만들고 found_8N.jsonl 을 읽음) → Google, 해외는 Google 이다.
쓰는 것: data/app_cells.json({"code:order": {name, search, addr, hint, overseas, kakao: [...], web: [...], google: [...]}}). 칸 번호는 100 부터라 앞선 칸과 겹치지 않는다. 고르는 일은 감사가 한다.
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/reco_app_resolve.py"""
from reco_env import KEYD, RR, RZ
import concurrent.futures as cf, glob, json, os, pathlib, re, sys
os.environ["USERSHARE_ZONE"] = RZ; os.environ["USERSHARE_ALL_TYPES"] = "1"
import usershare_resolve as U
S = pathlib.Path(__file__).resolve().parent.parent; D = S / "zones" / RZ / "data"; posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}
argv, sys.argv = sys.argv, ["reco_google.py"]; g = {"__file__": str(S / "scripts" / "reco_google.py")}; exec(compile(open(S / "scripts" / "reco_google.py").read().split("\nif len(sys.argv) > 2")[0], "g", "exec"), g); sys.argv = argv; ask, cache = g["ask"], g["cache"]
cells = {}; DROP = json.load(open(D / "app_drop.json"))   # 기준에 맞지 않아 뺀 글과 까닭
for f in sorted(glob.glob(str(D / "appcheck" / "out_*.json"))) + sorted(glob.glob(str(D / "appimg" / "dec_*.json"))):
    for x in json.load(open(f)):
        if x["code"] in DROP: continue
        for p in x["places"]:
            k = f"{x['code']}:{100 + sum(1 for y in cells if y.startswith(x['code'] + ':'))}"
            if any(y.startswith(x["code"] + ":") and U.nnorm(v["name"]) == U.nnorm(p["name_as_written"]) for y, v in cells.items()): continue
            cells[k] = {"name": p["name_as_written"], "search": p["search_name"], "addr": p.get("address_raw"), "hint": p.get("hint"), "overseas": bool(p.get("overseas")), "confidence": p.get("confidence"), "from": p.get("from"), "why": x.get("why"), "_p": p}
web = {}
for f in glob.glob(str(D / "screen" / "found_*.jsonl")):
    for l in open(f):
        if l.strip(): x = json.loads(l); web[x["q"]] = x["rows"]
U.web_search = lambda q: []
def one(k):
    c = cells[k]; p = c.pop("_p"); loc = c["addr"] or c["hint"] or ""
    if not c["overseas"]:
        r = U.resolve({**p, "phone": p.get("phone"), "order": 0}, posts.get(k.split(":")[0], {})); c["method"] = r["method"]
        cand = ([r["picked"]] if r.get("picked") else []) + (r.get("candidates") or []); seen = set()
        c["kakao"] = [{x: y.get(x) for x in ("kakao_place_id", "name", "category", "road_address", "address", "telephone")} for y in cand if y and not (y["kakao_place_id"] in seen or seen.add(y["kakao_place_id"]))][:8]
        h = [w for w in re.split(r"[\s,]+", loc) if re.search(r"(군|구|동|역|로|길|읍|면|리)$", w)]; c["q"] = f"{c['search']} {h[-1] if h else ''}".strip(); c["web"] = web.get(c["q"])
    qs = list(dict.fromkeys(" ".join(q.split()) for q in (f"{c['search']} {loc}", f"{c['name']} {loc}", f"{c['search']} {c['hint'] or ''}"))); [ask(q) for q in qs]; got = {}
    for q in qs: [got.setdefault(x["id"], x) for x in cache.get(q) or []]
    c["google"] = [{"id": i, "name": (x.get("displayName") or {}).get("text"), "address": x.get("formattedAddress"), "type": x.get("primaryType"), "status": x.get("businessStatus")} for i, x in got.items()][:8]
with cf.ThreadPoolExecutor(6) as ex: list(ex.map(one, list(cells)))
json.dump(cache, open(D / "google_cache.json", "w"), ensure_ascii=False); json.dump(U._cache, open(U.CACHE_F, "w"), ensure_ascii=False); json.dump(cells, open(D / "app_cells.json", "w"), ensure_ascii=False, indent=1)
todo = list(dict.fromkeys((c["q"], c["name"], c["addr"] or c["hint"] or "") for c in cells.values() if not c["overseas"] and c["web"] is None))
n = 80 + len(glob.glob(str(D / "screen" / "found_8*.jsonl")))
if todo: (D / "screen" / f"todo_{n}.tsv").write_text("id\tquery\tname\taddress_or_region\n" + "\n".join(f"{i}\t" + "\t".join(t) for i, t in enumerate(todo)) + "\n")
print("칸", len(cells), "/ 국내", sum(not c["overseas"] for c in cells.values()), "/ 카카오 후보 있음", sum(bool(c.get("kakao")) for c in cells.values()), "/ Google 후보 있음", sum(bool(c["google"]) for c in cells.values()), f"/ 카카오맵 웹에서 찾을 것 {len(todo)} (todo_{n}.tsv)")
