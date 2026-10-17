"""zones/_userpartial 에서 시드 규칙으로 다시 찾은 장소(data/resolved.json)와 운영 Supabase 가 찾은 장소(supabase_found.tsv)를 게시물마다 맞춰 보고 감사 대상을 고른다.
Supabase 장소는 이렇게 게시물의 가게에 짝짓는다: 시드가 고른 장소와 번호가 같으면 그 가게, 그 가게의 카카오 후보에 있으면 그 가게, 이름이 겹치면 그 가게.
감사(Opus)로 넘기는 것(kind):
  supabase_differs 시드가 고른 장소와 Supabase 장소가 다르다, supabase_only 시드는 못 골랐는데 Supabase 장소가 짝지어졌다,
  new_auto 시드가 바로 확정했고 Supabase 에는 없다(새로 찾은 장소라 전수 감사), new_review 시드가 감사로 넘겼고 Supabase 에도 없다,
  supabase_unmatched 게시물의 어느 가게에도 짝지어지지 않은 Supabase 장소.
시드가 고른 장소와 Supabase 장소가 같으면 감사하지 않는다. 다만 --verify-same 에 준 게시물은 같은 것도 check_batch_same.json 으로 다시 본다(캡션에 지역이 "서울"뿐이고 슬라이드에 주소가 있는 게시물처럼 같은 이름 하나로 정해진 것). 파싱이 먹고 마시는 가게가 없다고 본 게시물(해외, 팝업 등)의 Supabase 장소도 모두 supabase_unmatched 로 감사한다.
쓰는 것: data/compare.json(게시물마다 짝짓기 결과), data/check_batch_NN.json(감사 대상)
사용 (seed/ 에서): python3 scripts/userpartial_compare.py [--batch 20]
"""
import argparse, collections, glob, json, os, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / "_userpartial"
DATA = ROOT / "data"
ap = argparse.ArgumentParser(); ap.add_argument("--batch", type=int, default=20); ap.add_argument("--verify-same", nargs="*", default=[]); a = ap.parse_args()

# 이름 비교는 usershare_resolve.py(kakao_resolve.py)와 같다
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
def nnorm(s): return re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
def core_name(name):
    toks = (name or "").split()
    if len(toks) > 1 and BRANCH.search(toks[-1]): toks = toks[:-1]
    c = nnorm(" ".join(toks))
    return BRANCH.sub("", c) if len(toks) == 1 and len(BRANCH.sub("", c)) >= 2 else c
def name_match(query, cand_name):
    q, c = core_name(query), nnorm(cand_name)
    return len(q) >= 2 and (q in c or core_name(cand_name) in nnorm(query))
def same_name(row, nm): return any(n and (name_match(n, nm) or name_match(nm, n)) for n in (row.get("search_name"), row.get("name_as_written")))

sb_rows = [l.split("\t") for l in (ROOT / "supabase_found.tsv").read_text().splitlines()[1:] if l.strip()]
SB = {r[0]: list(dict.fromkeys(x for x in r[1].split(",") if x)) for r in sb_rows}
SBD = json.load(open(DATA / "supabase_places.json"))
resolved = json.load(open(DATA / "resolved.json"))
posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json"))}
parsed = {}
for f in sorted(glob.glob(str(DATA / "parsed" / "chunk_*.json"))):
    for e in json.load(open(f)): parsed[e["code"]] = e
for f in sorted(glob.glob(str(DATA / "parsed_media" / "*.json"))):   # 이미지 판독이 있으면 그 결과를 쓴다(usershare_resolve.py 와 같다)
    e = json.load(open(f)); code = e.get("code") or pathlib.Path(f).stem; parsed[code] = {**parsed.get(code, {}), **e}
unavailable = {u["shortcode"] for u in json.load(open(DATA / "unavailable.json"))}
def sb_view(pid):   # 카카오맵 웹 상세 → 후보와 같은 꼴
    d = SBD.get(pid) or {}
    return {"kakao_place_id": pid, "name": d.get("name"), "category": d.get("category"), "road_address": d.get("road_address"), "address": d.get("jibun"),
            "latitude": float(d["lat"]) if d.get("lat") else None, "longitude": float(d["lon"]) if d.get("lon") else None, "telephone": d.get("tel"), "status": d.get("status")}

