"""배치 작업 5단계: 넣은 뒤 확인(after.sh)의 after_json 한 줄로 확인을 맞추고, README 회차 기록에 쓸 사실과 다음 회차 기준값을 만든다.

사용(data-migration/에서):
  python3 batch/make_records.py --round 2026-11-23 --after work/read/ex1123/after.txt            # 맞춰 보고 글만 만든다
  python3 batch/make_records.py --round 2026-11-23 --after work/read/ex1123/after.txt --write-state  # 맞으면 round_state.json, BATCHES.md, 루트 README.md 도 고친다
  python3 batch/make_records.py --round 2026-11-23 --nothing-applied --write-state   # 넣을 것이 없어 넣지 않은 회차

--after 파일에는 after.sh 화면 출력을 통째로 붙여 넣어도 되고 「after_json: {...}」 한 줄만 있어도 된다.
쓰는 파일: work/read/<읽기 폴더>/records.md(README 기록에 쓸 사실, 새 batch 줄, 다음 기준값). 노션은 고치지 않는다(2026-12-27 정콩).
맞춰 보는 것: 운영 실패 게시물 목록이 seed rds_failed.tsv 와 같은지, 새 기준 시각 뒤 실패와 batch 10 경우가 0인지, 새 batch 가 모두 끝났는지.
"""
import argparse
import json
import os
import re

import batches as table
import roundlib as rl


def read_after(path):
    text = open(path, encoding="utf-8").read()
    m = re.search(r"after_json: (\{.*\})\s*$", text, re.M) or re.search(r"^(\{\"kind\": \"after\".*\})\s*$", text, re.M)
    if not m:
        raise SystemExit("after_json 줄을 찾지 못했습니다. after.sh 출력 끝의 「after_json: {...}」 줄을 파일에 넣어 주세요.")
    if "??" in m.group(1):
        raise SystemExit("after_json 에 ? 로 깨진 글자가 있습니다. 셸 로캘이 C 이면 pbpaste 가 한글을 깨뜨리니 decode_read.py --after 로 다시 저장해 주세요.")
    return json.loads(m.group(1))


def kind(batch):
    note = batch.get("note") or ""
    if "데이터 클렌징 batch" in note:
        return "round"
    if "영업시간과 메뉴" in note:
        return "place_info"
    return "other"


def move_numbers(rnd, state, values):
    """이번 회차 seed 단계 차수(연결 감사, 장소 채우기)를 다음 회차가 이어 쓰게 남긴다. 결과 파일을 쓴 일만 올린다."""
    if os.path.exists(rnd.wrong_links) and values.get("auditNo"):
        state["lastAuditNo"] = values["auditNo"]
    if os.path.exists(rnd.place_info) and values.get("placeInfoNo"):
        state["lastPlaceInfoNo"] = values["placeInfoNo"]


