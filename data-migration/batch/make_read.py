"""배치 작업 1단계: 운영 RDS 를 읽기만 하는 묶음(읽기 조회)을 만든다.

사용(data-migration/에서):
  python3 batch/make_read.py --round 2026-11-23 --copy

기준값은 지난 회차 기록에서 읽는다(바꿀 때만 옵션을 준다).
  --checked-until  실패 게시물 기준 시각(UTC). 기본은 seed zones/_review/failed_posts_checked.json 의 checked_until
  --audit-from     성공 게시물 검사(연결 감사) 기준 media_places.id. 기본은 seed zones/_linkaudit/checkpoint.json 의 maxMediaPlacesId
  --place-from     영업시간과 메뉴 채우기 기준 places.id. 기본은 batch/round_state.json 의 nextPlaceFrom
  --report-from    제보 기준 shared_media_reports.id. 기본은 batch/round_state.json 의 nextReportFrom

결과는 work/read/<읽기 폴더>/ 에 둔다.
  paste.txt      Session Manager(ec2-user)에 붙여 넣을 명령 하나(tar.gz 를 base64 로 품음). --copy 면 클립보드에도 넣는다.
  params.json    이번 기준값(뒤 단계 build_exports.py, make_round_bundle.py 가 읽는다)
  bundle/        묶음 안 파일(counts.sql, export.sql, run.sh, show.sh)
서버에서 run.sh 가 돌면 결과를 xz 와 base64 로 줄여 50,000자 조각으로 나누고 첫 조각을 화면에 찍는다. 조각은 decode_read.py 로 받는다.
묶음은 읽기 전용 트랜잭션만 쓰고, 결과에는 회원 번호가 들어 있어 서버와 노트북 모두 주인만 읽는 파일로 남긴다.
"""
import argparse
import base64
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile

import roundlib as rl

CODE = re.compile(r"^[A-Za-z0-9_-]{5,20}$")
TEMPLATES = ("counts.sql", "export.sql", "run.sh", "show.sh")


def render(text, values):
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    if "{{" in text:
        raise SystemExit("채우지 못한 자리표시가 남았습니다: " + text[text.index("{{"):text.index("{{") + 30])
    return text


def build(rnd, values):
    files = {}
    for name in TEMPLATES:
        with open(os.path.join(rl.HERE, "read", name + ".tmpl"), encoding="utf-8") as f:
            files[name] = render(f.read(), values).encode("utf-8")
    # 같은 입력이면 같은 묶음이 나오도록 파일 시각은 회차 날짜 0시(KST)로, gzip 머리 시각은 0으로 둔다.
    mtime = int(dt.datetime(rnd.date.year, rnd.date.month, rnd.date.day, tzinfo=rl.KST).timestamp())
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        info = tarfile.TarInfo(rnd.read_name)
        info.type, info.mode, info.mtime = tarfile.DIRTYPE, 0o700, mtime
        tar.addfile(info)
        for name in TEMPLATES:
            info = tarfile.TarInfo(f"{rnd.read_name}/{name}")
            info.size, info.mode, info.mtime = len(files[name]), 0o600, mtime
            tar.addfile(info, io.BytesIO(files[name]))
    return files, gzip.compress(buf.getvalue(), compresslevel=9, mtime=0)


def answer_codes(rnd):
    """디스코드 답을 넣을 게시물(ask_discord.py take). 옛 게시물이라 감사 기준 밖이어도 지금 연결을 함께 읽는다."""
    answers = rl.load_json(rnd.answers, default={"none": True})
    codes = sorted({x["shortcode"] for key in ("items", "adds", "failed") for x in answers.get(key, [])})
    if any(not CODE.match(c) for c in codes):
        raise SystemExit(f"shortcode 가 이상합니다: {codes}")
    return codes


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True, help="회차 이름(2026-11-23, 같은 날 두 번째는 2026-11-23-2)")
    p.add_argument("--checked-until")
    p.add_argument("--audit-from", type=int)
    p.add_argument("--place-from", type=int)
    p.add_argument("--report-from", type=int)
    p.add_argument("--copy", action="store_true", help="붙여 넣을 명령을 클립보드(pbcopy)에 넣는다")
    p.add_argument("--force", action="store_true", help="이미 만든 읽기 폴더를 다시 만든다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    state = rl.load_state()
    codes = answer_codes(rnd)
    values = {
        "ANSWER_CODES": ", ".join(f"'{c}'" for c in codes) or "''",
        "CHECKED_UNTIL": args.checked_until or rl.checked_until(),
        "AUDIT_FROM": args.audit_from if args.audit_from is not None else rl.audit_from(),
        "PLACE_FROM": args.place_from if args.place_from is not None else state["nextPlaceFrom"],
        "REPORT_FROM": args.report_from if args.report_from is not None else state["nextReportFrom"],
        "ROUND": rnd.name,
        "NAME": rnd.read_name,
    }
    if os.path.exists(os.path.join(rnd.read_dir, "paste.txt")) and not args.force:
        raise SystemExit(f"이미 만든 읽기 묶음이 있습니다: {rnd.read_dir} (다시 만들려면 --force)")
    files, tgz = build(rnd, values)
    sha = hashlib.sha256(tgz).hexdigest()
    b64 = base64.encodebytes(tgz).decode("ascii")
    name = rnd.read_name
    paste = (f"cd ~/yeogidam-migration && umask 077 && base64 -d > {name}.tgz <<'EOF' && echo '{sha}  {name}.tgz' | sha256sum -c "
             f"&& tar xzf {name}.tgz && bash {name}/run.sh\n" + b64 + "EOF\n")
    # Session Manager 붙여 넣기에서 깨지지 않게 ASCII 만 쓰고 느낌표(bash 기록 확장)와 탭은 넣지 않는다.
    assert all(ord(c) < 128 for c in paste) and "!" not in paste and "\t" not in paste
    rl.private_dir(rnd.read_dir)
    for fname, data in files.items():
        rl.write_private(os.path.join(rnd.read_dir, "bundle", name, fname), data)
    rl.write_private(os.path.join(rnd.read_dir, f"{name}.tgz"), tgz)
    rl.write_private(os.path.join(rnd.read_dir, "paste.txt"), paste)
    params = {"round": rnd.name, "readName": name, "tag": rnd.tag, "checkedUntil": values["CHECKED_UNTIL"],
              "auditFrom": values["AUDIT_FROM"], "placeFrom": values["PLACE_FROM"], "reportFrom": values["REPORT_FROM"],
              "tgzSha256": sha, "madeAt": dt.datetime.now(rl.KST).isoformat(timespec="seconds")}
    rl.dump_private_json(os.path.join(rnd.read_dir, "params.json"), params)
    if args.copy:
        subprocess.run(["pbcopy"], input=paste.encode("ascii"), check=True)
    print(f"읽기 묶음 {name}: 실패 기준 시각 {values['CHECKED_UNTIL']} UTC, 연결 감사 id {values['AUDIT_FROM']} 뒤, "
          f"장소 id {values['PLACE_FROM']} 뒤, 제보 id {values['REPORT_FROM']} 뒤"
          + (f", 디스코드 답을 넣을 게시물 {len(codes)}개" if codes else ""))
    print(f"tgz sha256 {sha[:16]}, 붙여 넣을 글자 {len(paste)}자 {paste.count(chr(10))}줄" + (", 클립보드에 넣음" if args.copy else ""))
    print(f"파일: {os.path.join(rnd.read_dir, 'paste.txt')}")


if __name__ == "__main__":
    main()
