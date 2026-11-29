"""배치 작업 5단계: 넣은 뒤 확인(after.sh)의 after_json 한 줄로 확인을 맞추고, 노션에 옮길 글과 다음 회차 기준값을 만든다.

사용(data-migration/에서):
  python3 batch/make_records.py --round 2026-11-23 --after work/read/ex1123/after.txt            # 맞춰 보고 글만 만든다
  python3 batch/make_records.py --round 2026-11-23 --after work/read/ex1123/after.txt --write-state  # 맞으면 round_state.json 도 고친다

--after 파일에는 after.sh 화면 출력을 통째로 붙여 넣어도 되고 「after_json: {...}」 한 줄만 있어도 된다.
쓰는 파일: work/read/<읽기 폴더>/records.md(노션 Data Cleansing 5절과 6절, SQL 런북 2절에 옮길 글, README 기록에 쓸 사실).
맞춰 보는 것: 운영 실패 게시물 목록이 seed rds_failed.tsv 와 같은지, 새 기준 시각 뒤 실패와 batch 10 경우가 0인지, 새 batch 가 모두 끝났는지.
"""
import argparse
import json
import os
import re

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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--after", required=True, help="after.sh 출력(또는 after_json 한 줄)을 담은 파일")
    p.add_argument("--write-state", action="store_true", help="확인이 맞으면 batch/round_state.json 을 고친다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    state = rl.load_state()
    summary = rl.load_json(os.path.join(rnd.read_dir, "summary.json"))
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
    kst = rl.utc_to_kst(checked)
    md = rnd.kst_label()
    n_failed = after["failedMedia"] - len(later)
    n_failed_shares = after["failedShares"] - (after["failedAfterCheckpoint"] if later else 0)
    round_batch = next((b for b in batches if kind(b) == "round"), None)
    rows = []
    for b in batches:
        k = kind(b)
        if k == "round":
            label = f"{md}{'-' + str(rnd.seq) if rnd.seq > 1 else ''}({b['media']})"
            found = b["media"]
            new_failed = len(summary.get("newFailed") or [])
            desc = (f"새로 실패한 {new_failed}개 가운데 {found}개에 장소 {b['mediaPlaces']}곳을 붙였고"
                    + (f", 나머지 {new_failed - found}개는 실패로 둡니다" if new_failed > found else "") + " [게시물 설명을 덧붙입니다]")
            counts = f"게시물 {b['media']}, 장소 {b['mediaPlaces']}(새 {b['placesNew']}), 공유 {b['shares']}, 보관 {b['saved']}"
        elif k == "place_info":
            label = f"장소 상세({b['infoPlaces']})"
            desc = f"{state['lastRound'].replace('2026-', '').replace('-', '/')} 회차 뒤 앱이 새로 만든 장소 {b['infoPlaces']}곳의 빈 영업시간과 메뉴를 카카오맵 상세 값으로 채웠습니다"
            counts = f"장소 {b['infoPlaces']}(영업시간 {b['infoHours']}, 메뉴 {b['infoMenus']})"
        else:
            label, desc, counts = "[직접 적음]", (b.get("note") or "")[:60], "[직접 적음]"
        rows.append((str(b["id"]), md, label, desc, counts, b.get("seedCommit") or ""))

    old_md = "/".join(str(int(x)) for x in state["lastRound"].split("-")[1:3])
    lines = [f"# {rnd.name} 회차 기록", ""]
    lines += ["## 넣은 뒤 확인", ""]
    lines += [f"- {x}" for x in problems] if problems else ["- 운영 실패 게시물 목록이 seed rds_failed.tsv 와 같고, 새 기준 시각 뒤 실패와 batch 10 경우는 0이며, 새 batch 는 모두 끝났습니다."
                                                            if not later else
                                                            f"- 운영 실패 게시물 목록은 seed rds_failed.tsv {len(seed_ids)}개에 읽은 뒤 새로 실패한 {later}(새 기준 시각 뒤 공유, 다음 회차 대상)를 더한 것과 같고, batch 10 경우는 0이며, 새 batch 는 모두 끝났습니다. 기록의 실패 수는 seed 목록 수 {n_failed}입니다."]
    lines += ["", f"- 운영 실패 게시물 {after['failedMedia']}, 실패 공유 {after['failedShares']}, 새 기준 시각 뒤 공유 {after['sharesAfterCheckpoint']}건",
              f"- 영업시간이 있는 장소 {after['placesWithHours']:,}곳, 메뉴가 있는 장소 {after['placesWithMenus']:,}곳, Google 장소 {after['googlePlaces']}곳",
              f"- 새 batch: " + (", ".join(f"{b['id']}({kind(b)})" for b in batches) or "없음"),
              f"- 고치기 백업: " + json.dumps(after.get("fixes") or {}, ensure_ascii=False), ""]
    lines += ["## 노션 Data Cleansing", "",
              "### 5절 인용(블록 e35e99ca)", "",
              f"- 지금: 「{old_md} 배치 작업 뒤 실패 게시물은 {state['failedMedia']}개이고, …」",
              f"- 새 글: 「{md} 배치 작업 뒤 실패 게시물은 {n_failed}개이고, 게시물마다 실패로 둔 이유는 seed zones/_review/FAILED_POSTS.md에 있습니다.」", "",
              "### 5절 기준 시각 문단(블록 97e25644)의 앞 두 문장", "",
              f"- 새 글: 「지금 기준 시각 {checked}은 {md} 회차를 읽을 때 운영에 들어온 마지막 공유 시각이고, {md} 회차"
              + (f"(batch {round_batch['id']})" if round_batch else "") + f"를 넣은 뒤 남은 실패 게시물 {n_failed}개를 확인했습니다.」",
              f"- 새 글: 「운영 DB 시각은 UTC라서 한국 시각으로는 {kst.month}/{kst.day} {kst:%H:%M}입니다.」",
              f"- 바꿀 곳: 기준 시각 글자(코드 서식) {summary.get('checkedUntilBefore')} → {checked}, 「{old_md} 회차」 두 곳, 실패 수 {state['failedMedia']} → {n_failed}, 한국 시각", "",
              "### 5절 쿼리 코드(블록 71f4ce52)", "",
              f"- HAVING 줄의 '{summary.get('checkedUntilBefore')}' → '{checked}'", "",
              "### 6절 batch 기록 표(블록 fe88610c)에 더할 줄", "",
              "| batch | 날짜 | 회차 | 내용 | 수 | seed |", "|---|---|---|---|---|---|"]
    lines += [f"| {' | '.join(r)} |" for r in rows] or ["| (새 batch 없음) | | | | | |"]
    lines += ["", "## 노션 SQL 런북 2절(코드 블록 둘)", "",
              f"- 「-- 쿼리 결과 {state['failedMedia']}개.」 → 「-- 쿼리 결과 {n_failed}개.」",
              f"- 「-- 결과가 {state['failedMedia']}개보다 증가했다면」 → 「-- 결과가 {n_failed}개보다 증가했다면」", "",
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
        cfg_path = os.path.join(rl.DM, "work", "seedwork", rnd.name, "round.json")
        if os.path.exists(cfg_path):   # 이번 회차 seed 단계 차수(연결 감사, 장소 채우기)를 다음 회차가 이어 쓰게 남긴다
            cfg = rl.load_json(cfg_path)
            if os.path.exists(rnd.wrong_links):
                state["lastAuditNo"] = cfg.get("linkaudit", {}).get("audit_no", state.get("lastAuditNo"))
            if os.path.exists(rnd.place_info):
                state["lastPlaceInfoNo"] = cfg.get("placeinfo", {}).get("info_no", state.get("lastPlaceInfoNo"))
        rl.save_state(state)
        print(f"round_state.json 을 고쳤습니다: 다음 장소 id {state['nextPlaceFrom']}, 제보 id {state['nextReportFrom']}, 마지막 batch {state['lastBatchId']}")


if __name__ == "__main__":
    main()
