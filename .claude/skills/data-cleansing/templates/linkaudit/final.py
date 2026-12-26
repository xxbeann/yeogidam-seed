"""성공 게시물 검사 마지막 단계: 결과를 seed/zones/_linkaudit 에 쓴다(seed-data 14차 la14/final.py 를 회차 설정으로 바꾼 본보기).
- wrong_links_<날짜>.json: 바꾸거나 뺄 연결(items, Google 연결 포함)과 목록 글에서 빠진 가게(adds), adds 가 있는 게시물의 칸 순서(lists), 옳은 장소가 해외라 넣을 수 없는 연결(overseas_only, 목록으로만)
- link_review_<날짜>.json: 연결 모두의 판단(코드, Sonnet, Opus, 사용자 결정)과 근거
- ambiguous_links_<날짜>.json: 가를 수 없어 그대로 두는 연결(있을 때만)
- checkpoint.json: 다음 감사 기준(data-migration 조회 값)과 이번 숫자, 지난 감사 값은 history 에 남긴다
decisions.json(사용자 결정과 본 세션 판단)이 Opus 판단보다 앞선다. 회차마다 바뀌는 설명 글은 round.json linkaudit.scope, rules_extra 에 적는다."""
import collections, datetime, glob, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
LA = rc.CFG.get("linkaudit", {})
OUT = rc.LINKAUDIT
SRC = rc.WORK_AUDIT
d = rc.load_media(SRC / "media.json")
M = {m["mediaId"]: m for m in d["media"]}
L = {p["linkId"]: (m, p) for m in d["media"] for p in m["places"]}
auto = set(json.load(open(HERE / "auto_same.json"))["auto_same"])
son = json.load(open(HERE / "sonnet_all.json")); srows = {int(k): v for k, v in son["rows"].items()}
op_rows, op_adds, op_posts = {}, [], {}
for f in sorted(glob.glob(str(HERE / "op_out" / "op_*.json"))):
    o = json.load(open(f))
    for r in o["rows"]:
        assert r["link_id"] not in op_rows, r["link_id"]; op_rows[r["link_id"]] = r
    op_adds += o["adds"]
    for p in o["posts"]: op_posts[p["shortcode"]] = p
want = {t["link_id"] for f in sorted(glob.glob(str(HERE / "op_in" / "op_*.json"))) for it in json.load(open(f))["items"] for t in it["targets"]}
assert want == set(op_rows), ("Opus 빠짐", sorted(want - set(op_rows)), sorted(set(op_rows) - want))
extra = {r["link_id"]: r for r in json.load(open(HERE / "extra_rows.json"))} if (HERE / "extra_rows.json").exists() else {}
dec = json.load(open(HERE / "decisions.json")) if (HERE / "decisions.json").exists() else {}   # 바꿀 판단이 없는 회차에는 파일이 없다. {"rows": {link_id: row 덮어쓰기}, "adds": {"shortcode|order": add 덮어쓰기 또는 null(지움)}, "place_override": {kakao_id: {opening_hours, menus, evidence}}}
for k, v in dec.get("rows", {}).items(): extra[int(k)] = v
po = dec.get("place_override", {})
def fix_place(pl):
    if pl and pl.get("kakao_place_id") in po: pl = {**pl, **po[pl["kakao_place_id"]]}
    return pl
final = {}
for lid, (m, p) in L.items():
    if lid in extra: r = extra[lid]; stage = r.get("stage", "seed-data 확인")
    elif lid in op_rows: r = op_rows[lid]; stage = "Opus(사진과 영상)"
    elif lid in auto: r = {"verdict": "same", "reason": "장소 이름과 주소의 동네나 길 이름이 캡션에 함께 있음"}; stage = "코드"
    else:
        s = srows[lid]; assert s["verdict"] == "same", (lid, s["verdict"]); r = {"verdict": "same", "reason": s["reason"]}; stage = "Sonnet(캡션)"
    assert not r.get("needs_user"), ("사용자 결정이 남음", lid)
    assert not r.get("needs_screen"), ("카카오맵 화면 검색이 남음(decisions.json rows 에 답을 적는다)", lid)
    final[lid] = (r, stage)
c = collections.Counter(r["verdict"] for r, _ in final.values())
print("final verdicts", dict(c))
items, overseas_only = [], []
for lid in sorted(final):
    r, stage = final[lid]
    if r["verdict"] != "wrong": continue
    m, p = L[lid]
    row = {"link_id": lid, "wrong_place_id": p["placeId"], "shortcode": m["shortcode"], "media_id": m["mediaId"], "wrong_place_name": p["name"],
           "map_provider": p.get("mapProvider"), "correct": fix_place(r.get("correct")), "correct_google": r.get("correct_google"), "already_linked": r.get("already_linked"), "reason": r["reason"]}
    if p.get("mapProvider") != "KAKAO":
        row.update({"external_place_id": p.get("externalPlaceId"), "country_code": p.get("countryCode")})
    if r.get("overseas_only"):   # 옳은 장소가 해외라 Google 에만 있어 도구로 넣을 수 없는 연결은 목록으로만 넘긴다(2026-11-15 data-migration 부탁)
        overseas_only.append({**row, "overseas_place": r.get("overseas_place")}); continue
    items.append(row)
