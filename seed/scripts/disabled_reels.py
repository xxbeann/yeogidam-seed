"""꺼 둔 시드 릴스 목록을 만든다 → zones/_review/disabled_reels.json, zones/_review/DISABLED_REELS.md
꺼 둔 릴스: 운영 DB 에서 시드 릴스의 미리 분석해 둔 결과(reel_extractions)를 cacheable = false 로 둔 것. 사용자가 공유하면 처음부터 분석한다.
시드 파일(seed_data.json)은 장소가 없는 릴스를 빼므로 이 릴스들은 시드 파일에 없다.
사용: python3 scripts/disabled_reels.py
  운영 DB 는 SUPABASE_SERVICE_ROLE_KEY 로 PostgREST 를 읽고, 막혀 있으면 zones/_review/disabled_reels_db.json 스냅샷을 쓴다.
  꺼 둔 이유는 zones/<zone>/data/region_audit/ 의 정정 기록에서 찾는다. 시드 파일에서는 장소가 다 빠졌지만 운영 DB 에 아직 넣지 못한
  변경(human_changes, listaudit_changes, tagcheck_changes, kakao404_changes, addrcheck_changes, misc_changes, human2_changes 의 빼기)으로 꺼질 릴스는 "DB 반영 대기"로 함께 적는다.
"""
import json, glob, os, re, collections, datetime, urllib.request, urllib.error, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from zonelib import Ctx
ROOT = pathlib.Path(__file__).resolve().parent.parent; REVIEW = ROOT / "zones" / "_review"
SEED_USER = "2507752c-cfe6-4c3c-bf04-3cc4c473aa8d"; URL = "https://hbbrgudsbvnwuylxqlta.supabase.co"
ZONES = ["gwangju", "busan", "seoul"]

def from_db():
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not key: return None
    def get(q):
        req = urllib.request.Request(f"{URL}/rest/v1/{q}", headers={"apikey": key, "Authorization": f"Bearer {key}"})
        return json.load(urllib.request.urlopen(req, timeout=60))
    try:
        reels = []
        for off in range(0, 100000, 1000):
            part = get(f"reels?select=instagram_shortcode,extraction_id&user_id=eq.{SEED_USER}&extraction_id=not.is.null&order=id&offset={off}&limit=1000")
            reels += part
            if len(part) < 1000: break
        ext = {r["extraction_id"]: r["instagram_shortcode"] for r in reels}
        off_ids = []
        for i in range(0, len(ext), 200):
            ids = ",".join(f'"{x}"' for x in list(ext)[i:i + 200])
            off_ids += [e["id"] for e in get(f"reel_extractions?select=id&cacheable=eq.false&id=in.({ids})")]
        rows = []
        for eid in off_ids:
            n = len(get(f"reel_extraction_places?select=place_id&extraction_id=eq.{eid}"))
            rows.append({"shortcode": ext[eid], "places": n})
        return rows, f"운영 DB({datetime.date.today()})"
    except (urllib.error.HTTPError, urllib.error.URLError) as e:
        print(f"운영 DB 를 읽지 못해 스냅샷을 쓴다: {e}", file=sys.stderr); return None

got = from_db()
if not got:
    snap = json.load(open(REVIEW / "disabled_reels_db.json")); got = (snap["rows"], f"스냅샷 {snap['taken_at']}(`disabled_reels_db.json`)")
db_rows, source = got
db_off = {r["shortcode"]: r for r in db_rows}

# 장소 이름: 확정 기록과 정정 때 받은 새 장소 상세
names = {}
for z in ZONES:
    ctx = Ctx(z)
    for e in ctx.load_resolved().values():
        if e.get("picked"): names.setdefault(e["picked"]["kakao_place_id"], e["picked"]["name"])
    for f in glob.glob(str(ctx.data / "region_audit" / "*new_places.json")):
        for k, v in json.load(open(f)).items(): names.setdefault(k, v.get("name"))

def category(text):
    t = text or ""
    if re.search(r"404 로 사라졌", t): return "폐업(카카오에서 장소가 사라짐)"
    if re.search(r"폐업|영업 종료|폐점", t): return "폐업"
    if re.search(r"음식점이 아니|음식점 아님|분류가 .*(관광|공원|전시|여가|미용|의료|공방|숙박)|nonfood|광고|축제|전시장|도서관|영화관", t): return "맛집이 아닌 장소"
    if re.search(r"노점|시장 안|장날|푸드트럭|트럭", t): return "카카오맵에 없음(노점, 시장 가게)"
    if re.search(r"팝업|기간 한정|행사", t): return "카카오맵에 없음(기간 한정 팝업, 행사)"
    if re.search(r"새로 (연|생긴)|신규 오픈|아직 (지도|카카오)", t): return "카카오맵에 없음(새로 연 가게)"
    return "카카오맵에 없음(등록 안 됨, 주소에 다른 가게만 있음)"

