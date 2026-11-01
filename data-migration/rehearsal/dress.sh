#!/bin/bash
# 실행 날 순서를 리허설 DB에서 처음부터 끝까지 돌린다. 운영과 Supabase에는 쓰지 않는다(Supabase는 export_data.py가 읽기만 한다).
# 사용: ./rehearsal/dress.sh [work/prewipe/before-wipe-<시각>.sql]
# 사본 덤프를 주면 비우기 전 사본(yeogidam_prewipe)을 되살려 결정 3 보완과 팀원 기록 다시 넣기까지 시험한다.
set -euo pipefail
cd "$(dirname "$0")/.."
MYSQL=${MYSQL_CLIENT:-/opt/homebrew/opt/mysql@8.0/bin/mysql}
CNF=work/rehearsal/client.cnf
DUMP=${1:-}
run() { python3 run_sql.py --env rehearsal "$@" 2>&1 | grep -v "Using a password\|Code 1051\|Code 1007\|Code 1265"; }

./rehearsal/up.sh 2>&1 | grep -v "Using a password" | tail -1
if [ -n "$DUMP" ]; then
  "$MYSQL" --defaults-extra-file="$CNF" -e "CREATE DATABASE yeogidam_prewipe CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci" 2>/dev/null
  # MariaDB mysqldump의 첫 줄(샌드박스 모드)은 MySQL 클라이언트가 읽지 못해 뺀다. 운영 서버의 MariaDB 클라이언트는 그대로 읽는다.
  grep -v '^/\*M!999999\\- enable the sandbox mode \*/' "$DUMP" | "$MYSQL" --defaults-extra-file="$CNF" --default-character-set=utf8mb4 yeogidam_prewipe 2>&1 | grep -v "Using a password" || true
fi
python3 export_data.py | head -1
EXP=$(ls -d work/export/*/ | sort | tail -1)
run "$EXP/staging.sql" sql/00_init.sql | grep -E "ERROR|멈췄" || true
if [ -n "$DUMP" ]; then run sql/07_snapshot_prewipe.sql | grep -E "ERROR|멈췄|^\| +[0-9]+ \|" || true; fi
run --set final=0 sql/10_build.sql | grep -E "ERROR|멈췄|^\| t_" || true
run --set kind=main --set final=0 --set note=dress sql/20_apply.sql | grep -E "ERROR|멈췄|^\| +1 \|" || true
run sql/30_verify.sql | grep -E "ERROR|FAIL|^\| +[0-9]+ \| +[0-9]+ \|$" || true
if [ -n "$DUMP" ]; then
  run sql/50_restore_prewipe.sql | grep -E "ERROR|멈췄|^\| +[0-9]+ \| +[0-9]+ \| +[0-9]+ \|" || true
  python3 convert_restored_thumbnails.py --env rehearsal --apply 2>&1 | grep -E "WebP로 바꾼|아직 JPEG|실패" || true
  run sql/30_verify.sql | grep -E "ERROR|FAIL|^\| +[0-9]+ \| +[0-9]+ \|$" || true
fi
run --set kind=delta --set final=0 --set note=dress-rerun sql/20_apply.sql | grep -E "ERROR|멈췄|^\| +2 \|" || true
python3 cleanup_s3.py --rehearsal-refs 2>&1 | head -12
