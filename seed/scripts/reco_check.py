"""zones/_reco 캡션 파싱 결과(data/parsed/chunk_NN.json)가 입력과 맞는지 검사한다. 지어낸 이름을 찾으려고 캡션, 위치 태그, 계정 태그에 없는 이름도 알려 준다.
사용 (seed/ 에서): python3 scripts/reco_check.py NN [NN ...] | all
"""
from reco_env import KEYD, RR, RZ
import glob, json, pathlib, re, sys
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"
ids = sys.argv[1:]
if ids == ["all"]: ids = [f[-7:-5] for f in sorted(glob.glob(str(D / "chunks" / "chunk_*.json")))]
n = lambda s: re.sub(r"[^0-9a-z가-힣ぁ-んァ-ヶ一-龥]", "", (s or "").lower())
tot = {"posts": 0, "relevant": 0, "need_media": 0, "overseas": 0, "places": 0}; errs = warns = 0
for i in ids:
    f = D / "parsed" / f"chunk_{i}.json"
    if not f.exists(): print(i, "아직 없음"); errs += 1; continue
    src = json.load(open(D / "chunks" / f"chunk_{i}.json")); out = json.load(open(f))
    if [e.get("code") for e in out] != [p["code"] for p in src]: print(i, "오류: 게시물 목록이나 순서가 다름", len(src), len(out), "빠짐", [p["code"] for p in src if p["code"] not in {e.get("code") for e in out}][:5]); errs += 1; continue
    for p, e in zip(src, out):
        bad = []
        for k in ("relevant", "need_media", "overseas", "places", "skip_reason"):
            if k not in e: bad.append(f"{k} 없음")
        if not e.get("relevant") and (e.get("places") or not e.get("skip_reason") or e.get("need_media")): bad.append("relevant false 인데 places 나 need_media 가 있거나 skip_reason 이 없음")
        if e.get("relevant") and not e.get("places") and not e.get("need_media"): bad.append("장소도 need_media 도 없음")
        if [x.get("order") for x in e.get("places") or []] != list(range(len(e.get("places") or []))): bad.append("order 가 0부터 차례가 아님")
        text = n(p.get("caption")) + n(json.dumps(p.get("location"), ensure_ascii=False)) + n(json.dumps(p.get("usertags"), ensure_ascii=False)) + n(json.dumps(p.get("coauthors"), ensure_ascii=False))
        for x in e.get("places") or []:
            if not x.get("search_name") or not x.get("from"): bad.append("search_name 이나 from 이 빔")
            if n(x.get("name_as_written")) not in text: print("확인", i, p["code"], "본문에 없는 이름:", x.get("name_as_written")); warns += 1
            if x.get("address_raw") and n(x["address_raw"]) not in text: print("확인", i, p["code"], "본문에 없는 주소:", x["address_raw"]); warns += 1
        if bad: print("오류", i, p["code"], "; ".join(bad)); errs += 1
        tot["posts"] += 1; tot["places"] += len(e.get("places") or [])
        for k in ("relevant", "need_media", "overseas"): tot[k] += bool(e.get(k))
print(f"오류 {errs} / 확인 {warns} /", tot)
