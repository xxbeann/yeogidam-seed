"""zones/_reco 에 붙일 장소의 카카오맵 상세(panel3)를 읽어 둔다. 영업 상태, 지금 이름과 주소, 영업시간, 메뉴를 감사와 시드 파일에 쓴다.
읽기와 규칙은 kakaomap_place_info.py 그대로다(2초 간격, 막히면 멈춤). 응답 시간 초과만 쉬었다 다시 읽고, 받은 JSON 은 data/panel3/ 에 두어 이어서 돈다.
사용 (seed/ 에서): python3 scripts/reco_details.py <id 목록 파일>   → data/details.jsonl
"""
from reco_env import KEYD, RR, RZ
import json, pathlib, socket, sys, time, urllib.error
import kakaomap_place_info as K
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; OUT = D / "details.jsonl"
have = {json.loads(l)["kakao_place_id"] for l in open(OUT)} if OUT.exists() else set()
ids = [x for x in dict.fromkeys(open(sys.argv[1]).read().split()) if x not in have]; print("읽을 장소", len(ids), "이미 읽음", len(have), flush=True)
with open(OUT, "a") as f:
    for i, k in enumerate(ids, 1):
        for t in range(5):
            try: d = K.fetch(k, D / "panel3"); break
            except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e: print("다시", k, type(e).__name__, flush=True); time.sleep(20 * (t + 1))
        else: sys.exit("응답이 없어 멈춤")
        s = d.get("summary") or {}; a = s.get("address") or {}; p = s.get("point") or {}
        try: info = K.place_info(d)
        except Exception as e: info = {"error": f"{type(e).__name__}: {e}"}
        f.write(json.dumps({"kakao_place_id": k, "found": d.get("_status") != 404 and bool(s), "name": s.get("name"), "status": s.get("status"), "road": a.get("road"), "jibun": a.get("jibun"), "disp": a.get("disp"), "lat": p.get("lat"), "lon": p.get("lon"),
                            "category": [v for k2, v in sorted((s.get("category") or {}).items()) if k2.startswith("name")], **info}, ensure_ascii=False) + "\n"); f.flush()
        if i % 200 == 0: print(i, flush=True)
print("끝", flush=True)
