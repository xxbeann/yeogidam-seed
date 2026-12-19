"""줄인 썸네일을 운영 앱 서버를 거쳐 S3에 올린다.

사용(data-migration/에서):
  python3 upload_thumbnails.py              올릴 것과 건너뛸 것을 세기만 한다
  python3 upload_thumbnails.py --apply      실제로 올린다(사용자 확인 뒤에만)
  python3 upload_thumbnails.py --verify     S3에 올라간 키 수를 로컬과 비교하고 공개 주소 몇 개를 열어 본다
  --only instagram|place 로 한 폴더만, --max-files N 으로 몇 개만 다룬다
  --format webp|jpeg 로 다룰 파일을 고른다. 기본은 webp(.webp, image/webp)이고 jpeg는 .jpg를 image/jpeg로 다룬다.
  WebP와 JPEG는 키의 확장자가 달라서 WebP를 올려도 JPEG를 덮지 않는다.

랩톱에는 AWS 자격이 없어서, 운영 앱 서버의 인스턴스 역할(yeogidam-ec2)로 올린다.
1. 서버에서 S3의 두 폴더(instagram-thumbnails/, place-thumbnails/) 키 목록을 읽는다.
2. work/thumbs/yeogidam/ 아래에서 --format의 확장자를 가진 파일 중 S3에 이미 있는 키와
   이미 올린 키(work/upload/uploaded_keys.txt)를 뺀다. 운영 Spring이 같은 키로 저장한 이미지를 덮지 않기 위해서다.
3. 남은 파일을 약 --batch-mb MB씩 tar로 묶어 ssh로 흘려보내고, 서버의 임시 폴더에 풀어 aws s3 cp로 올린 뒤 바로 지운다.
   서버 디스크는 남은 공간이 약 2GB이고 /tmp는 메모리 위의 456MB라서 한 번에 두지 않는다.
4. 묶음이 끝날 때마다 올린 키를 work/upload/uploaded_keys.txt에 덧붙이므로, 끊겨도 다시 돌리면 이어서 올린다.
"""
import argparse
import os
import random
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
THUMBS = os.path.join(ROOT, "work", "thumbs")
UPLOAD = os.path.join(ROOT, "work", "upload")
# 2026-12-19 서버 이전 뒤 새 계정 버킷이다(옛 버킷은 techcourse-project-2026). make_cover_fix.py가 이 줄을 글자로 읽으니 줄 끝에 주석을 붙이지 않는다.
BUCKET = "yeogidam-thumbnails"
REGION = "ap-northeast-2"
PREFIXES = ("yeogidam/prod/instagram-thumbnails/", "yeogidam/prod/place-thumbnails/")   # 운영 프로필 경로(PR #329)
PUBLIC_BASE_URL = f"https://{BUCKET}.s3.{REGION}.amazonaws.com"
FORMATS = {"webp": (".webp", "image/webp"), "jpeg": (".jpg", "image/jpeg")}   # 확장자, Content-Type
sys.path.insert(0, ROOT)
from run_sql import SSH  # noqa: E402  운영 앱 서버 접속 정보는 local.env에서 읽는다(run_sql.py)


def remote(command, stdin=None):
    return subprocess.run(SSH + [command], stdin=stdin, capture_output=True, text=True, check=True).stdout


def s3_keys(prefixes=PREFIXES):
    keys = set()
    for prefix in prefixes:
        output = remote(f"aws s3api list-objects-v2 --bucket {BUCKET} --prefix {prefix} --region {REGION} "
                        f"--query 'Contents[].Key' --output text")
        keys.update(key for key in output.split() if key != "None")
    return keys


def local_files(prefixes, extension):
    files = {}
    for prefix in prefixes:
        folder = os.path.join(THUMBS, prefix)
        if not os.path.isdir(folder):
            continue
        for name in os.listdir(folder):
            if name.endswith(extension) and not name.startswith("."):   # 만드는 중인 .tmp- 파일은 빼고
                files[prefix + name] = os.path.getsize(os.path.join(folder, name))
    return files


def read_uploaded():
    path = os.path.join(UPLOAD, "uploaded_keys.txt")
    if not os.path.exists(path):
        return set()
    with open(path) as f:
        return {line.strip() for line in f if line.strip()}


def batches(keys, sizes, limit_bytes):
    batch, total = [], 0
    for key in keys:
        if batch and total + sizes[key] > limit_bytes:
            yield batch
            batch, total = [], 0
        batch.append(key)
        total += sizes[key]
    if batch:
        yield batch


