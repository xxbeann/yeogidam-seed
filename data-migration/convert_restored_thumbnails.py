"""50_restore_prewipe.sql로 다시 넣은 팀원 기록 가운데 Spring이 만든 JPEG 키를 가리키는 게시물과 장소를 WebP로 바꾼다.

사용(data-migration/에서):
  python3 convert_restored_thumbnails.py --env rehearsal          # 세기만 한다
  python3 convert_restored_thumbnails.py --env prod --cnf /home/ec2-user/yeogidam-migration/my.cnf --apply

S3의 JPEG를 공개 주소로 받아 cwebp 품질 75로 바꾼다(Spring이 이미 긴 변 640px로 줄여서 크기는 바꾸지 않는다). 결과는 같은 경로의
.webp 키로 work/thumbs에 두고 upload_thumbnails.py로 올린 뒤, 행의 thumbnail_key를 .webp로 고친다. 고친 행과 옛 키는
작업용 DB의 mg_restored_thumb에 남긴다. 이미 같은 이름의 WebP가 있으면 받지 않고 그 키만 쓴다.
--env rehearsal은 리허설 DB의 행을 고치지만, S3에 올리는 것은 실제 버킷이라 --apply를 붙일 때만 올린다.
"""
import argparse
import os
import shlex
import subprocess
import urllib.request

import upload_thumbnails as u

ROOT = os.path.dirname(os.path.abspath(__file__))
LOCAL_MYSQL = os.environ.get("MYSQL_CLIENT", "/opt/homebrew/opt/mysql@8.0/bin/mysql")
TARGET, STAGE = "yeogidam", "yeogidam_migration"


