"""batch 기록 표(data-migration/BATCHES.md)에 줄을 더하고, 루트 README.md 의 「지금 상태」를 다시 쓴다. 운영 DB 에는 접속하지 않는다.

사용(data-migration/에서):
  python3 batch/batches.py                      # round_state.json 과 BATCHES.md 로 루트 README 만 다시 쓴다(넣은 batch 가 없는 회차)
  python3 batch/batches.py add --batch 113 --date 2026-12-30 --round "reco3-1230(500)" --what "…을 넣었습니다" \\
      --counts "게시물 500, 새 장소 700" --seed abc1234    # 시드 적재처럼 make_records.py 를 쓰지 않은 batch 한 줄

배치 작업 회차는 make_records.py --write-state 가 부르므로 따로 돌리지 않는다. 같은 batch 번호가 표에 있으면 더하지 않는다.
손으로 다듬은 줄을 덮어쓰지 않게 하려는 것이라, 고칠 때는 BATCHES.md 의 그 줄을 직접 고치고 인자 없이 한 번 돌린다.
두 파일은 공개 저장소에 올라간다. 회원 이름과 번호, 서버 주소를 적지 않는다.
"""
import argparse
import os
import re

import roundlib as rl

TABLE = os.path.join(rl.DM, "BATCHES.md")
README = os.path.join(rl.REPO, "README.md")
HEAD = "| batch | 날짜 | 회차 | 한 일 | 넣은 것 | seed 커밋 |"
RULE = "|---|---|---|---|---|---|"
START, END = "<!-- 지금 상태: 시작 -->", "<!-- 지금 상태: 끝 -->"
RECENT = 5


def cell(text):
    """표 칸 하나. 줄바꿈과 세로줄이 표를 깨뜨리지 않게 한다."""
    return re.sub(r"(?<!\\)\|", r"\\|", " ".join(str(text or "없음").split()))


def line(row):
    if len(row) != 6 or not str(row[0]).isdigit():
        raise SystemExit(f"batch 줄은 번호로 시작하는 여섯 칸이어야 합니다: {row}")
    return "| " + " | ".join(cell(x) for x in row) + " |"


def read():
    """(표 앞 글, 줄 목록). 줄은 큰 번호가 위에 있다."""
    text = open(TABLE, encoding="utf-8").read()
    mark = f"{HEAD}\n{RULE}\n"
    if text.count(mark) != 1:
        raise SystemExit("BATCHES.md 에서 표 머리를 찾지 못했습니다.")
    before, after = text.split(mark)
    return before + mark, [x for x in after.splitlines() if x.strip()]


def number(text):
    m = re.match(r"\| (\d+) \|", text)
    if not m:
        raise SystemExit(f"BATCHES.md 표에 번호가 없는 줄이 있습니다: {text[:60]}")
    return int(m.group(1))


def add(rows):
    before, lines = read()
    have = {number(x) for x in lines}
    new = [line(r) for r in rows if int(r[0]) not in have]
    lines = sorted(lines + new, key=number, reverse=True)
    if len({number(x) for x in lines}) != len(lines):
        raise SystemExit("BATCHES.md 에 같은 batch 번호가 두 번 있습니다.")
    with open(TABLE, "w", encoding="utf-8") as f:
        f.write(before + "\n".join(lines) + "\n")
    return len(new)


def refresh():
    state = rl.load_state()
    _, lines = read()
    text = open(README, encoding="utf-8").read()
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise SystemExit("루트 README.md 에서 「지금 상태」 자리를 찾지 못했습니다.")
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:-(\d+))?$", state["lastRound"])
    last = m.group(1) + (f" {m.group(2)}번째 회차" if m.group(2) else "")
    body = [START, "", "| 항목 | 값 |", "|---|---|",
            f"| 마지막 회차 | {last} |",
            f"| 운영 DB를 읽은 시각 | {rl.utc_to_kst(state['lastReadUtc']):%Y-%m-%d %H:%M}(한국 시각) |",
            f"| 마지막 batch | {state['lastBatchId']} |",
            f"| 장소를 찾지 못한 게시물 | {state['failedMedia']:,}개([이유](seed/zones/_review/FAILED_POSTS.md)) |", "",
            f"최근 batch {RECENT}개입니다. 전체 기록은 [BATCHES.md](data-migration/BATCHES.md)에 있습니다.", "",
            HEAD, RULE, *lines[:RECENT], "", END]
    i, j = text.index(START), text.index(END) + len(END)
    with open(README, "w", encoding="utf-8") as f:
        f.write(text[:i] + "\n".join(body) + text[j:])


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd")
    a = sub.add_parser("add")
    for name in ("batch", "date", "round", "what", "counts", "seed"):
        a.add_argument(f"--{name}", required=name != "seed", default="없음")
    args = p.parse_args()
    if args.cmd == "add":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
            raise SystemExit("날짜는 2026-12-30 꼴이어야 합니다.")
        n = add([(args.batch, args.date, args.round, args.what, args.counts, args.seed)])
        print(f"BATCHES.md 에 {n}줄을 더했습니다." if n else f"batch {args.batch} 는 이미 표에 있어 더하지 않았습니다.")
    refresh()
    print("루트 README.md 의 지금 상태를 다시 썼습니다.")


if __name__ == "__main__":
    main()
