"""SQL 파일의 {{TARGET}}(앱 DB)와 {{STAGE}}(작업용 DB) 자리를 채우고, 앞에 @변수를 붙여 mysql 클라이언트로 보낸다.

사용(data-migration/에서):
  python3 run_sql.py --env rehearsal sql/00_init.sql
  python3 run_sql.py --env rehearsal --set final=0 --set kind=main sql/10_build.sql sql/20_apply.sql
  python3 run_sql.py --env prod --cnf /tmp/<폴더>/my.cnf --set kind=main sql/20_apply.sql

rehearsal은 로컬 리허설 컨테이너(rehearsal/up.sh)에 보낸다. prod는 운영 앱 서버에 ssh로 들어가 그곳의 mysql 클라이언트로 보내며,
접속 정보는 정콩님이 서버에 만든 접속 파일(--cnf, 서버 쪽 경로)만 쓴다. 접속 파일의 내용은 읽거나 찍지 않는다.
파일은 하나씩 보내고, 한 파일에서 오류가 나면 mysql이 멈추고 이 스크립트도 다음 파일을 보내지 않는다.
"""
import argparse
import os
import shlex
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LOCAL_MYSQL = os.environ.get("MYSQL_CLIENT", "/opt/homebrew/opt/mysql@8.0/bin/mysql")


def _local_env():
    # 운영 앱 서버 접속 정보는 저장소에 적지 않는다. data-migration/local.env(커밋하지 않음)나 같은 이름의 환경 변수에서 읽는다.
    values = {}
    path = os.path.join(ROOT, "local.env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


_ENV = _local_env()
SSH_TARGET = os.environ.get("YEOGIDAM_SSH_TARGET", _ENV.get("YEOGIDAM_SSH_TARGET", ""))
SSH_KEY = os.path.expanduser(os.environ.get("YEOGIDAM_SSH_KEY", _ENV.get("YEOGIDAM_SSH_KEY", "")))
# 값이 없으면 ssh가 「local.env에 YEOGIDAM_SSH_TARGET을 적어 주세요」라는 이름의 호스트를 못 찾는다며 멈춘다.
SSH = (["ssh"] + (["-i", SSH_KEY] if SSH_KEY else []) + ["-o", "ConnectTimeout=10", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR"]
       + [SSH_TARGET or "set-YEOGIDAM_SSH_TARGET-in-local.env"])
CLIENT_OPTIONS = "--default-character-set=utf8mb4 --table --show-warnings"
# 운영 앱 서버의 클라이언트는 MariaDB 10.5라 RDS(caching_sha2_password)에 붙으려면 --ssl이 필요하다(infra 확인, 2026-10-17).
PROD_OPTIONS = "--ssl " + CLIENT_OPTIONS


def command(env, cnf):
    if env == "rehearsal":
        local_cnf = os.path.join(ROOT, "work", "rehearsal", "client.cnf")
        return [LOCAL_MYSQL, f"--defaults-extra-file={local_cnf}", *CLIENT_OPTIONS.split()]
    if not cnf:
        raise SystemExit("--env prod에는 서버 쪽 접속 파일 경로(--cnf)가 필요합니다.")
    return SSH + [f"mysql --defaults-extra-file={shlex.quote(cnf)} {PROD_OPTIONS}"]


def render(path, target, stage, collation, prewipe, variables):
    text = open(path, encoding="utf-8").read()
    text = (text.replace("{{TARGET}}", target).replace("{{STAGE}}", stage).replace("{{COLLATION}}", collation)
            .replace("{{PREWIPE}}", prewipe))
    # 운영 앱 서버의 mysql 클라이언트는 utf8mb4_general_ci로 붙어서, 연결 콜레이션을 먼저 맞추지 않으면 문자열 @변수와
    # 운영 열(utf8mb4_0900_ai_ci)을 비교할 때 ERROR 1267이 난다(2026-10-31 batch 12).
    prelude = "".join(f"SET @{name} = {value};\n" for name, value in variables)
    if prelude:
        prelude = f"SET NAMES utf8mb4 COLLATE {collation};\n" + prelude
    return prelude + text


def parse_set(item):
    name, _, value = item.partition("=")
    if not name.isidentifier():
        raise SystemExit(f"--set 이름이 올바르지 않습니다: {item}")
    if not value.lstrip("-").isdigit():
        value = "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
    return name, value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", choices=("rehearsal", "prod"), required=True)
    parser.add_argument("--cnf", help="prod: 서버에 있는 mysql 접속 파일 경로")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    parser.add_argument("--collation", default="utf8mb4_0900_ai_ci", help="운영 yeogidam DB의 기본 콜레이션(SHOW CREATE DATABASE yeogidam)")
    parser.add_argument("--prewipe", default="yeogidam_prewipe", help="비우기 직전 덤프를 되살린 DB(50_restore_prewipe.sql)")
    parser.add_argument("--set", action="append", default=[], help="SQL 앞에 붙일 @변수(예: final=0, kind=main)")
    parser.add_argument("--render-only", help="보내지 않고 채운 SQL을 이 폴더에 쓴다")
    parser.add_argument("--use-target", action="store_true",
                        help="앞에 USE <target>과 UTC 시간대를 붙인다(Backend의 schema.sql, data-onboarding.sql처럼 DB 이름이 없는 파일)")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()

    variables = [parse_set(item) for item in args.set]
    for path in args.files:
        sql = render(path, args.target, args.stage, args.collation, args.prewipe, variables)
        if args.use_target:
            sql = f"SET NAMES utf8mb4;\nSET time_zone = '+00:00';\nUSE {args.target};\n" + sql
        if args.render_only:
            os.makedirs(args.render_only, exist_ok=True)
            out = os.path.join(args.render_only, os.path.basename(path))
            with open(os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                f.write(sql)
            print(f"채움 {out}")
            continue
        print(f"== {os.path.relpath(path, ROOT)} ({args.env})", flush=True)
        result = subprocess.run(command(args.env, args.cnf), input=sql, text=True)
        if result.returncode != 0:
            raise SystemExit(f"{path}에서 멈췄습니다(mysql 종료 코드 {result.returncode}).")


if __name__ == "__main__":
    main()
