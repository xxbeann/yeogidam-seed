"""run.sh pull로 받은 TSV에서 유저 데이터 리포트 표를 만든다. 운영 DB에는 붙지 않는다.

사용(data-migration/에서):
  python3 user-report/calc.py work/user-report/<시각>
  python3 user-report/calc.py work/user-report/<시각> --sprint 2026-10-19,2026-10-26 --accounts-since 2026-10-13

정의는 README 「지표 정의」를 따른다. 결과는 <시각>/tables/*.csv와 <시각>/summary.md에 쓴다.
공유마다 하나로 나눈다(앞 번호가 이긴다).
  1. team      팀 계정과 담당 코치의 공유. 모든 표에서 뺀다.
  2. ut_test   사용성 테스트 참가자가 자기 테스트 창 안에서 한 공유
  3. tester    고정 테스터가 테스트 시작 시각 뒤에 한 공유
  4. natural   나머지. 「자연 사용」이다.
"""
import argparse
import collections
import csv
import datetime as dt
import os

HERE = os.path.dirname(os.path.abspath(__file__))
KST = dt.timedelta(hours=9)
FIRST_WEEK = dt.date(2026, 8, 24)  # Supabase 출시 주(스프린트 1 리포트의 첫 주)
REASONS = ("PLACE_NOT_EXTRACTED", "PLACE_NOT_MATCHED", "PROCESSING_FAILED", "CONTENT_UNAVAILABLE", "UNEXPECTED")


def read_tsv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def kst(utc_text):
    return dt.datetime.fromisoformat(utc_text.split(".")[0]) + KST


def week_of(t):
    return (t - dt.timedelta(days=t.weekday())).date()


def write_csv(path, rows, fields=None):
    if not rows:
        return
    fields = fields or list(rows[0].keys())
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    os.chmod(path, 0o600)


def load(run_dir, accounts_path):
    raw = os.path.join(run_dir, "raw")
    read_at = kst(read_tsv(os.path.join(raw, "01_meta.tsv"))[0]["read_at_utc"])
    members = {m["member_id"]: m for m in read_tsv(os.path.join(raw, "02_members.tsv"))}
    for m in members.values():
        m["created"] = kst(m["created_utc"])
        m["roles"] = []
    for a in read_tsv(accounts_path):
        for k in ("test_from_kst", "test_to_kst"):
            a[k] = dt.datetime.fromisoformat(a[k]) if a[k] else None
        m = members.get(a["member_id"])
        if m is None:
            continue  # 운영에서 지운 계정
        if a["h_src"] != m["h_src"]:
            raise SystemExit(f"accounts.tsv의 {a['member_id']} 해시({a['h_src']})가 운영 값({m['h_src']})과 다릅니다. 회원 번호가 바뀌었는지 봅니다.")
        m["roles"].append(a)
    shares = read_tsv(os.path.join(raw, "03_shares.tsv"))
    reports = read_tsv(os.path.join(raw, "04_reports.tsv"))
    sb_path = os.path.join(raw, "05_supabase_status.tsv")
    sb = {r["share_id"]: r for r in read_tsv(sb_path)} if os.path.exists(sb_path) else {}
    return read_at, members, shares, reports, sb


def classify(members, shares):
    for m in members.values():
        kinds = {a["kind"] for a in m["roles"]}
        if "internal" in kinds or m["team"] == "1":
            m["cat"] = "team"
        elif "tester" in kinds:
            m["cat"] = "tester"
        elif "ut" in kinds:
            m["cat"] = "ut"
        else:
            m["cat"] = "natural"
    for s in shares:
        m = members[s["member_id"]]
        s["t"] = kst(s["created_utc"])
        s["onb"] = s["onboarding"] == "1"
        if m["cat"] == "team":
            s["cat"] = "team"
            continue
        s["cat"] = "natural"
        for kind in ("ut", "tester"):
            for a in m["roles"]:
                if a["kind"] == kind and a["test_from_kst"] <= s["t"] and (a["test_to_kst"] is None or s["t"] < a["test_to_kst"]):
                    s["cat"] = "ut_test" if kind == "ut" else "tester"
                    break
            if s["cat"] != "natural":
                break


