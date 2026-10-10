"""인스타 위치 태그와 붙은 장소의 거리를 비교해 다른 지점이 붙었을 가능성이 있는 게시물을 뽑는다.
게시물에 가게 이름이 들어간 위치 태그가 있으면 그 좌표가 가게 위치에 가깝다. 붙은 장소가 태그에서 멀리 떨어져 있으면
같은 이름의 다른 지점이나 다른 가게가 붙었을 수 있다(같은 구 안의 다른 지점, 캡션에 주소가 없는 게시물도 잡힌다).
사용: python3 scripts/location_tag_check.py --zone gwangju → data/region_audit/tagcheck.json, tagcheck_batch_NN.json
뽑는 기준: 도시나 동네 이름이 아닌 가게 이름 태그만 본다. 태그가 붙은 가게의 이름(지점명을 뗀 이름)을 담고 있는데 300m 넘게 떨어졌거나,
가게 하나짜리 게시물에서 태그가 파싱한 가게 이름인데 이름이 다른 장소가 300m 넘게 떨어져 붙은 경우.
"""
import json, glob, math, re, collections
from zonelib import ctx_from_args
ctx, a = ctx_from_args(need_round=False)
AREA = re.compile(r"(South Korea|Korea|대한민국|특별시|광역시|특별자치|신도시|[시군구동읍면리가]$|해수욕장|해변|해안|역$|공원|시장$|거리$|마을$|섬$|산$|호수|저수지|계곡|강$|천$|대학교?$|백화점|아울렛|터미널|공항|항$|포구|전망대|캠퍼스|상가$)", re.I)
CITIES = set("서울 부산 대구 인천 광주 대전 울산 세종 제주 서귀포 수원 성남 고양 용인 부천 안산 안양 남양주 화성 평택 의정부 시흥 파주 김포 광명 하남 구리 오산 군포 의왕 이천 양주 동두천 과천 춘천 원주 강릉 속초 동해 삼척 청주 충주 제천 천안 아산 공주 보령 서산 당진 논산 전주 군산 익산 정읍 남원 김제 고창 부안 목포 여수 순천 나주 광양 담양 곡성 구례 고흥 보성 화순 장흥 강진 해남 영암 무안 함평 영광 장성 완도 진도 신안 포항 경주 김천 안동 구미 영주 영천 상주 문경 경산 칠곡 청도 창원 진주 통영 사천 김해 밀양 거제 양산 의령 함안 창녕 고성 남해 하동 산청 함양 거창 합천 기장 해운대 서면 전포 광안리 송정 남포 동래 첨단 상무 수완 동명 양림 충장".split())
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
def norm(s): return re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
def core(name):   # 지점 이름을 뗀 가게 이름
    toks = (name or "").split()
    if len(toks) > 1 and BRANCH.search(toks[-1]): toks = toks[:-1]
    return BRANCH.sub("", norm(" ".join(toks))) if len(toks) == 1 else norm(" ".join(toks))
def is_area(tag):
    t = tag.strip(); n = norm(t)
    return bool(AREA.search(t)) or not re.search(r"[가-힣]", t) or n in CITIES or any(n == norm(c) + x for c in CITIES for x in ("", "시", "군", "구"))
def mentions(tag, name):   # 태그가 그 가게 이름을 담고 있는가
    tn, cn = norm(tag), core(name)
    return len(cn) >= 2 and (cn in tn or (len(tn) >= 3 and tn in cn))
def dist(la1, lo1, la2, lo2):
    p = math.pi / 180; h = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))

posts = ctx.load_posts()
parse = {}
for f in glob.glob(str(ctx.data / "post_places_merged*.json")):
    for sc, pls in json.load(open(f)).items(): parse.setdefault(sc, pls)
out, st = [], collections.Counter()
for f in sorted(glob.glob(str(ctx.zone_dir / "rounds" / "*" / "seed_data.json"))):
    sd = json.load(open(f)); pl = {p["kakao_place_id"]: p for p in sd["places"]}
    for r in sd["reels"]:
        loc = (posts.get(r["shortcode"]) or {}).get("location") or {}
        if not loc.get("name") or loc.get("lat") is None: continue
        st["태그 있음"] += 1
        tname = loc["name"].strip()
        names = [x["search_name"] for x in parse.get(r["shortcode"], [])]
        if is_area(tname): continue
        st["가게 이름 태그"] += 1
        single = len(r["kakao_place_ids"]) == 1
        for k in r["kakao_place_ids"]:
            p = pl.get(k)
            if not p or p.get("latitude") is None: continue
            d = dist(float(loc["lat"]), float(loc["lng"]), float(p["latitude"]), float(p["longitude"]))
            why = None
            if mentions(tname, p["name"]) and d > 300: why = "태그가 붙은 가게 이름을 담고 있는데 300m 넘게 떨어짐"
            elif single and d > 300 and any(mentions(tname, n) for n in names) and not mentions(tname, p["name"]): why = "태그가 게시물의 가게 이름인데 다른 이름의 장소가 300m 넘게 떨어져 붙음"
            if not why: continue
            st[why] += 1
            out.append({"shortcode": r["shortcode"], "url": f"https://www.instagram.com/p/{r['shortcode']}/", "round": f.split("/")[-2], "why": why, "distance_m": round(d),
                        "tag": {"name": tname, "lat": loc["lat"], "lng": loc["lng"]}, "linked": {"kakao_place_id": k, "name": p["name"], "address": p.get("road_address") or p.get("address"), "category": p.get("category")},
                        "other_links": [pl[x]["name"] for x in r["kakao_place_ids"] if x != k and x in pl][:15], "parsed_names": names[:15],
                        "caption": ((posts.get(r["shortcode"]) or {}).get("caption") or "")[:600]})
AUD = ctx.data / "region_audit"; AUD.mkdir(exist_ok=True)
json.dump(out, open(AUD / "tagcheck.json", "w"), ensure_ascii=False, indent=1)
n = max(1, math.ceil(len(out) / 40)); size = math.ceil(len(out) / n) if out else 0
for i in range(n if out else 0):
    json.dump(out[i * size:(i + 1) * size], open(AUD / f"tagcheck_batch_{i:02d}.json", "w"), ensure_ascii=False, indent=1)
print(f"{ctx.zone_id}: {dict(st)} → 의심 {len(out)}건, tagcheck_batch {n if out else 0}개")
