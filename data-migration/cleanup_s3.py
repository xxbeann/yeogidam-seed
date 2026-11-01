"""실행 날 맨 끝에 운영 썸네일 폴더에서 아무 행도 가리키지 않는 객체를 지운다. JPEG를 모두 정리하고 WebP만 남긴다(2026-10-17 정콩 결정).

사용(data-migration/에서):
  python3 cleanup_s3.py --cnf /home/ec2-user/yeogidam-migration/my.cnf            # 세기만 한다
  python3 cleanup_s3.py --cnf /home/ec2-user/yeogidam-migration/my.cnf --apply    # 정콩님이 지시한 뒤에만

남기는 것
- 운영 DB의 media.thumbnail_key와 places.thumbnail_key가 가리키는 키(옮긴 행, 다시 넣은 팀원 행, 실행 뒤 심사자가 만든 행)
- data migration이 올린 WebP 전부
- 온보딩 시드의 JPEG 6장 키(개발 DB가 .jpg 키를 가리키던 동안 남겼다. 2026-10-17 #418과 개발 DB 수정 뒤 지워서 지금은 S3에 없고,
  기본 실행과 --drop-onboarding-jpg의 결과가 같다)
지우는 것: 그 밖의 모든 객체(data migration이 10월 10일에 올린 JPEG, 비운 행이 쓰던 Spring 썸네일, 부하 테스트 파일).
지운 키는 work/s3_cleanup/<시각>.txt에 남긴다.
"""
import argparse
import collections
import datetime
import json
import os
import re
import shlex
import subprocess

import upload_thumbnails as u

DELETE_BATCH = 1000
# Backend PR #430(Flyway)이 온보딩 시드를 db/seed/로 옮겼다. 작업 트리에 있는 쪽을 읽는다.
ONBOARDING_SQL_PATHS = tuple(os.path.expanduser(f"~/Desktop/Repository/2026-Yeogidam/Backend/src/main/resources/{path}")
                             for path in ("db/seed/data-onboarding.sql", "data-onboarding.sql"))


def referenced_keys(cnf, rehearsal=False):
    sql = ("SELECT thumbnail_key FROM yeogidam.media WHERE thumbnail_key IS NOT NULL "
           "UNION SELECT thumbnail_key FROM yeogidam.places WHERE thumbnail_key IS NOT NULL;")
    if rehearsal:
        cmd = ["/opt/homebrew/opt/mysql@8.0/bin/mysql", f"--defaults-extra-file={os.path.join(u.ROOT, 'work', 'rehearsal', 'client.cnf')}",
               "--default-character-set=utf8mb4", "-N", "--batch"]
    else:
        cmd = u.SSH + [f"mysql --defaults-extra-file={shlex.quote(cnf)} --ssl --default-character-set=utf8mb4 -N --batch"]
    result = subprocess.run(cmd, input=sql, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"운영 DB에서 키를 읽지 못했습니다: {result.stderr.strip()[:300]}")
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def onboarding_jpg_keys():
    path = next((p for p in ONBOARDING_SQL_PATHS if os.path.exists(p)), None)
    if path is None:
        raise SystemExit(f"data-onboarding.sql을 찾지 못했습니다: {ONBOARDING_SQL_PATHS}")
    text = open(path, encoding="utf-8").read()
    keys = set(re.findall(r"yeogidam/prod/(?:instagram|place)-thumbnails/[A-Za-z0-9_-]+\.(?:jpg|webp)", text))
    return {re.sub(r"\.webp$", ".jpg", key) for key in keys}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cnf", help="서버에 있는 mysql 접속 파일 경로")
    parser.add_argument("--rehearsal-refs", action="store_true", help="세기만: 운영 대신 리허설 DB가 가리키는 키로 센다")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--drop-onboarding-jpg", action="store_true", help="개발 DB의 온보딩 키를 .webp로 고친 뒤에만")
    args = parser.parse_args()

    uploaded = u.read_uploaded()
    our_webp = {key for key in uploaded if key.endswith(".webp")}
    if len(our_webp) < 24000:
        raise SystemExit(f"올린 WebP 목록이 너무 적습니다({len(our_webp)}개). work/upload/uploaded_keys.txt를 확인합니다.")
    if args.rehearsal_refs and args.apply:
        raise SystemExit("--rehearsal-refs는 세기만 할 때 씁니다.")
    if not args.rehearsal_refs and not args.cnf:
        raise SystemExit("--cnf가 필요합니다.")
    referenced = referenced_keys(args.cnf, rehearsal=args.rehearsal_refs)
    onboarding = set() if args.drop_onboarding_jpg else onboarding_jpg_keys()
    if not args.drop_onboarding_jpg and len(onboarding) != 6:
        raise SystemExit(f"온보딩 JPEG 키를 6개로 읽지 못했습니다({len(onboarding)}개).")
    keys = u.s3_keys(u.PREFIXES)
    keep = referenced | our_webp | onboarding
    targets = sorted(key for key in keys if key not in keep)
    missing = sorted(key for key in referenced if key.startswith("yeogidam/prod/") and key not in keys)
    summary = collections.Counter((key.split("/")[2], os.path.splitext(key)[1] or "(없음)") for key in targets)
    print(f"S3 객체 {len(keys)}개, 남길 객체 {len(keys) - len(targets)}개(운영 행이 가리킴 {len(referenced & keys)}, "
          f"우리 WebP {len(our_webp & keys)}, 온보딩 JPEG {len(onboarding & keys)}), 지울 대상 {len(targets)}개")
    for (folder, ext), n in sorted(summary.items()):
        print(f"  {folder} {ext}: {n}")
    if missing:
        print(f"주의: 운영 행이 가리키는데 S3에 없는 키 {len(missing)}개")
    if not args.apply:
        print("세기만 했습니다. 지우려면 --apply를 붙여 다시 돌립니다.")
        return

    out_dir = os.path.join(u.ROOT, "work", "s3_cleanup")
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(out_dir, f"{stamp}.txt"), "w") as f:
        f.write("\n".join(targets) + "\n")
    deleted = 0
    for start in range(0, len(targets), DELETE_BATCH):
        batch = targets[start:start + DELETE_BATCH]
        body = json.dumps({"Objects": [{"Key": key} for key in batch], "Quiet": True})
        command = ("d=$(mktemp -d ~/yeogidam-s3-cleanup.XXXXXX) && cat > \"$d/delete.json\" && "
                   f"aws s3api delete-objects --bucket {u.BUCKET} --region {u.REGION} --delete \"file://$d/delete.json\" "
                   "--output json; status=$?; rm -rf \"$d\"; exit $status")
        result = subprocess.run(u.SSH + [command], input=body, capture_output=True, text=True)
        if result.returncode != 0 or '"Errors"' in result.stdout:
            raise SystemExit(f"지우기 실패({start}번째부터): {result.stdout[:300]} {result.stderr[:300]}")
        deleted += len(batch)
        print(f"  {deleted}/{len(targets)} 지움")
    left = [key for key in u.s3_keys(u.PREFIXES) if key not in keep]
    print(f"끝. 남은 대상 {len(left)}개(0이어야 합니다). 지운 목록 work/s3_cleanup/{stamp}.txt")


if __name__ == "__main__":
    main()
