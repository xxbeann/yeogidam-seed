#!/bin/bash
# 배치 작업용 DB 계정 두 개를 만들고 접속 파일(read.cnf, write.cnf)을 쓴다. install.sh 를 먼저 돌린 뒤 운영 앱 서버에서 한 번만 돌린다:
#   sudo bash data-migration/server/setup_accounts.sh /home/ec2-user/yeogidam-migration/my.cnf
# DB 주소와 포트는 이미 쓰는 접속 파일(첫 인자)에서 읽고, 관리자 계정은 물어본다. 새 비밀번호는 여기서 만들어 접속 파일에만 쓰고 화면에 찍지 않는다.
# 계정이 이미 있으면 멈춘다. 만들다가 멈추면 이번에 만든 계정을 지운다.
set -euo pipefail
umask 077
[ "$(id -u)" = 0 ] || { echo "sudo 로 돌려 주세요." >&2; exit 1; }
BASE=${1:?쓰는 접속 파일 경로를 적어 주세요(예: /home/ec2-user/yeogidam-migration/my.cnf)}
HERE=$(cd "$(dirname "$0")" && pwd) CONF=/etc/yeogidam-batch
[ -d "$CONF" ] || { echo "install.sh 를 먼저 돌려 주세요." >&2; exit 1; }
for f in read write; do [ ! -e "$CONF/$f.cnf" ] || { echo "$CONF/$f.cnf 가 이미 있어 멈춥니다." >&2; exit 1; }; done
option() { sed -nE "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*[\"']?([^\"']*[^\"' ])[\"']?[[:space:]]*$/\1/p" "$BASE" | tail -1; }
DB_HOST=$(option host) DB_PORT=$(option port)
[ -n "$DB_HOST" ] || { echo "접속 파일에서 host 를 읽지 못했습니다." >&2; exit 1; }
SSL=--ssl-mode=REQUIRED
case "$(mysql --version)" in *MariaDB*) SSL=--ssl ;; esac
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
read -rp "DB 관리자 계정 이름: " ADMIN
read -rsp "DB 관리자 비밀번호(화면에 안 보임): " PASS; echo
quoted=${PASS//\\/\\\\}; quoted=${quoted//\"/\\\"}
printf '[client]\nhost=%s\nport=%s\nuser=%s\npassword="%s"\n' "$DB_HOST" "${DB_PORT:-3306}" "$ADMIN" "$quoted" > "$TMP/admin.cnf"
unset PASS quoted
sql() { mysql --defaults-extra-file="$1" $SSL --default-character-set=utf8mb4 -N -B; }
APP_HOST=$(echo "SELECT SUBSTRING_INDEX(USER(), '@', -1)" | sql "$TMP/admin.cnf")   # DB 가 보는 이 서버의 주소. 새 계정은 여기서만 접속된다
[ -n "$APP_HOST" ] || { echo "이 서버의 주소를 읽지 못했습니다." >&2; exit 1; }
if ! N=$(echo "SELECT COUNT(*) FROM mysql.user WHERE user IN ('yeogidam_batch_read', 'yeogidam_batch_write')" | sql "$TMP/admin.cnf"); then
    echo "계정 목록을 볼 수 없습니다. 관리자 계정인지 봐 주세요." >&2; exit 1
fi
[ "$N" = 0 ] || { echo "배치 계정이 이미 있어 멈춥니다." >&2; exit 1; }
READ_PASSWORD=$(/usr/bin/python3 -c 'import secrets; print("Aa1-" + secrets.token_urlsafe(30))')
WRITE_PASSWORD=$(/usr/bin/python3 -c 'import secrets; print("Aa1-" + secrets.token_urlsafe(30))')
sed -e "s/{{APP_HOST}}/$APP_HOST/g" -e "s/{{READ_PASSWORD}}/$READ_PASSWORD/" -e "s/{{WRITE_PASSWORD}}/$WRITE_PASSWORD/" "$HERE/grants.sql" | grep -v '^--' > "$TMP/grants.sql"
if ! sql "$TMP/admin.cnf" < "$TMP/grants.sql"; then
    printf "DROP USER IF EXISTS 'yeogidam_batch_read'@'%s', 'yeogidam_batch_write'@'%s';\n" "$APP_HOST" "$APP_HOST" | sql "$TMP/admin.cnf"
    echo "권한을 주다가 멈춰 이번에 만든 계정을 지웠습니다. 위 오류를 Claude 에게 보여 주세요." >&2; exit 1
fi
for k in read write; do
    [ $k = read ] && p=$READ_PASSWORD || p=$WRITE_PASSWORD
    printf '[client]\nhost=%s\nport=%s\nuser=yeogidam_batch_%s\npassword=%s\n' "$DB_HOST" "${DB_PORT:-3306}" "$k" "$p" > "$CONF/$k.cnf"
    chown root:yeogidam-batch "$CONF/$k.cnf"; chmod 640 "$CONF/$k.cnf"
    echo "SELECT 1 FROM yeogidam.media LIMIT 1" | sql "$CONF/$k.cnf" > /dev/null && echo "$k 계정: 접속됨"
    if echo "SELECT 1 FROM yeogidam.members LIMIT 1" | sql "$CONF/$k.cnf" > /dev/null 2>&1; then echo "$k 계정이 회원 표를 볼 수 있습니다. 멈추고 확인해 주세요." >&2; exit 1; fi
done
echo "계정 두 개를 만들었습니다. 회원 표는 볼 수 없습니다."
