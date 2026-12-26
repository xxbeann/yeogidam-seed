"""칸마다 어디까지 찾아봤는지, 글마다 사진을 다 봤는지 장부를 만들고, 빈틈이 있으면 오류로 끝난다(2026-12-25). 비운 칸은 카카오 API, 카카오맵 웹 화면, Google 을 모두 거쳐야 「없음」이 된다.
지점을 가를 단서가 없거나 끝난 행사처럼 찾을 필요가 없는 칸은 까닭을 적고 뺀다. 되살린 칸(app_cells.json)은 비웠으면 까닭을 data/app_blank.json({"code:order": 까닭})에 적거나 카카오맵 웹까지 거쳐야 하고, 국내인데 Google 로 붙인 칸도 카카오맵 웹을 거쳐야 한다. 장소 없음으로 뺀 글은 사진을 모두 훑은 기록(appimg/out_*.json)이 있어야 한다. 결과: data/ledger.json   사용 (seed/ 에서): python3 scripts/reco_ledger.py"""
from reco_env import KEYD, RR, RZ
import collections, glob, json, pathlib, re, sys
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; L = lambda n, d=None: json.load(open(D / n)) if (D / n).exists() else d
F = L("final.json"); cell = {f"{c}:{r['order']}": r for c, v in L("resolved.json").items() for r in v}; drop = L("drop_posts.json", {}); n = lambda s: re.sub(r"\s", "", s or "")
why = collections.defaultdict(str)
for f in glob.glob(str(D / "audit" / "out_*.json")) + glob.glob(str(D / "audit2" / "out_*.json")):
    for x in json.load(open(f)): why[f"{x['code']}:{x['order']}"] += " / " + (x.get("why") or "")
web = n("".join(open(f).read() for f in glob.glob(str(D / "screen" / "found_*.jsonl")) + glob.glob(str(D / "screen" / "todo_*.tsv")))); web_keys = {v.rstrip("b") for f in glob.glob(str(D / "screen" / "map_*.json")) for v in json.load(open(f)).values()} | set(re.findall(r"[\w-]{11}:\d+", "".join(open(f).read() for f in glob.glob(str(D / "screen" / "todo_*.tsv"))))); goo = n(" ".join(L("google_cache.json", {})))
SKIP = re.compile(r"지점을 가|가를 단서|가를 수 없|가릴 단서|끝났|끝난|전에 끝|체인 소개|DM 으로|트럭"); out = {}
for k, v in F.items():
    if v["id"] or k not in cell or k.split(":")[0] in drop or k in L("app_extra.json", {}): continue
    r = cell[k]; skip = bool(SKIP.search(why[k] + (v.get("why") or ""))); has = lambda t: n(r["search_name"]) in t or n(r["name_as_written"]) in t
    out[k] = {"name": r["name_as_written"], "skip": skip, "api_candidates": len(r.get("candidates") or []), "web": has(web) or k in web_keys, "google": has(goo), "why": why[k][:200]}
json.dump(out, open(D / "ledger.json", "w"), ensure_ascii=False, indent=1); need = {k: x for k, x in out.items() if not x["skip"]}; miss = [k for k, x in need.items() if not x["web"]]; missg = [k for k, x in need.items() if not x["google"]]
print("비운 칸", len(out), "/ 찾을 필요가 없는 칸", len(out) - len(need), "/ 카카오맵 웹을 안 본 칸", len(miss), "/ Google 을 안 본 칸", len(missg))
print("웹을 안 본 칸 가운데 카카오 API 후보가 있던 칸", sum(need[k]["api_candidates"] > 0 for k in miss), "/ 하나도 없던 칸", sum(need[k]["api_candidates"] == 0 for k in miss)); print("웹을 본 칸의 API 후보 있음과 없음", collections.Counter(x["api_candidates"] > 0 for x in need.values() if x["web"]))
# 되살린 칸과 해외 칸
A, GF, X, B = L("app_cells.json", {}), L("google_final.json", {}), L("app_extra.json", {}), L("app_blank.json", {}); bad = []; st = collections.Counter()
for k, x in A.items():
    if k.split(":")[0] in drop or k in X: st["붙임"] += k in X; continue
    v = GF.get(k)
    if v is None: bad.append((k, x["name"], "감사 결과 없음")); continue
    seen = n(x["search"]) in web or n(x["name"]) in web or k in web_keys; dom = not x["overseas"]
    if v["id"] and (v.get("provider") == "KAKAO" or not dom): st["붙임"] += 1
    elif v["id"]: st["국내 Google"] += 1; seen or bad.append((k, x["name"], "카카오맵 웹을 안 봄"))
    elif k in B: st["까닭을 적고 비움"] += 1
    elif dom and x["google"] is None: bad.append((k, x["name"], "비웠는데 Google 을 안 봄(reco_app_resolve.py blank)"))
    else: st["찾아보고 비움"] += 1; seen or not dom or bad.append((k, x["name"], "비웠는데 까닭도 웹 검색도 없음"))
print("되살린 칸", len(A), dict(st)); O2 = [f"{e['code']}:{x['order']}" for e in L("overseas.json", []) for x in e["places"] if f"{e['code']}:{x['order']}" not in GF]; print("해외 칸 가운데 감사 결과가 없는 칸", len(O2), O2[:5])
# 뺀 글은 사진을 다 봤는지
S = {r["shortcode"] for r in json.load(open(D.parent / "rounds" / RR / "seed_data.json"))["reels"]}; scan = {x["code"] for f in glob.glob(str(D / "appimg" / "out_*.json")) for x in json.load(open(f))}; cells = {k.split(":")[0] for k in list(F) + list(GF)}
nop = {l.split()[0] for f in glob.glob(str(D / "appcheck" / "in_*.md")) for l in [y[2:] for y in open(f).read().split("\n") if re.match(r"# [\w-]{11}$", y)]}; gap = sorted(nop - scan)
print("장소 없음으로 뺐던 글", len(nop), "/ 사진을 다 훑은 글", len(nop & scan), "/ 안 훑은 글", len(gap), gap[:10]); print("빈틈", len(bad) + len(miss) + len(missg) + len(gap) + len(O2)); [print("  ", *b) for b in bad[:30]]
sys.exit(1 if miss or missg or bad or gap or O2 else 0)
