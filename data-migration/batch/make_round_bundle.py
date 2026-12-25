"""배치 작업 4단계: 회차의 고치기를 Session Manager 에 붙여 넣는 넣기 묶음 하나로 만든다.

사용(data-migration/에서, make_batch.py, make_cover_fix.py, make_relink.py, make_place_info.py 를 돌린 뒤):
  python3 batch/make_round_bundle.py --round 2026-11-23
  python3 batch/make_round_bundle.py --round 2026-11-23 --fixes 2026-11-23 relink_linkaudit_20261123   # 고치기를 직접 고름

기본 고치기와 순서는 work/batch/ 에 있는 것만 이 순서로 넣는다.
  1. 회차 batch(work/batch/<회차>/, make_batch.py)            실패 게시물에 장소를 붙인다
  2. 표지 고치기(work/batch/cover_<날짜>/, make_cover_fix.py)  회차 batch 로 성공한 게시물의 표지
  2-1. 캡션 되돌리기(work/batch/meta_<날짜>/, make_meta_fix.py)  로그인 문구 캡션과 표지 고치기가 맡지 않은 표지
  3. 연결 고치기(work/batch/relink_linkaudit_<날짜>/, make_relink.py)  성공 게시물 검사 결과
  4. 영업시간과 메뉴(work/batch/place-info-<날짜>/, make_place_info.py)
make_ssm_bundle.py 의 표준 묶음(run.sh, 고치기마다 확인 부분)에 넣기 전 영향 조회(impact.sh)와 넣은 뒤 확인 조회(after.sh)를 더하고,
표지 고치기와 캡션 되돌리기가 있으면 WebP 와 upload.sh, upload-meta.sh 도 넣는다. 결과는 work/ssm/<묶음>/ 의 steps.html(단계마다 복사 버튼), steps.txt,
payload-N.txt, expect.json(확인 기준), cleanup.txt(넣은 뒤 서버 정리 명령)다.
넣은 뒤 확인 조회 끝에 찍히는 after_json 한 줄은 make_records.py 가 읽어 노션 기록과 다음 회차 기준값을 만든다.
"""
import argparse
import base64
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import sys
import tarfile

import roundlib as rl

sys.path.insert(0, rl.HERE)
import make_ssm_bundle as msb  # noqa: E402

BATCH_DIR = os.path.join(rl.DM, "work", "batch")
CUT = b"CREATE TABLE IF NOT EXISTS mg_conv_media"

SH = """#!/bin/bash
# {round} 묶음 {what}(읽기만). 회원 번호, 닉네임, 캡션은 찍지 않는다. 출력은 이 폴더의 {out}(권한 600)에도 남는다.
set -uo pipefail
cd "$(dirname "$0")" || exit 1
umask 077
mysql --defaults-extra-file="$HOME/yeogidam-migration/my.cnf" --ssl --default-character-set=utf8mb4 --table yeogidam < {sql} 2>&1 | tee {out}
echo "== {end} =="
"""


def q(s):
    return "'" + str(s).replace("\\", "\\\\").replace("'", "\\'") + "'"


def ids_sql(values):
    return ", ".join(q(v) for v in values) if values else "''"


def ensure_preflight(fix):
    folder = os.path.join(BATCH_DIR, fix)
    pre = os.path.join(folder, "preflight.sql")
    if not os.path.exists(pre):
        data = open(os.path.join(folder, "batch.sql"), "rb").read()
        if data.count(CUT) != 1:
            raise SystemExit(f"{fix}: batch.sql 에서 확인 부분을 자를 줄을 찾지 못했습니다.")
        rl.write_private(pre, data[:data.rfind(b"\n", 0, data.index(CUT)) + 1])
        print(f"{fix}: 확인 부분(preflight.sql)을 batch.sql 앞부분으로 만들었습니다.")


