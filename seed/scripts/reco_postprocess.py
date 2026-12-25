"""zones/_reco 파싱 결과의 빈 힌트를 채운다(postprocess_chunks.py 의 상권 힌트 채우기와 같은 단계). 주소도 힌트도 없는 장소에 게시물의 위치 태그 이름을 옮겨 적는다.
위치 태그가 도시나 나라뿐이면(Seoul, Korea) 도시 이름을 한국어로 적는다. 표본 대조에서 위치 태그를 옮기지 않아 지점을 못 가린 글(긴자료코 신사역)이 나와 더했다(2026-12-25).
사용 (seed/ 에서): python3 scripts/reco_postprocess.py [--dry-run]
"""
from reco_env import KEYD, RR, RZ
import glob, json, pathlib, re, sys
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; dry = "--dry-run" in sys.argv
CITY = {"seoul": "서울", "busan": "부산", "daegu": "대구", "incheon": "인천", "gwangju": "광주", "daejeon": "대전", "ulsan": "울산", "jeju": "제주", "suwon": "수원", "gangneung": "강릉"}
S = {p["code"]: p for f in glob.glob(str(D / "chunks" / "*.json")) for p in json.load(open(f))}
def tag(code):
    n = ((S.get(code) or {}).get("location") or {}).get("name")
    if not n: return None
    ko = " ".join(re.findall(r"[가-힣][가-힣0-9]*", n))
    return ko or next((v for k, v in CITY.items() if re.search(rf"\b{k}\b", n, re.I)), None)
n = 0; over = {pathlib.Path(f).stem for f in glob.glob(str(D / "parsed_media" / "*.json"))}
def fill(e):
    global n; ch = False
    if not e.get("relevant") or e.get("overseas"): return False
    for p in e.get("places") or []:
        if p.get("address_raw") or p.get("hint") or p.get("overseas"): continue
        t = tag(e["code"])
        if t and t != p["search_name"] and t not in ("캐리비안 베이",): p["hint"] = t; n += 1; ch = True; print(e["code"], p["search_name"], "→", t)
    return ch
for f in sorted(glob.glob(str(D / "parsed" / "chunk_*.json"))):
    d = json.load(open(f)); ch = [fill(e) for e in d if e["code"] not in over]
    if any(ch) and not dry: json.dump(d, open(f, "w"), ensure_ascii=False, indent=1)
for f in sorted(glob.glob(str(D / "parsed_media" / "*.json"))):
    e = json.load(open(f))
    if fill(e) and not dry: json.dump(e, open(f, "w"), ensure_ascii=False, indent=1)
print("채운 힌트", n)
