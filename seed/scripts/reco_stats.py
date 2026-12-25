"""zones/_reco 의 받은 글, 뺀 글과 까닭을 센다(캡션 파싱에 사진 판독 결과를 덮어쓴 값). 사용 (seed/ 에서): python3 scripts/reco_stats.py"""
from reco_env import KEYD, RR, RZ
import collections, csv, glob, json, pathlib, re
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"
full = json.load(open(D / "feed-bundle-1224.json")); sk = collections.Counter(s["why"] for s in json.load(open(D / "skipped.json")))
P = {e["code"]: e for f in sorted(glob.glob(str(D / "parsed" / "chunk_*.json"))) for e in json.load(open(f))}
for f in glob.glob(str(D / "parsed_media" / "*.json")): e = json.load(open(f)); P[e["code"]] = {**P.get(e["code"], {}), **e, "need_media": False}
R = [("DM 으로만 알려 줌", r"DM"), ("가게 이름을 끝내 알 수 없음", r"(이름|상호).{0,14}(없|알 수)|캡션과 화면에 없"), ("이미 끝났거나 오늘 끝나는 행사, 팝업", r"끝난|끝나|종료|지난|까지\)"),
     ("행사, 공연, 이벤트 공지", r"행사|콘서트|공연|축제|이벤트|팝업|공지|예매|일정"), ("뉴스, 소식", r"뉴스|소식|목격|현장|이슈|발표|기사"),
     ("상품, 브랜드 광고", r"상품|브랜드|메뉴|광고|할인|체인|프랜차이즈|편의점|쇼핑|제품|협찬|배달|홍보|굿즈|앱|온라인"), ("레시피, 유머, 인사", r"레시피|유머|일상|밈|인사|공감|잡담")]
X = [e for e in P.values() if not e["relevant"]]; G = collections.Counter(next((n for n, r in R if re.search(r, e.get("skip_reason") or "")), "그 밖") for e in X)
ok = [e for e in P.values() if e["relevant"]]
print(f"계정 {len(full)} / 받은 글 {sum(map(len, full.values()))} / 중복 {dict(sk)} / 분류한 글 {len(P)} / 장소 글 {len(ok)}(사진 더 볼 것 {sum(bool(e.get('need_media')) for e in ok)}, 해외 {sum(bool(e['overseas']) for e in ok)}) / 장소 {sum(len(e['places']) for e in ok)} / 제외 {len(X)}")
for n, c in G.most_common(): print(f"  {n}: {c}")
