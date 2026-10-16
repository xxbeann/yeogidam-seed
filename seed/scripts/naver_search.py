"""네이버 검색 API(공식 오픈 API)로 가게를 찾는다. 카카오맵에 없는 가게인지, 가게가 이전했는지 카카오만으로 가릴 수 없을 때 쓴다.
검색 API 는 2026-06-25 부터 네이버 클라우드 플랫폼의 NAVER API HUB 로 옮겨졌고, 개발자센터 신규 신청은 2026-07-31 에 끝났다.
키: seed/.env.local 의 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET(네이버 클라우드 콘솔 Services > Application Service > NAVER API HUB 에서
이용 신청 후 앱을 등록해 발급). 7월 이전에 개발자센터에서 받은 키를 쓰면 NAVER_API_LEGACY=1 을 함께 적는다(2027-06-30 까지).
환경 변수에 없으면 .env.local 에서 읽고, 키 값은 출력하지 않는다.
사용:
  python3 scripts/naver_search.py local "대합수제비 목동"      → 이름 | 분류 | 도로명 | 지번 | 전화 (지역 검색, 최대 5개)
  python3 scripts/naver_search.py blog "대합수제비 목동로 216"  → 날짜 | 제목 | 링크 (블로그 검색, 최대 10개, 이전이나 폐업 소식 확인용)
  python3 scripts/naver_search.py naver-list --zone gwangju --name addrcheck
      → data/region_audit/<이름>_naver.json 의 naver_query 를 지역 검색과 블로그 검색으로 찾아 <이름>_naver_results.json 에 쓴다
같은 요청은 /tmp/naver_search_cache.json(과 새 결과를 덧붙이는 .jsonl)에 저장해 다시 묻지 않는다. 여러 프로세스가 동시에 써도 깨지지 않게 줄 단위로 잠가서 덧붙인다.
"""
import json, os, re, sys, time, fcntl, pathlib, urllib.request, urllib.parse
SEED = pathlib.Path(__file__).resolve().parent.parent
CACHE = "/tmp/naver_search_cache.json"; CACHE_LOG = CACHE + "l"
def _load_cache():
    c = {}
    try: c = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    except Exception: c = {}   # 예전 방식(파일 전체 다시 쓰기)이 동시에 쓰다 깨진 파일이면 버린다
    if os.path.exists(CACHE_LOG):
        for line in open(CACHE_LOG):
            try: k, v = json.loads(line); c[k] = v
            except Exception: pass
    return c
_cache = _load_cache()
def _env():
    env = dict(os.environ)
    if (SEED / ".env.local").exists():
        for l in open(SEED / ".env.local"):
            if "=" in l and not l.lstrip().startswith("#"):
                k, v = l.strip().split("=", 1); env.setdefault(k, v.strip('"'))
    return env
def _keys():   # (주소, 헤더). API HUB 가 기본이고, NAVER_API_LEGACY=1 이면 개발자센터 주소와 헤더를 쓴다
    env = _env(); cid, sec = env.get("NAVER_CLIENT_ID"), env.get("NAVER_CLIENT_SECRET")
    if not (cid and sec): sys.exit("seed/.env.local 에 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET 이 없습니다.")
    if env.get("NAVER_API_LEGACY") == "1":
        return "https://openapi.naver.com/v1/search/{kind}.json", {"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec}
    return "https://naverapihub.apigw.ntruss.com/search/v1/{kind}", {"X-NCP-APIGW-API-KEY-ID": cid, "X-NCP-APIGW-API-KEY": sec}
def _strip(s): return re.sub(r"<[^>]+>", "", s or "").replace("&amp;", "&").replace("&quot;", '"').strip()
def _get(kind, query, display):
    key = f"{kind}:{display}:{query}"
    if key in _cache: return _cache[key]
    base, headers = _keys()
    req = urllib.request.Request(base.format(kind=kind) + "?" + urllib.parse.urlencode({"query": query, "display": display}), headers=headers)
    for i in range(3):
        try: items = json.load(urllib.request.urlopen(req, timeout=15)).get("items") or []; break
        except Exception: time.sleep(1.5 * (i + 1))
    else: return None
    time.sleep(0.12); _cache[key] = items
    with open(CACHE_LOG, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.write(json.dumps([key, items], ensure_ascii=False) + "\n")
    return items
def local(query):   # 지역 검색: 이름, 분류, 주소, 전화, 좌표(mapx, mapy 는 경도와 위도에 10^7 을 곱한 값)
    rows = _get("local", query, 5)
    return None if rows is None else [{"name": _strip(x.get("title")), "category": x.get("category"), "road_address": x.get("roadAddress") or None,
                                      "address": x.get("address") or None, "telephone": x.get("telephone") or None, "link": x.get("link") or None,
                                      "lat": int(x["mapy"]) / 1e7 if x.get("mapy") else None, "lng": int(x["mapx"]) / 1e7 if x.get("mapx") else None} for x in rows]
def blog(query):   # 블로그 검색: 제목, 날짜, 요약, 링크
    rows = _get("blog", query, 10)
    return None if rows is None else [{"title": _strip(x.get("title")), "date": x.get("postdate"), "summary": _strip(x.get("description"))[:160], "link": x.get("link")} for x in rows]

if __name__ == "__main__":
    if len(sys.argv) < 3: print(__doc__); sys.exit(1)
    if sys.argv[1] == "local":
        rows = local(sys.argv[2]) or []
        for r in rows: print(f"{r['name']} | {r['category'] or '-'} | {r['road_address'] or '-'} | {r['address'] or '-'} | {r['telephone'] or '-'}")
        if not rows: print("(결과 없음)")
    elif sys.argv[1] == "blog":
        rows = blog(sys.argv[2]) or []
        for r in rows: print(f"{r['date']} | {r['title']} | {r['link']}")
        if not rows: print("(결과 없음)")
    elif sys.argv[1] == "naver-list":
        args = dict(zip(sys.argv[2::2], sys.argv[3::2])); zone, name = args["--zone"], args["--name"]
        aud = SEED / "zones" / zone / "data" / "region_audit"; items = json.load(open(aud / f"{name}_naver.json"))
        for x in items:
            q = x.get("naver_query") or x.get("key") or x.get("name")
            x["naver_local"] = local(q); x["naver_blog"] = blog(q)
        json.dump(items, open(aud / f"{name}_naver_results.json", "w"), ensure_ascii=False, indent=1)
        print(f"{zone} {name}: 네이버로 찾은 건 {len(items)} → {name}_naver_results.json")