def upload_batch(keys, extension, content_type):
    """tar로 묶어 ssh로 보내고, 서버에서 풀어 S3에 올린 뒤 지운다."""
    list_path = os.path.join(UPLOAD, "batch.txt")
    with open(list_path, "w") as f:
        f.write("\n".join(keys) + "\n")
    # macOS tar는 확장 속성(com.apple.provenance 등)을 ._<파일명> 부속 파일로 같이 묶는다.
    # 2026-10-10 첫 업로드에서 부속 파일 13,769개가 S3에 같이 올라가 지운 적이 있어서, 묶을 때와 풀 때 둘 다 막는다.
    server = ("set -e; d=$(mktemp -d ~/thumbs-upload.XXXXXX); trap 'rm -rf \"$d\"' EXIT; "
              "tar -C \"$d\" --exclude='._*' -xf -; "
              f"aws s3 cp \"$d/yeogidam/\" s3://{BUCKET}/yeogidam/ --recursive --region {REGION} "
              f"--exclude '*' --include '*{extension}' --exclude '*/._*' --content-type {content_type} --only-show-errors")
    tar = subprocess.Popen(["tar", "--no-mac-metadata", "--no-xattrs", "-C", THUMBS, "-cf", "-", "-T", list_path],
                           stdout=subprocess.PIPE, env={**os.environ, "COPYFILE_DISABLE": "1"})
    result = subprocess.run(SSH + [server], stdin=tar.stdout, capture_output=True, text=True)
    tar.stdout.close()
    tar.wait()
    if tar.returncode != 0 or result.returncode != 0:
        raise SystemExit(f"묶음 올리기 실패: tar={tar.returncode}, ssh={result.returncode}, {result.stderr.strip()[:500]}")


def verify(prefixes, extension):
    files = local_files(prefixes, extension)
    keys = {key for key in s3_keys(prefixes) if key.endswith(extension)}
    missing = sorted(set(files) - keys)
    extra = sorted(keys - set(files))
    print(f"로컬 {len(files)}개, S3 {len(keys)}개, S3에 없는 로컬 키 {len(missing)}개, "
          f"로컬에 없는 S3 키 {len(extra)}개(그중 ._로 시작 {sum(1 for key in extra if '/._' in key)}개)")
    for key in extra[:5]:
        print(f"  로컬에 없는 S3 키: {key}")
    for key in random.Random(1).sample(sorted(set(files) & keys), min(5, len(set(files) & keys))):
        with urllib.request.urlopen(urllib.request.Request(f"{PUBLIC_BASE_URL}/{key}", method="HEAD"),
                                    timeout=10) as response:
            print(f"  {response.status} {response.headers.get('Content-Type')} {key}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--batch-mb", type=int, default=150)
    parser.add_argument("--only", choices=("instagram", "place"), help="한 폴더만 다룬다")
    parser.add_argument("--max-files", type=int, help="이번에 올릴 파일 수를 줄여 경로를 시험한다")
    parser.add_argument("--format", choices=tuple(FORMATS), default="webp")
    args = parser.parse_args()
    prefixes = tuple(p for p in PREFIXES if args.only is None or f"/{args.only}-thumbnails/" in p)
    extension, content_type = FORMATS[args.format]
    os.makedirs(UPLOAD, exist_ok=True)
    if args.verify:
        verify(prefixes, extension)
        return

    files = local_files(prefixes, extension)
    existing = s3_keys(prefixes)
    uploaded = read_uploaded()
    pending = sorted(key for key in files if key not in existing and key not in uploaded)
    skipped = sorted(key for key in files if key in existing and key not in uploaded)
    print(f"로컬 썸네일 {len(files)}개({sum(files.values()) // 1048576}MB), S3에 이미 있음 {len(skipped)}개, "
          f"이미 올림 {len(uploaded & set(files))}개, 이번에 올릴 것 {len(pending)}개({sum(files[k] for k in pending) // 1048576}MB)")
    for prefix in prefixes:
        print(f"  {prefix}: 올릴 것 {sum(1 for k in pending if k.startswith(prefix))}개")
    if args.max_files:
        pending = pending[:args.max_files]
        print(f"  --max-files로 {len(pending)}개만 다룹니다.")
    if not args.apply:
        print("세기만 했습니다. 올리려면 --apply를 붙여 다시 돌립니다.")
        return

    with open(os.path.join(UPLOAD, "uploaded_keys.txt"), "a") as log:
        done = 0
        for batch in batches(pending, files, args.batch_mb * 1048576):
            upload_batch(batch, extension, content_type)
            log.write("\n".join(batch) + "\n")
            log.flush()
            done += len(batch)
            print(f"  {done}/{len(pending)} 올림", flush=True)
    print("끝. --verify로 확인합니다.")


if __name__ == "__main__":
    sys.exit(main())
