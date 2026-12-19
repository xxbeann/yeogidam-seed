#!/bin/bash
# 배치 작업용 my.cnf 를 관리자 계정으로 다시 만든다. 접속이 될 때만 지금 파일을 바꾸고, 비밀번호는 화면에 찍지 않는다.
set -euo pipefail
umask 077
cd "$HOME/yeogidam-migration"
HOST=${1:?RDS host}
trap 'rm -f my.cnf.new .mkcnf.err' EXIT
read -r -p "DB 관리자 계정 이름: " U
read -r -s -p "DB 비밀번호(화면에 안 보임): " P; echo
E=${P//\\/\\\\}
printf '[client]\nhost=%s\nport=3306\nuser="%s"\npassword="%s"\n' "$HOST" "$U" "$E" > my.cnf.new
unset P E
Q="SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = 'yeogidam_migration'"
if N=$(mysql --defaults-extra-file=my.cnf.new --ssl -N -B -e "$Q" 2> .mkcnf.err); then
  mv my.cnf.new my.cnf
  if [ "$N" = 1 ]; then echo "CNF_OK 접속됐고 작업용 DB yeogidam_migration 도 보입니다."
  else echo "CNF_NO_STAGE 접속은 됐지만 작업용 DB yeogidam_migration 이 보이지 않습니다."; fi
else
  sed -E "s/user '[^']*'/user (가림)/" .mkcnf.err
  echo "CNF_FAIL 접속이 안 돼 지금 my.cnf 는 그대로 두었습니다. 다시 실행해 주세요."
fi
