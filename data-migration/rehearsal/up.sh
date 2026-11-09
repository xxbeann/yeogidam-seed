#!/bin/bash
# 리허설용 MySQL 8.4 컨테이너를 새로 띄우고, 실행 날 운영 표를 비운 뒤와 같은 상태(be-dev의 테이블 구조와 data-onboarding.sql)를 만든다.
# 테이블 구조는 MIGRATION_REF(기본 origin/be-dev) 판의 db/migration V 파일을 버전 순서대로 넣고, V 파일이 없는 Backend PR #430(Flyway)
# 전 판은 schema.sql을 넣는다. 로컬 작업 트리가 어느 브랜치에 있든 운영에 들어간 V 파일을 쓰려는 것이라, 돌리기 전에
# `git -C ~/Desktop/Repository/2026-Yeogidam fetch origin be-dev`로 받아 둔다(2026-11-08 운영에 V5, V6이 들어감).
# 리허설 DB에는 Flyway 실행 기록(flyway_schema_history)을 만들지 않는다.
# 접속 정보는 work/rehearsal/client.cnf(권한 600)에만 두고 화면에 찍지 않는다. 비밀번호는 이 컨테이너에서만 쓰는 임시 값이다.
set -euo pipefail
cd "$(dirname "$0")/.."

BACKEND=${BACKEND:-$HOME/Desktop/Repository/2026-Yeogidam/Backend}
MYSQL=${MYSQL_CLIENT:-/opt/homebrew/opt/mysql@8.0/bin/mysql}
NAME=ydm-rehearsal
PORT=3317
DIR=work/rehearsal
CNF=$DIR/client.cnf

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
"$MYSQL" --defaults-extra-file="$CNF" -e 'SELECT VERSION() AS mysql_version, @@time_zone AS time_zone, @@character_set_server AS charset'

"$MYSQL" --defaults-extra-file="$CNF" -e "CREATE DATABASE yeogidam CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
MIGRATION_REF=${MIGRATION_REF:-origin/be-dev}
MIGRATION_PATH=Backend/src/main/resources/db/migration
MIGRATIONS=$(git -C "$BACKEND/.." ls-tree --name-only "$MIGRATION_REF" "$MIGRATION_PATH/" | sed -E 's#^.*/##' \
  | { grep -E '^V[0-9]+__.*\.sql$' || true; } | sed -E 's/^V([0-9]+)__.*$/\1 &/' | sort -n | cut -d' ' -f2)
if [ -n "$MIGRATIONS" ]; then
  for file in $MIGRATIONS; do
    git -C "$BACKEND/.." show "$MIGRATION_REF:$MIGRATION_PATH/$file" \
      | "$MYSQL" --defaults-extra-file="$CNF" --default-character-set=utf8mb4 yeogidam
  done
else
  git -C "$BACKEND/.." show "$MIGRATION_REF:Backend/src/main/resources/schema.sql" \
    | "$MYSQL" --defaults-extra-file="$CNF" --default-character-set=utf8mb4 yeogidam
fi
# 온보딩 시드는 ONBOARDING_REF(기본 origin/be-dev, #418부터 .webp 키) 판을 넣는다.
ONBOARDING_REF=${ONBOARDING_REF:-origin/be-dev}
onboarding_sql() {
  git -C "$BACKEND/.." show "$ONBOARDING_REF:Backend/src/main/resources/db/seed/data-onboarding.sql" 2>/dev/null \
    || git -C "$BACKEND/.." show "$ONBOARDING_REF:Backend/src/main/resources/data-onboarding.sql"
}
{ echo "SET time_zone = '+00:00';"; onboarding_sql; } \
  | "$MYSQL" --defaults-extra-file="$CNF" --default-character-set=utf8mb4 yeogidam
"$MYSQL" --defaults-extra-file="$CNF" --table yeogidam -e "
  SELECT 'members' AS t, COUNT(*) AS n FROM members UNION ALL SELECT 'media', COUNT(*) FROM media
  UNION ALL SELECT 'places', COUNT(*) FROM places UNION ALL SELECT 'media_places', COUNT(*) FROM media_places"
echo "넣은 테이블 구조: $MIGRATION_REF $(echo $MIGRATIONS | tr ' ' ',')"
echo "리허설 DB 준비 끝: $(git -C "$BACKEND/.." log -1 --format='%h %s' "$MIGRATION_REF" -- "$MIGRATION_PATH" Backend/src/main/resources/db/seed/data-onboarding.sql Backend/src/main/resources/schema.sql Backend/src/main/resources/data-onboarding.sql)"
