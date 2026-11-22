"""성공 게시물 검사(연결 감사) 1단계: 장소 이름과 그 장소 주소의 구, 동, 길 이름이 캡션에 함께 나오는 연결은 코드로 맞음 처리하고, 나머지는 Sonnet 이 본다.
여러 도시에 있는 지역 낱말(중구, 서구, 신사 등)만으로 맞은 연결은 넘기지 않고, Sonnet 은 게시물을 모두 읽어 빠진 가게도 적는다.
사용: python3 prefilter.py [묶음 수, 기본 4]   (seed-data 14차 la14/prefilter.py 를 회차 설정으로 바꾼 본보기)"""
import json, re, sys, unicodedata, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
d = json.load(open(rc.WORK_AUDIT / "media.json"))
TOP = {"서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주", "전남광주통합특별시", "강원특별자치도", "전북특별자치도", "제주특별자치도", "세종특별자치시"}
# 여러 도시에 같은 이름이 있는 구, 동, 길(1차에서 올드하우스가 대전 중구 캡션에 서울 중구 장소로 넘어갔다)
AMBIG = {"중구", "동구", "서구", "남구", "북구", "강서구", "강서", "신사", "신사동", "중앙", "중앙동", "중앙로", "중동", "남동", "북동", "서동", "동동",
         "신촌", "송정", "송도", "봉명", "용산", "신평", "장전", "대연", "범어", "수성", "남산", "역전", "시장", "본동", "신동", "구로", "문화", "평화", "대학로"}
def norm(s): return re.sub(r"[\s\W_]+", "", unicodedata.normalize("NFKC", s or "").lower())
BR = re.compile(r"(?:\s|^)(\S*?(?:본점|직영점|지점|\d*호점|점))$")
def base_name(name):
    n = re.sub(r"\(.*?\)", "", name or "").strip()
    m = BR.search(n)
    return n[:m.start(1)].strip() if m and n[:m.start(1)].strip() else n
def region_tokens(p):
    toks = set()
    for addr in (p.get("landLotAddress"), p.get("roadAddress")):
        for w in (addr or "").split():
            if w in TOP or re.sub(r"(특별자치시|특별자치도|특별시|광역시)$", "", w) in TOP or re.fullmatch(r"[\d\-]+", w) or re.search(r"\d+-\d+$|^\d", w): continue
            if re.search(r"(시|군|구|읍|면|동|리|가|로|길)$", w) and len(w) >= 2:
                toks.add(w)
                s = re.sub(r"(특별시|광역시|시|군|구|읍|면|동|리)$", "", w)
                s = re.sub(r"\d+가$", "", s)
                if len(s) >= 2 and s not in TOP: toks.add(s)   # 「서울특별시」, 「대전광역시」는 도시 이름이라 단서로 보지 않는다
                r = re.sub(r"\d+.*$", "", w)          # 「도산대로51길」 → 「도산대로」
                if len(r) >= 3: toks.add(r)
    return toks - AMBIG
def name_hit(p, cap_raw, cap_n):
    full, base = norm(p["name"]), norm(base_name(p["name"]))
    for n in {full, base}:
        if not n: continue
        if len(n) <= 2: continue   # 한두 글자 이름(키, 산호, 광명, 페즈)은 코드로 넘기지 않고 Sonnet 이 본다(2차에서 바꿈)
        if n in cap_n: return True
    return False
# 코드가 맞다고 넘기면 안 되는 연결(round.json linkaudit.force, 본 세션이 캡션을 보고 고름)과 새 제보 게시물의 모든 연결은 Sonnet 에 넘긴다.
LA = rc.CFG.get("linkaudit", {})
REPORT_MEDIA = set(LA.get("report_media", []))
FORCE = set(LA.get("force", [])) | {p["linkId"] for m in d["media"] if m["mediaId"] in REPORT_MEDIA for p in m["places"]}
auto, todo, hits = [], [], {}
for m in d["media"]:
    cap = m["caption"] or ""; cap_n = norm(cap)
    for p in m["places"]:
        hit_n = name_hit(p, cap, cap_n); toks = [t for t in region_tokens(p) if t in cap]; hit_r = bool(toks)
        if p["linkId"] in FORCE: hit_r = False
        (auto if hit_n and hit_r else todo).append((m["mediaId"], p["linkId"], hit_n, hit_r))
        hits[p["linkId"]] = toks
print("links", len(auto) + len(todo), "| auto same", len(auto), "| to Sonnet", len(todo))
print("todo by name/region hit:", collections.Counter((h, r) for _, _, h, r in todo))
todo_set = {lid for _, lid, _, _ in todo}
print("media with todo", len({mid for mid, _, _, _ in todo}))
items = []
for m in sorted(d["media"], key=lambda m: m["mediaId"]):
    items.append({"mediaId": m["mediaId"], "shortcode": m["shortcode"], "caption": m["caption"],
                  "places": [{"linkId": p["linkId"], "placeId": p["placeId"], "order": p["order"], "name": p["name"], "category": p.get("category"),
                              "roadAddress": p.get("roadAddress"), "landLotAddress": p.get("landLotAddress"), "mapProvider": p.get("mapProvider"), "countryCode": p.get("countryCode"), "check": p["linkId"] in todo_set} for p in m["places"]]})
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4
w = [len(i["caption"] or "") + 150 * len(i["places"]) for i in items]; cap = sum(w) / N
chunks, cur, size = [], [], 0
for it, wi in zip(items, w):
    if cur and size + wi > cap and len(chunks) < N - 1: chunks.append(cur); cur, size = [], 0
    cur.append(it); size += wi
chunks.append(cur)
(HERE / "chunks").mkdir(exist_ok=True); (HERE / "out").mkdir(exist_ok=True)
for f in (HERE / "chunks").glob("*.json"): f.unlink()
for i, ch in enumerate(chunks, 1):
    json.dump({"chunk": i, "items": ch}, open(HERE / "chunks" / f"chunk_{i:02d}.json", "w"), ensure_ascii=False, indent=1)
    print(f"chunk_{i:02d}: media {len(ch)}, links to check {sum(p['check'] for x in ch for p in x['places'])}, caption chars {sum(len(x['caption'] or '') for x in ch)}")
json.dump({"auto_same": [lid for _, lid, _, _ in auto], "region_hits": {lid: hits[lid] for _, lid, _, _ in auto}}, open(HERE / "auto_same.json", "w"), ensure_ascii=False, indent=1)
