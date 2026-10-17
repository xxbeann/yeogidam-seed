"""카카오맵 웹 상세에서 온 장소(지번에 시도가 없고 도로명에 층이 붙음)를 카카오 검색 API 꼴로 맞춘다(시드 파일, Spring 이 만든 장소와 같은 꼴).
검색 API 에서 이름과 좌표로 같은 장소 번호를 찾아 그 값을 쓰고, 못 찾으면 지번 앞에 도로명의 시도와 시군구를 붙이고 도로명에서 층과 호를 뺀다.
usershare_build.py, userpartial_build.py 가 쓴다. KAKAO_REST_API_KEY 가 없으면 검색 API 없이 앞뒤만 고친다.
"""
import json, os, re, time, urllib.parse, urllib.request

KEY = os.environ.get("KAKAO_REST_API_KEY")
SIDO = ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주")
_cache, _cache_path = {}, None

def use_cache(path):   # usershare_resolve.py 와 같은 zone 캐시 파일을 쓴다
    global _cache, _cache_path
    _cache_path = str(path); _cache = json.load(open(path)) if os.path.exists(path) else {}
def save_cache():
    if _cache_path: json.dump(_cache, open(_cache_path, "w"), ensure_ascii=False)
def api_doc(pid, name, lat, lon):
    if not KEY: return None
    k = "search/keyword.json?" + urllib.parse.urlencode({"query": name, "x": lon, "y": lat, "radius": 300, "size": 15, "sort": "accuracy"})
    if k not in _cache:
        try:
            req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{k}", headers={"Authorization": f"KakaoAK {KEY}"})
            _cache[k] = json.load(urllib.request.urlopen(req, timeout=15)).get("documents", []); time.sleep(0.2)
        except Exception: return None
    return next((d for d in _cache[k] if str(d["id"]) == str(pid)), None)
def strip_floor(road):   # "운중로146번길 15-4 1층" → "운중로146번길 15-4"
    t = (road or "").split()
    for i in range(1, len(t)):
        if re.fullmatch(r"\d+(-\d+)?", t[i]) and re.search(r"(로|길)$", t[i - 1]): return " ".join(t[:i + 1])
    return road
def api_form(p):
    if not p.get("address") or p["address"].startswith(SIDO): return p
    d = api_doc(p["kakao_place_id"], p["name"], p["latitude"], p["longitude"])
    if d: return {**p, "name": d["place_name"], "category": d.get("category_name") or p.get("category"), "road_address": d.get("road_address_name") or None,
                  "address": d.get("address_name") or None, "latitude": float(d["y"]), "longitude": float(d["x"]), "telephone": d.get("phone") or p.get("telephone")}
    region = [t for t in (p.get("road_address") or "").split()[:3] if t in SIDO or re.search(r"(시|도|군|구)$", t)]
    return {**p, "road_address": strip_floor(p.get("road_address")), "address": " ".join(region + [p["address"]]) if region else p["address"]}
