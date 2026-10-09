"""감사 판정(audit_decisions{suffix}_*.json)을 kakao_resolved.json 에 반영. replace 의 id 가 후보에 없으면 카카오 검색으로 문서를 찾아 채운다.
사용: KAKAO_REST_API_KEY=... python3 scripts/apply_audit.py --zone gwangju --round 04-tierC
"""
import json, os, re, time, glob, urllib.request, urllib.parse
from zonelib import ctx_from_args
ctx, a = ctx_from_args()
KEY = os.environ["KAKAO_REST_API_KEY"]; res = ctx.load_resolved()
def api(q):
    p = urllib.parse.urlencode({"query": q, "size": 15}); req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/search/keyword.json?{p}", headers={"Authorization": f"KakaoAK {KEY}"}); time.sleep(0.3)
    try: return json.load(urllib.request.urlopen(req, timeout=15)).get("documents", [])
    except Exception: return []
def view(d): return {"kakao_place_id": d["id"], "name": d["place_name"], "category": d.get("category_name"), "road_address": d.get("road_address_name") or None, "address": d.get("address_name") or None, "latitude": float(d["y"]), "longitude": float(d["x"]), "telephone": d.get("phone") or None, "dist_m": None}
st = {"keep": 0, "replace": 0, "drop": 0, "replace_found": 0, "replace_failed": 0}
for f in sorted(glob.glob(str(ctx.data / f"audit_decisions{ctx.suffix}_*.json"))):
    for d in json.load(open(f)):
        e = res.get(d["search_name"])
        if not e: continue
        dec = d["decision"]
        if dec == "keep": e["audit"] = "keep"; st["keep"] += 1
        elif dec == "drop" and e.get("audit") == "drop": st["drop"] += 1
        elif dec == "drop": e["picked"] = None; e["method"] = f"dropped:audit:{(d.get('reason') or '')[:60]}"; e["audit"] = "drop"; st["drop"] += 1
        elif dec == "replace":
            pid = str(d.get("kakao_place_id") or "")
            if e.get("audit") == "replace" and (e.get("picked") or {}).get("kakao_place_id") == pid: st["replace"] += 1; continue  # 이미 반영됨(재실행 시 검색으로 못 찾아 지우는 사고 방지)
            c = next((c for c in e.get("candidates", []) if str(c.get("kakao_place_id")) == pid), None)
            if not c:
                hints = [h for h in (e.get("hints") or []) if h][:3]; names = [e.get("search_name") or d["search_name"]] + (e.get("names") or [])[:2]   # d["search_name"] 은 키("이름 | 지역")라 검색어로는 이름만 쓴다
                reason_words = [w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", d.get("reason") or "") if w not in ("부산", "캡션", "카카오", "검색", "주소", "이름", "게시물", "슬라이드", "후보")][:6]
                queries = names + [n + " " + h for n in names[:1] for h in hints] + [n + " 부산" for n in names[:1]] + reason_words
                for q in queries:
                    hit = next((x for x in api(q) if x["id"] == pid), None)
                    if hit: c = view(hit); st["replace_found"] += 1; break
            if c: e["picked"] = c; e["method"] = f"audit_replace:{pid}"; e["audit"] = "replace"; st["replace"] += 1
            else: e["picked"] = None; e["method"] = f"dropped:audit_replace_notfound:{pid}"; e["audit"] = "replace_failed"; st["replace_failed"] += 1
ctx.save_resolved(res)
print(st, "| 확정", sum(1 for v in res.values() if v.get("picked")), "/", len(res))
