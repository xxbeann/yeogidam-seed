"""공유 이력 계정을 회차로 나눈다. 공유 근거 순서(수도권 장소 공유 수, 공유자 수, 팔로워)대로 채우고, 한 회차는 12개월 추정 게시물 LIMIT 개까지 담는다.
사용: python3 zones/seoul/data/plan_rounds.py [LIMIT=4500]  → data/round_plan-<날짜>.json, zone.json registry.next
"""
import csv, json, pathlib, sys
D = pathlib.Path(__file__).parent; Z = D.parent; DAY = "2026-10-07"; LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 4500
share = {r["handle"]: r for r in csv.DictReader(open(D / f"shared_authors-{DAY}.csv"))}
acc = sorted(csv.DictReader(open(Z / "accounts.csv")), key=lambda a: (-(int(share[a["handle"]]["core"]) + int(share[a["handle"]]["outer"])), -int(share[a["handle"]]["sharers"]), -int(a["followers"] or 0)))
rate = {r["handle"]: r for r in csv.DictReader(open(D / f"post_rate-{DAY}.csv"))}
rounds, cur, n = [], [], 0
for a in acc:
    e = int((rate.get(a["handle"]) or {}).get("est_posts_12m") or 0)
    if cur and n + e > LIMIT: rounds.append((cur, n)); cur, n = [], 0
    cur.append((a["handle"], e)); n += e
if cur: rounds.append((cur, n))
plan = [{"round_id": f"{i:02d}-shared-{i}", "accounts": [h for h, _ in r], "est_posts_12m": n} for i, (r, n) in enumerate(rounds, 1)]
json.dump(plan, open(D / f"round_plan-{DAY}.json", "w"), ensure_ascii=False, indent=1)
total = sum(p["est_posts_12m"] for p in plan)
lines = [f"공유 이력 계정 {len(acc)}개의 12개월 추정 게시물은 {total:,}개다(첫 페이지 33개로 외삽, data/post_rate-{DAY}.csv). 한 회차는 {LIMIT:,}개 안쪽으로 잡아 아래처럼 {len(plan)}회차로 나눈다. 순서는 공유 근거 순이다(수도권 장소 공유 수, 공유자 수, 팔로워 순). 회차마다 채집이 끝나면 실제 개수로 다음 회차 경계를 다시 잡는다. 캡션 파싱과 이미지 판독은 클라우드 세션(cloud/<회차> 브랜치)에서 돌린다.",
         "", "| 회차 | 계정 수 | 12개월 추정 게시물 | 계정 |", "|---|---|---|---|"]
for p in plan: lines.append(f"| {p['round_id']} | {len(p['accounts'])} | {p['est_posts_12m']:,} | {', '.join(p['accounts'])} |")
z = json.load(open(Z / "zone.json")); z["registry"]["next"] = "\n".join(lines); json.dump(z, open(Z / "zone.json", "w"), ensure_ascii=False, indent=1)
for p in plan: print(p["round_id"], len(p["accounts"]), p["est_posts_12m"])
print("합계", total)