def round_data(rnd):
    seed = rl.load_json(os.path.join(rl.SEED, "zones", "_rdsfailed", "seed_data.json"))
    reels = [r for r in seed["reels"] if r.get("round") == rnd.name]
    batch_kakao, batch_google, media = [], [], []
    for r in reels:
        kakao = [str(x) for x in r.get("kakao_place_ids") or []]
        google = [str(x) for x in r.get("google_place_ids") or []]
        batch_kakao += kakao
        batch_google += google
        media.append({"media_id": int(r["rds_media_id"]), "shortcode": r["shortcode"], "places": len(kakao) + len(google)})
    rel_kakao, rel_google, rel_media = [], [], set()
    if os.path.exists(rnd.wrong_links):
        w = rl.load_json(rnd.wrong_links)
        for it in w.get("items", []):
            rel_media.add(int(it["media_id"]))
            if it.get("correct"):
                rel_kakao.append(str(it["correct"]["kakao_place_id"]))
            if it.get("correct_google"):
                rel_google.append(str(it["correct_google"]["google_place_id"]))
        for a in w.get("adds", []):
            if a.get("place"):
                rel_kakao.append(str(a["place"]["kakao_place_id"]))
                rel_media.add(int(a["media_id"]))
            if a.get("google") and a["google"].get("google_place_id"):
                rel_google.append(str(a["google"]["google_place_id"]))
                rel_media.add(int(a["media_id"]))
    return {"media": sorted(media, key=lambda x: x["media_id"]), "batch_kakao": batch_kakao, "batch_google": batch_google,
            "rel_kakao": sorted(set(rel_kakao)), "rel_google": sorted(set(rel_google)), "rel_media": sorted(rel_media)}


def impact_sql(rnd, d):
    lines = [f"-- {rnd.name} 묶음을 넣기 전 영향 조회(읽기만). 회원 번호와 닉네임은 찍지 않는다.", "SET time_zone = '+00:00';", "START TRANSACTION READ ONLY;"]
    kakao = d["batch_kakao"] + [k for k in d["rel_kakao"] if k not in d["batch_kakao"]]
    google = d["batch_google"] + [g for g in d["rel_google"] if g not in d["batch_google"]]
    if kakao or google:
        lines += [f"-- 회차 batch 와 연결 고치기가 붙일 장소 {len(kakao) + len(google)}곳 가운데 운영에 이미 있는 장소(없는 장소는 새로 들어간다)",
                  "SELECT IF(p.external_place_id IN (" + ids_sql(d["batch_kakao"] + d["batch_google"]) + "), 'batch', 'relink') AS fix,",
                  "  p.id, p.map_provider, p.external_place_id, LEFT(p.name, 20) AS name, p.thumbnail_key IS NOT NULL AS photo,",
                  "  p.opening_hours IS NOT NULL AS hours, p.menus IS NOT NULL AS menus",
                  "FROM places p",
                  f"WHERE (p.map_provider = 'KAKAO' AND p.external_place_id IN ({ids_sql(kakao)}))",
                  f"   OR (p.map_provider = 'GOOGLE' AND p.external_place_id IN ({ids_sql(google)}))",
                  "ORDER BY fix, p.id;"]
    if d["media"]:
        mids = ", ".join(str(m["media_id"]) for m in d["media"])
        add = " + ".join(f"{m['places']} * COUNT(DISTINCT IF(s.media_id = {m['media_id']}, s.media_id, NULL))" for m in d["media"])
        lines += ["SELECT m.id AS media_id, m.extraction_status AS status, m.thumbnail_key IS NOT NULL AS thumb, COUNT(s.id) AS shares,",
                  "  SUM(s.deleted_at IS NULL) AS live_shares, SUM(s.extraction_status = 'FAILED') AS failed_shares, COUNT(DISTINCT s.member_id) AS members,",
                  "  (SELECT COUNT(*) FROM media_places mp WHERE mp.media_id = m.id) AS places_now",
                  "FROM media m LEFT JOIN shared_media s ON s.media_id = m.id",
                  f"WHERE m.id IN ({mids})",
                  "GROUP BY m.id ORDER BY m.id;",
                  "-- 실패 게시물을 공유한 회원의 보관 수 변화(최대값: 게시물마다 붙일 장소 수를 더하고, 이미 보관한 장소는 늘지 않음)",
                  "SELECT x.posts AS failed_posts_shared, CONCAT(x.saved_now, ' -> ', x.saved_now + x.add_max) AS saved_change_max",
                  "FROM (SELECT s.member_id, COUNT(DISTINCT s.media_id) AS posts,",
                  f"        {add} AS add_max,",
                  "        (SELECT COUNT(*) FROM saved_places sp WHERE sp.member_id = s.member_id) AS saved_now",
                  f"      FROM shared_media s WHERE s.media_id IN ({mids}) AND s.deleted_at IS NULL",
                  "      GROUP BY s.member_id) x",
                  "ORDER BY x.saved_now;"]
    lines += ["SELECT id, DATE_FORMAT(started_at, '%Y-%m-%d %H:%i') AS started_utc, LEFT(note, 40) AS note FROM yeogidam_migration.mg_batch ORDER BY id DESC LIMIT 2;",
              "COMMIT;"]
    return "\n".join(lines) + "\n"