for x in dec.get("prev_audit_items", []):   # 지난 감사에서 목록으로만 넘긴 연결을 같은 기준으로 바꾸는 것(6차 Kita Onsen)
    items.append({k: x.get(k) for k in ("link_id", "wrong_place_id", "shortcode", "media_id", "wrong_place_name", "map_provider", "correct", "correct_google", "audit", "reason")} | {"already_linked": None})
adds = []
drop = {k for k, v in dec.get("adds", {}).items() if v is None}
for a in op_adds:
    key = f"{a['shortcode']}|{a['order']}"
    if key in drop: continue
    a = {**a, **dec.get("adds", {}).get(key, {})}
    assert not a.get("needs_user"), ("사용자 결정이 남은 칸", key)
    assert not a.get("needs_screen"), ("카카오맵 화면 검색이 남은 칸(decisions.json adds 에 답과 needs_screen null 을 적는다)", key)
    row = {"shortcode": a["shortcode"], "media_id": a["media_id"], "order": a["order"], "name_in_post": a.get("name_in_post"),
           "place": fix_place(a.get("place")), "seen": a.get("seen"), "reason": a["reason"]}
    if a.get("google") is not None or a.get("found_shop") is not None: row |= {"google": a.get("google"), "found_shop": a.get("found_shop")}
    adds.append(row)
for k, v in dec.get("adds", {}).items():   # 결정으로 새로 생긴 칸
    if v and not any(f"{a['shortcode']}|{a['order']}" == k for a in op_adds): adds.append(v)
adds.sort(key=lambda a: (a["media_id"], a["order"]))
for key in ((a["shortcode"], a["order"]) for a in adds): pass
dup = collections.Counter((a["shortcode"], a["order"]) for a in adds); assert max(dup.values(), default=1) == 1, dup.most_common(3)
dupk = collections.Counter((a["shortcode"], (a["place"] or {}).get("kakao_place_id")) for a in adds if a["place"]); assert max(dupk.values(), default=1) == 1, dupk.most_common(3)
# 같은 게시물에서 옳은 가게로 바꾸는 장소와 새로 붙일 장소가 겹치지 않는지
for a in adds:
    if not a["place"]: continue
    for it in items:
        if it["shortcode"] == a["shortcode"] and (it["correct"] or {}).get("kakao_place_id") == a["place"]["kakao_place_id"]: raise SystemExit(f"겹침 {a['shortcode']} {a['place']['name']}")
    for p in M[a["media_id"]]["places"]:
        if p["kakaoPlaceId"] == a["place"]["kakao_place_id"]: raise SystemExit(f"이미 붙은 장소를 다시 붙임 {a['shortcode']} {p['name']}")
lists = []
for code in sorted({a["shortcode"] for a in adds}):
    p = op_posts.get(code)
    lists.append({"shortcode": code, "media_id": M[[k for k in M if M[k]["shortcode"] == code][0]]["mediaId"], "list_total": dec.get("list_totals", {}).get(code) or (p or {}).get("list_total"), "list": dec.get("lists", {}).get(code) or (p or {}).get("list")})
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec="seconds")
rules = ["items 는 바꾸거나 뺄 연결이다. correct 는 게시물이 그 칸에 소개한 옳은 가게이고, 찾지 못했거나 문을 닫았거나 게시물이 소개하지 않은 장소라 빼는 연결이면 null 이며 reason 에 이유를 적었다.",
         "already_linked 는 옳은 가게가 같은 게시물에 이미 붙어 있을 때의 운영 place_id 이고, 그때는 잘못 붙은 연결만 빼면 된다.",
         "adds 는 게시물이 소개했는데 연결되지 않은 장소다. order 는 게시물 목록에서 그 장소의 칸 번호(1부터)이고, 기존 연결은 그대로 두는 게시물이라 lists 에 칸마다 지금 연결(link_id)과 새로 붙일 장소(add_kakao_id)를 적었다. place 가 null 인 칸은 붙이지 않고 reason 에 이유를 적었다.",
         "영업시간과 메뉴는 카카오맵 상세를 먼저 쓰고 카카오맵에 없는 칸만 게시물 값으로 채웠으며(#610 형식), evidence 에 열마다 출처를 적었다.",
         "판단 기준은 README 의 「사용자가 정한 기준」(2026-11-09)과 2026-11-11 에 사용자가 정한 것(README 2차 절)을 따랐다."]