def weekly(shares, members, weeks):
    real = [s for s in shares if s["cat"] != "team" and not s["onb"]]
    nat = [s for s in real if s["cat"] == "natural"]
    first_nat = {}
    for s in sorted(nat, key=lambda x: x["t"]):
        first_nat.setdefault(s["member_id"], s["t"])
    rows = []
    for w in weeks:
        ws = [s for s in real if week_of(s["t"]) == w]
        wn = [s for s in ws if s["cat"] == "natural"]
        per = collections.Counter(s["member_id"] for s in wn)
        start = dt.datetime.combine(w, dt.time())
        rows.append({
            "주(월요일)": w.isoformat(),
            "전체 WAU": len({s["member_id"] for s in ws}),
            "전체 공유": len(ws),
            "전체 실패": sum(s["status"] == "FAILED" for s in ws),
            "자연 WAU": len({s["member_id"] for s in wn}),
            "자연 완료 WAU": len({s["member_id"] for s in wn if s["status"] == "SUCCEEDED"}),
            "자연 공유": len(wn),
            "자연 실패": sum(s["status"] == "FAILED" for s in wn),
            "사용성 테스트 공유": sum(s["cat"] == "ut_test" for s in ws),
            "고정 테스터 공유": sum(s["cat"] == "tester" for s in ws),
            "추출 중 멈춤": sum(s["status"] == "EXTRACTING" for s in ws),
            "온보딩 행": sum(1 for s in shares if s["cat"] != "team" and s["onb"] and week_of(s["t"]) == w),
            "자연: 이전에 공유한 사람의 공유": sum(1 for s in wn if first_nat[s["member_id"]] < start),
            "자연: 같은 날 같은 게시물 접은 공유": len({(s["member_id"], s["t"].date(), s["media_h"]) for s in wn}),
            "자연: 1인 최다": max(per.values()) if per else 0,
            "새 계정(팀 제외)": sum(1 for m in members.values() if m["cat"] != "team" and week_of(m["created"]) == w),
            "새 계정(자연 사용자)": sum(1 for m in members.values() if m["cat"] == "natural" and week_of(m["created"]) == w),
        })
    return real, rows


