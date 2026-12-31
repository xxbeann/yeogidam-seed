#!/bin/bash
# 실패 게시물(_rdsfailed)과 성공 게시물 검사(_linkaudit) 게시물을 공개 페이지에서 받고 영상 프레임을 뽑는다(seed-data fetch_1122.sh 본보기).
# 받기 전에 두 zone 의 targets.tsv 에 이번 회차 줄이 있어야 한다(new_round.py 가 적는다). shortcode 는 쉼표 없이 띄어 쓴 codes.txt 에서 읽는다.
# 공개 페이지에서 열리지 않는 게시물(대개 CONTENT_UNAVAILABLE)은 로그인한 크롬에서 따로 읽는다(references/phase2a-failed-posts.md).
# 인스타가 막으면(403, 429 가 이어짐, 종료 코드 2) 뒤의 받기도 하지 않고 멈춘다. 시간을 두고 fetch.log 에 찍힌 --only 줄로 이어 받은 뒤 프레임을 뽑는다.
# USERSHARE_RETRY_WAIT 를 준 클라우드 회차는 쉬었다 다시 받아도 막힌 것만 남기고, 받은 게시물의 프레임까지 뽑은 뒤 멈춘다.
set -uo pipefail
# 영상을 끝까지 뽑지 못한 글은 뒤 단계가 표지만 보고 정하지 않게 화면에도 찍는다(phase2a-failed-posts.md 2번). 막혀서 멈출 때도 찍는다
frames_failed() { grep -hE "^FAIL " "$WORK"/rdsfailed/fetch.log "$WORK"/linkaudit/fetch.log 2>/dev/null; }
blocked() { frames_failed; echo "인스타가 막아 멈춤: $1 의 --only 줄로 시간을 두고 이어 받는다"; exit 2; }
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(dirname "$HERE")"
ROOT="$WORK"; while [ "$ROOT" != / ] && { [ ! -d "$ROOT/seed" ] || [ ! -d "$ROOT/data-migration" ]; }; do ROOT="$(dirname "$ROOT")"; done
cd "$ROOT/seed" || exit 1
RC=$(cat "$WORK/rdsfailed/codes.txt" 2>/dev/null)
LC=$(cat "$WORK/linkaudit/codes.txt" 2>/dev/null)
if [ -n "$RC" ]; then
  USERSHARE_ZONE=_rdsfailed USERSHARE_ALL_TYPES=1 python3 scripts/usershare_fetch.py --only $RC > "$WORK/rdsfailed/fetch.log" 2>&1; E=$?; echo "fetch exit $E" >> "$WORK/rdsfailed/fetch.log"
  [ "$E" -ne 2 ] || [ -n "${USERSHARE_RETRY_WAIT:-}" ] || blocked "$WORK/rdsfailed/fetch.log"
  USERSHARE_ZONE=_rdsfailed USERSHARE_ALL_TYPES=1 python3 scripts/usershare_frames.py --only $RC >> "$WORK/rdsfailed/fetch.log" 2>&1; echo "frames exit $?" >> "$WORK/rdsfailed/fetch.log"
  [ "$E" -ne 2 ] || blocked "$WORK/rdsfailed/fetch.log"
fi
if [ -n "$LC" ]; then
  USERSHARE_ZONE=_linkaudit python3 scripts/usershare_fetch.py --only $LC > "$WORK/linkaudit/fetch.log" 2>&1; E=$?; echo "fetch exit $E" >> "$WORK/linkaudit/fetch.log"
  [ "$E" -ne 2 ] || [ -n "${USERSHARE_RETRY_WAIT:-}" ] || blocked "$WORK/linkaudit/fetch.log"
  USERSHARE_ZONE=_linkaudit python3 scripts/usershare_frames.py --only $LC >> "$WORK/linkaudit/fetch.log" 2>&1; echo "frames exit $?" >> "$WORK/linkaudit/fetch.log"
  [ "$E" -ne 2 ] || blocked "$WORK/linkaudit/fetch.log"
fi
frames_failed
tail -2 "$WORK"/rdsfailed/fetch.log "$WORK"/linkaudit/fetch.log 2>/dev/null
