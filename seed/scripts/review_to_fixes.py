"""서브에이전트 판정 파일을 apply_manual_fixes.py 가 읽는 정정 목록(<이름>_fixes.json)으로 바꾼다.
게시물 판정(<이름>_review_NN.json: keep, replace, drop, naver)과 이름 묶음 판정(<이름>_decisions_NN.json: match, none, naver)을 모두 받는다.
naver 판정(카카오로 정하지 못해 네이버 검색 API 로 확인할 것)은 정정에 넣지 않고 <이름>_naver.json 에 모은다.
한 게시물에서 같은 옛 장소를 다른 이름이나 다른 주소 줄도 쓰고 있으면(양화옥 세 지점이 모두 대연동 양화옥 하나에 붙은 목록처럼) 옛 장소를 지우지 않는다.
이때 replace 는 add 로, drop 은 건너뛰기로 바꾸고, 같은 옛 장소를 바꾸는 판정이 여럿이면 첫 번째만 replace 로 두고 나머지는 add 로 바꾼다.
사용: python3 scripts/review_to_fixes.py --zone gwangju --name addrcheck → data/region_audit/addrcheck_fixes.json, addrcheck_naver.json
"""
import json, glob, collections
from zonelib import ctx_from_args, place_key
from addrlib import pick_for
def extra(ap): ap.add_argument("--name", required=True, help="판정 파일 이름 앞부분(addrcheck, unres2 같은)")
ctx, a = ctx_from_args(extra, need_round=False)
AUD = ctx.data / "region_audit"
reviews = [x for f in sorted(glob.glob(str(AUD / f"{a.name}_review_*.json"))) for x in json.load(open(f))]
# 게시물마다 옛 장소를 쓰는 파싱 줄 수(이름과 주소가 다른 줄)와, 그 가운데 판정에 올라온 줄 수
uses = collections.Counter()
if reviews:
    res = ctx.load_resolved(); parse = {}
    for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
        for sc, pls in json.load(open(f)).items(): parse.setdefault(sc, pls)
    for sc in {x["shortcode"] for x in reviews}:
        seen = set()
        for p in parse.get(sc, []):
            if (p["search_name"], p.get("address_raw")) in seen: continue
            seen.add((p["search_name"], p.get("address_raw")))
            e = res.get(place_key(p["search_name"], ctx.region_of(p.get("address_raw"), p.get("hint")))) or res.get(p["search_name"])
            pk = pick_for(e, p.get("address_raw"))
            if isinstance(pk, dict): uses[(sc, pk["kakao_place_id"])] += 1
judged = collections.Counter((x["shortcode"], str(x["old"])) for x in reviews)
kept = {(x["shortcode"], str(x["old"])) for x in reviews if x.get("decision") == "keep"}
needed = {k for k in judged if uses[k] > judged[k] or k in kept}   # 판정에 오르지 않은 다른 줄이나 keep 판정이 옛 장소를 쓴다
fixes, naver, st, moved = [], [], collections.Counter(), set()
for x in reviews:
    d = x.get("decision"); st[d] += 1; k = (x["shortcode"], str(x["old"]))
    if d == "replace" and x.get("new"):
        op = "add" if k in needed or k in moved else "replace"; moved.add(k)
        fixes.append({"shortcode": x["shortcode"], "op": op, "old": str(x["old"]) if op == "replace" else None, "new": str(x["new"]), "key": x.get("key"), "reason": x.get("reason")})
        if op == "add": st["replace→add"] += 1
    elif d == "drop":
        if k in needed or k in moved: st["drop 건너뜀(다른 줄이 씀)"] += 1; continue
        fixes.append({"shortcode": x["shortcode"], "op": "drop", "old": str(x["old"]), "key": x.get("key"), "reason": x.get("reason")}); moved.add(k)
    elif d == "naver": naver.append(x)
for f in sorted(glob.glob(str(AUD / f"{a.name}_decisions_*.json"))):
    for x in json.load(open(f)):
        d = x.get("decision"); st[d] += 1
        if d == "match" and x.get("kakao_place_id"):
            for sc in x.get("posts") or []:
                fixes.append({"shortcode": sc, "op": "add", "new": str(x["kakao_place_id"]), "key": x.get("name"), "reason": x.get("reason")})
        elif d == "naver": naver.append(x)
json.dump(fixes, open(AUD / f"{a.name}_fixes.json", "w"), ensure_ascii=False, indent=1)
json.dump(naver, open(AUD / f"{a.name}_naver.json", "w"), ensure_ascii=False, indent=1)
print(f"{ctx.zone_id} {a.name}: 판정 {dict(st)} → 정정 {dict(collections.Counter(x['op'] for x in fixes))}, 네이버 확인 {len(naver)}")
