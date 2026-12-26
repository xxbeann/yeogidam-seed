"""루트 현황판 STATUS.md 생성. zones.csv 의 zone 마다 계정 수, 적재완료 계정, 시드 릴스·장소, 마지막 수집·적재, 다음 갱신 예정을 로컬 파일에서 계산한다.
사용: python3 scripts/status.py     (seed/STATUS.md 를 덮어쓴다)
"""
import csv, json, glob, datetime, pathlib, collections
from zonelib import SEED_ROOT
zones = list(csv.DictReader(open(SEED_ROOT / "zones.csv")))
rows, detail = [], []
today = datetime.date.today()
tot = collections.Counter(); all_places = set()
for z in zones:
    zd = SEED_ROOT / "zones" / z["zone_id"]; zj = json.load(open(zd / "zone.json")) if (zd / "zone.json").exists() else {}
    acc = list(csv.DictReader(open(zd / "accounts.csv"))) if (zd / "accounts.csv").exists() else []
    done = [a for a in acc if a.get("collect_status", "").startswith(("적재완료", "수집완료"))]
    last_collect = max((a.get("collected_at") or "" for a in acc), default="") or ""
    reels = 0; places = set(); rounds = []; last_load = ""
    for rd in sorted(glob.glob(str(zd / "rounds" / "*" / "round.json"))):
        rj = json.load(open(rd)); sd = pathlib.Path(rd).parent / "seed_data.json"
        n_reels = n_places = 0
        if sd.exists():
            s = json.load(open(sd)); n_reels = len(s["reels"]); ps = {p["kakao_place_id"] for p in s["places"]}; n_places = len(ps); places |= ps; reels += n_reels
        rounds.append((rj.get("round_id", pathlib.Path(rd).parent.name), rj.get("label", ""), rj.get("collected_at", ""), rj.get("loaded_at", ""), n_reels, n_places))
        last_load = max(last_load, rj.get("loaded_at") or "")
        last_collect = max(last_collect, rj.get("collected_at") or "")
    refresh = zj.get("refresh_days"); nxt = ""
    if refresh and last_collect and z.get("status") == "active":
        nd = datetime.date.fromisoformat(last_collect) + datetime.timedelta(days=refresh); nxt = nd.isoformat() + (" (지남)" if nd < today else "")
    pending = len(acc) - len(done)
    rows.append((z["zone_id"], z["name"], z["status"], z["method"], len(acc), len(done), pending, reels, len(places), len(rounds), last_collect, last_load, nxt))
    detail.append((z, rounds, acc, done))
    tot["accounts"] += len(acc); tot["done"] += len(done); tot["reels"] += reels; all_places |= places
L = [f"# 시드 현황 ({today.isoformat()} 기준, scripts/status.py 가 생성)\n",
     "zone 이 늘면 zones.csv 에 한 줄 추가하고 zones/<zone_id>/ 를 만든다. 숫자는 로컬 산출물(accounts.csv, rounds/*/seed_data.json) 기준이다. 운영에 들어간 수는 zone 의 collection-log.md 와 data-migration/README.md 의 회차 기록에서 보고, 넣은 뒤 확인은 RUNBOOK 7번을 따른다.\n",
     "| zone | 이름 | 상태 | 방식 | 계정 | 적재완료 | 대기 | 시드 릴스 | 시드 장소 | 회차 | 마지막 수집 | 마지막 적재 | 다음 갱신 |",
     "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows: L.append("| " + " | ".join(str(x) for x in r) + " |")
L.append(f"| **합계** | | | | {tot['accounts']} | {tot['done']} | {tot['accounts']-tot['done']} | {tot['reels']:,} | {len(all_places):,} (zone 간 중복 제거) | | | | |")
dis = SEED_ROOT / "zones" / "_review" / "disabled_reels.json"
if dis.exists():
    dr = json.load(open(dis))["reels"]; c = collections.Counter((r["zone"], r["status"]) for r in dr)
    L.append("")
    L.append("꺼 둔 시드 릴스(운영 DB 에서 분석 결과 cacheable = false, seed_data.json 에는 없음): " + ", ".join(
        f"{z} {c.get((z, '꺼 둠'), 0)}" + (f"(+DB 반영 대기 {c[(z, 'DB 반영 대기')]})" if c.get((z, 'DB 반영 대기')) else "") for z in sorted({r['zone'] for r in dr})) + ". 목록과 이유는 zones/_review/DISABLED_REELS.md.")
L.append("")
for z, rounds, acc, done in detail:
    L.append(f"## {z['zone_id']} ({z['name']})\n")
    L.append("| 회차 | 내용 | 수집 | 적재 | 릴스 | 장소 |"); L.append("|---|---|---|---|---|---|")
    for rid, label, c, l, nr, np_ in rounds: L.append(f"| {rid} | {label} | {c} | {l} | {nr:,} | {np_:,} |")
    if acc:
        by_tier = collections.Counter(); by_tier_done = collections.Counter()
        for a in acc: by_tier[a.get("tier", "?")] += 1
        for a in done: by_tier_done[a.get("tier", "?")] += 1
        L.append(""); L.append("계정: " + ", ".join(f"tier {t} {by_tier_done[t]}/{by_tier[t]}" for t in sorted(by_tier)) + f" (적재완료/전체). 목록은 zones/{z['zone_id']}/accounts.csv, 회차 기록은 collection-log.md.")
    L.append("")
todo = SEED_ROOT / "TODO.md"
if todo.exists(): L += ["---", "", todo.read_text().rstrip(), ""]
(SEED_ROOT / "STATUS.md").write_text("\n".join(L) + "\n")
print("\n".join(L[:6]))
