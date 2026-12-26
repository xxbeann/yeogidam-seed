"""배치 작업 2단계 준비: seed 단계 작업 폴더를 만들고, 받을 게시물 목록과 회차 설정(round.json)을 채운다.

사용(저장소 뿌리에서, 1단계 build_exports.py 뒤):
  python3 .claude/skills/data-cleansing/scripts/new_round.py --round 2026-11-23 --operator 러키

하는 일
  1. data-migration/work/seedwork/<회차>/ 에 roundcfg.py, login_captions.py 와 본보기(linkaudit/, placeinfo/, rdsfailed/)를 복사한다.
  2. round.json 을 쓴다. 회차 이름 규칙, 회차를 시작할 때의 커밋(base_commit), 감사 차수, 새 제보 게시물(report_media),
     사진과 카카오까지 다시 볼 Google 연결(seed_check)을 미리 채운다. 코드가 넘기면 안 되는 연결(force), 사용자 결정, 설명 글은
     seed 단계를 하면서 본 세션이 더한다(references/phase2-seed.md).
  3. 받을 게시물(rdsfailed/codes.txt, linkaudit/codes.txt)과 카카오맵을 읽을 장소(placeinfo/kakao_ids.txt)를 적는다.
  4. 서브에이전트 지시문(SONNET.md, OPUS.md, PARSE.md)의 경로와 회차 자리표시를 채운다. 「이번 회차에서 더 볼 것」은 사실만 미리 적고
     판단은 본 세션이 보탠다.
  5. --write-targets(기본)면 seed zones/_rdsfailed/targets.tsv 와 zones/_linkaudit/targets.tsv 에 이번 회차 줄을 더한다(이미 있으면 건너뜀).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(SKILL)))
sys.path.insert(0, os.path.join(ROOT, "data-migration", "batch"))
import roundlib as rl  # noqa: E402

TEMPLATES = os.path.join(SKILL, "templates")


def fill(text, values):
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def add_targets(path, rows, round_name, key_col=0):
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    have = {(l.split("\t")[key_col], l.split("\t")[-1]) for l in lines[1:] if l.strip()}
    new = [r for r in rows if (r[key_col], round_name) not in have]
    if new:
        with open(path, "a", encoding="utf-8") as f:
            for r in new:
                f.write("\t".join(str(x) for x in r) + "\n")
    return len(new)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--operator", required=True, help="이번 회차를 맡은 사람(기록에 남김)")
    p.add_argument("--no-targets", action="store_true", help="seed targets.tsv 에 줄을 더하지 않는다")
    p.add_argument("--force", action="store_true", help="이미 만든 작업 폴더의 본보기와 설정을 다시 쓴다")
    p.add_argument("--base-commit", help="회차를 시작할 때의 커밋(기본 HEAD). 연결 감사 기준의 지난 값을 이 커밋에서 읽는다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    state = rl.load_state()
    summary = rl.load_json(os.path.join(rnd.read_dir, "summary.json"))
    failed = rl.load_json(os.path.join(rnd.failed_dir, "failed.json"))["media"]
    audit = rl.load_json(os.path.join(rnd.audit_dir, "media.json"))["media"]
    places = rl.load_json(os.path.join(rnd.pd_dir, "places.json"))["places"]
    work = os.path.join(rl.DM, "work", "seedwork", rnd.name)
    if os.path.exists(os.path.join(work, "round.json")) and not args.force:
        raise SystemExit(f"이미 만든 작업 폴더가 있습니다: {work} (다시 만들려면 --force, 설정과 지시문을 덮어씀)")
    rl.private_dir(work)
    for name in ("roundcfg.py", "login_captions.py"):
        shutil.copyfile(os.path.join(TEMPLATES, name), os.path.join(work, name))
    for sub in ("linkaudit", "placeinfo", "rdsfailed"):
        dst = rl.private_dir(os.path.join(work, sub))
        for name in os.listdir(os.path.join(TEMPLATES, sub)):
            src = os.path.join(TEMPLATES, sub, name)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(dst, name))
    base = args.base_commit or subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    report_media = sorted({r["mediaId"] for r in summary.get("reports", []) if r.get("mediaStatus") == "SUCCEEDED"})
    seed_check = {}
    for m in audit:
        for x in m["places"]:
            if x["newAppLink"] and x["mapProvider"] == "GOOGLE":
                if x.get("countryCode") == "KR":
                    seed_check[str(x["linkId"])] = (f"{x.get('roadAddress') or x.get('landLotAddress') or ''} 의 {x['name']}(Google). 앱의 국내 보조 검색이 붙인 Google 장소다. "
                                                    "캡션과 사진의 가게와 같은지 보고, 카카오에 같은 가게가 있는지 검색 API 로 찾아 `kakao_alt` 에 적는다(없으면 null 과 찾은 검색어). "
                                                    "같은 가게면 지난 감사처럼 `same` 으로 두고 연결은 바꾸지 않는다.")
                else:
                    seed_check[str(x["linkId"])] = f"{x.get('roadAddress') or x.get('landLotAddress') or ''} 의 {x['name']}(Google, {x.get('countryCode')}). 캡션과 사진이 소개한 장소와 같은지 본다."
    audit_no = int(state.get("lastAuditNo", 0)) + 1
    info_no = int(state.get("lastPlaceInfoNo", 0)) + 1
    cfg = {"round": rnd.name, "seq": rnd.seq, "tag": rnd.tag, "ymd": rnd.ymd, "base_commit": base, "operator": args.operator,
           "linkaudit": {"audit_no": audit_no, "force": [], "report_media": report_media, "seed_check": seed_check, "rules_extra": []},
           "placeinfo": {"info_no": info_no},
           "rdsfailed": {"parsed_chunks": [], "price_fix": []}}
    with open(os.path.join(work, "round.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n")

    rds_codes = [f["shortcode"] for f in failed]
    la_codes = [m["shortcode"] for m in audit]
    rl.write_private(os.path.join(work, "rdsfailed", "codes.txt"), " ".join(rds_codes) + "\n")
    rl.write_private(os.path.join(work, "linkaudit", "codes.txt"), " ".join(la_codes) + "\n")
    rl.write_private(os.path.join(work, "placeinfo", "kakao_ids.txt"), " ".join(str(x["kakaoPlaceId"]) for x in places) + "\n")

    report_lines = [f"- {r['reportId']}번 제보: {r['mediaId']}({r['shortcode']}), 판정 {r['verdict']}, 붙은 장소 {r['places']}곳" for r in summary.get("reports", [])]
    google_lines = [f"- {k}: {v}" for k, v in seed_check.items()]
    la_notes = "\n".join(["이번 대상은 게시물 {}개, 연결 {}건이다.".format(len(audit), sum(len(m["places"]) for m in audit))]
                         + (["", "새 제보 게시물:"] + report_lines if report_lines else [])
                         + (["", "사진과 카카오까지 다시 볼 Google 연결(seed_check):"] + google_lines if google_lines else [])
                         + ["", "(본 세션이 캡션을 읽고 보탠다: 연결이 많은 목록 글, 지점 단서가 약한 연결, 빠진 칸 후보)"])
    rds_notes = "\n".join([f"{i}. {f['shortcode']}({f['mediaId']}, {f['failureReason']}{', 운영 표지 없음' if not f['hasThumbnail'] else ''}): (본 세션이 캡션을 읽고 판단 방향을 적는다)"
                           for i, f in enumerate(failed, 1)])
    values = {"ROUND": rnd.name, "AUDIT_NO": audit_no, "INFO_NO": info_no, "SEED": rl.SEED, "WORK": work, "N_POSTS": len(failed),
              "CHUNK": "chunk_NN(rds_round.py chunk 가 알려 준 번호로 바꾼다)"}
    for sub, name, notes in (("linkaudit", "SONNET.md", la_notes), ("linkaudit", "OPUS.md", la_notes), ("placeinfo", "SONNET.md", ""),
                             ("rdsfailed", "PARSE.md", rds_notes), ("rdsfailed", "AUDIT.example.md", "")):
        path = os.path.join(work, sub, name)
        with open(path, encoding="utf-8") as f:
            text = fill(f.read(), {**values, "ROUND_NOTES": notes})
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    added = (0, 0)
    if not args.no_targets:
        rds_rows = [(f["shortcode"], "FAILED", f["failureReason"], f["mediaId"], f["createdAt"], f["shares"], f.get("members", ""), f["reports"],
                     "B_spring" if f["createdAt"] >= "2026-10-13" else "A_export", rnd.name) for f in failed]
        la_rows = [(m["shortcode"], m["mediaId"], len(m["places"]), 0, 0, 0, rnd.name) for m in audit]
        added = (add_targets(os.path.join(rl.SEED, "zones", "_rdsfailed", "targets.tsv"), rds_rows, rnd.name),
                 add_targets(os.path.join(rl.SEED, "zones", "_linkaudit", "targets.tsv"), la_rows, rnd.name))
    print(f"seed 작업 폴더: {work}")
    print(f"회차 설정: 감사 {audit_no}차, 장소 채우기 {info_no}차, 시작 커밋 {base}, 새 제보 게시물 {report_media}, Google 다시 보기 {len(seed_check)}건")
    print(f"받을 게시물: 실패 {len(rds_codes)}개, 성공 게시물 검사 {len(la_codes)}개, 카카오맵 읽을 장소 {len(places)}곳")
    print(f"targets.tsv 에 더한 줄: _rdsfailed {added[0]}, _linkaudit {added[1]}")
    suffix = rnd.ymd + (f"-{rnd.seq}" if rnd.seq > 1 else "")   # roundcfg.py 의 RDS_SUFFIX 와 같다
    print(f"실패 게시물 판정 파일 이름의 끝: {suffix} (review_decisions_{suffix}.json, 해를 빼면 지난 회차 판정에 진다)")


if __name__ == "__main__":
    main()
