"""카카오맵 웹 검색과 장소 상세(브라우저 없이). 검색 API(dapi)에 없는 새 가게, 이전한 가게를 확인할 때 쓴다.
사용:
  python3 scripts/kakaomap_web.py search "밍차이 일산"          → ID | 이름 | 도로명 | 지번 | 분류 | 전화 (최대 10줄)
  python3 scripts/kakaomap_web.py search "밍차이" --near 킨텍스로   (주소에 그 말이 든 후보만)
  python3 scripts/kakaomap_web.py detail 1242414909              → 이름, 영업 상태, 분류, 주소, 위경도, 전화, 정보 갱신일
2026-12-25 부터 search 는 쓸 수 없다. 옛 주소(search.map.kakao.com)는 404 이고, 화면이 쓰는 새 주소(map.kakao.com/api/v1/mapsearch/map)는 스크립트 접속을 403 「Restricted User Agent」로 거부한다. 우회하지 않고 카카오 로컬 API 와 네이버 검색 API(scripts/naver_search.py)로 찾는다.
두 API 로도 못 찾은 곳만 크롬에서 https://map.kakao.com/?q=<이름 도로명> 을 사람이 보듯 열어 결과의 이름, 주소, 상세보기 번호를 읽는다(2026-12-25 사용자 결정, 차단 화면이 나오면 멈춘다).
응답을 받지 못하면 빈 결과로 저장하지 않고 오류를 낸다(실패가 「없는 가게」로 남지 않게).
요청 사이에 0.7초를 쉬고, 같은 요청은 /tmp/kakaomap_web_cache.json(과 새 결과를 덧붙이는 .jsonl)에 저장해 다시 묻지 않는다.
"""
import json, sys, time, os, fcntl, urllib.request, urllib.parse
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
CACHE = "/tmp/kakaomap_web_cache.json"; CACHE_LOG = CACHE + "l"   # 새 결과는 줄 단위로 덧붙인다(큰 JSON 을 요청마다 다시 쓰면 느리다)
_mem = None
def _load():
    global _mem
    if _mem is None:
        _mem = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
        if os.path.exists(CACHE_LOG):
            for line in open(CACHE_LOG):
                try: k, v = json.loads(line); _mem[k] = v
                except Exception: pass
    return _mem
def _cache(key, fn):
    m = _load()
    if key in m: return m[key]
    v = fn(); time.sleep(0.7)
    m[key] = v
    with open(CACHE_LOG, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.write(json.dumps([key, v], ensure_ascii=False) + "\n")
    return v
def _get(url, headers):
    for i in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, **headers}), timeout=20).read().decode("utf-8")
        except Exception: time.sleep(2 * (i + 1))
    return ""
def search(q):
    def fn():
        t = _get("https://search.map.kakao.com/mapsearch/map.daum?" + urllib.parse.urlencode({"callback": "cb", "q": q, "msFlag": "A", "sort": "0"}), {"Referer": "https://map.kakao.com/"})
        if "(" not in t: raise RuntimeError("카카오맵 웹 검색이 응답하지 않음(위 설명)")
        j = json.loads(t[t.index("(") + 1:t.rindex(")")])
        return [{"kakao_place_id": str(p["confirmid"]), "name": p.get("name"), "road_address": p.get("new_address") or None, "address": p.get("address") or None,
                 "category": " > ".join(x for x in (p.get("cate_name_depth1"), p.get("cate_name_depth2"), p.get("cate_name_depth3")) if x), "tel": p.get("tel") or None,
                 "wx": p.get("x"), "wy": p.get("y")} for p in (j.get("place") or [])]
    return _cache("s:" + q, fn)
def detail(pid):
    def fn():
        t = _get(f"https://place-api.map.kakao.com/places/panel3/{pid}", {"pf": "web", "Referer": "https://place.map.kakao.com/"})
        if not t: raise RuntimeError(f"카카오맵 상세 {pid} 를 받지 못함")
        s = (json.loads(t).get("summary") or {})
        ad = s.get("address") or {}; pt = s.get("point") or {}; cat = s.get("category") or {}
        return {"kakao_place_id": str(s.get("confirm_id") or pid), "name": s.get("name"), "status": s.get("status"),
                "category": " > ".join(x for x in (cat.get("name1"), cat.get("name2"), cat.get("name3")) if x) or cat.get("name"),
                "road_address": ad.get("road"), "jibun": ad.get("jibun"), "disp": ad.get("disp"), "lat": pt.get("lat"), "lon": pt.get("lon"),
                "tel": ((s.get("phone_numbers") or [{}])[0] or {}).get("tel"), "updated_at": (s.get("meta") or {}).get("updated_at")}
    return _cache("d:" + str(pid), fn)
if __name__ == "__main__":
    if len(sys.argv) < 3: print(__doc__); sys.exit(1)
    if sys.argv[1] == "search":
        near = sys.argv[sys.argv.index("--near") + 1] if "--near" in sys.argv else None
        rows = [r for r in search(sys.argv[2]) if not near or near in f"{r['road_address'] or ''} {r['address'] or ''}"][:10]
        for r in rows: print(f"{r['kakao_place_id']} | {r['name']} | {r['road_address'] or '-'} | {r['address'] or '-'} | {r['category'] or '-'} | {r['tel'] or '-'}")
        if not rows: print("(결과 없음)")
    elif sys.argv[1] == "detail":
        d = detail(sys.argv[2]); print(json.dumps(d, ensure_ascii=False) if d else "(결과 없음)")