rules += LA.get("rules_extra", [])
scope = LA.get("scope") or (f"운영 EXTRACTED 성공 게시물 {len(M)}개에 앱이 붙인 장소 연결 {len(final)}건 감사({d['checkpoint']['snapshotUtc'][:19]} UTC 조회, "
                          f"media_places.id {d['checkpoint']['previousMaxMediaPlacesId'] + 1}~{d['checkpoint']['maxMediaPlacesId']} 가운데 data-migration 이 넣지 않은 연결)에서 바꾸거나 뺄 연결과 목록 글에서 빠진 장소")
json.dump({"version": 1, "createdAt": now, "scope": scope,
           "rules": rules, "items": items, "adds": adds, "lists": lists, "overseas_only": overseas_only}, open(OUT / rc.WRONG_NAME, "w"), ensure_ascii=False, indent=1)
open(OUT / rc.WRONG_NAME, "a").write("\n")
review = []
for lid in sorted(final):
    r, stage = final[lid]; m, p = L[lid]
    review.append({"link_id": lid, "media_id": m["mediaId"], "shortcode": m["shortcode"], "place_id": p["placeId"], "place_name": p["name"], "stage": stage,
                   "verdict": r["verdict"], "seen": r.get("seen"), "reason": r["reason"]} | ({"kakao_alt": r.get("kakao_alt")} if "kakao_alt" in r else {}))
counts = {"links": len(final), **{k: v for k, v in sorted(c.items())}, "same_by_code": sum(1 for r, s in final.values() if s == "코드"),
          "same_by_sonnet": sum(1 for r, s in final.values() if s == "Sonnet(캡션)"), "same_by_opus": sum(1 for r, s in final.values() if s == "Opus(사진과 영상)" and r["verdict"] == "same"),
          "wrong_with_correct": sum(1 for x in items if x["correct"]), "wrong_already_linked": sum(1 for x in items if x["already_linked"]),
          "wrong_google_correct": sum(1 for x in items if x.get("correct_google") and not x.get("audit")), "prev_audit_items": sum(1 for x in items if x.get("audit")),
          "wrong_no_correct": sum(1 for x in items if not x["correct"] and not x.get("correct_google") and not x["already_linked"]), "wrong_google": sum(1 for x in items if x["map_provider"] != "KAKAO" and not x.get("audit")), "overseas_only": len(overseas_only),
          "adds": len(adds), "adds_found": sum(1 for a in adds if a["place"] or a.get("google")), "adds_not_found": sum(1 for a in adds if not a["place"] and not a.get("google"))}
p = OUT / rc.REVIEW_NAME
p.write_text('{\n "version": 1,\n "createdAt": ' + json.dumps(now) + ',\n "counts": ' + json.dumps(counts, ensure_ascii=False) + ',\n "items": [\n'
             + ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in review) + "\n ]\n}\n")
assert json.load(open(p))["items"] == review
amb = [x for x in review if x["verdict"] in ("branch_unclear", "not_shown")]
if amb:
    q = OUT / rc.AMBIG_NAME
    q.write_text('{\n "version": 1,\n "createdAt": ' + json.dumps(now) + ',\n "scope": "사진과 영상까지 봐도 지점을 가를 수 없거나 게시물에서 칸을 찾지 못해 그대로 두는 연결",\n "items": [\n'
                 + ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in amb) + "\n ]\n}\n")
import subprocess
old = json.loads(rc.git_show("seed/zones/_linkaudit/checkpoint.json"))   # 회차를 시작할 때 커밋된 값을 읽어 다시 돌려도 지난 감사 값이 겹치지 않게 한다
cp = json.load(open(SRC / "checkpoint.json"))
hist = old.pop("history", [])
json.dump({**cp, "auditedBy": LA.get("audited_by") or f"{rc.CFG.get('operator', 'seed-data')} {rc.ROUND}(배치 작업)", "counts": counts, "history": hist + [old]}, open(OUT / "checkpoint.json", "w"), ensure_ascii=False, indent=1)
open(OUT / "checkpoint.json", "a").write("\n")
# targets.tsv 의 이번 회차 줄에 Sonnet 이 캡션으로 가르지 못한 수를 적는다
t = (OUT / "targets.tsv").read_text().splitlines(); out = [t[0]]
for line in t[1:]:
    f = line.split("\t")
    if f[-1] == rc.ROUND:
        mid = int(f[1]); lids = [p["linkId"] for p in M[mid]["places"]]
        f[3] = str(sum(1 for l in lids if srows.get(l, {}).get("verdict") == "branch_unclear")); f[4] = str(sum(1 for l in lids if srows.get(l, {}).get("verdict") == "not_in_caption")); f[5] = "0"
    out.append("\t".join(f))
(OUT / "targets.tsv").write_text("\n".join(out) + "\n")
print(json.dumps(counts, ensure_ascii=False))
