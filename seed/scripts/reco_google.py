"""zones/_reco 의 해외 칸(data/overseas.json)을 Google Places API 텍스트 검색으로 찾아 후보를 모은다(2026-12-25 사용자가 해외를 뺀 까닭을 물어 넣기로 고침, decisions.md 「해외 장소」).
같은 검색어는 한 번만 묻고(감사가 -q 로 다시 찾은 것도 google_cache.json 에 남긴다), 이름이 맞는 결과가 나오면 다음 검색어는 묻지 않는다. 고르는 일은 감사(GOOGLE.md)가 한다. 키는 ../data-migration/local.env 의 GOOGLE_PLACES_API_KEY 를 읽으며 찍지 않는다.
쓰는 것: data/google_candidates.json(git 제외), data/google/in_N.md   사용 (seed/ 에서): python3 scripts/reco_google.py [묶음 수]"""
from reco_env import KEYD, RR, RZ
import concurrent.futures as cf, fcntl, json, os, pathlib, re, sys, threading, time, unicodedata, urllib.error, urllib.request
import google_usage
S = pathlib.Path(__file__).resolve().parent.parent; D = S / "zones" / RZ / "data"; G = D / "google"; G.mkdir(exist_ok=True)
key = os.environ.get("GOOGLE_PLACES_API_KEY") or next(l.split("=", 1)[1].strip().strip("\"'") for l in open(S.parent / "data-migration" / "local.env") if l.startswith("GOOGLE_PLACES_API_KEY="))
MASK = ",".join("places." + x for x in "id displayName formattedAddress location primaryType types businessStatus googleMapsUri".split()); CF = D / "google_cache.json"; cache = json.load(open(CF)) if CF.exists() else {}
GAP = float(os.environ.get("GOOGLE_GAP", "1.3")); LF = KEYD / "google.last"; _n = [0]; _lock = threading.Lock(); _asking = {}
nn = lambda t: re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", t or "").lower())
def save():   # 여러 감사가 한꺼번에 돌아도 서로의 기록을 지우지 않게, 잠그고 파일에 있는 것과 합쳐 쓴다(2026-12-26)
    with open(KEYD / "google.cache.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX); old = json.load(open(CF)) if CF.exists() else {}; new = {**old, **dict(cache)}
        if new != old: t = KEYD / "google_cache.tmp"; t.write_text(json.dumps(new, ensure_ascii=False)); os.replace(t, CF)
def first(qs, ok):   # 차례로 묻다가 맞는 결과가 나오면 멈춘다. 이미 받아 둔 검색어는 다시 묻지 않는다
    for q in qs:
        ask(q)
        if ok(cache.get(q) or []): return
def seek(qs, search, name):   # 해외 칸. 이름이 겹치는 곳이 나오거나, 현지어로 찾아 결과가 있으면 멈춘다
    first(qs, lambda got: any(a and b and (a in b or b in a) for a in (nn(search), nn(name)) for b in (nn((x.get("displayName") or {}).get("text")) for x in got)) or (bool(got) and not re.search(r"[가-힣]", search)))
def slow():   # 운영 앱이 같은 프로젝트의 분당 한도를 나눠 쓰므로 모든 프로세스를 합쳐 1분에 45번쯤만 묻는다(2026-12-25 에 다섯 갈래로 물어 분당 한도에 걸렸다). 50번마다 받은 것을 저장한다
    with _lock, open(LF, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX); fh.seek(0); t = float(fh.read() or 0); w = GAP - (time.time() - t); w > 0 and time.sleep(w); fh.seek(0); fh.truncate(); fh.write(str(time.time())); fh.flush(); _n[0] += 1
        if _n[0] % 50 == 0: save()
def ask(q):   # 같은 검색어를 두 갈래가 동시에 묻지 않게 검색어마다 잠근다
    with _asking.setdefault(q, threading.Lock()): q in cache or _ask(q)
def _ask(q):
    slow()
    r = urllib.request.Request("https://places.googleapis.com/v1/places:searchText", data=json.dumps({"textQuery": q, "languageCode": "ko", "pageSize": 6}).encode(), headers={"Content-Type": "application/json", "X-Goog-Api-Key": key, "X-Goog-FieldMask": MASK})
    for t in range(3):
        try: google_usage.take("search")   # 다시 묻는 요청까지 센다. 결제 보고서를 읽지 않았거나 한 달 한도에 닿거나 2026-12-31 까지면 멈춘다
        except SystemExit: save(); raise
        try: cache[q] = json.load(urllib.request.urlopen(r, timeout=20)).get("places") or []; return
        except urllib.error.HTTPError as e:
            if e.code == 429 and t < 2: time.sleep(65); continue
            if e.code in (400, 401, 403, 429): save(); raise SystemExit(f"Places API {e.code}: {e.read().decode('utf-8', 'replace')[:200].replace(key, '***')}")
            time.sleep(2 * (t + 1))
        except Exception: time.sleep(2 * (t + 1))
if len(sys.argv) > 2 and sys.argv[1] == "-q":   # 감사가 검색어를 바꿔 다시 찾을 때: python3 scripts/reco_google.py -q "검색어" ["검색어" ...]
    try:
        for q in sys.argv[2:]: ask(q); print("#", q, "" if q in cache else "(받지 못함)"); [print("-", x["id"], "|", (x.get("displayName") or {}).get("text"), "|", x.get("formattedAddress"), "|", x.get("primaryType"), "|", "" if x.get("businessStatus") == "OPERATIONAL" else x.get("businessStatus")) for x in cache.get(q) or []]
    finally: save()
    sys.exit()
O = json.load(open(D / "overseas.json")); posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}
def queries(p): a, h = p.get("address_raw") or "", p.get("hint") or ""; return [q for q in dict.fromkeys(" ".join(x.split()) for x in (f"{p['search_name']} {h}", f"{p['name_as_written']} {h}", f"{p['search_name']} {a}" if a else "")) if q.strip()]
Q = list(dict.fromkeys(q for o in O for p in o["places"] for q in queries(p))); print("검색어", len(Q), "새로 물을 것 많아야", sum(q not in cache for q in Q), flush=True)
with cf.ThreadPoolExecutor(5) as ex: list(ex.map(lambda p: seek(queries(p), p["search_name"], p["name_as_written"]), [p for o in O for p in o["places"]]))
save(); C = {}
for o in O:
    for p in o["places"]:
        got = {}
        for q in queries(p): [got.setdefault(x["id"], x) for x in cache.get(q) or []]
        C[f"{o['code']}:{p['order']}"] = [{"id": i, "name": (x.get("displayName") or {}).get("text"), "address": x.get("formattedAddress"), "type": x.get("primaryType"), "types": (x.get("types") or [])[:5], "status": x.get("businessStatus"), "lat": x["location"]["latitude"], "lng": x["location"]["longitude"]} for i, x in got.items()]
