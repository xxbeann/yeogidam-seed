"""앱 2.0.0 기준으로 더한 장소(appstd_resolve.py 결과와 감사 판정 data/appstd_decisions*.json)를 usershare_build.py, userpartial_build.py 가
게시물에 끼워 넣을 때 쓴다(2026-10-19 사용자 결정). 바로 확정한 것은 판정이 없어도 넣고, 감사가 keep 이나 replace 로 정한 것을 넣으며,
none 이거나 판정이 없는 것은 못 찾은 장소로 돌려준다. 끼우는 자리는 게시물 순서에서 바로 앞에 나오는 기존 장소(after_kakao_place_id) 뒤다.
"""
import glob, json

def load(DATA):
    f = DATA / "appstd_resolved.json"
    resolved = json.load(open(f)) if f.exists() else {}
    decisions = {}
    for g in sorted(glob.glob(str(DATA / "appstd_decisions*.json"))):
        for d in json.load(open(g)): decisions[d["key"]] = d
    adds, missed = {}, {}
    for code, rows in resolved.items():
        for r in rows:
            d = decisions.get(f"{code}#{r['order']}"); label = r.get("name_as_written") or r["search_name"]
            if d and d.get("decision") == "none":
                missed.setdefault(code, []).append({"name": label, "reason_code": d.get("none_reason") or "none", "reason": d.get("reason")}); continue
            if d and d.get("decision") in ("keep", "replace") and (d.get("kakao_place_id") or r.get("picked")):
                pid = str(d.get("kakao_place_id") or r["picked"]["kakao_place_id"])
            elif not d and r.get("auto") and r.get("picked"): pid = str(r["picked"]["kakao_place_id"])
            else:
                missed.setdefault(code, []).append({"name": label, "reason_code": "no_decision", "reason": "감사 판정 없음"}); continue
            cand = next((c for c in [r.get("picked")] + (r.get("candidates") or []) if c and str(c["kakao_place_id"]) == pid), None)
            adds.setdefault(code, []).append({"kakao_place_id": pid, "candidate": cand, "after": r.get("after_kakao_place_id"), "address_raw": r.get("address_raw"),
                                              "name": label, "type": r.get("type")})
    return adds, missed

def insert(ids, adds):   # 이미 있는 장소는 제자리에 두고, 새 장소만 앞 장소 뒤에 끼운다(앞 장소가 없으면 맨 앞, 목록에 없는 앞 장소면 맨 뒤)
    have = set(ids); new = [x for x in adds if x["kakao_place_id"] not in have]
    front = [x["kakao_place_id"] for x in new if not x.get("after")]
    after, tail = {}, []
    for x in new:
        if not x.get("after"): continue
        if x["after"] in have: after.setdefault(x["after"], []).append(x["kakao_place_id"])
        else: tail.append(x["kakao_place_id"])
    out = list(front)
    for pid in ids: out.append(pid); out.extend(after.get(pid, []))
    return list(dict.fromkeys(out + tail))

def view(x):   # 후보 꼴 → 시드 장소 꼴(kakao_form.api_form 에 넘길 값)
    c = x["candidate"]
    return {"kakao_place_id": x["kakao_place_id"], "name": c["name"], "category": c.get("category"), "road_address": c.get("road_address"), "address": c.get("address"),
            "latitude": c["latitude"], "longitude": c["longitude"], "telephone": c.get("telephone")}
