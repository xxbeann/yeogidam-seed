"""검토가 끝난 회차의 REVIEW_recommended.md 에 있는 카카오ID를 data/reviewed_place_ids.json 에 남기고 md 를 지운다.
사용: python3 scripts/mark_reviewed.py --zone gwangju --round 04-tierC
"""
import json, datetime
from zonelib import ctx_from_args
ctx, a = ctx_from_args()
md = ctx.round_dir / "REVIEW_recommended.md"; rv = ctx.data / "reviewed_place_ids.json"
reviewed = json.load(open(rv)) if rv.exists() else {}
n = 0
if md.exists():
    for l in md.read_text().splitlines():
        if l.startswith("|") and not l.startswith("|---") and not l.startswith("|카카오ID"):
            c = [x.strip() for x in l.strip("|").split("|")]
            if c and c[0].isdigit() and c[0] not in reviewed: reviewed[c[0]] = {"name": c[1], "round": f"{ctx.zone_id}/{ctx.round_id}", "reviewed_at": datetime.date.today().isoformat()}; n += 1
    md.unlink()
json.dump(reviewed, open(rv, "w"), ensure_ascii=False, indent=1)
print(f"검토 완료 ID {n}개 추가 → 누적 {len(reviewed)}. {md.name} 삭제.")