def close_empty(rnd, state, values, write):
    """넣은 것이 없는 회차를 닫는다. 넣은 뒤 확인이 없으므로 읽을 때의 운영 실패 수가 seed 실패 목록과 같은지만 맞춘다."""
    seed = len(rl.rds_failed_ids())
    if seed != values["failedMedia"]:
        raise SystemExit(f"읽을 때 운영 실패 게시물은 {values['failedMedia']}개인데 seed rds_failed.tsv 는 {seed}개입니다. "
                         "rds_round.py failed 를 돌렸는지, 넣어야 할 것이 남았는지 봅니다. build_exports.py 가 「seed 에만 있는 것」을 적었으면 앱에서 다시 성공한 게시물이니 "
                         "seed/zones/_review/rds_failed.tsv 에서 그 줄을 지우고 cd seed && python3 scripts/failed_posts.py 를 돌립니다. round_state.json 은 고치지 않았습니다.")
    print(f"# {rnd.name} 회차 기록(넣은 것 없음)\n\n- 운영 실패 게시물 {values['failedMedia']}, 실패 공유 {values['failedShares']}. seed 실패 목록과 같습니다.\n"
          f"- 새 batch: 없음\n- 다음 기준: 실패 {rl.checked_until()} UTC, 연결 감사 {rl.audit_from()}, 장소 id {values['nextPlaceFrom']}, 제보 id {values['nextReportFrom']}\n")
    if not write:
        return
    state.update({"lastRound": rnd.name, "lastReadUtc": values["snapshotUtc"], "nextPlaceFrom": values["nextPlaceFrom"], "nextReportFrom": values["nextReportFrom"],
                  "failedMedia": values["failedMedia"], "failedShares": values["failedShares"], "inProgress": None})
    move_numbers(rnd, state, values)
    rl.save_state(state)
    table.refresh()
    print("round_state.json 과 루트 README.md 를 고치고 잠금을 풀었습니다. data-migration/README.md 에 회차를 적고 모두 커밋해 push 합니다. push 하지 않으면 다음 회차가 시작하지 않습니다.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--after", help="after.sh 출력(또는 after_json 한 줄)을 담은 파일")
    p.add_argument("--nothing-applied", action="store_true", help="넣을 것이 없어 넣지 않은 회차. 읽은 값으로 다음 기준값만 고친다")
    p.add_argument("--write-state", action="store_true", help="확인이 맞으면 batch/round_state.json 을 고친다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    state = rl.load_state()
    if bool(args.after) == args.nothing_applied:
        raise SystemExit("--after 와 --nothing-applied 가운데 하나만 줍니다.")
    summary = rl.round_values(rnd, state)
    if args.nothing_applied:
        close_empty(rnd, state, summary, args.write_state)
        return
    after = read_after(args.after)
    if after.get("round") != rnd.name:
        raise SystemExit(f"after_json 의 회차({after.get('round')})가 {rnd.name} 과 다릅니다.")
    batches = sorted(after.get("batches") or [], key=lambda b: b["id"])
    seed_ids = rl.rds_failed_ids()
    got_ids = sorted(after.get("failedMediaIds") or [])
    problems = []
    # 읽은 뒤 새로 실패한 게시물(새 기준 시각 뒤 공유)은 다음 회차 대상이라 이번 기록의 실패 수에서 빼고 따로 적는다(exceptions.md,
    # 2026-11-29 18645). 읽을 때 이미 실패였는데 seed 목록에 없는 게시물이나 seed 에만 있는 게시물은 그대로 멈춘다.
    extra = sorted(set(got_ids) - set(seed_ids))
    later = [x for x in extra if x not in set(summary.get("failedIdsNotInSeed") or [])]
    if not (later == extra and len(later) <= after["failedAfterCheckpoint"]):
        later = []
    if got_ids != seed_ids and not (later and set(got_ids) - set(later) == set(seed_ids)):
        problems.append(f"운영 실패 게시물 목록이 seed rds_failed.tsv 와 다릅니다: 운영에만 {extra}, seed 에만 {sorted(set(seed_ids) - set(got_ids))}")
    if after["failedAfterCheckpoint"] and not later:
        problems.append(f"새 기준 시각 뒤 실패 공유가 {after['failedAfterCheckpoint']}건 있습니다(다음 회차 대상인지 봅니다).")
    if after["batch10"]:
        problems.append(f"게시물은 성공인데 공유만 실패한 경우(batch 10)가 {after['batch10']}건 있습니다.")
    unfinished = [b["id"] for b in batches if not b["finished"]]
    if unfinished:
        problems.append(f"끝나지 않은 batch: {unfinished}")

    checked = rl.checked_until()
    md = rnd.kst_label()
    n_failed = after["failedMedia"] - len(later)
    n_failed_shares = after["failedShares"] - (after["failedAfterCheckpoint"] if later else 0)
    prev = rl.Round(state["lastRound"])
    prev_label = prev.kst_label() + (f" {prev.seq}번째" if prev.seq > 1 else "")
    rows = []
    for b in batches:
        k = kind(b)
        if k == "round":
            label = f"{md}{'-' + str(rnd.seq) if rnd.seq > 1 else ''}({b['media']})"
            found = b["media"]
            new_failed = summary["newFailedCount"]
            if new_failed > found:
                desc = f"새로 실패한 {new_failed}개 가운데 {found}개에 장소 {b['mediaPlaces']}곳을 붙였고, 나머지 {new_failed - found}개는 실패로 둡니다"
            else:   # 디스코드 답으로 채운 옛 실패 게시물이 섞이면 새 실패보다 많을 수 있다
                desc = f"실패 게시물 {found}개에 장소 {b['mediaPlaces']}곳을 붙였습니다"
            counts = f"게시물 {b['media']}, 장소 {b['mediaPlaces']}(새 {b['placesNew']}), 공유 {b['shares']}, 보관 {b['saved']}"
        elif k == "place_info":
            label = f"장소 상세({b['infoPlaces']})"
            desc = f"{prev_label} 회차 뒤 앱이 새로 만든 장소 {b['infoPlaces']}곳의 빈 영업시간과 메뉴를 카카오맵 상세 값으로 채웠습니다"
            counts = f"장소 {b['infoPlaces']}(영업시간 {b['infoHours']}, 메뉴 {b['infoMenus']})"
        else:
            label, desc, counts = "기타", (b.get("note") or "없음")[:60], "없음"
        rows.append((str(b["id"]), rnd.date.isoformat(), label, desc, counts, b.get("seedCommit") or ""))

    lines = [f"# {rnd.name} 회차 기록", ""]
    lines += ["## 넣은 뒤 확인", ""]
    lines += [f"- {x}" for x in problems] if problems else ["- 운영 실패 게시물 목록이 seed rds_failed.tsv 와 같고, 새 기준 시각 뒤 실패와 batch 10 경우는 0이며, 새 batch 는 모두 끝났습니다."
                                                            if not later else
                                                            f"- 운영 실패 게시물 목록은 seed rds_failed.tsv {len(seed_ids)}개에 읽은 뒤 새로 실패한 {later}(새 기준 시각 뒤 공유, 다음 회차 대상)를 더한 것과 같고, batch 10 경우는 0이며, 새 batch 는 모두 끝났습니다. 기록의 실패 수는 seed 목록 수 {n_failed}입니다."]
    lines += ["", f"- 운영 실패 게시물 {after['failedMedia']}, 실패 공유 {after['failedShares']}, 새 기준 시각 뒤 공유 {after['sharesAfterCheckpoint']}건",
              f"- 영업시간이 있는 장소 {after['placesWithHours']:,}곳, 메뉴가 있는 장소 {after['placesWithMenus']:,}곳, Google 장소 {after['googlePlaces']}곳",
              f"- 새 batch: " + (", ".join(f"{b['id']}({kind(b)})" for b in batches) or "없음"),
              f"- 고치기 백업: " + json.dumps(after.get("fixes") or {}, ensure_ascii=False), ""]
    lines += ["## 새 batch 줄(--write-state 면 data-migration/BATCHES.md 에 더한다)", "",
              "| batch | 날짜 | 회차 | 한 일 | 넣은 것 | seed 커밋 |", "|---|---|---|---|---|---|"]
    lines += [f"| {' | '.join(r)} |" for r in rows] or ["| (새 batch 없음) | | | | | |"]
    lines += ["",
              "## 다음 회차 기준값", "",
              f"- 실패 게시물 기준 시각 {checked}(seed failed_posts_checked.json)",
              f"- 성공 게시물 검사 media_places.id {rl.audit_from()}(seed _linkaudit/checkpoint.json)",
              f"- 영업시간과 메뉴 places.id {summary['nextPlaceFrom']}, 제보 id {summary['nextReportFrom']}(batch/round_state.json)", ""]
    out = os.path.join(rnd.read_dir, "records.md")
    rl.write_private(out, "\n".join(lines))
    print("\n".join(lines))
    if problems:
        print("확인이 맞지 않아 round_state.json 은 고치지 않았습니다.")
        raise SystemExit(1)
    if args.write_state:
        state.update({"lastRound": rnd.name, "lastReadUtc": summary["snapshotUtc"], "nextPlaceFrom": summary["nextPlaceFrom"],
                      "nextReportFrom": summary["nextReportFrom"], "lastBatchId": max([b["id"] for b in batches] + [state["lastBatchId"]]),
                      "failedMedia": n_failed, "failedShares": n_failed_shares, "inProgress": None})
        move_numbers(rnd, state, summary)
        # 표를 먼저 고친다. 상태를 먼저 저장하면 표에서 멈춘 뒤 다시 돌릴 때 「지난 회차」가 이번 회차로 바뀌어 적힌다.
        n = table.add(rows)
        rl.save_state(state)
        print(f"round_state.json 을 고쳤습니다: 다음 장소 id {state['nextPlaceFrom']}, 제보 id {state['nextReportFrom']}, 마지막 batch {state['lastBatchId']}")
        table.refresh()
        print(f"BATCHES.md 에 {n}줄을 더하고 루트 README.md 의 지금 상태를 다시 썼습니다.")


if __name__ == "__main__":
    main()
