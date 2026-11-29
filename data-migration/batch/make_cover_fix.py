"""배치 작업 3단계: 운영에 표지가 없는 실패 게시물(주로 CONTENT_UNAVAILABLE)을 회차 batch 로 성공시킬 때 표지 고치기를 만든다.

사용(data-migration/에서, make_batch.py --round 뒤에):
  python3 batch/make_cover_fix.py --round 2026-11-23              # 회차 게시물 가운데 운영 표지가 없던 게시물을 고른다
  python3 batch/make_cover_fix.py --round 2026-11-23 --media 17706 17718

하는 일
  1. seed 가 받은 첫 화면(seed zones/_rdsfailed/<reel.thumbnail_file>)을 work/images/instagram/<shortcode>.jpg 로 옮기고
     work/images/instagram.jsonl 에 적은 뒤 prepare_thumbnails.py --only instagram 으로 WebP(긴 변 640px)를 만든다.
  2. work/batch/<cover 고치기>/ 에 batch.sql(회차 batch 뒤 게시물과 새 장소에 키를 넣음), preflight.sql(넣기 전 확인),
     upload.sh(서버에서 aws s3 cp 로 올림, 이미 있는 키면 하나도 올리지 않음), files.json(묶음에 넣을 WebP 목록)을 쓴다.
표지는 게시물 thumbnail_key 에 넣고, 같은 게시물에 붙은 장소 가운데 이번 회차 batch 가 새로 넣었고 사진이 없는 장소에도
batch 와 같은 규칙으로 그 게시물 표지(thumbnail_source INSTAGRAM)를 쓴다. 운영에 있던 장소의 사진은 그대로 둔다.
원래 값(NULL)은 작업용 DB 의 mg_fix_backup 에 남기고, 회차 batch 를 되돌릴 때는 이 표지부터 비운다.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess

import roundlib as rl

ZONE = os.path.join(rl.SEED, "zones", "_rdsfailed")
PREFIX = "yeogidam/prod/instagram-thumbnails"


def bucket_and_region():
    text = open(os.path.join(rl.DM, "upload_thumbnails.py"), encoding="utf-8").read()
    return re.search(r'^BUCKET = "(.+)"$', text, re.M).group(1), re.search(r'^REGION = "(.+)"$', text, re.M).group(1)


def q(s):
    return "'" + str(s).replace("\\", "\\\\").replace("'", "\\'") + "'"


def pick(rnd, media_ids):
    data = rl.load_json(os.path.join(ZONE, "seed_data.json"))
    reels = [r for r in data["reels"] if r.get("round") == rnd.name]
    if not reels:
        raise SystemExit(f"seed_data.json 에 회차 {rnd.name} 게시물이 없습니다.")
    if media_ids:
        chosen = [r for r in reels if int(r["rds_media_id"]) in set(media_ids)]
        if len(chosen) != len(set(media_ids)):
            raise SystemExit(f"회차에 없는 media_id 가 있습니다: {sorted(set(media_ids) - {int(r['rds_media_id']) for r in chosen})}")
    else:
        failed = rl.load_json(os.path.join(rnd.failed_dir, "failed.json"))["media"]
        no_thumb = {f["mediaId"] for f in failed if not f["hasThumbnail"]}
        chosen = [r for r in reels if int(r["rds_media_id"]) in no_thumb]
    out = []
    for r in chosen:
        if not r.get("thumbnail_file"):
            raise SystemExit(f"{r['shortcode']} 의 seed 표지(thumbnail_file)가 없습니다. seed 단계에서 첫 화면을 받아 둡니다.")
        src = os.path.join(ZONE, r["thumbnail_file"])
        if not os.path.exists(src):
            raise SystemExit(f"{r['shortcode']} 의 seed 표지 파일이 없습니다(git 에 넣지 않는 파일): {src}")
        links = len(r.get("kakao_place_ids") or []) + len(r.get("google_place_ids") or [])
        out.append({"media_id": int(r["rds_media_id"]), "shortcode": r["shortcode"], "src": src, "links": links})
    return sorted(out, key=lambda x: x["media_id"])


def prepare(items):
    images = os.path.join(rl.DM, "work", "images")
    os.makedirs(os.path.join(images, "instagram"), exist_ok=True)
    log = os.path.join(images, "instagram.jsonl")
    known = set()
    if os.path.exists(log):
        for line in open(log, encoding="utf-8"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("status") == "ok":
                known.add(row["id"])
    for it in items:
        dst = os.path.join(images, "instagram", f"{it['shortcode']}.jpg")
        if it["shortcode"] in known and os.path.exists(dst):
            continue
        shutil.copyfile(it["src"], dst)
        os.chmod(dst, 0o600)
        row = {"id": it["shortcode"], "status": "ok", "file": f"instagram/{it['shortcode']}.jpg", "bytes": os.path.getsize(dst),
               "type": "image/jpeg", "source": "seed_rdsfailed", "host": "chrome_login",
               "at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()}
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    subprocess.run(["python3", os.path.join(rl.DM, "prepare_thumbnails.py"), "--only", "instagram"], check=True,
                   cwd=rl.DM, stdout=subprocess.DEVNULL)
    for it in items:
        webp = os.path.join(rl.DM, "work", "thumbs", PREFIX, f"{it['shortcode']}.webp")
        if not os.path.exists(webp):
            raise SystemExit(f"WebP 를 만들지 못했습니다: {webp}")
        it["webp"], it["size"], it["key"] = webp, os.path.getsize(webp), f"{PREFIX}/{it['shortcode']}.webp"


def media_sql(items):
    rows = ",\n  ".join(f"({it['media_id']}, {q(it['shortcode'])}, {q(it['key'])}, {it['links']})" for it in items)
    return ("DROP TEMPORARY TABLE IF EXISTS cover_media;\n"
            "CREATE TEMPORARY TABLE cover_media (\n"
            "    media_id  BIGINT       NOT NULL PRIMARY KEY,\n"
            "    shortcode VARCHAR(64)  NOT NULL,\n"
            "    thumb_key VARCHAR(255) NOT NULL,\n"
            "    links     INT          NOT NULL\n"
            ");\n"
            f"INSERT INTO cover_media (media_id, shortcode, thumb_key, links) VALUES\n  {rows};\n"
            f"SET @n_media = {len(items)};\n")


KEY_UNUSED = """SET @used_media = (SELECT COUNT(*) FROM yeogidam.media m JOIN cover_media c ON m.thumbnail_key = c.thumb_key);
SET @used_places = (SELECT COUNT(*) FROM yeogidam.places p JOIN cover_media c ON p.thumbnail_key = c.thumb_key);
SELECT IF(@used_media = 0 AND @used_places = 0, 'ok', (SELECT 'stop' UNION SELECT 'cover key already used')) AS assert_key_unused;
"""


def build_sql(rnd, items):
    names = ", ".join(f"{it['media_id']}({it['shortcode']})" for it in items)
    head = (f"SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci;\nSET time_zone = '+00:00';\nUSE yeogidam_migration;\nSET @fix = {q(rnd.cover_fix)};\n"
            + media_sql(items))
    preflight = (f"-- {rnd.cover_fix} 먼저 보기(회차 {rnd.name} batch 전): 게시물이 표지 없는 실패 게시물인지와 표지 키가 비어 있는지만 본다.\n"
                 "-- 장소 확인은 batch.sql 머리에서 batch 뒤에 한다.\n" + head +
                 "SELECT IF(NOT EXISTS (SELECT 1 FROM mg_fix_backup WHERE fix = @fix), 'ok',\n"
                 "          (SELECT 'stop' UNION SELECT 'fix already applied')) AS assert_fix_new;\n"
                 "SELECT IF((SELECT COUNT(*) FROM yeogidam.media m JOIN cover_media c ON c.media_id = m.id AND c.shortcode = m.media_shortcode\n"
                 "           WHERE m.extraction_status = 'FAILED' AND m.thumbnail_key IS NULL) = @n_media, 'ok',\n"
                 "          (SELECT 'stop' UNION SELECT 'posts are not failed posts without cover')) AS assert_posts_before;\n"
                 + KEY_UNUSED)
    batch = (f"-- {rnd.date.isoformat()} 표지 채우기 {rnd.cover_fix}: 회차 {rnd.name}로 성공이 되는 게시물 {names}은 운영에 표지가 없다.\n"
             "-- seed 단계가 로그인한 크롬으로 받은 첫 화면을 prepare_thumbnails.py로 WebP로 줄였고, 같은 묶음의 upload.sh가 서버에서 aws s3 cp로\n"
             "-- 올린 뒤 여기서는 키만 넣는다. 게시물에 붙은 장소 가운데 이번 회차 batch가 새로 넣었고 사진이 없는 장소는 batch처럼 그 게시물 표지\n"
             "-- (INSTAGRAM)를 쓰고, 운영에 있던 장소는 사진을 그대로 둔다. 원래 값(NULL)은 작업용 DB의 mg_fix_backup(fix 이름 그대로)에 남기고,\n"
             f"-- 회차 batch를 되돌릴 때는 이 표지부터 비운다. 회차 {rnd.name} batch를 넣은 뒤에 돌린다(batch/make_cover_fix.py).\n"
             + head +
             f"SET @bid = (SELECT MAX(id) FROM mg_batch WHERE note LIKE {q('%회차 ' + rnd.name + ',%')} AND finished_at IS NOT NULL);\n\n"
             "-- 표지를 쓸 장소: 이번 회차 batch가 새로 넣었고(map_place.inserted) 사진이 없는 장소. 두 게시물에 함께 붙은 장소는\n"
             "-- media_id가 작은 게시물의 표지를 쓴다(2026-11-29-2 회차에서 제주 글 둘이 같은 새 장소를 써서 기본 키 중복으로 멈춤).\n"
             "DROP TEMPORARY TABLE IF EXISTS cover_places;\n"
             "CREATE TEMPORARY TABLE cover_places (\n"
             "    place_id  BIGINT       NOT NULL PRIMARY KEY,\n"
             "    media_id  BIGINT       NOT NULL,\n"
             "    thumb_key VARCHAR(255) NOT NULL\n"
             ");\n"
             "INSERT INTO cover_places (place_id, media_id, thumb_key)\n"
             "SELECT x.place_id, x.media_id, x.thumb_key FROM (\n"
             "    SELECT mm.place_id, c.media_id, c.thumb_key, ROW_NUMBER() OVER (PARTITION BY mm.place_id ORDER BY c.media_id) AS rn\n"
             "    FROM map_place mm\n"
             "    JOIN yeogidam.media_places mp ON mp.place_id = mm.place_id\n"
             "    JOIN cover_media c ON c.media_id = mp.media_id\n"
             "    JOIN yeogidam.places p ON p.id = mm.place_id\n"
             "    WHERE mm.batch_id = @bid AND mm.inserted = 1 AND p.thumbnail_key IS NULL AND p.thumbnail_source IS NULL\n"
             ") x WHERE x.rn = 1;\n\n"
             "SELECT @bid AS batch_id, COUNT(*) AS places_get_cover FROM cover_places;\n"
             "SELECT media_id, COUNT(*) AS places_get_cover FROM cover_places GROUP BY media_id ORDER BY media_id;\n"
             "SELECT IF(NOT EXISTS (SELECT 1 FROM mg_fix_backup WHERE fix = @fix), 'ok',\n"
             "          (SELECT 'stop' UNION SELECT 'fix already applied')) AS assert_fix_new;\n"
             f"SELECT IF(@bid IS NOT NULL AND (SELECT COUNT(*) FROM mg_batch WHERE note LIKE {q('%회차 ' + rnd.name + ',%')}) = 1, 'ok',\n"
             f"          (SELECT 'stop' UNION SELECT 'round {rnd.name} batch not found')) AS assert_round_batch;\n"
             "SELECT IF((SELECT COUNT(*) FROM yeogidam.media m JOIN cover_media c ON c.media_id = m.id AND c.shortcode = m.media_shortcode\n"
             "           WHERE m.extraction_status = 'SUCCEEDED' AND m.thumbnail_key IS NULL) = @n_media, 'ok',\n"
             "          (SELECT 'stop' UNION SELECT 'posts are not succeeded posts without cover')) AS assert_posts;\n"
             "SELECT IF(NOT EXISTS (SELECT 1 FROM cover_media c WHERE c.links <> (SELECT COUNT(*) FROM yeogidam.media_places mp WHERE mp.media_id = c.media_id)), 'ok',\n"
             "          (SELECT 'stop' UNION SELECT 'link counts differ from batch')) AS assert_links;\n"
             + KEY_UNUSED + "\n"
             "START TRANSACTION;\n"
             "INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)\n"
             "SELECT @fix, 'media', x.id, 'update', JSON_OBJECT('thumbnail_key', x.thumbnail_key) FROM yeogidam.media x JOIN cover_media c ON c.media_id = x.id;\n"
             "INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)\n"
             "SELECT @fix, 'places', x.id, 'update', JSON_OBJECT('thumbnail_key', x.thumbnail_key, 'thumbnail_source', x.thumbnail_source)\n"
             "FROM yeogidam.places x JOIN cover_places c ON c.place_id = x.id;\n"
             "UPDATE yeogidam.media m JOIN cover_media c ON c.media_id = m.id SET m.thumbnail_key = c.thumb_key WHERE m.thumbnail_key IS NULL;\n"
             "UPDATE yeogidam.places p JOIN cover_places c ON c.place_id = p.id\n"
             "SET p.thumbnail_key = c.thumb_key, p.thumbnail_source = 'INSTAGRAM'\n"
             "WHERE p.thumbnail_key IS NULL AND p.thumbnail_source IS NULL;\n"
             "SET @n = (SELECT COUNT(*) FROM cover_places);\n"
             "SET @set_media = (SELECT COUNT(*) FROM yeogidam.media m JOIN cover_media c ON c.media_id = m.id AND m.thumbnail_key = c.thumb_key);\n"
             "SET @set_places = (SELECT COUNT(*) FROM yeogidam.places p JOIN cover_places c ON c.place_id = p.id\n"
             "                   WHERE p.thumbnail_key = c.thumb_key AND p.thumbnail_source = 'INSTAGRAM');\n"
             "SELECT IF(@set_media = @n_media AND @set_places = @n AND (SELECT COUNT(*) FROM mg_fix_backup WHERE fix = @fix) = @n_media + @n, 'ok',\n"
             "          (SELECT 'stop' UNION SELECT 'cover keys not set')) AS assert_after;\n"
             "COMMIT;\n\n"
             "SELECT m.id, m.media_shortcode, m.thumbnail_key FROM yeogidam.media m JOIN cover_media c ON c.media_id = m.id ORDER BY m.id;\n"
             "SELECT mp.media_id, COUNT(*) AS links, SUM(p.thumbnail_key IS NOT NULL) AS with_photo, SUM(p.thumbnail_key = c.thumb_key) AS with_this_cover\n"
             "FROM yeogidam.media_places mp JOIN cover_media c ON c.media_id = mp.media_id JOIN yeogidam.places p ON p.id = mp.place_id\n"
             "GROUP BY mp.media_id ORDER BY mp.media_id;\n"
             "SELECT fix, table_name, action, COUNT(*) AS rows_backed_up FROM mg_fix_backup WHERE fix = @fix GROUP BY fix, table_name, action;\n")
    return preflight, batch


def build_upload(rnd, items, fix=None, log="upload.txt"):
    fix = fix or rnd.cover_fix
    bucket, region = bucket_and_region()
    files = "\n".join(f'    "{os.path.basename(it["webp"])} {it["size"]}"' for it in items)
    names = ", ".join(f"{it['shortcode']}({it['media_id']})" for it in items)
    return f"""#!/bin/bash