def after_sql(rnd, d, fixes, state, report_media):
    cp = rl.checked_until()
    last = int(state["lastBatchId"])
    mids = ", ".join(str(m["media_id"]) for m in d["media"])
    fix_names = [f for f in fixes if f.startswith(("relink_", "cover_", "meta_"))]
    lines = [f"-- {rnd.name} 묶음을 넣은 뒤 확인(읽기만). 새 기준 시각은 seed checked_until {cp}이다. 회원 번호와 캡션은 찍지 않는다.",
             "SET SESSION group_concat_max_len = 1000000;", "SET time_zone = '+00:00';", "START TRANSACTION READ ONLY;",
             "SELECT UTC_TIMESTAMP(6) AS now_utc,",
             "  (SELECT COUNT(*) FROM media WHERE extraction_status = 'FAILED') AS failed_media,",
             "  (SELECT COUNT(*) FROM shared_media WHERE extraction_status = 'FAILED') AS failed_shares,",
             "  (SELECT COUNT(*) FROM media WHERE extraction_status = 'EXTRACTING') AS extracting_media,",
             f"  (SELECT COUNT(*) FROM shared_media WHERE created_at > {q(cp)}) AS shares_after_new_cp,",
             f"  (SELECT COUNT(*) FROM shared_media WHERE extraction_status = 'FAILED' AND created_at > {q(cp)}) AS failed_after_new_cp,",
             "  (SELECT DATE_FORMAT(MAX(created_at), '%Y-%m-%d %H:%i:%s.%f') FROM shared_media) AS last_share_utc,",
             "  (SELECT MAX(id) FROM places) AS max_place_id,",
             "  (SELECT MAX(id) FROM media_places) AS max_mp_id,",
             "  (SELECT COUNT(*) FROM places WHERE map_provider = 'GOOGLE') AS google_places,",
             "  (SELECT COUNT(*) FROM places WHERE opening_hours IS NOT NULL) AS places_with_hours,",
             "  (SELECT COUNT(*) FROM places WHERE menus IS NOT NULL) AS places_with_menus,",
             "  (SELECT COUNT(*) FROM shared_media_reports) AS reports\\G",
             "SELECT COUNT(*) AS batch10_case FROM shared_media sm JOIN media m ON m.id = sm.media_id",
             "WHERE sm.extraction_status = 'FAILED' AND m.extraction_status = 'SUCCEEDED'",
             "  AND NOT EXISTS (SELECT 1 FROM shared_media o WHERE o.member_id = sm.member_id AND o.media_id = sm.media_id AND o.extraction_status = 'SUCCEEDED');",
             "SELECT GROUP_CONCAT(id ORDER BY id) AS failed_media_ids FROM media WHERE extraction_status = 'FAILED'\\G",
             "SELECT id, kind, seed_commit, DATE_FORMAT(started_at, '%Y-%m-%d %H:%i:%s') AS started_utc, DATE_FORMAT(finished_at, '%Y-%m-%d %H:%i:%s') AS finished_utc",
             f"FROM yeogidam_migration.mg_batch WHERE id >= {last} ORDER BY id;",
             "SELECT mm.batch_id, COUNT(*) AS places, SUM(mm.inserted) AS inserted, SUM(p.thumbnail_key IS NOT NULL) AS thumb,",
             "  SUM(p.thumbnail_source = 'INSTAGRAM') AS instagram_thumb, SUM(p.opening_hours IS NOT NULL) AS hours, SUM(p.menus IS NOT NULL) AS menus,",
             "  MIN(mm.place_id) AS min_place_id, MAX(mm.place_id) AS max_place_id",
             f"FROM yeogidam_migration.map_place mm JOIN places p ON p.id = mm.place_id WHERE mm.batch_id > {last} GROUP BY mm.batch_id ORDER BY mm.batch_id;"]
    # 새 장소의 사진 출처: KAKAO 는 카카오 대표 사진, INSTAGRAM 은 게시물 표지다. 카카오 장소의 INSTAGRAM 수는 사진이 없던 곳 수와 같아야 한다.
    relink_names = [f for f in fixes if f.startswith("relink_")]
    lines += ["SELECT x.src, p.map_provider, p.thumbnail_source, COUNT(*) AS new_places FROM (",
              f"  SELECT CONCAT('batch ', batch_id) AS src, place_id FROM yeogidam_migration.map_place WHERE inserted = 1 AND batch_id > {last}",
              "  UNION ALL SELECT fix, row_id FROM yeogidam_migration.mg_fix_backup",
              f"  WHERE table_name = 'places' AND action = 'insert' AND fix IN ({ids_sql(relink_names)})",
              ") x JOIN places p ON p.id = x.place_id GROUP BY x.src, p.map_provider, p.thumbnail_source ORDER BY x.src, p.map_provider;"]
    if mids:
        lines += ["SELECT m.id AS media_id, m.extraction_status AS status, m.source_type, m.thumbnail_key AS cover_key,",
                  "  (SELECT COUNT(*) FROM media_places mp WHERE mp.media_id = m.id) AS places",
                  f"FROM media m WHERE m.id IN ({mids}) ORDER BY m.id;",
                  "SELECT s.media_id, s.extraction_status AS share_status, s.failure_reason,",
                  "  (SELECT COUNT(*) FROM shared_media_saved_places l WHERE l.shared_media_id = s.id) AS links",
                  f"FROM shared_media s WHERE s.media_id IN ({mids}) ORDER BY s.media_id;",
                  "SELECT mp.media_id, COUNT(*) AS links, SUM(p.thumbnail_key IS NOT NULL) AS photo, SUM(p.opening_hours IS NOT NULL) AS hours,",
                  "  SUM(p.menus IS NOT NULL) AS menus, MIN(mp.id) AS min_link_id, MAX(mp.id) AS max_link_id",
                  f"FROM media_places mp JOIN places p ON p.id = mp.place_id WHERE mp.media_id IN ({mids}) GROUP BY mp.media_id ORDER BY mp.media_id;"]
    for mid in report_media:
        lines += [f"-- 제보 게시물({mid})의 연결: 성공 게시물 검사 결과대로 바뀌었는지 본다.",
                  "SELECT mp.id AS link_id, mp.place_id, p.map_provider, p.external_place_id, LEFT(p.name, 20) AS name",
                  f"FROM media_places mp JOIN places p ON p.id = mp.place_id WHERE mp.media_id = {mid} ORDER BY mp.id;"]
    if fix_names:
        lines += ["SELECT fix, table_name, action, COUNT(*) AS rows_backed_up FROM yeogidam_migration.mg_fix_backup",
                  f"WHERE fix IN ({ids_sql(fix_names)}) GROUP BY fix, table_name, action ORDER BY fix, table_name, action;"]
    lines += ["SELECT COUNT(*) AS dup_external FROM (SELECT map_provider, external_place_id FROM places GROUP BY map_provider, external_place_id HAVING COUNT(*) > 1) x;",
              "-- make_records.py 가 읽는 요약 한 줄(after_json). 회원 정보는 없다.",
              "SELECT JSON_OBJECT('kind', 'after', 'round', " + q(rnd.name) + ", 'bundle', " + q(rnd.bundle) + ",",
              "  'nowUtc', DATE_FORMAT(UTC_TIMESTAMP(6), '%Y-%m-%d %H:%i:%s.%f'),",
              "  'failedMedia', (SELECT COUNT(*) FROM media WHERE extraction_status = 'FAILED'),",
              "  'failedShares', (SELECT COUNT(*) FROM shared_media WHERE extraction_status = 'FAILED'),",
              "  'extractingMedia', (SELECT COUNT(*) FROM media WHERE extraction_status = 'EXTRACTING'),",
              f"  'sharesAfterCheckpoint', (SELECT COUNT(*) FROM shared_media WHERE created_at > {q(cp)}),",
              f"  'failedAfterCheckpoint', (SELECT COUNT(*) FROM shared_media WHERE extraction_status = 'FAILED' AND created_at > {q(cp)}),",
              "  'batch10', (SELECT COUNT(*) FROM shared_media sm JOIN media m ON m.id = sm.media_id WHERE sm.extraction_status = 'FAILED' AND m.extraction_status = 'SUCCEEDED'",
              "    AND NOT EXISTS (SELECT 1 FROM shared_media o WHERE o.member_id = sm.member_id AND o.media_id = sm.media_id AND o.extraction_status = 'SUCCEEDED')),",
              "  'maxPlaceId', (SELECT MAX(id) FROM places), 'maxMediaPlacesId', (SELECT MAX(id) FROM media_places),",
              "  'googlePlaces', (SELECT COUNT(*) FROM places WHERE map_provider = 'GOOGLE'),",
              "  'placesWithHours', (SELECT COUNT(*) FROM places WHERE opening_hours IS NOT NULL),",
              "  'placesWithMenus', (SELECT COUNT(*) FROM places WHERE menus IS NOT NULL),",
              "  'reports', (SELECT COUNT(*) FROM shared_media_reports), 'maxReportId', (SELECT MAX(id) FROM shared_media_reports),",
              "  'failedMediaIds', (SELECT JSON_ARRAYAGG(id) FROM media WHERE extraction_status = 'FAILED'),",
              "  'batches', (SELECT JSON_ARRAYAGG(JSON_OBJECT('id', b.id, 'seedCommit', b.seed_commit, 'note', b.note,",
              "      'startedUtc', DATE_FORMAT(b.started_at, '%Y-%m-%d %H:%i:%s'), 'finished', b.finished_at IS NOT NULL,",
              "      'media', (SELECT COUNT(*) FROM yeogidam_migration.mg_conv_media c WHERE c.batch_id = b.id),",
              "      'shares', (SELECT COUNT(*) FROM yeogidam_migration.mg_conv_share c WHERE c.batch_id = b.id),",
              "      'saved', (SELECT COUNT(*) FROM yeogidam_migration.mg_conv_row c WHERE c.batch_id = b.id AND c.table_name = 'saved_places'),",
              "      'links', (SELECT COUNT(*) FROM yeogidam_migration.mg_conv_row c WHERE c.batch_id = b.id AND c.table_name = 'links'),",
              "      'mediaPlaces', (SELECT COUNT(*) FROM yeogidam_migration.mg_conv_row c WHERE c.batch_id = b.id AND c.table_name = 'media_places'),",
              "      'places', (SELECT COUNT(*) FROM yeogidam_migration.map_place mm WHERE mm.batch_id = b.id),",
              "      'placesNew', (SELECT COALESCE(SUM(mm.inserted), 0) FROM yeogidam_migration.map_place mm WHERE mm.batch_id = b.id),",
              "      'infoPlaces', (SELECT COUNT(*) FROM yeogidam_migration.mg_conv_place_info i WHERE i.batch_id = b.id),",
              "      'infoHours', (SELECT COALESCE(SUM(i.opening_hours IS NOT NULL), 0) FROM yeogidam_migration.mg_conv_place_info i WHERE i.batch_id = b.id),",
              "      'infoMenus', (SELECT COALESCE(SUM(i.menus IS NOT NULL), 0) FROM yeogidam_migration.mg_conv_place_info i WHERE i.batch_id = b.id)))",
              f"    FROM yeogidam_migration.mg_batch b WHERE b.id > {last}),",
              "  'fixes', (SELECT JSON_OBJECTAGG(CONCAT(f.fix, ' ', f.table_name, ' ', f.action), f.n) FROM",
              "    (SELECT fix, table_name, action, COUNT(*) AS n FROM yeogidam_migration.mg_fix_backup",
              f"     WHERE fix IN ({ids_sql(fix_names)}) GROUP BY fix, table_name, action) f)) AS after_json\\G",
              "COMMIT;"]
    return "\n".join(lines) + "\n"


