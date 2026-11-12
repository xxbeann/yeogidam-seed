"""10/26 ~ 11/2 에타 이벤트(P1)와 앞뒤 기간(P0, P2)의 마케팅 실험 점검 집계(2026-11-02 회의 안건 4). user-report 조회 폴더의 raw TSV만 읽고 운영에는 붙지 않는다.

사용(data-migration/에서): ./user-report/run.sh pull 뒤 python3 user-report/event_1026.py work/user-report/<조회 시각>
결과는 같은 폴더의 event_1102.md(권한 600)와 event_top10_ids.txt이고, 닉네임과 소셜 ID는 넣지 않는다.

정의
- 시각은 모두 KST. 회원 구분과 공유 구분은 user-report/calc.py의 classify를 그대로 쓴다(team=팀과 내부, tester=고정 테스터, ut=사용성 테스트, natural=외부).
- 공유는 shared_media 1행이고 온보딩 예시 행은 뺀다. 상태는 공유 당시 상태로 센다: batch 9 뒤 batch가 바꾼 공유는 mg_conv_share의 바꾸기 전 값을,
  연결 고치기가 성공을 실패로 바꾼 공유는 mg_fix_backup의 옛 값을 쓴다(07_shares_ext.sql의 fix_old_status, 2026-11-12).
- 장소 저장: 공유 당시 성공한 공유마다 그 게시물의 장소(batch가 넣은 장소 행은 뺀다)가 보관함에 들어간 것으로 센다(앱은 추출에 성공하면 게시물의 장소를 모두 보관함에 넣는다). 남아 있는 수는 지금 saved_places에 있는지로 본다.
"""
import collections
import datetime as dt
import os
import sys

DM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(DM, "user-report"))
import calc  # noqa: E402

run = sys.argv[1]
read_at, members, shares, reports, _ = calc.load(run, os.path.join(DM, "user-report", "accounts.tsv"))
calc.classify(members, shares)
raw = os.path.join(run, "raw")
ext = {r["share_id"]: r for r in calc.read_tsv(os.path.join(raw, "07_shares_ext.tsv"))}
mp = collections.defaultdict(list)
for r in calc.read_tsv(os.path.join(raw, "08_media_places.tsv")):
    if r["by_batch"] != "1":
        mp[r["media_id"]].append(r["place_id"])
saved_now = {(r["member_id"], r["place_id"]) for r in calc.read_tsv(os.path.join(raw, "09_saved.tsv"))}

K = lambda y, mo, d, h=0: dt.datetime(y, mo, d, h)
P = {"P0": (K(2026, 10, 19, 13), K(2026, 10, 26, 13)), "P1": (K(2026, 10, 26, 13), K(2026, 11, 2, 13)),
     "P2": (K(2026, 11, 2, 13), max(read_at, K(2026, 11, 2, 13)))}
NEW_SINCE = K(2026, 11, 1)
CAT_KO = {"natural": "외부", "tester": "고정 테스터", "ut": "사용성 테스트", "team": "팀과 내부"}

for s in shares:
    e = ext[s["share_id"]]
    s["media_id"] = e["media_id"]
    s["status_t"] = e["old_status"] if e["conv_batch"] else (e.get("fix_old_status") or e["status_now"])
    s["conv"] = e["conv_batch"]
    s["places"] = mp[e["media_id"]] if s["status_t"] == "SUCCEEDED" else []
sh = [s for s in shares if not s["onb"]]
by_member = collections.defaultdict(list)
for s in sh:
    by_member[s["member_id"]].append(s)
for v in by_member.values():
    v.sort(key=lambda s: s["t"])

ext_members = {i for i, m in members.items() if m["cat"] == "natural"}
out = []
w = out.append
w(f"조회 시각 {read_at:%Y-%m-%d %H:%M} KST, 회원 {len(members)}명, 공유 {len(shares)}행(온보딩 행 {len(shares) - len(sh)} 제외)")
late = sorted((i for i in ext_members if members[i]["created"] >= NEW_SINCE), key=int)
w(f"11/1 뒤 가입해 구분표에 없는 회원(외부로 셈): {', '.join(late) if late else '없음'}")
conv = [s for s in sh if s["conv"]]
w(f"공유 당시 상태로 되돌려 센 공유: {len(conv)}행(batch {', '.join(sorted({s['conv'] for s in conv}, key=int))})")
w("")