DECIDED = {   # 사람 판정(2026-10-12)으로 연결 없이 두기로 정한 릴스
    "DUUlg2DgdRK": ("카카오맵에 없음(등록 안 됨, 주소에 다른 가게만 있음)", "사람 판정(2026-10-12): 몬스터치즈랩 기장 매장(오시리아스퀘어 3층 351호)은 카카오에 없고, 같은 호수의 카페 시랑으로 대신하지 않는다."),
}
out = []
for z in ZONES:
    ctx = Ctx(z); A = ctx.data / "region_audit"; posts = ctx.load_posts()
    parse = {}
    for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
        for sc, pls in json.load(open(f)).items(): parse.setdefault(sc, pls)
    infile = {r["shortcode"] for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")) for r in json.load(open(f))["reels"]}
    dec = {}
    for P in ("web", "web2", "web3"):
        for f in sorted(glob.glob(str(A / f"{P}_decisions_*.json"))):
            for d in json.load(open(f)): dec[(d["key"], d["post_region"])] = (P, d)
    events = collections.defaultdict(list)   # 게시물 → (이유 글, 뺀 카카오 ID, 반영 여부)
    def load(name): return json.load(open(A / name)) if (A / name).exists() else []
    for e in load("db_fix_log.json"):
        if e.get("decision") != "drop" or e.get("error"): continue
        P, d = dec.get((e["key"], e["post_region"]), (None, None))
        if d is None: why = f"지점 정정에서 뺀 {e['key']}을 카카오맵 웹에서 다시 찾았지만 게시물 지역의 후보가 없었다."
        elif d["decision"] == "nonfood" or d.get("third_pass") == "nonfood": why = f"{e['key']}: 음식점이 아니다. {d.get('reason') or ''}"
        elif d["decision"] == "unsure": why = f"사람 판정 대기(HUMAN_REVIEW.md). {d.get('reason') or ''}"
        elif d["decision"] == "match": why = f"{e['key']}: 맞는 장소는 찾았지만 음식점이 아니거나 같은 게시물의 다른 분석 결과가 이미 쓰이고 있다. {d.get('reason') or ''}"
        else: why = f"{e['key']}: {d.get('reason') or d.get('evidence') or ''}"
        events[e["shortcode"]].append((why, e.get("old_kakao_place_id"), True))
    for name, label in (("nonfood_fix_log.json", "정정으로 바꾼 장소가 음식점이 아니어서 뺐다"), ("closed_fix_log.json", "폐업"), ("golden_fix_log.json", None), ("unsure_fix_log.json", None)):
        for e in load(name):
            if e.get("decision") == "drop" and not e.get("error"):
                events[e["shortcode"]].append((label or e.get("reason") or "", e.get("old_kakao_place_id"), True))
    for name in ("human_changes.json", "listaudit_changes.json", "tagcheck_changes.json", "kakao404_changes.json", "addrcheck_changes.json", "misc_changes.json", "human2_changes.json"):   # 시드 파일에만 반영(운영 DB 대기)
        for e in load(name):
            if e.get("decision") == "drop": events[e["shortcode"]].append((e.get("reason") or "", e.get("old_kakao_place_id"), False))
    for sc, evs in events.items():
        off_now = sc in db_off
        pending = not off_now and sc not in infile and any(not applied for _, _, applied in evs)
        if not off_now and not pending: continue
        if off_now and db_off[sc]["places"] > 0:
            cat, why = "다른 분석 결과가 대신 쓰임", "맞는 장소를 다시 붙였지만, 같은 게시물을 앱이 따로 분석한 결과(같은 장소)가 먼저 재사용되고 있어 이 결과는 켤 수 없다(유일 인덱스)."
        elif sc in DECIDED:
            cat, why = DECIDED[sc]
        elif off_now and sc in infile:
            cat, why = "시드 파일에 다시 붙임", "운영 DB 에서는 꺼져 있지만 시드 파일에서 맞는 장소를 다시 붙였다. 이관이 seed_data.json 을 읽어 RDS 로 옮긴다."
        else:
            why = " / ".join(dict.fromkeys(w for w, _, _ in evs if w))[:400]
            cat = "사람 판정 대기" if "사람 판정 대기" in why else category(why)
        removed = [names.get(str(k), str(k)) for _, k, _ in evs if k]
        intro = [p["search_name"] for p in parse.get(sc, [])][:6]
        out.append({"zone": z, "shortcode": sc, "url": f"https://www.instagram.com/p/{sc}/", "status": "꺼 둠" if off_now else "DB 반영 대기",
                    "category": cat, "removed": list(dict.fromkeys(removed)), "introduced": intro,
                    "caption": ((posts.get(sc) or {}).get("caption") or "").split("\n")[0][:80], "reason": why})
missing = sorted(set(db_off) - {o["shortcode"] for o in out})
for sc in missing: out.append({"zone": "?", "shortcode": sc, "url": f"https://www.instagram.com/p/{sc}/", "status": "꺼 둠", "category": "기록 없음", "removed": [], "introduced": [], "caption": "", "reason": "정정 기록에서 이유를 찾지 못했다."})
out.sort(key=lambda o: (o["status"] != "꺼 둠", o["category"], o["zone"], o["shortcode"]))
json.dump({"source": source, "generated": str(datetime.date.today()), "reels": out}, open(REVIEW / "disabled_reels.json", "w"), ensure_ascii=False, indent=1)

cnt = collections.Counter((o["status"], o["category"], o["zone"]) for o in out)
cats = sorted({(s, c) for s, c, _ in cnt}, key=lambda x: (x[0] != "꺼 둠", -sum(v for (s, c, _), v in cnt.items() if (s, c) == x)))
def cell(t): return (t or "").replace("|", "/").replace("\n", " ")
md = [f"# 꺼 둔 시드 릴스 ({datetime.date.today()} 기준)", "",
      "운영 DB 에서 시드 릴스의 미리 분석해 둔 결과(`reel_extractions`)를 `cacheable = false` 로 꺼 둔 릴스 목록이다. 지점을 바로잡다가 붙은 장소가 하나도 남지 않은 릴스를 꺼서, 사용자가 공유하면 \"장소 없음\"을 바로 보여 주지 않고 앱이 처음부터 분석하게 했다. 릴스 기록, 썸네일, 분석 결과 행은 지우지 않았다.",
      "", "- 시드 파일(`seed_data.json`)은 장소가 없는 릴스를 빼므로 이 목록의 릴스는 시드 파일에 없다. Supabase 에서 RDS 로 옮기는 이관은 이 릴스를 옮기지 않는다(2026-10-10 결정, SEEDED 게시물은 장소가 있어야 한다). 컷오버 뒤 누가 공유하면 Spring 파이프라인이 새로 분석한다.",
      "- 다시 켜기: 맞는 장소를 찾으면 `scripts/add_place_links.mjs` 로 연결을 붙인다. 정정으로 꺼 둔 결과는 이때 다시 켜진다. 같은 게시물에 재사용 중인 다른 분석 결과가 있으면 유일 인덱스(`reel_extractions_active_cache_key`) 때문에 켤 수 없다.",
      "- 다시 뽑기: 릴스를 끄거나 켠 뒤 `python3 scripts/disabled_reels.py`. 운영 DB 를 읽을 수 없으면 `disabled_reels_db.json` 스냅샷을 쓴다.",
      f"- 이번 목록의 운영 DB 기준: {source}. \"DB 반영 대기\"는 시드 파일에서는 장소가 다 빠졌지만 Supabase 가 막혀 운영 DB 에 아직 넣지 못한 변경으로, 넣으면 꺼진다.",
      "", "## 이유별 개수", "", "| 상태 | 이유 | 광주 | 부산 | 서울 | 합계 |", "|---|---|---|---|---|---|"]
for s, c in cats:
    row = [cnt.get((s, c, z), 0) for z in ZONES]
    md.append(f"| {s} | {c} | " + " | ".join(str(x) for x in row) + f" | {sum(row)} |")
md.append(f"| | 합계 | " + " | ".join(str(sum(v for (s, c, zz), v in cnt.items() if zz == z)) for z in ZONES) + f" | {len(out)} |")
for s, c in cats:
    md += ["", f"## {s}: {c}", "", "| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |", "|---|---|---|---|---|"]
    for o in out:
        if (o["status"], o["category"]) != (s, c): continue
        md.append(f"| {o['zone']} | [{o['shortcode']}]({o['url']}) | {cell(', '.join(o['introduced']) or o['caption'])} | {cell(', '.join(o['removed']))} | {cell(o['reason'])} |")
open(REVIEW / "DISABLED_REELS.md", "w").write("\n".join(md) + "\n")
print(f"꺼 둔 릴스 {sum(1 for o in out if o['status'] == '꺼 둠')}, DB 반영 대기 {sum(1 for o in out if o['status'] != '꺼 둠')} → zones/_review/DISABLED_REELS.md ({source})")
for (s, c) in cats: print(f"  {s} {c}: {sum(v for (ss, cc, _), v in cnt.items() if (ss, cc) == (s, c))}")
