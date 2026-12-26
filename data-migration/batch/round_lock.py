"""배치 작업 회차 잠금: 두 사람이 같은 때 회차를 돌려 기준값이 엇갈리지 않게 round_state.json 의 inProgress 를 쓴다.

사용(data-migration/에서, git pull 바로 뒤):
  python3 batch/round_lock.py show
  python3 batch/round_lock.py start --round 2026-11-23 --by 러키   # 비어 있거나 같은 사람이 잡은 회차일 때만 잡는다. 잡은 뒤 커밋하고 push 해서 알린다
  python3 batch/round_lock.py save --round 2026-11-23               # seed 결과를 커밋하기 전에, 넣은 뒤 다른 세션이 이어서 기록할 값을 잠금에 담는다
  python3 batch/round_lock.py clear --round 2026-11-23              # 회차를 그만둘 때(넣기까지 마치면 make_records.py --write-state 가 비운다)
"""
import argparse
import datetime as dt
import os

import roundlib as rl


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("show", "start", "save", "clear"))
    p.add_argument("--round")
    p.add_argument("--by")
    args = p.parse_args()
    state = rl.load_state()
    cur = state.get("inProgress")
    if args.action == "show":
        if not cur:
            print(f"지난 회차 {state['lastRound']}, 진행 중: 없음")
        else:
            print(f"지난 회차 {state['lastRound']}, 진행 중: {cur['round']}(맡은 사람 {cur.get('by')}, 시작 {cur.get('startedAt')}, "
                  f"이어서 기록할 값 {'있음' if cur.get('resume') else '없음'})")
        return
    rnd = rl.Round(args.round)
    if args.action == "start":
        if not args.by:
            raise SystemExit("--by 로 맡은 사람을 적습니다.")
        last = rl.Round(state["lastRound"])
        if (rnd.date, rnd.seq) <= (last.date, last.seq):   # 같은 이름으로 다시 돌면 그 회차의 seed 결과를 덮어쓴다
            raise SystemExit(f"이미 끝난 회차 이름입니다(지난 회차 {last.name}). 같은 날 다시 돌리면 {last.date.isoformat()}-{last.seq + 1} 처럼 다음 번호를 씁니다.")
        if cur and cur.get("round") != rnd.name:
            raise SystemExit(f"다른 회차가 진행 중입니다: {cur}. 맡은 사람에게 확인한 뒤에만 clear 합니다.")
        if cur and cur.get("by") != args.by:
            raise SystemExit(f"같은 이름의 회차가 이미 있습니다(맡은 사람 {cur.get('by')}, 잡은 시각 {cur.get('startedAt')}). "
                             "맡은 사람에게 확인하고, 따로 도는 회차면 이름을 바꿉니다(예: 2026-11-23-2).")
        if cur:   # 같은 사람이 같은 회차를 다시 잡으면 시작 시각과 이어서 기록할 값을 지킨다
            print(f"회차 {rnd.name} 은 이미 {args.by} 이름으로 잡혀 있어 그대로 둡니다.")
            return
        state["inProgress"] = {"round": rnd.name, "by": args.by, "startedAt": dt.datetime.now(rl.KST).isoformat(timespec="minutes")}
        rl.save_state(state)
        print(f"회차 {rnd.name} 을 {args.by} 이름으로 잡았습니다. data-migration/batch/round_state.json 을 커밋하고 push 해서 알립니다.")
    elif args.action == "save":
        if not cur or cur.get("round") != rnd.name:
            raise SystemExit(f"회차 {rnd.name} 을 먼저 start 로 잡습니다(지금 진행 중: {cur['round'] if cur else '없음'}).")
        cur["resume"] = rl.resume_values(rl.load_json(os.path.join(rnd.read_dir, "summary.json")), rnd)
        rl.save_state(state)
        print("이어서 기록할 값을 잠금에 담았습니다. round_state.json 을 seed 결과와 함께 커밋하고 push 합니다.")
    else:
        if cur and cur.get("round") != rnd.name:
            raise SystemExit(f"진행 중인 회차({cur.get('round')})와 이름이 다릅니다.")
        state["inProgress"] = None
        rl.save_state(state)
        print("잠금을 풀었습니다. round_state.json 을 커밋하고 push 합니다.")


if __name__ == "__main__":
    main()
