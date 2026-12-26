"""kakao_resolve.py 의 확정 규칙을 고친 뒤, 예전에 틀리게 붙었던 사례로 결과를 확인한다(카카오 REST 와 카카오맵 상세를 실제로 부른다).
카카오맵 웹 검색은 2026-12-25 부터 막혀 kakao_resolve.py 에서 껐다. 웹 검색으로만 찾던 가게는 기대한 번호 대신 미확정으로 나올 수 있고, 틀린 곳을 고르지 않았는지만 본다.
사용: KAKAO_REST_API_KEY=... python3 scripts/resolve_regression.py
사례는 2026-10-10 지점 정정, 골든셋 검증, 목록 게시물 점검, 주소 거리 점검에서 나온 것이다. expect 가 None 이면 틀린 곳을 고르지 않고 미확정으로 남아야 한다.
"""
import sys, json, os, re, time, math, glob, urllib.request, urllib.parse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from zonelib import Ctx, place_key, in_region
from kakaomap_web import detail as web_detail
CASES = {
    "busan": [("미술공방", ["부산 중구 부평동1가 30-46"], "", "1076693211"),          # 예전: 같은 이름 공방(음식점 아님)
              ("녹아웃", [], "부산진구", None),                                   # 예전: 창원 복싱장. 실제 가게는 넉아웃(이름 오타)
              ("공장", ["부산 부산진구 전포대로246번길 13-8 1층"], "부산진구", "1725790687"),   # 예전: 농심 부산공장
              ("산마루", ["부산 남구 수영로266번길 6"], "", "16349409")],           # 예전: 양산 산마루
    "gwangju": [("김금자숯불갈비", ["광주 북구 연양로81번길 42"], "북구", "980900276"),  # 예전: 같은 구의 동림점
                ("스시바다", [], "북구", "1200361290"),
                ("여백", ["광주 동구 필문대로205번길 47"], "동구", "94144516"),      # 예전: 광산구 꽃집 여백식물
                ("명품한우", ["광주 북구 하서로 372"], "북구", None),                # 예전: 캡션 주소를 보지 않고 고른 해남 대동명품한우
                ("모토이시", ["광주 광산구 수완로 70 1층"], "광산구", "2094918527")],  # 예전: 송정역 게시물 주소로 고른 송정점을 수완지구 게시물에도 붙임
}
src = (pathlib.Path(__file__).parent / "kakao_resolve.py").read_text()
body = src[src.index('KEY = os.environ.get("KAKAO_REST_API_KEY")'):src.index('reg = json.load(open(ctx.d("place_registry")))')]
fails = 0
for z, cases in CASES.items():
    ns = {"ctx": Ctx(z), "json": json, "os": os, "re": re, "time": time, "math": math, "glob": glob, "urllib": urllib, "place_key": place_key, "in_region": in_region,
          "web_detail": web_detail}
    exec(body, ns)
    for name, addrs, region, expect in cases:
        pick, how, _ = ns["resolve"]({"search_name": name, "addresses": addrs, "region": region})
        got = (pick or {}).get("kakao_place_id")
        ok = got == expect; fails += not ok
        print(f"{'통과' if ok else '실패'} {z} {name}: {got} {(pick or {}).get('name')} [{how}] (기대 {expect})")
print("모두 통과" if not fails else f"실패 {fails}건"); sys.exit(1 if fails else 0)
