"""회차 기록 파일을 만든다(RUNBOOK 8): zones/_reco/accounts.csv(다른 zone 과 같은 칸), rounds/reco-1224/round.json. 숫자는 seed_data.json 에서 센다. 사용 (seed/ 에서): python3 scripts/reco_round_files.py <적재일 YYYY-MM-DD>"""
from reco_env import KEYD, RR, RZ
import collections, csv, json, pathlib, sys
Z = pathlib.Path(__file__).resolve().parent.parent / "zones"; D = Z / RZ / "data"; R = Z / RZ / "rounds" / RR
S = json.load(open(R / "seed_data.json")); full = json.load(open(next(iter(sorted(D.glob("feed-bundle-1*.json")))))); META = json.load(open(Z / RZ / "round_meta.json")) if (Z / RZ / "round_meta.json").exists() else {}; posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}
rec = {r["handle"]: r for r in csv.DictReader(open(Z / "_research" / "recommended-accounts-2026-12-24.tsv"), delimiter="\t")}
n, pl = collections.Counter(), collections.defaultdict(set)
for r in S["reels"]: h = posts[r["shortcode"]]["handle"]; n[h] += 1; pl[h] |= set(r["kakao_place_ids"]) | set(r.get("google_place_ids") or [])
cols = "order,zone,handle,followers,exclusivity,posts,display_name,tier,source,db_shares,status,note,collect_status,collect_range,collected_at,posts_collected,reels_seeded,places_seeded,batch".split(",")
with open(Z / RZ / "accounts.csv", "w", newline="") as f:
    w = csv.DictWriter(f, cols); w.writeheader()
    for i, h in enumerate(sorted(full, key=lambda h: -int(rec.get(h, {}).get("overlap") or 0)), 1):
        w.writerow({"order": i, "zone": "전국", "handle": h, "exclusivity": "광역", "tier": META.get("tier", "R"), "source": f"추천 겹침 {rec.get(h, {}).get('overlap', 0 if META else '')}", "db_shares": rec.get(h, {}).get("shares", ""), "status": "확인", "note": rec.get(h, {}).get("registry") or "",
                    "collect_status": "수집완료", "collect_range": META.get("collect_range", "30일(2026-11-24~12-24)"), "collected_at": META.get("collected_at", "2026-12-24"), "posts_collected": len(full[h]), "reels_seeded": n[h], "places_seeded": len(pl[h]), "batch": RR})
L = sum(len(r["kakao_place_ids"]) + len(r.get("google_place_ids") or []) for r in S["reels"])
json.dump({"round_id": RR, "label": META.get("label", "2차 시드: 인스타 추천이 겹치고 회원이 공유한 적 있는 55계정의 최근 30일 글(장소 종류를 가리지 않음)"), "suffix": "", "collected_at": META.get("collected_at", "2026-12-24"), "loaded_at": sys.argv[1], "accounts": sorted(full), "kind": META.get("kind", "recommended"),
           "result": {"reels": len(S["reels"]), "places": len(S["places"]), "google_places": len(S.get("google_places") or []), "links": L}}, open(R / "round.json", "w"), ensure_ascii=False, indent=1)
print(len(full), "계정 /", len(S["reels"]), len(S["places"]), "Google", len(S.get("google_places") or []), "연결", L, "/ 시드에 하나도 안 들어간 계정", [h for h in full if not n[h]])
print("적게 들어간 계정", sorted(((h, len(full[h]), n[h]) for h in full), key=lambda x: x[2] / max(1, x[1]))[:8])