compare, checks, same_checks = {}, [], []
for code, sbids in SB.items():
    rows = resolved.get(code, [])
    assoc, used = {}, set()
    for i, row in enumerate(rows):   # 1) 시드가 고른 장소와 번호가 같다
        pid = str((row.get("picked") or {}).get("kakao_place_id") or "")
        if pid in sbids and pid not in used: assoc[i] = pid; used.add(pid)
    for pid in sbids:   # 2) 그 가게의 카카오 후보에 있다
        if pid in used: continue
        for i, row in enumerate(rows):
            if i not in assoc and any(str(c["kakao_place_id"]) == pid for c in row.get("candidates") or []): assoc[i] = pid; used.add(pid); break
    for pid in sbids:   # 3) 이름이 겹친다
        if pid in used or not (SBD.get(pid) or {}).get("name"): continue
        for i, row in enumerate(rows):
            if i not in assoc and same_name(row, SBD[pid]["name"]): assoc[i] = pid; used.add(pid); break
    post = posts.get(code, {})
    base = {"url": f"https://www.instagram.com/p/{code}/", "caption": (post.get("caption") or "")[:2500], "location_tag": post.get("location")}
    out_rows = []
    for i, row in enumerate(rows):
        picked, sbp = row.get("picked"), assoc.get(i)
        pk = str(picked["kakao_place_id"]) if picked else None
        if sbp and pk == sbp: kind = "same"
        elif sbp: kind = "supabase_differs" if pk else "supabase_only"
        else: kind = "new_auto" if row["auto"] and picked else "new_review"
        out_rows.append({"order": row["order"], "search_name": row["search_name"], "name_as_written": row.get("name_as_written"), "address_raw": row.get("address_raw"),
                         "kind": kind, "seed_pick": pk, "seed_method": row["method"], "seed_auto": row["auto"], "supabase_pick": sbp})
        if kind != "same" or code in a.verify_same:
            (checks if kind != "same" else same_checks).append({"key": f"{code}#{row['order']}", "code": code, "order": row["order"], "kind": kind, **base,
                           "place": {k: row.get(k) for k in ("name_as_written", "search_name", "address_raw", "hint", "phone", "from", "confidence")},
                           "proposed": picked, "method": row["method"], "supabase_pick": sb_view(sbp) if sbp else None,
                           "candidates": row.get("candidates"), "anchors": row.get("anchors")})
    unmatched = [pid for pid in sbids if pid not in used]
    for pid in ([] if code in unavailable else unmatched):   # 인스타에서 열리지 않은 게시물은 다시 볼 원본이 없어 Supabase 장소를 그대로 둔다
        checks.append({"key": f"{code}#sb{pid}", "code": code, "order": None, "kind": "supabase_unmatched", **base, "place": None, "proposed": None, "method": None,
                       "supabase_pick": sb_view(pid), "candidates": None, "anchors": None,
                       "parsed_places": [r["search_name"] for r in rows], "post_relevant": bool(parsed.get(code, {}).get("relevant")),
                       "skip_reason": parsed.get(code, {}).get("skip_reason") or parsed.get(code, {}).get("note")})
    compare[code] = {"reanalyzed": code not in unavailable, "relevant": bool(parsed.get(code, {}).get("relevant")), "skip_reason": parsed.get(code, {}).get("skip_reason"), "supabase_ids": sbids, "rows": out_rows, "supabase_unmatched": unmatched}
json.dump(compare, open(DATA / "compare.json", "w"), ensure_ascii=False, indent=1)
for f in glob.glob(str(DATA / "check_batch_*.json")): os.remove(f)
checks.sort(key=lambda c: (c["code"], c["order"] if c["order"] is not None else 10**6))
batches, cur = [], []
for c in checks:   # 같은 게시물은 한 묶음에 둔다(캡션과 이미지를 한 번만 보게)
    if cur and len(cur) >= a.batch and cur[-1]["code"] != c["code"]: batches.append(cur); cur = []
    cur.append(c)
if cur: batches.append(cur)
for i, b in enumerate(batches): json.dump(b, open(DATA / f"check_batch_{i:02d}.json", "w"), ensure_ascii=False, indent=1)
if same_checks: json.dump(same_checks, open(DATA / "check_batch_same.json", "w"), ensure_ascii=False, indent=1)
kinds = collections.Counter(r["kind"] for v in compare.values() for r in v["rows"])
print(f"게시물 {len(compare)}(다시 분석 {sum(v['reanalyzed'] for v in compare.values())}) / 가게 {sum(kinds.values())} {dict(kinds)}")
print(f"Supabase 장소 {sum(len(v['supabase_ids']) for v in compare.values())} / 짝지어지지 않음 {sum(len(v['supabase_unmatched']) for v in compare.values())}")
print(f"감사 {len(checks)} → check_batch {len(batches)}개 ({[len(b) for b in batches]})" + (f", 같다고 본 것 다시 보기 {len(same_checks)} → check_batch_same.json" if same_checks else ""))
