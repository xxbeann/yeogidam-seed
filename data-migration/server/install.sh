#!/bin/bash
# 운영 앱 서버에 문지기를 깐다. 관리 권한이 있는 사람이 저장소를 받은 폴더에서 돌린다: sudo bash data-migration/server/install.sh
# 다시 돌리면 코드만 새로 바꾸고, /etc/yeogidam-batch 의 설정(한도, 접속 파일)과 /var/lib/yeogidam-batch 의 기록은 그대로 둔다.
# DB 접속 파일(read.cnf, write.cnf)은 이 스크립트가 만들지 않는다. setup_accounts.sh 가 만든다.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "sudo 로 돌려 주세요." >&2; exit 1; }
SRC=$(cd "$(dirname "$0")/.." && pwd)
CODE=/opt/yeogidam-batch CONF=/etc/yeogidam-batch STATE=/var/lib/yeogidam-batch WHO=yeogidam-batch
command -v mysql > /dev/null && command -v mysqldump > /dev/null && command -v aws > /dev/null || { echo "mysql, mysqldump, aws 가 필요합니다." >&2; exit 1; }
/usr/bin/python3 -c 'import sys, lzma; sys.exit(sys.version_info < (3, 9))' || { echo "python3 3.9 이상이 필요합니다." >&2; exit 1; }
id "$WHO" > /dev/null 2>&1 || useradd --system --no-create-home --home-dir "$STATE" --shell /sbin/nologin "$WHO"

NEW=$(mktemp -d /opt/.yeogidam-batch.XXXXXX)
mkdir -p "$NEW/server" "$NEW/batch/read" "$NEW/sql"
cp "$SRC"/server/{gate,content}.py "$NEW/server/"
cp "$SRC"/batch/{make_batch,make_relink,make_place_info,make_place_photos,make_round_bundle,make_ssm_bundle,decode_read,roundlib}.py "$NEW/batch/"
cp "$SRC"/batch/read/{counts,export}.sql.tmpl "$NEW/batch/read/"
cp "$SRC"/sql/{26_fill_batch,27_fill_place_info,72_relink_places}.sql "$NEW/sql/"
cp "$SRC"/{run_sql,upload_thumbnails}.py "$NEW/"
/usr/bin/python3 -m compileall -q "$NEW"
chown -R root:root "$NEW"
chmod -R u=rwX,go=rX "$NEW"
rm -rf "$CODE.old"
[ ! -e "$CODE" ] || mv "$CODE" "$CODE.old"
mv "$NEW" "$CODE"
rm -rf "$CODE.old"

install -d -o root -g "$WHO" -m 750 "$CONF"
[ -e "$CONF/limits.json" ] || install -o root -g "$WHO" -m 640 "$SRC/server/limits.json" "$CONF/limits.json"
for f in read.cnf write.cnf; do
    if [ -e "$CONF/$f" ]; then chown root:"$WHO" "$CONF/$f"; chmod 640 "$CONF/$f"; else echo "아직 없음: $CONF/$f (다음에 setup_accounts.sh 를 돌려 주세요)"; fi
done
install -d -o "$WHO" -g "$WHO" -m 700 "$STATE"
echo "깔았습니다. 넣기는 $CONF/limits.json 의 applyEnabled 를 true 로 바꾸기 전까지 꺼져 있습니다."
