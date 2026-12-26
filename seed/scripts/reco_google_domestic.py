"""카카오에 없어 비운 국내 칸을 앱의 국내 보조 검색(GoogleDomesticPlaceSearcher)처럼 Google 에서 한 번 더 찾는다(2026-12-25 사용자 결정 「앱 기준」).
앱 규칙: 「장소명 + 주소나 지역」으로 찾고, 한국 안의 가게나 시설만 보며, Google 이름과 글의 이름 가운데 하나가 다른 하나를 품을 때만 후보로 둔다. 지점을 가를 수 없거나 끝난 행사라 비운 칸은 찾지 않는다. 찾는 이름(search_name)이 맞는 결과가 나오면 다음 검색어는 묻지 않는다(2026-12-26, 두 회차 기록으로 되짚어 고른 104곳을 하나도 놓치지 않고 검색어가 1,122개에서 894개로 줄었다).
쓰는 것: data/google/dom_in_N.md   사용 (seed/ 에서): python3 scripts/reco_google_domestic.py [묶음 수]"""
from reco_env import KEYD, RR, RZ
import concurrent.futures as cf, glob, importlib.util, json, pathlib, re, sys, unicodedata
S = pathlib.Path(__file__).resolve().parent.parent; D = S / "zones" / RZ / "data"; src = open(S / "scripts" / "reco_google.py").read().split("\nif len(sys.argv) > 2")[0]
argv, sys.argv = sys.argv, ["reco_google.py"]; g = {"__file__": str(S / "scripts" / "reco_google.py")}; exec(compile(src, "reco_google.py", "exec"), g); sys.argv = argv; first, save, cache = g["first"], g["save"], g["cache"]
F = json.load(open(D / "final.json")); cell = {f"{c}:{r['order']}": r for c, v in json.load(open(D / "resolved.json")).items() for r in v}; posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}; drop = json.load(open(D / "drop_posts.json"))
why = {}
for f in sorted(glob.glob(str(D / "audit" / "out_*.json"))) + sorted(glob.glob(str(D / "audit2" / "out_*.json"))):
    for x in json.load(open(f)): k = f"{x['code']}:{x['order']}"; why[k] = (why.get(k, "") + " / " + (x.get("why") or "")).strip(" /")
SKIP = re.compile(r"지점을 가|가를 단서|가를 수 없|가릴 단서|끝났|끝난|전에 끝|체인 소개|DM 으로|트럭"); n = lambda s: re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", s or "").lower())
todo = [k for k, v in F.items() if not v["id"] and k in cell and k.split(":")[0] not in drop and not SKIP.search(why.get(k, "") + (v.get("why") or ""))]
def qs(k): r = cell[k]; loc = r.get("address_raw") or r.get("hint") or ""; return list(dict.fromkeys(" ".join(q.split()) for q in (f"{r['search_name']} {loc}", f"{r['name_as_written']} {loc}", f"{r['search_name']} {r.get('hint') or ''}")))
AREA = {"locality", "administrative_area_level_1", "administrative_area_level_2", "sublocality", "sublocality_level_1", "neighborhood"}
def good(x, ns):   # 한국 안의 가게나 시설이고 이름이 서로 품는다
    name = n(((x.get("displayName") or {}).get("text") or "").split(",")[0]); la, lo = x["location"]["latitude"], x["location"]["longitude"]
    return len(name) >= 2 and 33 < la < 38.7 and 124.5 < lo < 131.9 and any(a and (a in name or name in a) for a in ns) and not set(x.get("types") or []) & AREA
Q = list(dict.fromkeys(q for k in todo for q in qs(k))); print("비운 칸", sum(not v["id"] for v in F.values()), "/ 찾을 칸", len(todo), "/ 새 검색어 많아야", sum(q not in cache for q in Q), flush=True)
# 「고대점」처럼 지점 이름만 쓴 칸은 쓴 이름이 다른 가게와도 맞아서, 멈출지는 찾는 이름으로만 본다
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(lambda k: first(qs(k), lambda got: any(good(x, [n(cell[k]["search_name"])]) for x in got)), todo))
save(); hit = {}
for k in todo:
    r = cell[k]; ns = [n(r["name_as_written"]), n(r["search_name"])]; got = {}
    for q in qs(k):
        for x in cache.get(q) or []:
            if good(x, ns): got[x["id"]] = x
    if got: hit[k] = list(got.values())
N = int(argv[1]) if len(argv) > 1 else 2; codes = list(dict.fromkeys(k.split(":")[0] for k in hit)); per = -(-len(codes) // N)
for i in range(N):
    t = ""
    for c in codes[i * per:(i + 1) * per]:
        p = posts[c]; m = S / "zones" / RZ / "media" / c; t += f"\n# {c}  https://www.instagram.com/p/{c}/\n계정 {p['handle']} / 위치 태그 {(p.get('location') or {}).get('name')} / 사진 zones/{RZ}/media/{c} ({', '.join(sorted(x.name for x in m.glob('*.jpg') if x.name.startswith(('sheet', 'cover'))))})\n캡션:\n{(p.get('caption') or '').strip()[:1800]}\n"
        for k in [k for k in hit if k.startswith(c + ":")]: r = cell[k]; t += f"\n칸 {r['order']} 「{r['name_as_written']}」 / 글의 주소 {r.get('address_raw')} / 지역 {r.get('hint')} / 카카오로 비운 까닭: {why.get(k, '')[:260]}\n" + "".join(f"- {x['id']} | {(x.get('displayName') or {}).get('text')} | {x.get('formattedAddress')} | {x.get('primaryType')} | {'' if x.get('businessStatus') == 'OPERATIONAL' else x.get('businessStatus')}\n" for x in hit[k])
    (D / "google" / f"dom_in_{i}.md").write_text(t); print(i, len(codes[i * per:(i + 1) * per]), len(t))
print("후보가 나온 칸", len(hit), "글", len(codes))
