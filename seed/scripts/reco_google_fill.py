"""고른 Google 장소(data/google_final.json) 가운데 값이 없는 것을 Places API 상세로 받아 data/google_details.json(git 제외)에 둔다. 국내 장소는 같은 자리(150m)의 카카오 장소에 같은 이름이 있는지 찾아 알려 준다(있으면 카카오를 쓴다).
사용 (seed/ 에서): KAKAO_REST_API_KEY=... python3 scripts/reco_google_fill.py"""
from reco_env import KEYD, RR, RZ
import concurrent.futures as cf, json, os, pathlib, re, time, urllib.parse, urllib.request
import google_usage
import addrlib
S = pathlib.Path(__file__).resolve().parent.parent; D = S / "zones" / RZ / "data"; key = next(l.split("=", 1)[1].strip().strip("\"'") for l in open(S.parent / "data-migration" / "local.env") if l.startswith("GOOGLE_PLACES_API_KEY="))
F = {**json.load(open(D / "google_final.json")), **(json.load(open(D / "app_extra.json")) if (D / "app_extra.json").exists() else {})}; C = {x["id"]: x for v in json.load(open(D / "google_cache.json")).values() for x in v}; P = D / "google_details.json"; H = json.load(open(P)) if P.exists() else {}
def get(i):
    r = urllib.request.Request(f"https://places.googleapis.com/v1/places/{urllib.parse.quote(i, safe='')}?languageCode=ko", headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": "id,displayName,formattedAddress,location,primaryType,types,businessStatus"})
    google_usage.take("details")   # 한 달 한도를 저장소 장부로 센다
    try: H[i] = json.load(urllib.request.urlopen(r, timeout=20))
    except Exception as e: print("받지 못함", i, type(e).__name__, getattr(e, "code", ""))
todo = sorted({v["id"] for v in F.values() if v["id"] and v.get("provider", "GOOGLE") == "GOOGLE" and v["id"] not in C and v["id"] not in H})
for i in todo: get(i); time.sleep(0.8)   # 운영 앱과 분당 한도를 나눠 쓰므로 천천히 받는다
json.dump(H, open(P, "w"), ensure_ascii=False); V = {**C, **H}; print("받은 값", len(todo), "/ 문 닫음", [(k, V[v["id"]]["displayName"]["text"], V[v["id"]]["businessStatus"]) for k, v in F.items() if v["id"] in V and V[v["id"]].get("businessStatus") not in ("OPERATIONAL", None)])
n = lambda s: re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower()); final = json.load(open(D / "final.json"))
def dom(k):
    x = V[F[k]["id"]]; nm = x["displayName"]["text"].split(",")[0]; la, lo = x["location"]["latitude"], x["location"]["longitude"]
    if not (33 < la < 38.7 and 124.5 < lo < 131.9): return None
    hit = {d["id"]: (d["id"], d["place_name"], d["road_address_name"] or d["address_name"], d["category_name"].split(" > ")[-1]) for q in dict.fromkeys([nm, nm.split()[0]]) for d in addrlib._rest("search/keyword.json", query=q, x=lo, y=la, radius=150, size=5) or [] if n(d["place_name"]) and (n(d["place_name"]) in n(nm) or n(nm) in n(d["place_name"]))}
    return k, nm, x.get("formattedAddress"), list(hit.values())
ks = [k for k, v in F.items() if v["id"] in V and v.get("by") and not (final.get(k) or {}).get("id")]
with cf.ThreadPoolExecutor(6) as ex: R = [r for r in ex.map(dom, ks) if r]
print("국내 Google 장소", len(R)); [print(k, nm, "|", ad, "=>", h[:3]) for k, nm, ad, h in R if h]
