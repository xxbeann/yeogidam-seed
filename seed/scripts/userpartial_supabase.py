"""운영 Supabase 가 찾은 장소(zones/_userpartial/supabase_found.tsv 의 카카오 장소 번호)의 이름, 분류, 주소, 좌표, 영업 상태를 카카오맵 웹 상세에서 받는다.
시드 규칙으로 다시 찾은 장소와 Supabase 가 찾은 장소를 맞춰 볼 때(userpartial_compare.py) 쓴다. 운영 Supabase 는 읽지 않는다.
쓰는 것: zones/_userpartial/data/supabase_places.json ({카카오 장소 번호: 상세})
사용 (seed/ 에서): python3 scripts/userpartial_supabase.py
"""
import collections, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kakaomap_web import detail

ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / "_userpartial"
rows = [l.split("\t") for l in (ROOT / "supabase_found.tsv").read_text().splitlines()[1:] if l.strip()]
ids = list(dict.fromkeys(x for r in rows for x in r[1].split(",") if x))
out, miss = {}, []
for i, pid in enumerate(ids, 1):
    d = detail(pid)
    if d and d.get("name"): out[pid] = d
    else: miss.append(pid)
    if i % 25 == 0: print(f"[{i}/{len(ids)}]", flush=True)
json.dump(out, open(ROOT / "data" / "supabase_places.json", "w"), ensure_ascii=False, indent=1)
food = sum(1 for d in out.values() if (d.get("category") or "").startswith("음식점"))
print(f"장소 {len(ids)} / 상세 받음 {len(out)} / 못 받음 {len(miss)} {miss} / 음식점 분류 {food}")
print("영업 상태", dict(collections.Counter(str(d.get("status")) for d in out.values())))
