"""옛 이름 키(지역 없이 이름만) 중 게시물이 말한 지역과 확정 장소의 지역이 어긋난 줄을 찾는다(ADR 결정 8 이전에 확정된 줄 점검).
사용: KAKAO_REST_API_KEY=... python3 scripts/region_mismatch.py --zone gwangju  → data/region_mismatch-<날짜>.json
게시물 쪽 지역은 파싱 기록(post_places_merged*.json)의 address_raw 에서 시, 군, 구 토큰을 뽑고, 주소가 없으면 hint 가 시, 군, 구일 때만 쓴다.
확정 장소의 도로명, 지번 주소 토큰에 그 시, 군, 구가 없으면 어긋남이다. 어긋난 (이름, 지역) 쌍마다 "이름 지역"으로 카카오를 다시 찾아
그 지역 후보를 붙인다. 판정은 하지 않는다(서브에이전트나 사람이 keep/replace/split 을 정한다).
"""
import json, os, glob, re, time, datetime, collections, urllib.request, urllib.parse
from zonelib import ctx_from_args, _is_unit
ctx, a = ctx_from_args(need_round=False)
KEY = os.environ.get("KAKAO_REST_API_KEY")
METRO = ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "제주")
PROV = ("경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "충청", "전라", "경상")
def admin_tokens(addr):
    """주소에서 비교에 쓸 시, 군, 구 토큰. 광역시와 도 이름은 빼고, '구', '시'처럼 한 글자는 무시한다."""
    out = []
    for t in (ctx.norm_addr(addr) or "").split():
        t = t.strip(",()")
        if len(t) < 2 or t.startswith(METRO + PROV) and (t in METRO + PROV or t.endswith(("광역시", "특별시", "특별자치시", "특별자치도", "도"))): continue
        if t.endswith(("시", "군", "구")) and not t.endswith(("구청", "시청", "군청")): out.append(t)
        elif out: break   # 시, 군, 구가 이어지다 끊기면(동, 로, 길) 멈춘다
    return out
def hint_token(hint):
    h = (hint or "").strip()
    if ctx.zone.get("region_terms"):
        r = ctx.region_of(h)
        if r: return r
    return h if re.fullmatch(r"[가-힣]{1,4}(시|군|구)", h) and not h.endswith("지구") else ""   # 상무지구, 수완지구 같은 상권 이름은 빼다
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)")
def same_street(addr, paddr):
    """게시물 주소의 도로명+건물번호가 확정 주소에 그대로 있으면 같은 곳이다(행정구역 개편으로 구 이름만 바뀐 경우, 예: 인천 중구 → 영종구)."""
    m = STREET.search(addr or "")
    return bool(m) and f"{m.group(1)} {m.group(2)}" in (paddr or "")
def has_token(addr, tok):
    toks = (addr or "").split()
    if " " in tok: return all(any(_is_unit(t, part) for t in toks) for part in tok.split())
    return any(_is_unit(t, tok) or _is_unit(t, re.sub(r"(시|군|구)$", "", tok)) for t in toks)
def kakao(q):
    if not KEY: return []
    req = urllib.request.Request("https://dapi.kakao.com/v2/local/search/keyword.json?" + urllib.parse.urlencode({"query": q, "size": 15}), headers={"Authorization": f"KakaoAK {KEY}"})
    try: docs = json.load(urllib.request.urlopen(req, timeout=20))["documents"]
    except Exception: return []
    time.sleep(0.3)
    return [{"kakao_place_id": d["id"], "name": d["place_name"], "category": d.get("category_name"), "road_address": d.get("road_address_name") or None, "address": d.get("address_name") or None} for d in docs]

res = ctx.load_resolved()
POSTS = ctx.load_posts()   # 캡션 앞부분을 판정 근거로 붙인다
loaded = {}   # shortcode → (회차, 그 게시물에 붙은 kakao id 목록)
for f in glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json")):
    rid = f.split("/")[-2]
    for r in json.load(open(f))["reels"]: loaded[r["shortcode"]] = (rid, r["kakao_place_ids"])
uses = collections.defaultdict(list)   # 옛 키 → [(shortcode, address_raw, hint)]
for f in sorted(glob.glob(str(ctx.data / "post_places_merged*.json"))):
    for sc, pls in json.load(open(f)).items():
        for pl in pls:
            if pl.get("region"): continue   # 지역 키로 확정되는 항목은 점검 대상이 아니다
            uses[pl["search_name"]].append((sc, pl.get("address_raw"), pl.get("hint")))
out, stats = [], collections.Counter()
for k, e in res.items():
    if " | " in k or not e.get("picked"): continue
    pk = e["picked"]; paddr = f"{pk.get('road_address') or ''} {pk.get('address') or ''}"
    stats["옛 키(확정)"] += 1
    seen, bad = set(), collections.defaultdict(list)
    for sc, addr, hint in uses.get(k, []):
        if (sc, addr, hint) in seen: continue
        seen.add((sc, addr, hint))
        toks = admin_tokens(addr); src = "address"
        if not toks:
            h = hint_token(hint); toks = [h] if h else []; src = "hint"
        if not toks: continue
        miss = [t for t in toks if not has_token(paddr, t)]
        if miss and src == "address" and same_street(addr, paddr): stats["도로명 같아 제외"] += 1; continue
        if miss:
            lr = loaded.get(sc)
            cap = (POSTS.get(sc) or {}).get("caption") or ""
            bad[" ".join(toks)].append({"shortcode": sc, "evidence": src, "address_raw": addr, "hint": hint, "caption": re.sub(r"\s+", " ", cap)[:240],
                                        "loaded_round": lr[0] if lr else None, "linked_to_picked": bool(lr and pk["kakao_place_id"] in lr[1])})
    if not bad: continue
    stats["어긋난 옛 키"] += 1; stats["어긋난 게시물"] += sum(len(v) for v in bad.values())
    groups = []
    for region, posts in bad.items():
        cands = [c for c in kakao(f"{k} {region.split()[-1]}") if has_token(f"{c['road_address'] or ''} {c['address'] or ''}", region.split()[-1])][:6]
        groups.append({"post_region": region, "posts": posts, "region_candidates": cands})
    out.append({"key": k, "picked": {x: pk.get(x) for x in ("kakao_place_id", "name", "category", "road_address", "address")}, "method": e.get("method"),
                "total_uses": len(seen), "mismatch_groups": groups})
path = ctx.data / f"region_mismatch-{datetime.date.today().isoformat()}.json"
json.dump(out, open(path, "w"), ensure_ascii=False, indent=1)
print(f"{ctx.zone_id}: {dict(stats)}, 적재된 게시물 중 확정 장소에 연결된 것 {sum(1 for o in out for g in o['mismatch_groups'] for p in g['posts'] if p['linked_to_picked'])} → {path.name}")
