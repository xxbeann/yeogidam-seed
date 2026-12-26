#!/bin/bash
# AWS 콘솔 Session Manager에서 data migration 고치기 묶음을 돌린다(batch/make_ssm_bundle.py가 묶음에 run.sh로 넣는다).
#   bash run.sh unpack  batch-*.sql 앞부분을 잘라 확인 부분(preflight-*.sql)을 만들고 묶음 파일의 sha256을 맞춘다
#   bash run.sh check   확인 부분만 돌린다(운영은 읽기만 하고, 작업용 DB에는 작업 표만 쓴다)
#   bash run.sh dump    운영 DB와 작업용 DB 덤프를 ~/yeogidam-migration에 남긴다
#   bash run.sh photos  고치기 SQL에 적힌 사진 키가 S3에 모두 있는지 본다(apply가 넣기 전에 스스로 부른다)
#   bash run.sh apply   덤프가 끝났고 사진이 S3에 모두 있을 때만 고치기를 차례로 넣는다(하나가 멈추면 뒤의 고치기는 돌리지 않는다)
# 출력 전체는 이 폴더의 check-*.txt와 apply-*.txt에 남고, 화면에는 행이 많은 표를 앞 3행만 보여 준다.
set -euo pipefail
cd "$(dirname "$0")"
FIXES=(__FIXES__)
TARGET=__TARGET__
STAGE=__STAGE__
BUCKET=__BUCKET__
REGION=__REGION__
CNF=${CNF:-$HOME/yeogidam-migration/my.cnf}
SSL=${SSL-"--ssl"}
DUMP_DIR=${DUMP_DIR:-$HOME/yeogidam-migration}
umask 077

die() { echo "멈춤: $*" >&2; exit 1; }

mysql_run() { mysql --defaults-extra-file="$CNF" $SSL --default-character-set=utf8mb4 --table --show-warnings; }

dump_db() { mysqldump --defaults-extra-file="$CNF" $SSL --single-transaction --no-tablespaces --hex-blob --default-character-set=utf8mb4 "$1"; }

# mysql --table 출력을 줄여 찍는다. 칸과 행이 하나인 표(assert)는 「이름: 값」 한 줄로, 행이 12개를 넘는 표는 머리와 앞 3행만
# 찍고, 표가 있다거나 없다는 알림(Code 1050, 1051)은 뺀다.
show() {
    awk -v file="$1" -v max=12 '
        function trim(s) { gsub(/^\| *| *\|$/, "", s); return s }
        function flush(i, rows, h) {
            rows = n - 4
            h = buf[2]
            if (rows == 1 && gsub(/\|/, "", h) == 2) {
                print trim(buf[2]) ": " trim(buf[4])
            } else if (rows <= max) {
                for (i = 1; i <= n; i++) print buf[i]
            } else {
                for (i = 1; i <= 6; i++) print buf[i]
                printf "  ... %d행 가운데 3행만 보입니다(전체는 %s)\n", rows, file
                print buf[n]
            }
            n = 0
            borders = 0
        }
        /^\+[-+]+\+$/ { buf[++n] = $0; if (++borders == 3) flush(); next }
        /^Note \(Code 105[01]\)/ && borders == 0 { next }
        { if (borders > 0) buf[++n] = $0; else print }
        END { for (i = 1; i <= n; i++) print buf[i] }
    ' "$1"
}

run_each() {
    local kind=$1 prefix=$2 fix out
    for fix in "${FIXES[@]}"; do
        out="$prefix-$fix.txt"
        echo "== $fix $kind =="
        [ ! -e "$out" ] || mv "$out" "$prefix-$fix.$(date -u +%H%M%S).txt"
        if mysql_run < "$3-$fix.sql" > "$out" 2>&1; then
            show "$out"
        else
            show "$out"
            die "${fix} ${kind}에서 멈췄습니다. 화면 출력을 그대로 보내 주세요."
        fi
    done
}

unpack() {
    local fix bytes
    while read -r fix bytes; do
        head -c "$bytes" "batch-$fix.sql" > "preflight-$fix.sql"
    done < PREFLIGHT
    sha256sum -c SHA256SUMS
}

check() {
    sha256sum -c SHA256SUMS
    run_each 확인 check preflight
    echo "== 확인 끝: 위 assert가 모두 ok인지 보고 화면 출력을 보내 주세요 =="
}

dump() {
    local ts app stage
    ts=$(date -u +%Y%m%dT%H%M%SZ)
    app="$DUMP_DIR/before-fix-$ts.sql"
    stage="$DUMP_DIR/stage-before-fix-$ts.sql"
    dump_db "$TARGET" > "$app"
    dump_db "$STAGE" > "$stage"
    chmod 600 "$app" "$stage"
    ls -la "$app" "$stage"
    tail -1 "$app"
    tail -1 "$stage"
    df -h / | tail -1
    echo "$ts" > dump.txt
    echo "== 덤프 끝: 두 줄 모두 Dump completed면 bash run.sh apply =="
}

# 올리지 않은 사진 키를 넣으면 앱에서 사진이 깨지므로, SQL에 적힌 키를 S3 목록과 맞춘다.
photos() {
    local prefix missing
    [ -s THUMB_KEYS ] || { echo "SQL에 적힌 사진 키가 없습니다."; return 0; }
    : > s3-keys.txt
    while read -r prefix; do
        aws s3api list-objects-v2 --bucket "$BUCKET" --region "$REGION" --prefix "$prefix" --query 'Contents[].Key' --output text \
            < /dev/null > s3-list.txt || die "S3 목록을 읽지 못했습니다: $prefix"
        tr -s '[:space:]' '\n' < s3-list.txt >> s3-keys.txt
    done < <(sed 's#[^/]*$##' THUMB_KEYS | sort -u)
    LC_ALL=C sort -u s3-keys.txt -o s3-keys.txt
    missing=$(LC_ALL=C sort -u THUMB_KEYS | LC_ALL=C comm -23 - s3-keys.txt)
    rm -f s3-list.txt s3-keys.txt
    if [ -n "$missing" ]; then
        printf '%s\n' "$missing" | head -10
        die "S3에 없는 사진이 $(printf '%s\n' "$missing" | wc -l | tr -d ' ')장 있습니다. 사진을 올린 뒤 다시 돌립니다."
    fi
    echo "S3 확인: SQL에 적힌 사진 $(wc -l < THUMB_KEYS | tr -d ' ')장이 모두 있습니다."
}

apply() {
    local ts f
    [ -s dump.txt ] || die "덤프가 없습니다. 먼저 bash run.sh dump를 돌립니다."
    ts=$(cat dump.txt)
    for f in "$DUMP_DIR/before-fix-$ts.sql" "$DUMP_DIR/stage-before-fix-$ts.sql"; do
        tail -1 "$f" | grep -q '^-- Dump completed' || die "덤프가 끝나지 않았습니다: $f"
    done
    sha256sum -c SHA256SUMS
    photos
    run_each 넣기 apply batch
    echo "== 넣기 끝: 화면 출력을 보내 주세요 =="
}

case "${1:-}" in
    unpack) unpack ;;
    check) check ;;
    dump) dump ;;
    photos) photos ;;
    apply) apply ;;
    *) echo "사용: bash run.sh unpack | check | dump | photos | apply" >&2; exit 2 ;;
esac