def mysql(env, cnf, sql):
    if env == "rehearsal":
        cmd = [LOCAL_MYSQL, f"--defaults-extra-file={os.path.join(ROOT, 'work', 'rehearsal', 'client.cnf')}",
               "--default-character-set=utf8mb4", "-N", "--batch"]
    else:
        cmd = u.SSH + [f"mysql --defaults-extra-file={shlex.quote(cnf)} --ssl --default-character-set=utf8mb4 -N --batch"]
    result = subprocess.run(cmd, input=sql, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"mysql 실패: {result.stderr.strip()[:300]}")
    return [line.split("\t") for line in result.stdout.splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", choices=("rehearsal", "prod"), required=True)
    parser.add_argument("--cnf")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    rows = mysql(args.env, args.cnf, f"""
        SELECT 'media', x.id, x.thumbnail_key FROM {STAGE}.mg_restored rr
        JOIN {STAGE}.mg_restored_run run ON run.id = rr.run_id AND run.undone_at IS NULL
        JOIN {TARGET}.media x ON x.id = rr.row_id
        WHERE rr.table_name = 'media' AND x.thumbnail_key LIKE 'yeogidam/prod/%.jpg'
        UNION ALL
        SELECT 'places', x.id, x.thumbnail_key FROM {STAGE}.mg_restored rr
        JOIN {STAGE}.mg_restored_run run ON run.id = rr.run_id AND run.undone_at IS NULL
        JOIN {TARGET}.places x ON x.id = rr.row_id
        WHERE rr.table_name = 'places' AND x.thumbnail_key LIKE 'yeogidam/prod/%.jpg';""")
    keys = sorted({key for _, _, key in rows})
    uploaded = u.read_uploaded()
    print(f"JPEG 키를 가리키는 다시 넣은 행 {len(rows)}개(게시물 {sum(1 for r in rows if r[0] == 'media')}, "
          f"장소 {sum(1 for r in rows if r[0] == 'places')}), 서로 다른 키 {len(keys)}개, "
          f"이미 같은 이름의 WebP가 있는 키 {sum(1 for k in keys if k[:-4] + '.webp' in uploaded)}개")
    if not args.apply:
        print("세기만 했습니다. 바꾸려면 --apply를 붙입니다.")
        return

    jpg_dir = os.path.join(ROOT, "work", "restored_jpg")
    converted, failed = [], []
    for key in keys:
        webp_key = key[:-4] + ".webp"
        if webp_key in uploaded:
            converted.append(key)
            continue
        source = os.path.join(jpg_dir, key)
        target = os.path.join(u.THUMBS, webp_key)
        os.makedirs(os.path.dirname(source), exist_ok=True)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        try:
            with urllib.request.urlopen(f"{u.PUBLIC_BASE_URL}/{key}", timeout=30) as response:
                open(source, "wb").write(response.read())
            subprocess.run(["cwebp", "-quiet", "-q", "75", "-metadata", "none", source, "-o", target],
                           check=True, capture_output=True)
            converted.append(key)
        except Exception as error:   # 받지 못하거나 바꾸지 못한 키는 JPEG로 둔다
            failed.append((key, str(error)[:80]))
    print(f"WebP로 바꾼 키 {len(converted)}개, 실패 {len(failed)}개")
    for key, error in failed[:5]:
        print(f"  실패 {key.split('/')[2]}: {error}")
    for only in ("instagram", "place"):
        subprocess.run(["python3", os.path.join(ROOT, "upload_thumbnails.py"), "--only", only, "--apply"], check=True)
    uploaded = u.read_uploaded()
    done = [key for key in converted if key[:-4] + ".webp" in uploaded]
    if not done:
        return
    values = ",".join("('" + key.replace("'", "''") + "')" for key in done)
    mysql(args.env, args.cnf, f"""
        SET NAMES utf8mb4;
        CREATE TABLE IF NOT EXISTS {STAGE}.mg_restored_thumb
        (table_name VARCHAR(40) NOT NULL, row_id BIGINT NOT NULL, old_key VARCHAR(255) NOT NULL, PRIMARY KEY (table_name, row_id));
        CREATE TEMPORARY TABLE {STAGE}.conv_keys (k VARCHAR(255) NOT NULL PRIMARY KEY);
        INSERT INTO {STAGE}.conv_keys (k) VALUES {values};
        INSERT IGNORE INTO {STAGE}.mg_restored_thumb (table_name, row_id, old_key)
        SELECT 'media', x.id, x.thumbnail_key FROM {TARGET}.media x JOIN {STAGE}.conv_keys c ON c.k = x.thumbnail_key
        JOIN {STAGE}.mg_restored rr ON rr.table_name = 'media' AND rr.row_id = x.id;
        INSERT IGNORE INTO {STAGE}.mg_restored_thumb (table_name, row_id, old_key)
        SELECT 'places', x.id, x.thumbnail_key FROM {TARGET}.places x JOIN {STAGE}.conv_keys c ON c.k = x.thumbnail_key
        JOIN {STAGE}.mg_restored rr ON rr.table_name = 'places' AND rr.row_id = x.id;
        UPDATE {TARGET}.media x JOIN {STAGE}.mg_restored_thumb t ON t.table_name = 'media' AND t.row_id = x.id AND t.old_key = x.thumbnail_key
        SET x.thumbnail_key = CONCAT(LEFT(x.thumbnail_key, CHAR_LENGTH(x.thumbnail_key) - 4), '.webp');
        UPDATE {TARGET}.places x JOIN {STAGE}.mg_restored_thumb t ON t.table_name = 'places' AND t.row_id = x.id AND t.old_key = x.thumbnail_key
        SET x.thumbnail_key = CONCAT(LEFT(x.thumbnail_key, CHAR_LENGTH(x.thumbnail_key) - 4), '.webp');""")
    left = mysql(args.env, args.cnf, f"""
        SELECT COUNT(*) FROM {STAGE}.mg_restored rr JOIN {TARGET}.media x ON x.id = rr.row_id
        WHERE rr.table_name = 'media' AND x.thumbnail_key LIKE '%.jpg';""")
    print(f"행의 키를 .webp로 고쳤습니다. 아직 JPEG 키인 다시 넣은 게시물 {left[0][0]}개")


if __name__ == "__main__":
    main()