def count_asserts(path):
    return open(path, encoding="utf-8").read().count("AS assert")


def place_photo_keys(fixes):
    """고치기 SQL 이 새 카카오 장소에 쓸 수 있는 카카오 대표 사진의 S3 키."""
    found = set()
    for fix in fixes:
        path = os.path.join(BATCH_DIR, fix, "batch.sql")
        found |= set(re.findall(r"yeogidam/prod/place-thumbnails/\d+\.webp", open(path, encoding="utf-8").read()))
    return sorted(found)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--fixes", nargs="*", help="넣을 고치기 폴더 이름(넣을 순서대로). 없으면 회차 이름 규칙으로 찾는다")
    p.add_argument("--uploaded", action="store_true", help="표지를 이미 S3 에 올렸을 때(넣기 중 멈춰 다시 묶을 때). WebP 와 올리기 스크립트를 넣지 않는다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    state = rl.load_state()
    fixes = args.fixes or [f for f in (rnd.name, rnd.cover_fix, rnd.meta_fix, rnd.relink_fix, rnd.place_info_fix)
                           if os.path.isdir(os.path.join(BATCH_DIR, f))]
    if not fixes:
        raise SystemExit("넣을 고치기가 없습니다. 3단계 도구를 먼저 돌립니다.")
    for fix in fixes:
        ensure_preflight(fix)
    d = round_data(rnd)
    summary = rl.load_json(os.path.join(rnd.read_dir, "summary.json"), default={})
    report_media = sorted({r["mediaId"] for r in summary.get("reports", []) if r.get("mediaStatus") == "SUCCEEDED"})
    extra_dir = rl.private_dir(os.path.join(rl.DM, "work", "ssm", rnd.bundle, "extra"))
    extras = []   # (묶음 안 이름, 내용 bytes, 권한)
    cover = None
    if rnd.cover_fix in fixes and not args.uploaded:
        cover = rl.load_json(os.path.join(BATCH_DIR, rnd.cover_fix, "files.json"))
        for f in cover["files"]:
            extras.append((f["name"], open(f["path"], "rb").read(), 0o600))
        extras.append(("upload.sh", open(os.path.join(BATCH_DIR, rnd.cover_fix, "upload.sh"), "rb").read(), 0o700))
    uploads = ["upload.sh"] if cover else []
    if rnd.meta_fix in fixes and not args.uploaded:
        meta = rl.load_json(os.path.join(BATCH_DIR, rnd.meta_fix, "files.json"))
        if meta["files"]:
            for f in meta["files"]:
                extras.append((f["name"], open(f["path"], "rb").read(), 0o600))
            extras.append(("upload-meta.sh", open(os.path.join(BATCH_DIR, rnd.meta_fix, "upload-meta.sh"), "rb").read(), 0o700))
            uploads.append("upload-meta.sh")
            cover = {"files": (cover or {"files": []})["files"] + meta["files"]}
    impact = impact_sql(rnd, d)
    after = after_sql(rnd, d, fixes, state, report_media)
    extras += [("impact.sh", SH.format(round=rnd.name, what="넣기 전 영향 조회", out="impact.txt", sql="impact.sql", end="영향 조회 끝: 위 확인 출력과 함께 화면을 보내 주세요").encode(), 0o700),
               ("impact.sql", impact.encode(), 0o600),
               ("after.sh", SH.format(round=rnd.name, what="넣은 뒤 확인", out="after.txt", sql="after.sql", end="넣은 뒤 확인 끝: 넣기 출력과 함께 화면을 보내 주세요").encode(), 0o700),
               ("after.sql", after.encode(), 0o600)]
    for name, data, mode in extras:
        rl.write_private(os.path.join(extra_dir, name), data, mode=mode)

    tgz, _ = msb.build_tgz(rnd.bundle, fixes, "yeogidam", "yeogidam_migration")
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(tgz))) as src:
        members = [(m, src.extractfile(m).read()) for m in src.getmembers()]
    mtime = members[0][0].mtime
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for m, data in members:
            if m.name == f"{rnd.bundle}/SHA256SUMS":
                data += "".join(f"{hashlib.sha256(x).hexdigest()}  {n}\n" for n, x, _ in extras).encode()
            msb.add(tar, m.name, data, m.mode, mtime)
        for n, x, mode in extras:
            msb.add(tar, f"{rnd.bundle}/{n}", x, mode, mtime)
    tgz = gzip.compress(buf.getvalue(), compresslevel=9, mtime=0)
    b64 = base64.b64encode(tgz).decode("ascii")
    lines = [b64[i:i + msb.LINE] for i in range(0, len(b64), msb.LINE)]
    count = -(-len(b64) // msb.PART_CHARS)
    per_part = -(-len(lines) // count)
    chunks = [lines[i:i + per_part] for i in range(0, len(lines), per_part)]
    parts = [f"cat {'>' if n == 0 else '>>'} {rnd.bundle}.b64 <<'EOF'\n" + "\n".join(chunk) + "\nEOF" for n, chunk in enumerate(chunks)]
    photos = place_photo_keys(fixes)
    photo_note = (f"새 카카오 장소 사진 {len(photos)}장은 노트북에서 python3 batch/make_place_photos.py --round {rnd.name} --upload 로 먼저 올립니다. "
                  "Claude Code에게 사진 올리기가 끝났는지 확인한 뒤 돌립니다. " if photos else "")
    items, b64_sha = msb.steps(rnd.bundle, fixes, "\n".join(lines) + "\n", parts)

    # 작업자의 Session Manager 창이 이미 ec2-user 로 열려 있다고 보고 처음 두 단계는 뺀다(첫 단계 설명에 다시 여는 법을 적는다).
    items = items[2:]
    title, desc, cmd, after_txt = items[0]
    items[0] = (title, "창이 끊겼으면 Session Manager를 다시 열고 sudo su - ec2-user부터 합니다. 이어서 쓰는 창이면 바로 이 명령을 붙여 넣습니다.", cmd, after_txt)
    out = []
    for title, desc, cmd, after_txt in items:
        after_txt = (after_txt or "").replace("data-migration 창", "Claude Code 창") or None
        if cmd == "bash run.sh check":
            out.append((title, desc + " 이어서 붙일 장소가 운영에 있는지와 회원 보관 수 변화를 읽기만 하는 영향 조회를 돌립니다.",
                        "bash run.sh check && bash impact.sh", "화면 출력을 Claude Code 창에 그대로 보내 주세요. 숫자를 맞춰 본 뒤 다음 단계를 말씀드립니다."))
        elif cmd == "bash run.sh dump" and cover:
            out.append(("표지 올리기와 덤프 남기기", photo_note + f"표지 WebP {len(cover['files'])}장을 S3에 올리고(이미 있는 키면 하나도 올리지 않고 멈추며, 올린 뒤 키와 크기를 다시 읽음) 이어서 " + desc,
                        " && ".join(f"bash {u}" for u in uploads) + " && bash run.sh dump",
                        "Claude Code가 확인 출력을 맞춰 본 뒤 말씀드리면 돌립니다. 「올리기 끝」과 Dump completed 두 줄을 봅니다."))
        elif cmd == "bash run.sh dump":
            out.append((title, photo_note + desc, cmd, "Claude Code가 확인 출력을 맞춰 본 뒤 말씀드리면 돌립니다. Dump completed 두 줄을 봅니다."))
        elif cmd == "bash run.sh apply":
            out.append((title, desc + " 다 넣으면 이어서 실패 수, 새 batch와 새 장소, 고치기 백업 수를 읽기만 하는 확인 조회를 돌립니다(회원 번호와 캡션은 찍지 않음).",
                        "bash run.sh apply && bash after.sh", "화면 출력을 Claude Code 창에 그대로 보내 주세요. 맨 끝의 after_json 한 줄로 기록을 만듭니다."))
        else:
            out.append((title, desc, cmd, after_txt))

    out_dir = os.path.join(rl.DM, "work", "ssm", rnd.bundle)
    rl.write_private(os.path.join(out_dir, f"{rnd.bundle}.tgz"), tgz)
    for n, part in enumerate(parts, 1):
        rl.write_private(os.path.join(out_dir, f"payload-{n}.txt"), part + "\n")
    old = os.umask(0o077)
    try:
        msb.write_txt(os.path.join(out_dir, "steps.txt"), out)
        msb.write_html(os.path.join(out_dir, "steps.html"), rnd.bundle, fixes, out)
    finally:
        os.umask(old)
    expect = {"round": rnd.name, "bundle": rnd.bundle, "fixes": fixes, "b64Sha256": b64_sha, "parts": len(parts),
              "checkAsserts": {f: count_asserts(os.path.join(BATCH_DIR, f, "preflight.sql")) for f in fixes},
              "applyAsserts": {f: count_asserts(os.path.join(BATCH_DIR, f, "batch.sql")) for f in fixes},
              "failedAfter": len(rl.rds_failed_ids()), "checkedUntil": rl.checked_until(), "lastBatchIdBefore": state["lastBatchId"],
              "media": d["media"], "relinkMedia": d["rel_media"], "reportMedia": report_media}
    expect["placePhotos"] = len(photos)
    expect["checkAssertsTotal"] = sum(expect["checkAsserts"].values())
    rl.dump_private_json(os.path.join(out_dir, "expect.json"), expect)
    # 넣은 뒤 새 장소 번호를 seed new_places_<날짜>.tsv 에 적도록 읽기 때 최대 장소 id 뒤의 장소를 먼저 읽는다.
    # my.cnf 에는 데이터베이스 이름이 없어서 yeogidam 을 붙인다(2026-11-23). 읽기 뒤 앱이 만든 장소도 함께 나오니 seed 의 장소 ID 와 맞는 줄만 적는다.
    place_after = summary.get("nextPlaceFrom")
    read_new = (f"mysql --defaults-extra-file=my.cnf --ssl --default-character-set=utf8mb4 --table yeogidam "
                f"-e \"SELECT id, map_provider, external_place_id, name FROM places WHERE id > {int(place_after)} ORDER BY id\" && ") if place_after else ""
    cleanup = (f"cd ~/yeogidam-migration && {read_new}ts=$(cat {rnd.bundle}/dump.txt) && rm before-fix-$ts.sql stage-before-fix-$ts.sql "
               f"&& rm -r {rnd.read_name} {rnd.bundle} && rm {rnd.read_name}.tgz {rnd.bundle}.tgz {rnd.bundle}.b64 && ls -la\n")
    rl.write_private(os.path.join(out_dir, "cleanup.txt"), cleanup)
    print(f"묶음 {rnd.bundle}: 고치기 {', '.join(fixes)}, tgz {len(tgz)}바이트, 덩어리 {len(parts)}개, b64 sha256 {b64_sha[:16]}")
    print("확인 assert: " + ", ".join(f"{f} {n}" for f, n in expect["checkAsserts"].items()) + f" (모두 {expect['checkAssertsTotal']}개)")
    print(f"넣은 뒤 실패 게시물은 seed rds_failed.tsv 와 같은 {expect['failedAfter']}개, 새 기준 시각 {expect['checkedUntil']}")
    if photos:
        print(f"카카오 대표 사진 {len(photos)}장: 넣으라는 답을 들은 뒤, 덤프 전에 노트북에서 "
              f"python3 batch/make_place_photos.py --round {rnd.name} --upload 를 돌리고 「사진이 모두 있습니다」를 본 뒤에만 넣습니다.")
    print(f"파일: {out_dir}/steps.html, expect.json, cleanup.txt")


if __name__ == "__main__":
    main()
