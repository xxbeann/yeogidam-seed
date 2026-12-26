"""배치 작업 3단계: 앱이 인스타 로그인 안내 문구를 캡션으로 저장한 게시물의 캡션, 작성자, 표지를 원래 값으로 되돌리는 고치기를 만든다.

2026-11-29 15:01 KST부터 운영 서버에서 인스타 일반 게시물 페이지가 로그인 페이지로 돌려져서, 앱(InstagramMediaHtmlReader)이
로그인 페이지의 메타 문구를 캡션으로 저장하고 작성자는 비우고 릴스 표지는 받지 못했다. 회차 batch 는 장소와 상태만 바꾸므로
이 고치기가 캡션과 작성자를 되돌리고, 표지 고치기(make_cover_fix.py)가 맡지 않은 표지 없는 게시물에 표지를 넣는다.

사용(data-migration/에서, make_batch.py 와 make_cover_fix.py 뒤에):
  python3 batch/make_meta_fix.py --round 2026-11-29-2
  python3 batch/make_meta_fix.py --round 2026-11-29-2 --skip 101     # 원본을 받지 못한 게시물은 빼고 만든다

입력
  work/read/<읽기 폴더>/login_caption.tsv               운영에서 캡션이 로그인 문구인 게시물(media_id, shortcode, thumb N/T)
  work/seedwork/<회차>/meta_restore.json                 seed 단계가 노트북에서 받은 원본 [{media_id, shortcode, caption, author, cover_file}]
  work/batch/<표지 고치기>/files.json(있으면)            표지 고치기가 이미 표지를 넣는 게시물은 여기서 표지를 넣지 않는다
쓰는 것: work/batch/meta_<날짜>/ 의 preflight.sql, batch.sql, upload-meta.sh, files.json.
캡션 원문은 운영에 되돌릴 값이라 work/ 아래(권한 600)에만 두고, 화면 출력에는 길이만 찍는다.
"""
import argparse
import csv
import os

import make_cover_fix as mcf
from make_batch import app_caption
import roundlib as rl

LOGIN = "Instagram을 다시 방문"
q = mcf.q


