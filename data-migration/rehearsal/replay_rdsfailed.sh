#!/bin/bash
# 2026-10-26 운영 실패 게시물 바꾸기(_rdsfailed)와 잘못 붙은 장소 빼기(_userpartial)를 로컬 리허설 DB에서 운영 순서대로 돈다.
# 리허설 DB는 운영 batch 8 직후와 같은 상태(로컬 batch 12)에서 시작하고, 출시 뒤 운영에만 생긴 Spring 행은
# rehearsal/simulate_rdsfailed.sql이 흉내 낸다. 내보내기는 운영과 같은 명령에 리허설용 S3 키 목록을 준 것이다.
#   python3 export_data.py --supabase-from work/export/20261019T070246Z --s3-keys <키 목록> --out work/rehearsal/export-1026
# 사용(data-migration/에서): ./rehearsal/replay_rdsfailed.sh work/rehearsal/export-1026
set -euo pipefail
cd "$(dirname "$0")/.."
EXPORT=${1:?내보내기 폴더를 주세요}

run() {
  python3 run_sql.py --env rehearsal "$@" 2>&1 | { grep -v -E "Code 105[01]" || true; }
}

run rehearsal/simulate_rdsfailed.sql
run sql/70_wrong_places_check.sql
run sql/71_wrong_places_fix.sql
run "$EXPORT/staging.sql"
run --set final=1 sql/10_build.sql
run sql/16_check_convert.sql
run --set kind=delta --set final=1 --set note=r-rdsfailed sql/20_apply.sql
run sql/25_convert_failed.sql
run sql/30_verify.sql
# 같은 내보내기로 다시 돌리면 0행이어야 한다.
run --set kind=delta --set final=1 --set note=r-rdsfailed-rerun sql/20_apply.sql
run sql/25_convert_failed.sql
run sql/30_verify.sql
