"""Supabase 시절(08-24 주 ~ 10-12 주) 공유를 Supabase 최종 상태로 센다. run.sh pull의 06_supabase_shares.tsv를 쓴다.

스프린트 1, 2 리포트의 실패율과 원인 미상 실패를 당시 사용자가 겪은 상태로 맞출 때 쓴다. 갈래는 calc.py와 같다(accounts.tsv).
사용(data-migration/에서):
  python3 user-report/supabase_era.py work/user-report/<시각>
결과는 <시각>/tables/supabase_era_<범위>.csv와 화면 표다. 범위는 전체(10-18 23:59 KST까지), 스프린트 1 제출(10-01 10:40), 스프린트 2 제출(10-15 16:33)이다.
"""
import argparse
import collections
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calc  # noqa: E402

REASONS = ("GEMINI_PLACE_NOT_FOUND", "KAKAO_PLACE_NOT_FOUND", "UNKNOWN", "IG_CAPTION_NOT_FOUND", "IG_FETCH_FAILED")
CUTS = {
    "전체": dt.datetime(2026, 10, 19, 0, 0),
    "스프린트1제출": dt.datetime(2026, 10, 1, 10, 40),
    "스프린트2제출": dt.datetime(2026, 10, 15, 16, 33),
}
GROUPS = (("외부 전체", {"natural", "ut_test", "tester"}), ("자연", {"natural"}), ("사용성 테스트", {"ut_test"}), ("고정 테스터", {"tester"}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("run_dir")
    p.add_argument("--accounts", default=os.path.join(calc.HERE, "accounts.tsv"))
    args = p.parse_args()
    _, members, _, _, _ = calc.load(args.run_dir, args.accounts)
    sb = calc.read_tsv(os.path.join(args.run_dir, "raw", "06_supabase_shares.tsv"))
    calc.classify(members, sb)
    for s in sb:
        s["updated"] = calc.kst(s["sb_updated_utc"]) if s["sb_updated_utc"] else None
    out = os.path.join(args.run_dir, "tables")
    os.makedirs(out, exist_ok=True)
    weeks = [calc.FIRST_WEEK + dt.timedelta(days=7 * i) for i in range(8)]  # 08-24 ~ 10-12 주
    for cut_name, cut in CUTS.items():
        rows = []
        for w in weeks:
            start = dt.datetime.combine(w, dt.time())
            if start >= cut:
                continue
            ws = [s for s in sb if calc.week_of(s["t"]) == w and s["t"] < cut]
            for gname, cats in GROUPS:
                g = [s for s in ws if s["cat"] in cats and not s["onb"]]
                reasons = collections.Counter(s["sb_reason"] for s in g if s["sb_status"] == "FAILED")
                rows.append({
                    "주(월요일)": w.isoformat(), "묶음": gname, "공유": len(g),
                    "COMPLETED": sum(s["sb_status"] == "COMPLETED" for s in g),
                    "FAILED": sum(s["sb_status"] == "FAILED" for s in g),
                    "그 밖(PROCESSING 등)": sum(s["sb_status"] not in ("COMPLETED", "FAILED") for s in g),
                    **{r: reasons.get(r, 0) for r in REASONS},
                    "실패율(%)": round(100 * sum(s["sb_status"] == "FAILED" for s in g) / len(g), 1) if g else "",
                    "WAU": len({s["member_id"] for s in g}),
                    "지금 성공으로 바뀜": sum(s["sb_status"] != "COMPLETED" and s["now_status"] == "SUCCEEDED" for s in g),
                    "지금 실패로 바뀜": sum(s["sb_status"] == "COMPLETED" and s["now_status"] != "SUCCEEDED" for s in g),
                    "범위 끝 뒤에 상태가 바뀌었을 수 있음": sum(1 for s in g if s["updated"] and s["updated"] >= cut),
                    "온보딩 행": sum(1 for s in ws if s["cat"] in cats and s["onb"]),
                })
        calc.write_csv(os.path.join(out, f"supabase_era_{cut_name}.csv"), rows)
        print(f"## {cut_name}(끝 {cut:%m-%d %H:%M} KST)")
        print("| 주 | 묶음 | 공유 | WAU | COMPLETED | FAILED | 그 밖 | GEMINI | KAKAO | UNKNOWN | IG_CAPTION | IG_FETCH | 실패율 | 지금 성공으로 바뀜 | 끝 뒤 갱신 | 온보딩 |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            if r["공유"] == 0 and r["묶음"] in ("고정 테스터", "사용성 테스트") and r["온보딩 행"] == 0:
                continue
            print(f"| {r['주(월요일)'][5:]} | {r['묶음']} | {r['공유']} | {r['WAU']} | {r['COMPLETED']} | {r['FAILED']} | {r['그 밖(PROCESSING 등)']} | "
                  f"{r['GEMINI_PLACE_NOT_FOUND']} | {r['KAKAO_PLACE_NOT_FOUND']} | {r['UNKNOWN']} | {r['IG_CAPTION_NOT_FOUND']} | {r['IG_FETCH_FAILED']} | "
                  f"{r['실패율(%)']} | {r['지금 성공으로 바뀜']} | {r['범위 끝 뒤에 상태가 바뀌었을 수 있음']} | {r['온보딩 행']} |")
        print()
    team = [s for s in sb if s["cat"] == "team"]
    print(f"팀 계정 공유 {len(team)}행(표에서 뺌), 그중 지금 성공으로 바뀐 행 {sum(s['sb_status'] != 'COMPLETED' and s['now_status'] == 'SUCCEEDED' for s in team)}")


if __name__ == "__main__":
    main()