def load_targets(rnd, skip):
    path = os.path.join(rnd.read_dir, "login_caption.tsv")
    if not os.path.exists(path):   # build_exports.py는 로그인 문구 캡션이 있을 때만 이 파일을 쓴다
        return []
    rows = list(csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"))
    return [r for r in rows if int(r["media_id"]) not in skip]


def load_restore(rnd):
    path = os.path.join(rl.DM, "work", "seedwork", rnd.name, "meta_restore.json")
    data = rl.load_json(path)
    if data is None:
        raise SystemExit(f"seed 단계의 원본 파일이 없습니다: {path}")
    return {int(x["media_id"]): x for x in data}


def cover_fix_media(rnd):
    files = rl.load_json(os.path.join(rl.DM, "work", "batch", rnd.cover_fix, "files.json"), default={"files": []})
    return {int(f["media_id"]) for f in files["files"]}


def pick(rnd, skip):
    targets = load_targets(rnd, skip)
    if not targets:
        return []
    restore = load_restore(rnd)
    by_cover = cover_fix_media(rnd)
    items, problems = [], []
    for t in targets:
        mid = int(t["media_id"])
        r = restore.get(mid)
        if r is None or r.get("shortcode") != t["shortcode"]:
            problems.append(f"{mid} {t['shortcode']}: meta_restore.json 에 없거나 shortcode 가 다릅니다")
            continue
        caption = (r.get("caption") or "").strip()
        if not caption or caption.startswith(LOGIN):
            problems.append(f"{mid} {t['shortcode']}: 원본 캡션이 비었거나 로그인 문구입니다")
            continue
        author = (r.get("author") or "").strip().lower() or None
        if author and len(author) > 100:
            problems.append(f"{mid} {t['shortcode']}: 작성자가 100자를 넘습니다")
        needs_cover = t["thumb"] == "N" and mid not in by_cover
        src = r.get("cover_file")
        if src and not os.path.isabs(src):   # seed 단계는 저장소 뿌리 기준 경로로 적는다
            src = os.path.join(rl.REPO, src)
        if needs_cover and not (src and os.path.exists(src)):
            problems.append(f"{mid} {t['shortcode']}: 표지가 없는 게시물인데 cover_file 이 없습니다({src})")
            continue
        items.append({"media_id": mid, "shortcode": t["shortcode"], "caption": app_caption(author, caption), "author": author,
                      "cover": needs_cover, "src": src if needs_cover else None})
    if problems:
        raise SystemExit("멈춤:\n  " + "\n  ".join(problems) + "\n받지 못한 게시물은 --skip 으로 빼고 다시 돌립니다.")
    return sorted(items, key=lambda x: x["media_id"])


def media_sql(items):
    rows = ",\n  ".join(f"({it['media_id']}, {q(it['shortcode'])}, {q(it['caption'])}, {q(it['author']) if it['author'] else 'NULL'}, "
                        f"{q(it['key']) if it['cover'] else 'NULL'})" for it in items)
    return ("DROP TEMPORARY TABLE IF EXISTS meta_media;\n"
            "CREATE TEMPORARY TABLE meta_media (\n"
            "    media_id  BIGINT       NOT NULL PRIMARY KEY,\n"
            "    shortcode VARCHAR(64)  NOT NULL,\n"
            "    caption   TEXT         NOT NULL,\n"
            "    author    VARCHAR(100) NULL,\n"
            "    thumb_key VARCHAR(255) NULL\n"
            ");\n"
            f"INSERT INTO meta_media (media_id, shortcode, caption, author, thumb_key) VALUES\n  {rows};\n"
            f"SET @n_media = {len(items)};\n"
            f"SET @n_thumb = {sum(it['cover'] for it in items)};\n"
            f"SET @login = {q(LOGIN + '%')};\n")


CHECKS = """SELECT IF(NOT EXISTS (SELECT 1 FROM mg_fix_backup WHERE fix = @fix), 'ok',
          (SELECT 'stop' UNION SELECT 'fix already applied')) AS assert_fix_new;
SELECT IF((SELECT COUNT(*) FROM yeogidam.media m JOIN meta_media c ON c.media_id = m.id AND c.shortcode = m.media_shortcode
           WHERE m.caption LIKE @login) = @n_media, 'ok',
          (SELECT 'stop' UNION SELECT 'posts do not have the login caption')) AS assert_posts;
SELECT IF((SELECT COUNT(*) FROM yeogidam.media m JOIN meta_media c ON c.media_id = m.id
           WHERE c.thumb_key IS NOT NULL AND m.thumbnail_key IS NULL) = @n_thumb, 'ok',
          (SELECT 'stop' UNION SELECT 'posts to get cover already have one')) AS assert_thumbs;
SET @used_media = (SELECT COUNT(*) FROM yeogidam.media m JOIN meta_media c ON m.thumbnail_key = c.thumb_key);
SET @used_places = (SELECT COUNT(*) FROM yeogidam.places p JOIN meta_media c ON p.thumbnail_key = c.thumb_key);
SELECT IF(@used_media = 0 AND @used_places = 0, 'ok', (SELECT 'stop' UNION SELECT 'cover key already used')) AS assert_key_unused;
"""


def build_sql(rnd, items):
    fix = rnd.meta_fix
    head = (f"SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci;\nSET time_zone = '+00:00';\nUSE yeogidam_migration;\nSET @fix = {q(fix)};\n"
            + media_sql(items))
    preflight = (f"-- {fix} 먼저 보기(회차 {rnd.name}): 게시물 {len(items)}개의 캡션이 아직 로그인 문구인지, 표지를 넣을 게시물에 표지가 없는지,\n"
                 "-- 표지 키가 비어 있는지만 본다. 캡션 원문은 찍지 않는다.\n" + head + CHECKS)
    batch = (preflight + "\n"
             f"-- {rnd.date.isoformat()} 캡션 되돌리기 {fix}: 앱이 인스타 로그인 페이지의 메타 문구를 캡션으로 저장한 게시물의 캡션과 작성자를\n"
             "-- seed 단계가 노트북에서 받은 원본으로 되돌리고, 표지 고치기가 맡지 않은 표지 없는 게시물에는 upload-meta.sh 가 올린 표지 키를 넣는다.\n"
             "-- 캡션이 로그인 문구인 행만 바꾸고, 원래 값(캡션, 작성자, 표지 키)은 작업용 DB 의 mg_fix_backup(fix 이름 그대로)에 남긴다.\n"
             "START TRANSACTION;\n"
             "INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)\n"
             "SELECT @fix, 'media', x.id, 'update', JSON_OBJECT('caption', x.caption, 'author', x.author, 'thumbnail_key', x.thumbnail_key)\n"
             "FROM yeogidam.media x JOIN meta_media c ON c.media_id = x.id;\n"
             "UPDATE yeogidam.media m JOIN meta_media c ON c.media_id = m.id\n"
             "SET m.caption = c.caption, m.author = COALESCE(c.author, m.author)\n"
             "WHERE m.caption LIKE @login;\n"
             "UPDATE yeogidam.media m JOIN meta_media c ON c.media_id = m.id\n"
             "SET m.thumbnail_key = c.thumb_key\n"
             "WHERE c.thumb_key IS NOT NULL AND m.thumbnail_key IS NULL;\n"
             "SET @set_caption = (SELECT COUNT(*) FROM yeogidam.media m JOIN meta_media c ON c.media_id = m.id AND m.caption = c.caption);\n"
             "SET @set_thumb = (SELECT COUNT(*) FROM yeogidam.media m JOIN meta_media c ON c.media_id = m.id AND m.thumbnail_key = c.thumb_key);\n"
             "SET @left_login = (SELECT COUNT(*) FROM yeogidam.media m JOIN meta_media c ON c.media_id = m.id WHERE m.caption LIKE @login);\n"
             "SELECT IF(@set_caption = @n_media AND @set_thumb = @n_thumb AND @left_login = 0\n"
             "          AND (SELECT COUNT(*) FROM mg_fix_backup WHERE fix = @fix) = @n_media, 'ok',\n"
             "          (SELECT 'stop' UNION SELECT 'captions or covers not set')) AS assert_after;\n"
             "COMMIT;\n\n"
             "SELECT m.id, m.media_shortcode, m.extraction_status, CHAR_LENGTH(m.caption) AS caption_chars, m.author IS NOT NULL AS has_author,\n"
             "  m.thumbnail_key IS NOT NULL AS has_cover FROM yeogidam.media m JOIN meta_media c ON c.media_id = m.id ORDER BY m.id;\n"
             "SELECT fix, table_name, action, COUNT(*) AS rows_backed_up FROM mg_fix_backup WHERE fix = @fix GROUP BY fix, table_name, action;\n")
    return preflight, batch


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--skip", type=int, nargs="*", default=[], help="원본을 받지 못해 이번에 빼는 media_id")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    items = pick(rnd, set(args.skip))
    if not items:
        print(f"회차 {rnd.name} 에 되돌릴 캡션이 없어 고치기를 만들지 않습니다.")
        return
    covers = [it for it in items if it["cover"]]
    if covers:
        mcf.prepare(covers)
    preflight, batch = build_sql(rnd, items)
    out = rl.private_dir(os.path.join(rl.DM, "work", "batch", rnd.meta_fix))
    rl.write_private(os.path.join(out, "preflight.sql"), preflight)
    rl.write_private(os.path.join(out, "batch.sql"), batch)
    if covers:
        rl.write_private(os.path.join(out, "upload-meta.sh"), mcf.build_upload(rnd, covers, fix=rnd.meta_fix, log="upload-meta.txt"), mode=0o700)
    rl.dump_private_json(os.path.join(out, "files.json"),
                         {"fix": rnd.meta_fix, "media": [it["media_id"] for it in items],
                          "files": [{"name": os.path.basename(it["webp"]), "path": it["webp"], "size": it["size"], "key": it["key"],
                                     "media_id": it["media_id"], "shortcode": it["shortcode"]} for it in covers]})
    for it in items:
        cover = f", 표지 {it['key']}({it['size']}바이트)" if it["cover"] else ""
        print(f"{it['media_id']} {it['shortcode']}: 캡션 {len(it['caption'])}자, 작성자 {'있음' if it['author'] else '없음'}{cover}")
    print(f"게시물 {len(items)}개, 표지 {len(covers)}장. 파일: {out}/preflight.sql, batch.sql" + (", upload-meta.sh" if covers else "") + ", files.json")


if __name__ == "__main__":
    main()