# {fix}: {names} 표지 WebP 를 S3 에 올린다(캠퍼스 밖이라 upload_thumbnails.py 대신 SSM 묶음, batch/make_cover_fix.py 가 만듦).
# 이미 있는 키는 덮지 않고(키 가운데 하나라도 있으면 하나도 올리지 않음), 올린 뒤 키와 크기를 다시 읽는다. 출력은 {log} 에도 남는다.
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export AWS_PAGER=""
BUCKET={bucket}
REGION={region}
PREFIX={PREFIX}
FILES=(
{files}
)
list() {{ aws s3api list-objects-v2 --bucket "$BUCKET" --prefix "$1" --region "$REGION" --query 'Contents[].[Key,Size]' --output text; }}
{{
    sha256sum -c SHA256SUMS
    for item in "${{FILES[@]}}"; do
        read -r file size <<< "$item"
        before=$(list "$PREFIX/$file")
        echo "올리기 전 $file: ${{before:-없음}}"
        if [ -n "$before" ] && [ "$before" != "None" ]; then echo "멈춤: 이미 있는 키라 덮지 않습니다"; exit 1; fi
    done
    for item in "${{FILES[@]}}"; do
        read -r file size <<< "$item"
        aws s3 cp "$file" "s3://$BUCKET/$PREFIX/$file" --region "$REGION" --content-type image/webp --only-show-errors
        after=$(list "$PREFIX/$file")
        echo "올린 뒤: $after"
        echo "$after" | awk -v k="$PREFIX/$file" -v s="$size" '$1 == k && $2 == s {{ ok = 1 }} END {{ exit ok ? 0 : 1 }}' || {{ echo "멈춤: 키나 크기가 다릅니다"; exit 1; }}
    done
    echo "== 올리기 끝: 표지 {len(items)}장 =="
}} 2>&1 | tee {log}
"""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--media", type=int, nargs="*", help="표지를 넣을 운영 media_id(없으면 failed.json 의 표지 없는 게시물)")
    p.add_argument("--after-batch", action="store_true",
                   help="회차 batch 가 이미 들어간 뒤 표지 고치기만 다시 넣을 때. 확인 부분을 batch.sql 의 트랜잭션 앞부분(성공 게시물 기준)으로 만든다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    items = pick(rnd, args.media)
    if not items:
        print(f"회차 {rnd.name} 에 표지가 없는 게시물이 없어 표지 고치기를 만들지 않습니다.")
        return
    prepare(items)
    preflight, batch = build_sql(rnd, items)
    if args.after_batch:   # 넣기 중 멈춰 회차 batch 만 들어갔을 때(exceptions.md): 실패 게시물 확인 대신 batch 뒤 확인을 미리 돌린다
        preflight = batch[:batch.index("START TRANSACTION;")]
    out = rl.private_dir(os.path.join(rl.DM, "work", "batch", rnd.cover_fix))
    rl.write_private(os.path.join(out, "preflight.sql"), preflight)
    rl.write_private(os.path.join(out, "batch.sql"), batch)
    rl.write_private(os.path.join(out, "upload.sh"), build_upload(rnd, items), mode=0o700)
    rl.dump_private_json(os.path.join(out, "files.json"),
                         {"fix": rnd.cover_fix, "files": [{"name": os.path.basename(it["webp"]), "path": it["webp"], "size": it["size"],
                                                           "key": it["key"], "media_id": it["media_id"], "shortcode": it["shortcode"]} for it in items]})
    for it in items:
        print(f"{it['media_id']} {it['shortcode']}: WebP {it['size']}바이트, 연결 {it['links']}곳, 키 {it['key']}")
    print(f"파일: {out}/batch.sql, preflight.sql, upload.sh, files.json")


if __name__ == "__main__":
    main()
