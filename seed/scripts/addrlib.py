"""캡션 주소 도우미: 주소 다듬기, 도로명(없으면 동과 지번) 낱말 뽑기, 카카오 주소 검색으로 좌표 구하기(/tmp 캐시).
addr_distance_check.py(적재 전 주소 거리 점검), kakao_resolve.py(캡션 주소에서 먼 후보 거르기, 주소가 다른 게시물끼리 확정 결과 나누기),
build_seed.py(게시물 주소에 맞는 확정 결과 고르기)가 쓴다. 좌표를 구할 때만 KAKAO_REST_API_KEY 가 필요하다.
"""
import json, os, re, math, time, urllib.request, urllib.parse
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)(?![\d가])")   # "한강로3가 40-412" 같은 동 이름은 도로명이 아니다
LOT = re.compile(r"([가-힣0-9]+(?:동|가|리|읍|면))\s+(산?\d+(?:-\d+)?)")
ADDR_TOK = re.compile(r"^(서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주|전남광주|[가-힣]+(?:특별시|광역시|특별자치시|특별자치도|도|시|군|구|읍|면|동|리|가))$")
CITY_TOK = re.compile(r"^(서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주|전남광주|[가-힣]+(?:특별시|광역시|특별자치시|특별자치도|도|시|군))$")
CITIES = set("서울 부산 대구 인천 광주 대전 울산 세종 제주 서귀포 수원 성남 고양 용인 부천 안산 안양 남양주 화성 평택 의정부 시흥 파주 김포 광명 하남 구리 오산 군포 의왕 이천 양주 동두천 과천 춘천 원주 강릉 속초 동해 삼척 청주 충주 제천 천안 아산 공주 보령 서산 당진 논산 전주 군산 익산 정읍 남원 김제 고창 부안 목포 여수 순천 나주 광양 담양 곡성 구례 고흥 보성 화순 장흥 강진 해남 영암 무안 함평 영광 장성 완도 진도 신안 포항 경주 김천 안동 구미 영주 영천 상주 문경 경산 칠곡 청도 창원 진주 통영 사천 김해 밀양 거제 양산 의령 함안 창녕 고성 남해 하동 산청 함양 거창 합천 기장 해운대 서면 전포 광안리 송정 남포 동래 첨단 상무 수완 동명 양림 충장".split())   # 시, 군 이름과 큰 동네 이름(가게 이름에 붙은 지역 낱말을 뗄 때, 위치 태그가 지역 이름인지 볼 때 쓴다)
GEO_CACHE = "/tmp/kakao_geocode_cache.json"
_geo = None

def norm_addr(addr):   # "시청로 20번길 13" → "시청로20번길 13", "한강대로 15길 19" → "한강대로15길 19", "임방울대로801번길38" → "임방울대로801번길 38", "211층" → "21 1층"
    s = re.sub(r"[‐‑‒–—―]", "-", addr or "")
    s = re.sub(r"([가-힣A-Za-z0-9](?:로|길))\s*(\d+)\s*((?:번)?[가-힣]?길)(?![가-힣])", r"\1\2\3", s)
    s = re.sub(r"(\d)\s+길", r"\1길", s)
    s = re.sub(r"((?:번)?[가-힣]?길)(\d)", r"\1 \2", s)
    s = re.sub(r"(\d)([1-9])층", r"\1 \2층", s)
    return re.sub(r"\s+", " ", s).strip()

def addr_token(addr):   # (정규식 매치, "도로명 번지" 또는 "동 지번"), 없으면 (None, None)
    s = norm_addr(addr); m = STREET.search(s)
    if m: return m, f"{m.group(1)} {m.group(2)}"
    l = LOT.search(s)
    return (l, f"{l.group(1)} {l.group(2)}") if l else (None, None)

def geo_queries(addr, linked_addr=None):   # 주소 낱말(시, 도, 군, 구, 동)과 도로명, 번지만 남긴 꼴. 시나 도가 없으면 붙은 장소의 시와 구를 앞에 붙인 꼴을 먼저 묻는다
    s = norm_addr(addr); m, tok = addr_token(addr)
    if not m: return []
    head = [t for t in s[:m.start()].split() if ADDR_TOK.match(t)][-3:]
    q = " ".join(head + [tok]); lhead = " ".join((linked_addr or "").split()[:2])
    qs = [q] if head and CITY_TOK.match(head[0]) else []
    return list(dict.fromkeys(qs + ([f"{lhead} {tok}"] if lhead else []) + [q]))

def _rest(path, **q):   # 요청이 실패하면 세 번까지 다시 묻고, 그래도 안 되면 None(빈 결과 [] 와 구분해 캐시에 남기지 않는다)
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?" + urllib.parse.urlencode(q), headers={"Authorization": f"KakaoAK {os.environ['KAKAO_REST_API_KEY']}"})
    for i in range(3):
        try: j = json.load(urllib.request.urlopen(req, timeout=15)); time.sleep(0.15); return j.get("documents") or []
        except Exception: time.sleep(1.5 * (i + 1))
    return None

def _coords1(q, wcong):
    global _geo
    if _geo is None: _geo = json.load(open(GEO_CACHE)) if os.path.exists(GEO_CACHE) else {}
    v = _geo.get(q)
    if q not in _geo:
        d = _rest("search/address.json", query=q, size=1)
        if d is None: return None
        v = [float(d[0]["y"]), float(d[0]["x"]), None, None] if d else None
        _geo[q] = v
    if v and wcong and v[2] is None:   # 카카오맵 웹 후보 좌표는 WCONG(미터의 2.5배)라서 필요할 때 바꿔 둔다
        w = _rest("geo/transcoord.json", x=v[1], y=v[0], input_coord="WGS84", output_coord="WCONGNAMUL")
        if w: v[2], v[3] = float(w[0]["x"]), float(w[0]["y"])
    return v

def coords(addr, linked_addr=None, wcong=False):   # 캡션 주소 → [위도, 경도, WCONG x, WCONG y], 못 구하면 None
    for q in geo_queries(addr, linked_addr):
        v = _coords1(q, wcong)
        if v: return v
    return None

def save_cache():
    if _geo is not None: json.dump(_geo, open(GEO_CACHE, "w"), ensure_ascii=False)

def dist_m(la1, lo1, la2, lo2):
    p = math.pi / 180; h = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))

def pick_for(entry, address_raw):   # 확정 결과에서 이 게시물 주소에 맞는 장소. 주소가 다른 게시물끼리 나눠 정한 by_address 가 있으면 그 주소 것을 쓴다
    if not entry: return None
    ba = entry.get("by_address")
    if ba:
        tok = addr_token(address_raw)[1]
        if tok in ba: return ba[tok].get("picked")
    return entry.get("picked")