json.dump(C, open(D / "google_candidates.json", "w"), ensure_ascii=False, indent=0); n = int(sys.argv[1]) if len(sys.argv) > 1 else 4; B = [[] for _ in range(n)]; w = [0] * n
for o in sorted(O, key=lambda o: -len(o["places"])): i = w.index(min(w)); B[i].append(o); w[i] += len(o["places"]) + 1
for i, b in enumerate(B):
    t = ""
    for o in b:
        c = o["code"]; p = posts[c]; m = S / "zones" / RZ / "media" / c
        t += f"\n# {c}  https://www.instagram.com/p/{c}/\n계정 {p['handle']} / 위치 태그 {(p.get('location') or {}).get('name')} / 사진 zones/{RZ}/media/{c} ({', '.join(sorted(x.name for x in m.glob('*.jpg') if x.name.startswith(('sheet', 'cover'))))})\n캡션:\n{(p.get('caption') or '').strip()}\n"
        for x in o["places"]:
            t += f"\n칸 {x['order']} 「{x['name_as_written']}」 / 찾은 이름 {x['search_name']} / 글의 주소 {x.get('address_raw')} / 지역 {x.get('hint')}\n" + ("".join(f"- {y['id']} | {y['name']} | {y['address']} | {y['type']} | {'' if y['status'] == 'OPERATIONAL' else y['status']}\n" for y in C[f"{c}:{x['order']}"]) or "- 후보 없음\n")
    (G / f"in_{i}.md").write_text(t); print(f"in_{i}", len(b), "글", sum(len(o["places"]) for o in b), "칸", len(t))
print("칸", len(C), "/ 후보 없는 칸", [k for k, v in C.items() if not v])