# 1. 일별 표
w("## 1. 일별 표(KST)")
w("| 날짜 | 가입 전체 | 가입 외부 | 외부 공유 | 외부 공유 회원 | 외부 장소 저장 | 외부 저장 회원 | 그날 가입해 첫 공유한 외부 |")
w("|---|---|---|---|---|---|---|---|")
day = dt.date(2026, 10, 13)
while day <= read_at.date():
    d0 = dt.datetime.combine(day, dt.time())
    d1 = d0 + dt.timedelta(days=1)
    new_all = [m for m in members.values() if d0 <= m["created"] < d1]
    new_ext = [m for m in new_all if m["cat"] == "natural"]
    ds = [s for s in sh if d0 <= s["t"] < d1 and s["member_id"] in ext_members]
    pairs = {(s["member_id"], p) for s in ds for p in s["places"]}
    first_same = sum(1 for m in new_ext if by_member[m["member_id"]] and d0 <= by_member[m["member_id"]][0]["t"] < d1)
    w(f"| {day:%m/%d} | {len(new_all)} | {len(new_ext)} | {len(ds)} | {len({s['member_id'] for s in ds})} | {len(pairs)} | {len({p[0] for p in pairs})} | {first_same} |")
    day += dt.timedelta(days=1)
w("")

# 2. 기간별 요약
w("## 2. 기간별 요약")
w("| 기간 | 가입 외부 | 가입 고정 테스터 | 가입 사용성 테스트 | 가입 팀과 내부 | 외부 신규 중 공유 1회 이상 | 24시간 안 첫 공유 | 장소 저장 1곳 이상 | 성공 공유 있음 | 기간 전 가입 외부 중 그 기간 공유 | 외부 공유 | 외부 실패 | 실패율 |")
w("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for name, (a, b) in P.items():
    b = min(b, read_at)
    new = [m for m in members.values() if a <= m["created"] < b]
    cnt = collections.Counter(m["cat"] for m in new)
    ne = [m["member_id"] for m in new if m["cat"] == "natural"]
    any_share = [i for i in ne if by_member[i]]
    in24 = [i for i in ne if by_member[i] and by_member[i][0]["t"] - members[i]["created"] <= dt.timedelta(hours=24)]
    saved1 = [i for i in ne if any(s["places"] for s in by_member[i])]
    ok = [i for i in ne if any(s["status_t"] == "SUCCEEDED" for s in by_member[i])]
    ps = [s for s in sh if a <= s["t"] < b and s["member_id"] in ext_members]
    old = {s["member_id"] for s in ps if members[s["member_id"]]["created"] < a}
    fail = sum(s["status_t"] == "FAILED" for s in ps)
    rate = f"{fail / len(ps) * 100:.1f}%" if ps else "-"
    label = f"{name}({a:%m/%d %H:%M} ~ {b:%m/%d %H:%M})" + (" 아직 시작 전" if b <= a else (" 진행 중" if b < P[name][1] else ""))
    w(f"| {label} | {cnt['natural']} | {cnt['tester']} | {cnt['ut']} | {cnt['team']} | {len(any_share)} | {len(in24)} | {len(saved1)} | {len(ok)} | {len(old)} | {len(ps)} | {fail} | {rate} |")
w("")
w("외부 신규의 공유, 24시간, 저장, 성공 공유는 조회 시각까지 본 값입니다.")
w("")

# 3. P1 순위
a, b = P["P1"][0], min(P["P1"][1], read_at)
rows = []
for i, m in members.items():
    if m["cat"] not in ("natural", "tester"):
        continue
    p1 = [s for s in by_member[i] if a <= s["t"] < b and s["cat"] in ("natural", "tester")]
    if not p1:
        continue
    places = {p for s in p1 for p in s["places"]}
    before = {p for s in by_member[i] if s["t"] < a for p in s["places"]}
    remain = {p for p in places if (i, p) in saved_now}
    rows.append({"id": i, "cat": CAT_KO[m["cat"]], "created": m["created"], "in_event": a <= m["created"] < b,
                 "saved": len(places), "new": len(places - before), "remain": len(remain), "shares": len(p1),
                 "ok": sum(s["status_t"] == "SUCCEEDED" for s in p1)})
rows.sort(key=lambda r: (-r["saved"], -r["shares"], int(r["id"])))
w(f"## 3. P1 장소 저장 순위(10/26 13:00 ~ {b:%m/%d %H:%M}" + (", 진행 중)" if b < P["P1"][1] else ", 최종)"))
w("| 순위 | 회원 | 구분 | 가입 시각 | 이벤트 중 가입 | P1 저장 장소 | 그중 P1 전에 없던 장소 | 그중 지금 남은 장소 | P1 공유(성공) |")
w("|---|---|---|---|---|---|---|---|---|")
rank = 0
prev = None
for n, r in enumerate(rows[:10], start=1):
    if r["saved"] != prev:
        rank = n
        prev = r["saved"]
    tie = sum(x["saved"] == r["saved"] for x in rows) > 1
    w(f"| {rank}{' (동점)' if tie else ''} | {r['id']} | {r['cat']} | {r['created']:%m/%d %H:%M} | {'예' if r['in_event'] else '아니오'} | {r['saved']} | {r['new']} | {r['remain']} | {r['shares']}({r['ok']}) |")
w("")
w(f"P1에 공유한 외부와 고정 테스터 {len(rows)}명 가운데 상위 10명입니다.")
print("\n".join(out))
open(os.path.join(run, "event_1102.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
os.chmod(os.path.join(run, "event_1102.md"), 0o600)
top_ids = [r["id"] for r in rows[:10]]
with open(os.open(os.path.join(run, "event_top10_ids.txt"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write(",".join(top_ids))

# 5. P1 신규 외부 회원의 활동 일수(조회 시각까지, 공유한 날 = 저장한 날)
a, b = P["P1"][0], min(P["P1"][1], read_at)
newp1 = [i for i, m in members.items() if m["cat"] == "natural" and a <= m["created"] < b]
days = {i: len({s["t"].date() for s in by_member[i]}) for i in newp1}
dist = collections.Counter("0일" if d == 0 else ("1일" if d == 1 else ("2일" if d == 2 else "3일 이상")) for d in days.values())
extra = ["", "## 5. P1 신규 외부 회원의 활동 일수(가입 뒤 공유하거나 저장한 날, 조회 시각까지)",
         "| 0일 | 1일 | 2일 | 3일 이상 | 합계 |", "|---|---|---|---|---|",
         f"| {dist['0일']} | {dist['1일']} | {dist['2일']} | {dist['3일 이상']} | {len(newp1)} |"]

# 참고: batch로 나중에 채운 장소까지 넣으면 순위표 저장 수가 어떻게 바뀌나
mp_all = collections.defaultdict(list)
for r in calc.read_tsv(os.path.join(raw, "08_media_places.tsv")):
    mp_all[r["media_id"]].append(r["place_id"])
alt = []
for i in [r["id"] for r in rows[:10]]:
    p1 = [s for s in by_member[i] if a <= s["t"] < b and s["cat"] in ("natural", "tester")]
    now_places = {p for s in p1 if ext[s["share_id"]]["status_now"] == "SUCCEEDED" for p in mp_all[s["media_id"]]}
    base = next(r["saved"] for r in rows if r["id"] == i)
    if len(now_places) != base:
        alt.append(f"{i}: {base} → {len(now_places)}")
extra += ["", "참고: 지금 상태(batch로 나중에 채운 장소 포함)로 세면 상위 10명 중 바뀌는 회원: " + (", ".join(alt) if alt else "없음")]
print("\n".join(extra))
with open(os.path.join(run, "event_1102.md"), "a", encoding="utf-8") as f:
    f.write("\n".join(extra) + "\n")
