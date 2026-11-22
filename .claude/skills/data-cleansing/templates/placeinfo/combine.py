"""영업시간과 메뉴 채우기 3단계: 카카오맵 값(kakao.jsonl, seed scripts/kakaomap_place_info.py 출력)과 캡션 값(merged.json)을 합쳐 combined.json 을 쓴다.
열마다 카카오맵 값을 먼저 쓰고, 카카오맵에 없는 칸만 캡션 값으로 채운다(1차 pd/combine.py 와 같은 규칙).
카카오에 장소가 없거나(404) 장소 화면이 아니거나 이름과 주소가 모두 운영 값과 다르면 두 열 모두 비우고, 임시 휴업 같은 안내가 있으면 영업시간을 캡션으로도 채우지 않는다.
--pick 이면 최종에 쓰이는 캡션 값의 (게시물, 장소) 짝을 audit_pick.json 에 적는다(감사 대상)."""
import json, re, sys, unicodedata
from difflib import SequenceMatcher
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
SRC = rc.WORK_PD
P = sorted(json.load(open(SRC / "places.json"))["places"], key=lambda p: p["placeId"])
SC2MID = {m["shortcode"]: m["mediaId"] for m in json.load(open(SRC / "media.json"))["media"]}
K = {}
for line in open(HERE / "kakao.jsonl"):
    r = json.loads(line); K[r["kakao_place_id"]] = r
C = {r["placeId"]: r for r in json.load(open(HERE / "merged.json"))["places"]}
def norm_name(s): return re.sub(r"[\s\W_]+", "", unicodedata.normalize("NFKC", s or "").lower())
def same_place(db, k):   # 1차 pd/kakao_parse.py 의 same_place 와 같은 기준(이름 비슷함, 도로명 끝 두 마디나 지번이 같음)
    a, b = norm_name(db["name"]), norm_name(k.get("name"))
    name_ok = bool(a and b) and (a == b or a in b or b in a or SequenceMatcher(None, a, b).ratio() >= 0.6)
    road_db, road_k = (db.get("roadAddress") or "").split(), (k.get("road") or "").split()
    jibun_db, jibun_k = (db.get("landLotAddress") or ""), (k.get("jibun") or "")
    addr_ok = (len(road_db) >= 3 and road_db[-2:] == road_k[-2:]) or (road_db[-2:] and " ".join(road_db[-2:]) in " ".join(road_k)) \
        or (jibun_k and jibun_db.endswith(jibun_k)) or not (road_db or jibun_db)
    return name_ok, bool(addr_ok)
out, pick = [], set()
stats = {"places": len(P), "hours_kakao": 0, "hours_caption": 0, "menus_kakao": 0, "menus_caption": 0, "either": 0, "hours_text_only": 0,
         "kakao_not_found": 0, "kakao_other_panel": 0, "kakao_identity_mismatch": 0, "kakao_partial_identity": 0, "kakao_notice": 0, "kakao_not_fetched": 0, "kakao_closed": 0}
for p in P:
    pid = p["placeId"]; k = K.get(p["kakaoPlaceId"], {"status": "not_fetched", "flags": []}); c = C[pid]
    st = k["status"]
    if st == "ok":
        name_ok, addr_ok = same_place(p, k)
        if not (name_ok or addr_ok): st = "identity_mismatch"
        elif not (name_ok and addr_ok): k = {**k, "flags": k.get("flags", []) + ["partial_identity"]}; stats["kakao_partial_identity"] += 1
        if st == "ok" and k.get("kakao_status") not in (None, "Y"): k = {**k, "flags": k.get("flags", []) + [f"kakao_status:{k.get('kakao_status')}"]}; stats["kakao_closed"] += 1
    if st != "ok": stats[f"kakao_{st}"] = stats.get(f"kakao_{st}", 0) + 1
    hold_all = st in ("not_found", "identity_mismatch", "other_panel") or any(f.startswith("kakao_status:") for f in k.get("flags", []))
    notice = "notice" in k.get("flags", []); stats["kakao_notice"] += notice
    rec = {"placeId": pid, "kakaoPlaceId": p["kakaoPlaceId"], "name": p["name"], "opening_hours": None, "menus": None,
           "evidence": {"opening_hours": None, "menus": None}, "source": {"opening_hours": None, "menus": None}, "opening_hours_text": None,
           "kakao": {"status": st, "name": k.get("name"), "hours_source": k.get("hours_source"), "flags": k.get("flags", []), "updated_at": k.get("updated_at")}, "caption_flags": c["flags"]}
    for col in ("opening_hours", "menus"):
        if st == "ok" and not hold_all and k.get(col):
            rec[col] = k[col]; rec["evidence"][col] = k["url"]; rec["source"][col] = "kakao"
        elif not hold_all and not (col == "opening_hours" and notice) and c[col]:
            rec[col] = c[col]; rec["evidence"][col] = c["evidence"][col]; rec["source"][col] = "caption"
            pick.add((SC2MID[c["evidence"][col]], pid))
    if not rec["opening_hours"] and not hold_all and not notice and c.get("hours_text"):
        rec["opening_hours_text"] = c["hours_text"]; stats["hours_text_only"] += 1
    for col in ("opening_hours", "menus"):
        if rec["source"][col]: stats[f"{'hours' if col == 'opening_hours' else 'menus'}_{rec['source'][col]}"] += 1
    stats["either"] += bool(rec["opening_hours"] or rec["menus"])
    out.append(rec)
json.dump({"stats": stats, "places": out}, open(HERE / "combined.json", "w"), ensure_ascii=False, indent=1)
print(stats)
if "--pick" in sys.argv:
    json.dump({"pick": sorted(map(list, pick))}, open(HERE / "audit_pick.json", "w"), ensure_ascii=False, indent=1)
    print("caption pairs used:", len(pick), "media:", len({m for m, _ in pick}))
