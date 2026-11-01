#!/bin/bash
# 2026-10-17 보정 보충 실행(결정 11~14)을 운영과 같은 순서로 로컬에서 다시 돈다. 운영과 Supabase에는 쓰지 않는다.
# 옛 규칙(커밋 c0ad0f4)으로 본 실행과 팀원 기록 다시 넣기를 하고, simulate_review.sql로 심사 기간을 흉내 낸 뒤,
# 지금 규칙으로 보충 실행과 온보딩 시드 다시 넣기를 하고 검증한다. 같은 내보내기로 한 번 더 돌려 새로 넣는 행이 0인지도 본다.
# 사용: ./rehearsal/replay_fix.sh <새 내보내기 폴더> [본 실행 내보내기 폴더] [온보딩 시드 판]
set -uo pipefail
cd "$(dirname "$0")/.."
NEW=${1:?새 내보내기 폴더(work/export/<시각>)가 필요합니다}
MAIN=${2:-work/export/20261017T111124Z}
ONBOARDING_REF=${3:-origin/chore/#419}
OLD_COMMIT=c0ad0f4
MYSQL=${MYSQL_CLIENT:-/opt/homebrew/opt/mysql@8.0/bin/mysql}
CNF=work/rehearsal/client.cnf
DUMP=$(ls work/prewipe/before-wipe-*.sql | tail -1)
TMP=$(mktemp -d work/rehearsal/replay.XXXXXX)
trap 'rm -rf "$TMP"' EXIT
for f in 00_init 07_snapshot_prewipe 10_build 20_apply 30_verify 50_restore_prewipe; do
  git show "$OLD_COMMIT:sql/$f.sql" > "$TMP/$f.sql"
done
# Backend PR #430(Flyway)부터 온보딩 시드는 db/seed/에 있다. 그 전 판은 옛 경로에서 읽는다.
git -C ../../2026-Yeogidam show "$ONBOARDING_REF:Backend/src/main/resources/db/seed/data-onboarding.sql" > "$TMP/data-onboarding.sql" 2>/dev/null \
  || git -C ../../2026-Yeogidam show "$ONBOARDING_REF:Backend/src/main/resources/data-onboarding.sql" > "$TMP/data-onboarding.sql"
run() { python3 run_sql.py --env rehearsal "$@" 2>&1 | grep -v "Using a password\|Code 1051\|Code 1007\|Code 1265"; }

echo "== 1. 비운 운영 상태"
./rehearsal/up.sh 2>&1 | grep -v "Using a password" | tail -1
"$MYSQL" --defaults-extra-file="$CNF" -e "CREATE DATABASE yeogidam_prewipe CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci" 2>/dev/null
grep -v '^/\*M!999999\\- enable the sandbox mode \*/' "$DUMP" \
  | "$MYSQL" --defaults-extra-file="$CNF" --default-character-set=utf8mb4 yeogidam_prewipe 2>&1 | grep -v "Using a password"
echo "== 2. 옛 규칙($OLD_COMMIT)으로 본 실행($MAIN)과 팀원 기록"
run "$MAIN/staging.sql" "$TMP/00_init.sql" | grep -E "ERROR|멈췄"
run "$TMP/07_snapshot_prewipe.sql" | grep -E "ERROR|멈췄"
run --set final=0 "$TMP/10_build.sql" | grep -E "ERROR|멈췄"
run --set kind=main --set final=0 --set note=replay-main "$TMP/20_apply.sql" | grep -E "ERROR|멈췄|^\| +1 \|"
run "$TMP/30_verify.sql" | grep -E "ERROR|^\| +[0-9]+ \| +[0-9]+ \|$"
run "$TMP/50_restore_prewipe.sql" | grep -E "ERROR|멈췄"
python3 convert_restored_thumbnails.py --env rehearsal --apply 2>&1 | grep -E "WebP로 바꾼|실패" | head -2
echo "== 3. 심사 기간 흉내"
run rehearsal/simulate_review.sql | grep -E "ERROR"
echo "== 4. 지금 규칙으로 보충 실행($NEW)과 온보딩 시드($ONBOARDING_REF)"
run "$NEW/staging.sql" | grep -E "ERROR"
run --set final=0 sql/10_build.sql | grep -E "ERROR|멈췄"
run --set kind=delta --set final=0 --set note=replay-fix sql/20_apply.sql | grep -E "ERROR|멈췄|^\| batch_id|^\| +[0-9]+ \|"
run --use-target "$TMP/data-onboarding.sql" | grep -E "ERROR"
run sql/60_after_onboarding_seed.sql | grep -E "ERROR|stop|^\| +[0-9]+ \|"
run sql/30_verify.sql | grep -E "ERROR|FAIL|^\| +[0-9]+ \| +[0-9]+ \|$"
echo "== 5. 같은 내보내기로 한 번 더(새로 넣는 행이 0이어야 한다)"
run --set kind=delta --set final=0 --set note=replay-rerun sql/20_apply.sql | grep -E "ERROR|멈췄|^\| batch_id|^\| +[0-9]+ \|"
run sql/30_verify.sql | grep -E "ERROR|FAIL|^\| +[0-9]+ \| +[0-9]+ \|$"
