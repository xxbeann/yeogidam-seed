"""zones/_reco 사진 판독 결과(data/parsed_media/<code>.json)를 검사한다. 사용 (seed/ 에서): python3 scripts/reco_check_media.py NN [NN ...] | all"""
from reco_env import KEYD, RR, RZ
import glob, json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"
ids = sys.argv[1:]
if ids == ["all"]: ids = [f[-7:-5] for f in sorted(glob.glob(str(D / "media_in" / "batch_*.json")))]
errs = n = places = skipped = less = 0
for i in ids:
    for p in json.load(open(D / "media_in" / f"batch_{i}.json")):
        f = D / "parsed_media" / f"{p['code']}.json"; bad = []
        if not f.exists(): print("없음", i, p["code"]); errs += 1; continue
        e = json.load(open(f)); n += 1; P = e.get("places") or []; places += len(P)
        if e.get("code") != p["code"]: bad.append("code 가 다름")
        if e.get("relevant") and not P: bad.append("relevant 인데 장소가 없음")
        if not e.get("relevant"):
            skipped += 1
            if P or not e.get("skip_reason"): bad.append("relevant false 인데 places 가 있거나 skip_reason 이 없음")
        if [x.get("order") for x in P] != list(range(len(P))): bad.append("order 가 0부터 차례가 아님")
        for x in P:
            if not x.get("search_name") or not x.get("name_as_written") or x.get("from") not in ("image", "video", "caption", "location_tag", "usertag") or x.get("confidence") not in ("high", "medium", "low"): bad.append(f"장소 {x.get('order')} 의 이름, from, confidence 확인")
        miss = [s.split("/")[-1] for s in p["sheets"] if s.split("/")[-1] not in (e.get("media_read") or [])]
        if miss: bad.append(f"보지 않은 시트 {miss}")
        if bad: print("오류", i, p["code"], "; ".join(bad)); errs += 1
        if e.get("relevant") and p.get("expected") and len(P) < p["expected"]: less += 1; print("확인", i, p["code"], f"expected {p['expected']} / 읽음 {len(P)}")
print(f"오류 {errs} / 게시물 {n} / 장소 {places} / 뺌 {skipped} / 적게 읽음 {less}")
