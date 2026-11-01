#!/bin/bash
# 운영 덤프(앱 DB와 작업용 DB)를 그대로 불러온 리허설 DB에서, 보충 실행 한 번을 운영과 같은 순서로 미리 돈다(2026-10-29 batch 11부터).
# 운영 반영 직전 상태에서 시작하므로 출시 뒤 Spring 행을 흉내 낼 필요가 없다. 같은 내보내기로 다시 돌려 0행인지도 본다.
# 덤프는 서버에서 `mysqldump ... yeogidam`과 `mysqldump ... yeogidam_migration`으로 뜬 것(--databases 없이)을 work/rehearsal/에 받아 쓴다.
# 사용(data-migration/에서): ./rehearsal/replay_on_prod_copy.sh <앱 덤프> <작업용 덤프> <내보내기 폴더> <메모>
# 끝나면 확인한 뒤 `docker stop ydm-rehearsal`로 컨테이너를 끈다.
set -euo pipefail
cd "$(dirname "$0")/.."
APP_DUMP=${1:?앱 DB 덤프를 주세요}
STAGE_DUMP=${2:?작업용 DB 덤프를 주세요}
EXPORT=${3:?내보내기 폴더를 주세요}
NOTE=${4:-rehearsal}

MYSQL=${MYSQL_CLIENT:-/opt/homebrew/opt/mysql@8.0/bin/mysql}
NAME=ydm-rehearsal
PORT=3317
DIR=work/rehearsal
CNF=$DIR/client.cnf

for f in "$APP_DUMP" "$STAGE_DUMP"; do
  if grep -q -E '^(USE|CREATE DATABASE)' "$f"; then
    echo "$f에 USE나 CREATE DATABASE가 있습니다. --databases 없이 뜬 덤프를 씁니다." >&2
    exit 1
  fi
done

mkdir -p "$DIR"
chmod 700 "$DIR"
umask 077
if [ ! -s "$DIR/root.pw" ]; then
  openssl rand -hex 16 > "$DIR/root.pw"
fi
printf '[client]\nhost=127.0.0.1\nport=%s\nuser=root\npassword=%s\n' "$PORT" "$(cat "$DIR/root.pw")" > "$CNF"

docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" -p "127.0.0.1:$PORT:3306" -e "MYSQL_ROOT_PASSWORD=$(cat "$DIR/root.pw")" mysql:8.4 \
  --character-set-server=utf8mb4 --collation-server=utf8mb4_0900_ai_ci --default-time-zone=+00:00 >/dev/null
for _ in $(seq 1 90); do
  if "$MYSQL" --defaults-extra-file="$CNF" -e 'SELECT 1' >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

"$MYSQL" --defaults-extra-file="$CNF" -e "CREATE DATABASE yeogidam CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE yeogidam_migration CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
"$MYSQL" --defaults-extra-file="$CNF" --default-character-set=utf8mb4 yeogidam < "$APP_DUMP"
"$MYSQL" --defaults-extra-file="$CNF" --default-character-set=utf8mb4 yeogidam_migration < "$STAGE_DUMP"

counts() {
  "$MYSQL" --defaults-extra-file="$CNF" --table -e "SELECT '$1' AS at,
    (SELECT COUNT(*) FROM yeogidam.members) AS members, (SELECT COUNT(*) FROM yeogidam.media) AS media,
    (SELECT COUNT(*) FROM yeogidam.media WHERE extraction_status = 'FAILED') AS failed_media,
    (SELECT COUNT(*) FROM yeogidam.places) AS places, (SELECT COUNT(*) FROM yeogidam.media_places) AS media_places,
    (SELECT COUNT(*) FROM yeogidam.shared_media) AS shares,
    (SELECT COUNT(*) FROM yeogidam.shared_media WHERE extraction_status = 'FAILED') AS failed_shares,
    (SELECT COUNT(*) FROM yeogidam.saved_places) AS saved, (SELECT COUNT(*) FROM yeogidam.shared_media_saved_places) AS links"
}
run() {
  python3 run_sql.py --env rehearsal "$@" 2>&1 | { grep -v -E "Code 105[01]" || true; }
}

counts before
run "$EXPORT/staging.sql"
run --set final=1 sql/10_build.sql
run sql/16_check_convert.sql
run sql/17_check_lone_failed.sql
run --set kind=delta --set final=1 --set note="$NOTE" sql/20_apply.sql
run sql/25_convert_failed.sql
run sql/30_verify.sql
counts after
# 같은 내보내기로 다시 돌리면 0행이어야 한다.
run --set kind=delta --set final=1 --set note="$NOTE-rerun" sql/20_apply.sql
run sql/25_convert_failed.sql
run sql/30_verify.sql
counts rerun
