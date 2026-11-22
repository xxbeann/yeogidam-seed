"""Sonnet 결과(out/chunk_*.json)를 페어 스킬의 normalize_place_info 로 #610 형식으로 바꾸고 장소별로 합친다.
감사 결정(audit_decisions.json, 있으면)을 먼저 적용한다. 쓰는 것: merged.json(장소별 값과 근거, 표시), audit_pick.json(감사할 장소).
한 장소에 값이 있는 게시물이 여럿이면 인스타 게시 시각(shortcode 에서 푼 값)이 가장 늦은 게시물 값을 쓴다.
"""
import datetime, json, random, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
from normalize_place_info import normalize_hours, normalize_menus

SRC = rc.WORK_PD
M = {x["mediaId"]: x for x in json.load(open(SRC / "media.json"))["media"]}; P = {x["placeId"]: x for x in json.load(open(SRC / "places.json"))["places"]}
A64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
def posted(mid):   # 인스타 게시 시각(미디어 ID 앞 41비트가 2011-08-24 기준 밀리초, 시드 taken_at 과 1분 안팎으로 맞음)
    n = 0
    for ch in M[mid]["shortcode"][:11]: n = n * 64 + A64.index(ch)
    return datetime.datetime.fromtimestamp(((n >> 23) + 1314220021721) / 1000, datetime.timezone.utc)
want = {(it["mediaId"], pl["placeId"]) for f in sorted((HERE / "chunks").glob("chunk_*.json")) for it in json.load(open(f))["items"] for pl in it["places"]}

rows, problems = {}, []
for f in sorted((HERE / "out").glob("chunk_*.json")):
    for r in json.load(open(f))["rows"]:
        k = (r["mediaId"], r["placeId"])
        if k not in want: problems.append(f"{f.name}: 입력에 없는 짝 {k}"); continue
        if k in rows: problems.append(f"{f.name}: 짝이 두 번 {k}"); continue
        rows[k] = r
missing = sorted(want - set(rows))
if missing: problems.append(f"결과가 없는 짝 {len(missing)}개: {missing[:8]}")

AUD = HERE / "audit_decisions.json"
decisions = {(x["mediaId"], x["placeId"]): x for x in json.load(open(AUD))["decisions"]} if AUD.exists() else {}
for k, dec in decisions.items():
    if k not in rows: problems.append(f"감사 결정의 짝이 결과에 없음 {k}"); continue
    for col in ("hours", "hours_text", "menus"):
        if col in dec: rows[k][col] = dec[col]
    rows[k]["audited"] = dec.get("verdict")

def price_in(m):   # 「변동가격」은 페어 스킬 prepare.py 처럼 null 로 본다
    return [{**x, "price": None if x.get("price") == "변동가격" else x.get("price")} for x in m] if isinstance(m, list) else m

norm, errors = {}, []
for k, r in rows.items():
    out = {"hours": None, "menus": None, "flags": []}
    try:
        out["hours"] = normalize_hours(r.get("hours"))
    except Exception as e:
        errors.append((k, "hours", str(e))); out["flags"].append("hours_error")
    try:
        out["menus"] = normalize_menus(price_in(r.get("menus")))
    except Exception as e:
        errors.append((k, "menus", str(e))); out["flags"].append("menus_error")
    h = out["hours"]
    if h:
        for day in h:
            for pr in day["periods"]:
                o, c = pr["opensAt"], pr["closesAt"]
                if o < "05:00" and not (o == "00:00" and c == "24:00"): out["flags"].append("hours_early_open")
                if c > o and c < "10:00": out["flags"].append("hours_early_close")
    for m in out["menus"] or []:
        if m["price"] is not None and (m["price"] < 500 or m["price"] > 500000): out["flags"].append("menu_price_odd")
        if len(m["name"]) > 40: out["flags"].append("menu_name_long")
    if out["menus"] and len(out["menus"]) > 30: out["flags"].append("menu_many")
    if len(M[k[0]]["places"]) > 1 and (h or out["menus"]): out["flags"].append("list_post")
    out["flags"] = sorted(set(out["flags"]))
    norm[k] = out

places, stats = [], {"places": len(P), "hours": 0, "menus": 0, "either": 0, "hours_text_only": 0, "conflict_hours": 0, "conflict_menus": 0}
for pid in sorted(P):
    p = P[pid]; ks = sorted(((mid, pid) for mid in p["mediaIds"] if (mid, pid) in norm), key=lambda k: posted(k[0]), reverse=True)
    rec = {"placeId": pid, "kakaoPlaceId": p["kakaoPlaceId"], "name": p["name"], "opening_hours": None, "menus": None,
           "evidence": {"opening_hours": None, "menus": None}, "hours_text": None, "flags": []}
    for col, key in (("hours", "opening_hours"), ("menus", "menus")):
        vals = [(k, norm[k][col]) for k in ks if norm[k][col]]
        if vals:
            rec[key] = vals[0][1]; rec["evidence"][key] = M[vals[0][0][0]]["shortcode"]
            if len({json.dumps(v, ensure_ascii=False, sort_keys=True) for _, v in vals}) > 1:
                rec["flags"].append(f"conflict_{col}"); stats[f"conflict_{col}"] += 1
    texts = [rows[k].get("hours_text") for k in ks if rows[k].get("hours_text")]
    if not rec["opening_hours"] and texts: rec["hours_text"] = texts[0]; stats["hours_text_only"] += 1
    for k in ks: rec["flags"] += norm[k]["flags"]
    rec["flags"] = sorted(set(rec["flags"]))
    stats["hours"] += bool(rec["opening_hours"]); stats["menus"] += bool(rec["menus"]); stats["either"] += bool(rec["opening_hours"] or rec["menus"])
    places.append(rec)

json.dump([{"mediaId": k[0], "placeId": k[1], "row": rows[k], "normalized": {"hours": norm[k]["hours"], "menus": norm[k]["menus"]}, "flags": norm[k]["flags"]}
           for k in sorted(norm)], open(HERE / "pairs.json", "w"), ensure_ascii=False, indent=1)
json.dump({"stats": stats, "problems": problems, "errors": [list(map(str, e)) for e in errors], "places": places},
          open(HERE / "merged.json", "w"), ensure_ascii=False, indent=1)
print("stats", stats)
print("problems", len(problems), problems[:5])
print("normalize errors", len(errors))
for e in errors[:20]: print("  ", e)

if "--pick" in sys.argv:   # 감사 대상: 표시가 붙은 짝 전부와, 값이 있는 나머지에서 무작위 40개
    valued = [k for k, n in norm.items() if n["hours"] or n["menus"]]
    flagged = sorted({k for k, n in norm.items() if n["flags"]} | {(e[0][0], e[0][1]) for e in errors}
                     | {(mid, r["placeId"]) for r in places if any(f.startswith("conflict") for f in r["flags"]) for mid in P[r["placeId"]]["mediaIds"] if (mid, r["placeId"]) in rows})
    rest = sorted(set(valued) - set(flagged)); random.Random(1111).shuffle(rest)
    pick = flagged + sorted(rest[:40])
    json.dump({"pick": [list(k) for k in pick], "flagged": len(flagged), "sampled": min(40, len(rest)), "valued_pairs": len(valued)},
              open(HERE / "audit_pick.json", "w"), ensure_ascii=False, indent=1)
    print("audit pick", len(pick), "flagged", len(flagged), "sampled", min(40, len(rest)), "valued pairs", len(valued))
