"""카카오맵에 영업시간이나 메뉴가 없는 시드 장소를 글의 캡션으로 채운다(2026-12-26 사용자 결정, 클렌징의 phase2c-place-details.md 와 같은 순서).
회차 하나나 여럿을 함께 읽는다. 중간 파일은 작업 폴더(저장소 밖)에 두고, 끝으로 zones/<zone>/data/caption_info.json 을 쓰면 reco_build.py 가 빈 칸에만 넣는다.
사용 (seed/ 에서, --rounds 는 zone:round 를 쉼표로 잇는다):
  python3 scripts/reco_caption_info.py prep  --work <폴더> --rounds _reco:reco-1224,_reco2:reco2-1225 --n 10   → chunks/chunk_NN.json, 지시문은 zones/_reco/CAPTION.md(Sonnet)
  python3 scripts/reco_caption_info.py check --work <폴더> 1 2 ...                                            → out/chunk_NN.json 검사(짝, 찾는 칸, 근거가 캡션에 있는지, 형식)
  python3 scripts/reco_caption_info.py audit-prep --work <폴더> --n 3                                         → audit/in_N.json, 지시문은 zones/_reco/CAPTION_AUDIT.md(Opus)
  python3 scripts/reco_caption_info.py audit-check --work <폴더> 0 1 2                                        → audit/out_N.json 검사
  python3 scripts/reco_caption_info.py merge --work <폴더> --rounds ...                                       → 대조를 마친 값만 zone 마다 caption_info.json 으로
휴업 안내가 붙은 곳의 영업시간은 채우지 않는다. 한 장소에 값이 있는 글이 여럿이면 가장 늦게 올라온 글의 값을 쓴다.
"""
import argparse, collections, datetime, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; Z = ROOT / "zones"
sys.path.insert(0, str(ROOT.parent / ".claude/skills/data-cleansing/templates/placeinfo"))
from normalize_place_info import normalize_hours, normalize_menus
SIG = {"time_range": re.compile(r"(?:[01]?\d|2[0-4])\s*(?::|시)\s*\d{0,2}\s*(?:분)?\s*(?:~|-|–|—|부터|to)\s*(?:익일|새벽|오전|오후|AM|PM|am|pm)?\s*(?:[01]?\d|2[0-4])\s*(?::|시)?"),
       "hours_word": re.compile(r"영업|운영\s*시간|이용\s*시간|관람\s*시간|휴무|쉬어요|쉽니다|정기\s*휴|휴관|브레이크|BREAK|break|연중무휴|24\s*시간|⏰|🕐|🕒|🕙|⏱|🕰|상시\s*개방"),
       "price": re.compile(r"\d{1,3}(?:,\d{3})+|\d+\s*원|\d+(?:\.\d+)?\s*만\s*원|₩\s*\d|\d+(?:\.\d)?\s*(?:k|K)\b|\b\d{1,2}\.\d\b"),
       "menu_word": re.compile(r"메뉴|MENU|menu|Menu|가격|💰|💸|🍽|시그니처")}
J = lambda p: json.load(open(p))
def W(p, o): p.parent.mkdir(parents=True, exist_ok=True); json.dump(o, open(p, "w"), ensure_ascii=False, indent=1)
menus_ok = lambda m: normalize_menus([{**x, "price": None if x.get("price") == "변동가격" else x.get("price")} for x in m] if m else None)
def split(items, n, w):
    cap, ch, s = sum(map(w, items)) / n, [[]], 0
    for it in items:
        if ch[-1] and s + w(it) > cap and len(ch) < n: ch.append([]); s = 0
        ch[-1].append(it); s += w(it)
    return ch
def rounds(a):
    for x in a.rounds.split(","): z, r = x.split(":"); yield z, r, J(Z / z / "rounds" / r / "seed_data.json")
def details(z): return {x["kakao_place_id"]: x for x in map(json.loads, filter(str.strip, open(Z / z / "data" / "details.jsonl")))}
def needs(q):   # 카카오맵에 없어서 캡션으로 찾을 칸
    if not q["found"] or q.get("kakao_status") not in (None, "Y"): return []
    return [c for c, m in (("hours", not q.get("opening_hours") and "notice" not in (q.get("flags") or [])), ("menus", not q.get("menus"))) if m]