def cohort(src, weeks, last_week, basis):
    """basis=active: 해당 주에 공유한 사람 전체가 n(스프린트 1 ~ 3 리포트 기준). basis=first: 첫 공유 주가 해당 주인 사람만 n."""
    active = collections.defaultdict(set)
    first = {}
    for s in sorted(src, key=lambda x: x["t"]):
        active[s["member_id"]].add(week_of(s["t"]))
        first.setdefault(s["member_id"], week_of(s["t"]))
    rows = []
    for w in weeks:
        base = [m for m, ws in active.items() if w in ws] if basis == "active" else [m for m, f in first.items() if f == w]
        row = {"기준 주": w.isoformat(), "n": len(base)}
        k = 1
        while w + dt.timedelta(days=7 * k) <= last_week:
            row[f"W+{k}"] = sum(w + dt.timedelta(days=7 * k) in active[m] for m in base)
            k += 1
        rows.append(row)
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("run_dir")
    p.add_argument("--accounts", default=os.path.join(HERE, "accounts.tsv"))
    p.add_argument("--sprint", help="이번 스프린트 주의 월요일들, 쉼표로(예: 2026-10-19,2026-10-26). 없으면 마지막 두 주")
    p.add_argument("--accounts-since", default=None, help="가입 계정 목록을 뽑을 시작 날짜(KST, 예: 2026-10-13). 없으면 이번 스프린트 첫 주")
    args = p.parse_args()

    read_at, members, shares, reports, sb = load(args.run_dir, args.accounts)
    classify(members, shares)
    last_week = week_of(read_at)
    weeks = [FIRST_WEEK + dt.timedelta(days=7 * i) for i in range((last_week - FIRST_WEEK).days // 7 + 1)]
    sprint = [dt.date.fromisoformat(x) for x in args.sprint.split(",")] if args.sprint else weeks[-2:]
    since = dt.datetime.fromisoformat(args.accounts_since) if args.accounts_since else dt.datetime.combine(sprint[0], dt.time())
    out = os.path.join(args.run_dir, "tables")
    os.makedirs(out, exist_ok=True)

    real, rows = weekly(shares, members, weeks)
    write_csv(os.path.join(out, "weekly.csv"), rows)
    nat = [s for s in real if s["cat"] == "natural"]
    keys = ["기준 주", "n"] + [f"W+{k}" for k in range(1, len(weeks))]
    for name, src in (("natural", nat), ("all", real)):
        for basis in ("active", "first"):
            write_csv(os.path.join(out, f"cohort_{name}_{basis}.csv"), cohort(src, weeks, last_week, basis), keys)

    fails = []
    for name, src in (("자연", nat), ("전체", real)):
        for w in sprint:
            ws = [s for s in src if week_of(s["t"]) == w]
            reasons = collections.Counter(s["reason"] for s in ws if s["status"] == "FAILED")
            fails.append({"범위": name, "주(월요일)": w.isoformat(), "공유": len(ws), "FAILED": sum(reasons.values()),
                          **{r: reasons.get(r, 0) for r in REASONS},
                          "추출 중 멈춤": sum(s["status"] == "EXTRACTING" for s in ws),
                          "실패율(%)": round(100 * sum(reasons.values()) / len(ws), 1) if ws else ""})
    write_csv(os.path.join(out, "sprint_failures.csv"), fails)

    first_any = {}
    for s in sorted(real, key=lambda x: x["t"]):
        first_any.setdefault(s["member_id"], s["t"])
    signup = []
    for name, cats in (("팀 제외 전체", {"natural", "tester", "ut"}), ("자연 사용자 계정", {"natural"})):
        for w in sprint:
            ms = [m for m in members.values() if m["cat"] in cats and week_of(m["created"]) == w]
            signup.append({"범위": name, "주(월요일)": w.isoformat(), "가입": len(ms),
                           "24시간 안에 첫 공유": sum(1 for m in ms if m["member_id"] in first_any
                                                and first_any[m["member_id"]] - m["created"] <= dt.timedelta(hours=24)),
                           "공유 0회": sum(1 for m in ms if m["member_id"] not in first_any)})
        allm = [m for m in members.values() if m["cat"] in cats]
        signup.append({"범위": name, "주(월요일)": "전체", "가입": len(allm), "24시간 안에 첫 공유": "",
                       "공유 0회": sum(1 for m in allm if m["member_id"] not in first_any)})
    write_csv(os.path.join(out, "sprint_signups.csv"), signup)

    sid = {s["share_id"]: s for s in shares}
    rep = []
    for w in weeks:
        rs = [r for r in reports if week_of(kst(r["created_utc"])) == w and sid[r["share_id"]]["cat"] != "team"]
        rep.append({"주(월요일)": w.isoformat(), "제보(팀 제외)": len(rs), "제보(자연 공유)": sum(sid[r["share_id"]]["cat"] == "natural" for r in rs)})
    write_csv(os.path.join(out, "reports.csv"), rep)

    acct = []
    for m in sorted(members.values(), key=lambda x: x["created"]):
        if m["created"] < since:
            continue
        ms = [s for s in shares if s["member_id"] == m["member_id"] and not s["onb"]]
        row = {"member_id": m["member_id"], "h_id": m["h_id"], "h_src": m["h_src"], "가입(KST)": m["created"].strftime("%m-%d %H:%M"),
               "수단": m["provider"], "구분": m["cat"], "역할": ", ".join(f"{a['kind']}:{a['group']}" for a in m["roles"]), "공유": len(ms),
               "자연 공유": sum(s["cat"] == "natural" for s in ms)}
        for w in sorted({week_of(since)} | set(sprint)):
            ww = [s for s in ms if week_of(s["t"]) == w]
            row[f"{w:%m-%d} 주 공유"] = len(ww)
            row[f"{w:%m-%d} 주 공유한 날"] = len({s["t"].date() for s in ww})
        row["온보딩 행"] = sum(1 for s in shares if s["member_id"] == m["member_id"] and s["onb"])
        row["첫 공유"] = min(s["t"] for s in ms).strftime("%m-%d %H:%M") if ms else ""
        row["마지막 공유"] = max(s["t"] for s in ms).strftime("%m-%d %H:%M") if ms else ""
        acct.append(row)
    write_csv(os.path.join(out, "accounts_since.csv"), acct)

    if sb:
        changed = collections.Counter((week_of(s["t"]).isoformat(), sb[s["share_id"]]["sb_status"], s["status"])
                                      for s in shares if s["share_id"] in sb and s["cat"] != "team")
        write_csv(os.path.join(out, "supabase_status_change.csv"),
                  [{"주(월요일)": k[0], "Supabase 상태": k[1], "지금 상태": k[2], "공유": v} for k, v in sorted(changed.items())])

    cats = collections.Counter(m["cat"] for m in members.values())
    md = [f"# 유저 데이터 리포트 집계 ({read_at:%Y-%m-%d %H:%M} KST 조회)", "",
          f"- 회원 {len(members)}명: 자연 사용자 {cats['natural']}, 고정 테스터 {cats['tester']}, 사용성 테스트 참가자 {cats['ut']}, 팀과 코치 {cats['team']}",
          f"- 이번 스프린트 주: {', '.join(w.isoformat() for w in sprint)}. 마지막 주는 조회 시각까지만 셌다.", "",
          "| 주 | 전체 WAU | 전체 공유 | 자연 WAU | 자연 공유 | 자연 실패 | 사용성 테스트 공유 | 고정 테스터 공유 | 온보딩 행 | 새 자연 사용자 계정 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    md += [f"| {r['주(월요일)']} | {r['전체 WAU']} | {r['전체 공유']} | {r['자연 WAU']} | {r['자연 공유']} | {r['자연 실패']} | "
           f"{r['사용성 테스트 공유']} | {r['고정 테스터 공유']} | {r['온보딩 행']} | {r['새 계정(자연 사용자)']} |" for r in rows]
    md += ["", "- 이번 스프린트 실패: " + ", ".join(f"{f['범위']} {f['주(월요일)']} {f['FAILED']}/{f['공유']}" for f in fails),
           "- 이번 스프린트 가입: " + ", ".join(f"{s['범위']} {s['주(월요일)']} {s['가입']}명(24시간 안 첫 공유 {s['24시간 안에 첫 공유']}, 공유 0회 {s['공유 0회']})"
                                         for s in signup if s["주(월요일)"] != "전체"), ""]
    path = os.path.join(args.run_dir, "summary.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"표: {out}")


if __name__ == "__main__":
    main()
