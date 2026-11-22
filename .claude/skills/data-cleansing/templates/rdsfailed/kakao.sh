#!/bin/bash
# 장소의 카카오맵 상세를 2초 간격으로 읽는다(seed scripts/kakaomap_place_info.py, 막히면 종료 코드 2 로 멈춤).
# kakao_ids.txt(같은 폴더, 띄어 쓴 카카오 ID)를 읽는다. placeinfo 는 new_round.py 가, rdsfailed 는 확정 뒤 본 세션이 적는다.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HERE"; while [ "$ROOT" != / ] && { [ ! -d "$ROOT/seed" ] || [ ! -d "$ROOT/data-migration" ]; }; do ROOT="$(dirname "$ROOT")"; done
cd "$ROOT/seed" || exit 1
python3 scripts/kakaomap_place_info.py $(cat "$HERE/kakao_ids.txt") --raw "$HERE/kakao_raw" > "$HERE/kakao.jsonl" 2> "$HERE/kakao.err"
echo "kakao exit $?" >> "$HERE/kakao.err"
tail -1 "$HERE/kakao.err"