def prep(a):
    P, items, taken, seen = {}, [], {}, set()
    for z, r, d in rounds(a):
        det, res, fin = details(z), J(Z / z / "data/resolved.json"), J(Z / z / "data/final.json"); nm = {}
        for p in d["places"]: P.setdefault(str(p["kakao_place_id"]), {**p, "need": needs(det[str(p["kakao_place_id"])])})
        for k, v in fin.items():
            c, o = k.rsplit(":", 1)
            if v.get("id"): nm.setdefault((c, str(v["id"])), []).append(next((x.get("name_as_written") for x in res.get(c, []) if str(x["order"]) == o), None) or v.get("name"))
        for x in d["reels"]:
            c, t = x["shortcode"], x.get("description") or ""; s = [k for k, rx in SIG.items() if rx.search(t)]; taken[c] = x["taken_at"]
            if c in seen: continue
            seen.add(c); hit = {"hours": bool({"time_range", "hours_word"} & set(s)), "menus": bool({"price", "menu_word"} & set(s))}; ps = []
            for i in map(str, x["kakao_place_ids"]):
                nd = [k for k in P[i]["need"] if hit[k]]
                if nd: ps.append({"placeId": i, "name": P[i]["name"], "nameInPost": nm.get((c, i)), "category": P[i]["category"], "roadAddress": P[i].get("road_address"), "landLotAddress": P[i].get("address"), "need": nd})
            if ps: items.append({"shortcode": c, "signals": s, "linkedPlaces": len(x["kakao_place_ids"]) + len(x.get("google_place_ids") or []), "caption": re.sub(r"(?<!\w)@[\w.]+", "@…", t), "places": ps})
    for f in (a.work / "chunks").glob("*.json"): f.unlink()
    for n, c in enumerate(split(items, a.n, lambda i: len(i["caption"]) + 250 * len(i["places"])), 1): W(a.work / f"chunks/chunk_{n:02d}.json", {"chunk": n, "items": c}); print(n, "글", len(c), "짝", sum(len(i["places"]) for i in c))
    W(a.work / "base.json", {"taken": taken}); print("장소", len(P), "빈 영업시간", sum("hours" in p["need"] for p in P.values()), "빈 메뉴", sum("menus" in p["need"] for p in P.values()), "읽을 글", len(items))
sq = lambda s: re.sub(r"[\s\u200b\ufe0f]+", "", s or "")
def check(a):
    bad = 0
    for n in map(int, a.ids):
        I, rows = J(a.work / f"chunks/chunk_{n:02d}.json")["items"], J(a.work / f"out/chunk_{n:02d}.json")["rows"]; want = {(i["shortcode"], p["placeId"]): (p, i) for i in I for p in i["places"]}; cnt = collections.Counter((r["shortcode"], str(r["placeId"])) for r in rows)
        err = [f"빠진 짝 {k}" for k in want if k not in cnt] + [f"없는 짝 {k}" for k in cnt if k not in want] + [f"겹친 짝 {k}" for k, v in cnt.items() if v > 1]
        for r in rows:
            k = (r["shortcode"], str(r["placeId"]))
            if k not in want: continue
            p, i = want[k]; cap = sq(i["caption"])
            for col in ("hours", "menus"):
                if r.get(col) is None: continue
                if col not in p["need"]: err.append(f"{k} {col} 은 찾는 칸이 아님")
                if not r.get(col + "_quote"): err.append(f"{k} {col} 근거 없음"); continue
                err += [f"{k} {col} 근거가 캡션에 없음: {q[:40]}" for q in re.split(r"\s*(?:…|\.\.\.)\s*", r[col + "_quote"]) if sq(q) and sq(q) not in cap]
            for col, fn in (("hours", normalize_hours), ("menus", menus_ok)):
                try: fn(r.get(col))
                except Exception as e: err.append(f"{k} {col} 형식 {e}")
        bad += len(err); print(f"묶음 {n}: 줄 {len(rows)}, 영업시간 {sum(bool(r.get('hours')) for r in rows)}, 원문만 {sum(bool(r.get('hours_text')) and not r.get('hours') for r in rows)}, 메뉴 {sum(bool(r.get('menus')) for r in rows)}, 오류 {len(err)}"); [print("  ", e) for e in err[:30]]
    sys.exit(bool(bad))
def load(a):
    I = {i["shortcode"]: i for f in sorted((a.work / "chunks").glob("*.json")) for i in J(f)["items"]}; R = {(r["shortcode"], str(r["placeId"])): r for f in sorted((a.work / "out").glob("chunk_*.json")) for r in J(f)["rows"]}
    want = {(c, p["placeId"]) for c, i in I.items() for p in i["places"]}
    if want != set(R): sys.exit(f"읽지 않은 짝 {len(want - set(R))}, 없는 짝 {len(set(R) - want)}")
    return I, R
def audit_prep(a):   # 값이 있는 짝 전부와, 값은 없지만 시간 범위나 가격이 보이는 짝
    I, R = load(a); items = []
    for c, i in I.items():
        rows = [{**{k: p[k] for k in ("placeId", "name", "nameInPost", "category", "roadAddress", "need")}, **{k: r.get(k) for k in ("hours", "hours_text", "menus", "note")}} for p in i["places"] for r in [R[(c, p["placeId"])]]
                if r.get("hours") or r.get("menus") or r.get("hours_text") or ("hours" in p["need"] and "time_range" in i["signals"]) or ("menus" in p["need"] and "price" in i["signals"])]
        if rows: items.append({"shortcode": c, "linkedPlaces": i["linkedPlaces"], "caption": i["caption"], "rows": rows})
    for n, c in enumerate(split(items, a.n, lambda t: len(t["caption"]) + 400 * len(t["rows"]))): W(a.work / f"audit/in_{n}.json", {"items": c}); print(n, "글", len(c), "짝", sum(len(t["rows"]) for t in c))
