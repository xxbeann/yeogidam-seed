"""카카오 장소 상세(panel3)가 404 인 시드 장소(zones/_review/kakao_404_places.json)의 다시 등록된 장소 후보를 찾는다.
가게가 카카오맵에서 지워졌으면 폐업했거나, 같은 가게가 새 ID 로 다시 등록된 경우가 많다. 옛 ID 의 상세를 한 번 더 확인하고,
이름(지점명을 뗀 이름)과 주소(도로명과 번지, 지번)로 카카오맵 웹을 찾아 음식점 후보를 모은다.
사용: python3 scripts/kakao_gone_candidates.py → zones/_review/kakao_404_batch.json (서브에이전트 판정 → kakao_404_decisions.json)
"""
import json, re, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from kakaomap_web import search, detail
REVIEW = pathlib.Path(__file__).resolve().parent.parent / "zones" / "_review"
STREET = re.compile(r"([가-힣A-Za-z0-9]+(?:로|길))\s*(\d+(?:-\d+)?)")
LOT = re.compile(r"([가-힣0-9]+(?:동|가|리|읍|면))\s+(산?\d+(?:-\d+)?)")
BRANCH = re.compile(r"(본점|직영점|[가-힣A-Za-z0-9]+점)$")
def norm(s): return re.sub(r"[^가-힣a-z0-9]", "", (s or "").lower())
def core(name):
    toks = (name or "").split()
    if len(toks) > 1 and BRANCH.search(toks[-1]): toks = toks[:-1]
    c = norm(" ".join(toks))
    return BRANCH.sub("", c) if len(toks) == 1 and len(BRANCH.sub("", c)) >= 2 else c

src = json.load(open(REVIEW / "kakao_404_places.json"))["places"]
out = []
for p in src:
    still = detail(p["kakao_place_id"])
    road, jibun = p.get("road_address") or "", p.get("address") or ""
    m, l = STREET.search(road), LOT.search(jibun)
    area = (l.group(1) if l else (jibun.split()[2] if len(jibun.split()) > 2 else ""))
    qs = [p["name"], f"{core(p['name'])} {area}".strip()]
    if m: qs.append(f"{m.group(1)} {m.group(2)}")
    if l: qs.append(f"{l.group(1)} {l.group(2)}")
    cands, seen = [], {p["kakao_place_id"]}
    for q in list(dict.fromkeys(qs)):
        for c in search(q):
            if c["kakao_place_id"] in seen or not (c.get("category") or "").startswith("음식점"): continue
            seen.add(c["kakao_place_id"])
            addrs = f"{c.get('road_address') or ''} {c.get('address') or ''}"
            c["name_hit"] = bool(core(p["name"])) and (core(p["name"]) in norm(c["name"]) or core(c["name"]) in norm(p["name"]))
            c["addr_hit"] = bool((m and f"{m.group(1)} {m.group(2)}" in addrs) or (l and f"{l.group(1)} {l.group(2)}" in addrs))
            cands.append(c)
    cands.sort(key=lambda c: (not (c["name_hit"] and c["addr_hit"]), not c["name_hit"], not c["addr_hit"]))
    out.append({"kakao_place_id": p["kakao_place_id"], "name": p["name"], "category": p.get("category"), "road_address": road, "address": jibun,
                "old_detail_now": "다시 나옴" if still else "404", "links": p["links"],
                "candidates": [f"{c['kakao_place_id']} {c['name']} | {c.get('road_address') or c.get('address')} | {(c.get('category') or '').split(' > ')[-1]}{' | 이름 겹침' if c['name_hit'] else ''}{' | 주소 같음' if c['addr_hit'] else ''}" for c in cands[:8]]})
json.dump(out, open(REVIEW / "kakao_404_batch.json", "w"), ensure_ascii=False, indent=1)
print(f"{len(out)}곳 | 옛 ID 가 다시 나온 곳 {sum(1 for o in out if o['old_detail_now'] != '404')} | 이름과 주소가 같은 후보가 있는 곳 {sum(1 for o in out if any('이름 겹침 | 주소 같음' in c for c in o['candidates']))} | 후보 없음 {sum(1 for o in out if not o['candidates'])}")
