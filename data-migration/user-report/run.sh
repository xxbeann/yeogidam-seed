#!/bin/bash
# 유저 데이터 리포트용 운영 조회. 읽기 전용 SQL만 보낸다(README 「실행」).
#   user-report/run.sh pull              01~05를 돌려 work/user-report/<시각>/raw/에 TSV로 받는다
#   user-report/run.sh nick 1154,1155    닉네임을 화면에 찍는다(정콩이 그 세션에서 직접 승인했을 때만, 파일로 남기지 않는다)
#   user-report/run.sh shares [날 수]     최근 날짜별 공유 수와 최근 7일, 직전 7일을 화면에 찍는다(기본 14일, 팀과 내부 계정은 따로 셈)
# 운영 앱 서버에 ssh로 들어가 그곳의 mysql 클라이언트로 보낸다(2026-12-19 서버 이전 뒤에는 어디서나 된다).
# 접속 정보는 정콩이 서버에 만든 ~/yeogidam-migration/my.cnf만 쓰고, 그 내용은 읽거나 찍지 않는다.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
# ssh 명령은 run_sql.py의 SSH 값을 그대로 쓴다(운영 서버 주소를 여기 따로 적지 않는다).
SSH=()
while IFS= read -r part; do SSH+=("$part"); done < <(cd "$ROOT" && python3 -c 'import run_sql; print("\n".join(run_sql.SSH))')
MYSQL='mysql --defaults-extra-file=$HOME/yeogidam-migration/my.cnf --ssl --default-character-set=utf8mb4 --batch'

case "${1:-}" in
  pull)
    "${SSH[@]}" 'test -f "$HOME/yeogidam-migration/my.cnf"' || { echo "서버에 ~/yeogidam-migration/my.cnf가 없습니다. 정콩에게 만들어 달라고 합니다." >&2; exit 1; }
    STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
    OUT="$ROOT/work/user-report/$STAMP/raw"
    mkdir -p "$OUT"; chmod 700 "$ROOT/work/user-report/$STAMP"
    for f in "$HERE"/sql/0*.sql; do
      name="$(basename "$f" .sql)"
      "${SSH[@]}" "$MYSQL" < "$f" > "$OUT/$name.tsv"
      chmod 600 "$OUT/$name.tsv"
      echo "$name $(($(wc -l < "$OUT/$name.tsv") - 1))행"
    done
    echo "받은 폴더: $ROOT/work/user-report/$STAMP"
    ;;
  nick)
    ids="${2:?run.sh nick 1154,1155처럼 member id를 쉼표로 넘깁니다}"
    [[ "$ids" =~ ^[0-9]+(,[0-9]+)*$ ]] || { echo "member id는 숫자와 쉼표만 씁니다." >&2; exit 1; }
    { echo "SET @ids = '$ids';"; cat "$HERE/sql/90_nicknames.sql"; } | "${SSH[@]}" "$MYSQL --table"
    ;;
  shares)
    days="${2:-14}"
    [[ "$days" =~ ^[0-9]+$ ]] && (( days >= 1 )) || { echo "날 수는 1 이상의 숫자로 씁니다." >&2; exit 1; }
    team="$(awk -F'\t' 'NR==1{for(i=1;i<=NF;i++) if($i=="kind") k=i; next} $k=="internal"{printf "%s%s", sep, $1; sep=","}' "$HERE/accounts.tsv")"
    { echo "SET @team = '$team'; SET @days = $days;"; cat "$HERE/sql/91_daily_shares.sql"; } | "${SSH[@]}" "$MYSQL --table"
    ;;
  *)
    sed -n '2,7p' "$0"; exit 1 ;;
esac