def audit_check(a, quiet=False):
    bad = 0
    for n in a.ids:
        I = {(i["shortcode"], r["placeId"]): r for i in J(a.work / f"audit/in_{n}.json")["items"] for r in i["rows"]}; O = J(a.work / f"audit/out_{n}.json"); cnt = collections.Counter((x["shortcode"], str(x["placeId"])) for x in O); c = {"hours": collections.Counter(), "menus": collections.Counter()}
        err = [f"빠진 짝 {k}" for k in I if k not in cnt] + [f"없는 짝 {k}" for k in cnt if k not in I] + [f"겹친 짝 {k}" for k, v in cnt.items() if v > 1]
        for x in O:
            k = (x["shortcode"], str(x["placeId"])); r = I.get(k)
            if not r: continue
            for col, fn in (("hours", normalize_hours), ("menus", menus_ok)):
                v, need, has = x.get(col + "_verdict"), col in r["need"], bool(r.get(col)); c[col][v] += 1
                if not {"ok": need and has, "fix": need and has, "none": need and has, "add": need and not has, "empty": need and not has, "skip": not need}.get(v): err.append(f"{k} {col} 판정 {v} 이 입력과 안 맞음")
                if v in ("fix", "add"):
                    try:
                        if not fn(x.get(col)): err.append(f"{k} {col} 고친 값이 비었음")
                    except Exception as e: err.append(f"{k} {col} 형식 {e}")
                if v in ("fix", "none", "add") and not x.get("why"): err.append(f"{k} {col} 까닭 없음")
        bad += len(err); print(n, {k: dict(v) for k, v in c.items()}, "오류", len(err)); [print("  ", e) for e in err[:30]]
    if bad or not quiet: sys.exit(bool(bad))
def merge(a):
    I, R = load(a); a.ids = [f.stem[3:] for f in sorted((a.work / "audit").glob("in_*.json"))]; audit_check(a, quiet=True); taken = J(a.work / "base.json")["taken"]
    V = {(x["shortcode"], str(x["placeId"])): x for n in a.ids for x in J(a.work / f"audit/out_{n}.json")}; best = {"hours": {}, "menus": {}}; many = collections.defaultdict(set)
    for k, r in R.items():
        for col, fn in (("hours", normalize_hours), ("menus", menus_ok)):
            v = (V.get(k) or {}).get(col + "_verdict"); val = V[k].get(col) if v in ("fix", "add") else r.get(col) if v == "ok" else None
            if r.get(col) and not v: sys.exit(f"대조하지 않은 값 {k} {col}")
            if not val: continue
            many[(k[1], col)].add(json.dumps(fn(val), ensure_ascii=False))
            if k[1] not in best[col] or taken[k[0]] > taken[best[col][k[1]][1]]: best[col][k[1]] = (fn(val), k[0])
    for z, r, d in rounds(a):
        det, out = details(z), {}
        for i in (str(p["kakao_place_id"]) for p in d["places"]):
            x = {"opening_hours": best["hours"].get(i) if "hours" in needs(det[i]) else None, "menus": best["menus"].get(i) if "menus" in needs(det[i]) else None}
            if any(x.values()): out[i] = {"name": det[i]["name"], **{k: v and v[0] for k, v in x.items()}, "evidence": {k: v and v[1] for k, v in x.items()}}
        W(Z / z / "data/caption_info.json", {"note": "카카오맵에 없는 영업시간과 메뉴를 글의 캡션에서 읽은 값. evidence 는 근거 글의 shortcode. reco_caption_info.py merge 가 쓴다.", "created": datetime.date.today().isoformat(), "places": dict(sorted(out.items(), key=lambda t: int(t[0])))})
        print(z, "채울 장소", len(out), "영업시간", sum(bool(v["opening_hours"]) for v in out.values()), "메뉴", sum(bool(v["menus"]) for v in out.values()))
    print("글마다 값이 다른 장소", [(k, len(v)) for k, v in many.items() if len(v) > 1])
if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("cmd", choices=["prep", "check", "audit-prep", "audit-check", "merge"]); p.add_argument("ids", nargs="*"); p.add_argument("--work", type=pathlib.Path, required=True); p.add_argument("--rounds", default="_reco:reco-1224"); p.add_argument("--n", type=int, default=5)
    a = p.parse_intermixed_args(); {"prep": prep, "check": check, "audit-prep": audit_prep, "audit-check": audit_check, "merge": merge}[a.cmd](a)
