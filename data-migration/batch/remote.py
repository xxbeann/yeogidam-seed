"""운영 앱 서버에서 명령 하나를 ssh 로 돌리고 출력을 주인만 읽는 파일로 남긴다.

사용(data-migration/에서, 접속 값은 local.env 의 YEOGIDAM_SSH_TARGET, YEOGIDAM_SSH_KEY):
  python3 batch/remote.py --out work/read/ex1219/run_out.txt 'bash -s' < 명령.sh   # 표준 입력을 서버로 그대로 넘긴다
  python3 batch/remote.py --out work/ssm/batch_20261219/check.out 'cd ~/yeogidam-migration/batch_20261219 && bash run.sh check'

출력에는 캡션과 회원 번호가 있을 수 있어 화면에는 찍지 않고, 끝난 코드와 줄 수만 알린다. 서버 명령의 종료 코드를 그대로 돌려준다.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from run_sql import SSH  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--out", required=True, help="출력을 남길 파일(권한 600)")
parser.add_argument("command", help="서버에서 돌릴 명령")
args = parser.parse_args()
fd = os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "wb") as out:
    code = subprocess.run(SSH + [args.command], stdin=None if not sys.stdin.isatty() else subprocess.DEVNULL,
                          stdout=out, stderr=subprocess.STDOUT).returncode
with open(args.out, "rb") as saved:
    print(f"종료 코드 {code}, 출력 {sum(1 for _ in saved)}줄: {args.out}")
sys.exit(code)
