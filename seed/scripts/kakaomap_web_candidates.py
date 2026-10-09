"""지역 어긋남 판정에서 drop(맞는 지점이 카카오 검색 API 후보에 없음)이 된 묶음을 카카오맵 웹 검색으로 다시 찾는다(TODO 1 방식).
사용: python3 scripts/kakaomap_web_candidates.py --zone gwangju  → data/region_audit/web_batch_NN.json(서브에이전트 판정용), web_candidates.json(전체)
웹 검색(search.map.kakao.com/mapsearch/map.daum)은 검색 API 에 아직 없는 새 가게도 돌려준다. "이름 지역", "이름" 두 번 찾아
게시물 지역(시, 군, 구) 주소인 후보만 남긴다. 좌표는 카카오 내부 좌표(WCONGNAMUL)라 반영할 때 위경도로 바꾼다.
"""
import json, glob, re, time, math, urllib.request, urllib.parse
from zonelib import ctx_from_args, _is_unit
ctx, a = ctx_from_args(need_round=False)
AUD = ctx.data / "region_audit"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
def web(q):
    u = "https://search.map.kakao.com/mapsearch/map.daum?" + urllib.parse.urlencode({"callback": "cb", "q": q, "msFlag": "A", "sort": "0"})
    req = urllib.request.Request(u, headers={"Referer": "https://map.kakao.com/", "User-Agent": UA})
    for _ in range(3):
        try:
            t = urllib.request.urlopen(req, timeout=20).read().decode("utf-8"); time.sleep(0.5)
            j = json.loads(t[t.index("(") + 1:t.rindex(")")])
            return [{"kakao_place_id": str(p["confirmid"]), "name": p.get("name"), "road_address": p.get("new_address") or None, "address": p.get("address") or None,
                     "category": " > ".join(x for x in (p.get("cate_name_depth1"), p.get("cate_name_depth2"), p.get("cate_name_depth3")) if x), "wx": p.get("x"), "wy": p.get("y"), "tel": p.get("tel") or None}
                    for p in (j.get("place") or [])]
        except Exception: time.sleep(2)
    return []
def has_token(addr, tok):
    toks = (addr or "").split()
    return any(_is_unit(t, tok) or _is_unit(t, re.sub(r"(시|군|구)$", "", tok)) for t in toks)

mm = {o["key"]: o for o in json.load(open(sorted(glob.glob(str(ctx.data / "region_mismatch-*.json")))[-1]))}
drops = [d for f in sorted(glob.glob(str(AUD / "decisions_*.json"))) for d in json.load(open(f)) if d["decision"] == "drop"]
out = []
for i, d in enumerate(drops, 1):
    o = mm.get(d["key"]); g = o and next((g for g in o["mismatch_groups"] if g["post_region"] == d["post_region"]), None)
    if not g: continue
    tok = d["post_region"].split()[-1]; seen, cands = set(), []
    for q in (f"{d['key']} {tok}", d["key"]):
        for c in web(q):
            if c["kakao_place_id"] in seen or c["kakao_place_id"] == o["picked"]["kakao_place_id"]: continue
            seen.add(c["kakao_place_id"])
            if has_token(f"{c['road_address'] or ''} {c['address'] or ''}", tok): cands.append(c)
    out.append({"key": d["key"], "post_region": d["post_region"], "drop_reason": d.get("reason"), "old_picked": o["picked"],
                "posts": g["posts"], "web_candidates": cands[:6]})
    if i % 50 == 0: print(f"  {i}/{len(drops)}", flush=True)
json.dump(out, open(AUD / "web_candidates.json", "w"), ensure_ascii=False, indent=1)
# 서브에이전트 판정용 묶음(후보가 있는 묶음만)
def short(a_): return (a_ or "").replace("전남광주통합특별시 ", "광주통합 ")
todo = [o for o in out if o["web_candidates"]]
size = 60; n = max(1, math.ceil(len(todo) / size))
for k in range(n):
    part = todo[k * size:(k + 1) * size]
    if not part: continue
    json.dump([{"key": o["key"], "post_region": o["post_region"], "old_picked": f"{o['old_picked']['name']} | {short(o['old_picked']['road_address'] or o['old_picked']['address'])}",
                "drop_reason": o["drop_reason"], "n_posts": len(o["posts"]),
                "posts": [{"sc": p["shortcode"], "addr": p["address_raw"], "hint": p["hint"], "cap": (p.get("caption") or "")[:170]} for p in o["posts"][:4]],
                "candidates": [f"{c['kakao_place_id']} {c['name']} | {short(c['road_address'] or c['address'])} | {(c['category'] or '').split(' > ')[-1]}" for c in o["web_candidates"]]}
               for o in part], open(AUD / f"web_batch_{k:02d}.json", "w"), ensure_ascii=False, indent=0)
print(f"{ctx.zone_id}: drop 묶음 {len(out)}, 웹 후보가 있는 묶음 {len(todo)} → web_batch {n}개")
