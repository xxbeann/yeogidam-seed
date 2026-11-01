"""운영 Supabase(읽기만)와 로컬 시드, seed-data 결과 파일, S3 키 목록을 읽어 작업용 DB에 넣을 원본 SQL을 만든다.

사용(data-migration/에서):
  python3 export_data.py [--out work/export/<시각>] [--s3-keys work/upload/uploaded_keys.txt] [--onboarding-ref origin/be-dev]
                         [--supabase-from work/export/<앞선 시각>]

결과는 <out>/staging.sql과 <out>/meta.json이다. staging.sql은 작업용 DB({{STAGE}})의 원본 표(raw_*)를 지우고 다시 만든 뒤 값을 넣는다.
작업용 DB의 콜레이션({{COLLATION}})은 운영 yeogidam DB와 같아야 두 DB를 잇는 비교에서 콜레이션 충돌이 나지 않는다.
Supabase 행은 열 그대로 넣고, 시드 파일은 늦은 회차가 이기는 규칙만 적용해 펼친다. 온보딩 게시물과 장소는 Backend의
data-onboarding.sql(--onboarding-ref 판)에서 읽는다. 규칙(상태, 버전, 보관 추가 등)은
sql/10_build.sql이 SQL로 적용한다.

staging.sql과 meta.json에는 이메일, 제공자 id, 닉네임 같은 개인정보가 들어가므로 work/ 밖으로 옮기지 않고 커밋하지 않는다.
화면에는 표마다 행 수만 찍는다. 운영 Supabase에는 SELECT만 보낸다.

--supabase-from을 주면 Supabase를 다시 읽지 않고 앞선 내보내기의 raw_sb_* INSERT 문을 그대로 옮긴다. 시드 파일과 S3 키 목록만
새로 읽으므로, 그 내보내기를 이미 넣은 운영에 보충 실행을 하면 시드에서 바뀐 행만 들어간다(2026-10-19 공식 계정 게시물).
시드 계정이 그 내보내기 때와 같을 때만 쓴다. Supabase 행의 시드 계정 제외가 그때의 계정으로 되어 있기 때문이다.
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import subprocess

import make_image_lists as m

ROOT = os.path.dirname(os.path.abspath(__file__))
SEED_DIR = os.path.abspath(os.path.join(ROOT, "..", "seed"))
BACKEND_REPO = os.path.expanduser("~/Desktop/Repository/2026-Yeogidam")
# Backend PR #430(Flyway)이 온보딩 시드를 db/seed/로 옮겼다. 새 경로를 먼저 찾고, 그 전 판을 읽을 때는 옛 경로를 쓴다.
ONBOARDING_SQL_PATHS = ("Backend/src/main/resources/db/seed/data-onboarding.sql", "Backend/src/main/resources/data-onboarding.sql")
PROJECT_REF = "hbbrgudsbvnwuylxqlta"
INSERT_CHUNK = 400
TS = "to_char({col} at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS.US')"

RAW_TABLES = {
    "raw_sb_users": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        email VARCHAR(320),
        primary_provider VARCHAR(20),
        created_at DATETIME(6) NOT NULL""",
    "raw_sb_identities": """
        user_id CHAR(36) NOT NULL,
        provider VARCHAR(20) NOT NULL,
        provider_id VARCHAR(255) NOT NULL,
        created_at DATETIME(6),
        PRIMARY KEY (user_id, provider)""",
    "raw_sb_profiles": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        nickname VARCHAR(255),
        avatar_url TEXT""",
    "raw_sb_places": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        kakao_place_id VARCHAR(64),
        name VARCHAR(255),
        category VARCHAR(255),
        road_address VARCHAR(255),
        address VARCHAR(255),
        latitude DECIMAL(13, 10),
        longitude DECIMAL(13, 10),
        telephone VARCHAR(64),
        created_at DATETIME(6),
        KEY (kakao_place_id)""",
    "raw_sb_reels": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        user_id CHAR(36) NOT NULL,
        instagram_url TEXT,
        shortcode VARCHAR(64),
        description TEXT,
        author VARCHAR(255),
        processing_status VARCHAR(20),
        failure_reason VARCHAR(64),
        request_id VARCHAR(64),
        created_at DATETIME(6) NOT NULL,
        updated_at DATETIME(6),
        KEY (shortcode),
        KEY (user_id)""",
    "raw_sb_reel_places": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        reel_id CHAR(36) NOT NULL,
        place_id CHAR(36) NOT NULL,
        position INT,
        review_status VARCHAR(20),
        created_at DATETIME(6),
        reviewed_at DATETIME(6),
        KEY (reel_id)""",
    "raw_sb_extractions": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        shortcode VARCHAR(64),
        processing_status VARCHAR(20),
        failure_reason VARCHAR(64),
        cacheable TINYINT,
        description TEXT,
        author VARCHAR(255),
        created_at DATETIME(6),
        updated_at DATETIME(6),
        KEY (shortcode)""",
    "raw_sb_extraction_places": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        extraction_id CHAR(36) NOT NULL,
        place_id CHAR(36) NOT NULL,
        position INT,
        KEY (extraction_id)""",
    "raw_sb_saved_places": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        user_id CHAR(36) NOT NULL,
        place_id CHAR(36) NOT NULL,
        created_at DATETIME(6),
        last_saved_at DATETIME(6),
        KEY (user_id)""",
    "raw_sb_reports": """
        id CHAR(36) NOT NULL PRIMARY KEY,
        user_id CHAR(36),
        reel_id CHAR(36) NOT NULL,
        created_at DATETIME(6)""",
    "raw_sd_media": """
        shortcode VARCHAR(64) NOT NULL PRIMARY KEY,
        source VARCHAR(20) NOT NULL,
        caption TEXT,
        author VARCHAR(100),
        taken_at DATETIME(6)""",
    "raw_sd_media_places": """
        shortcode VARCHAR(64) NOT NULL,
        kakao_place_id VARCHAR(64) NOT NULL,
        position INT NOT NULL,
        PRIMARY KEY (shortcode, kakao_place_id)""",
    "raw_sd_places": """
        kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY,
        source VARCHAR(20) NOT NULL,
        name VARCHAR(255),
        category VARCHAR(255),
        address VARCHAR(255),
        road_address VARCHAR(255),
        telephone VARCHAR(64),
        latitude DECIMAL(13, 10),
        longitude DECIMAL(13, 10)""",
    "raw_sd_partial_places": """
        shortcode VARCHAR(64) NOT NULL,
        kakao_place_id VARCHAR(64) NOT NULL,
        position INT NOT NULL,
        PRIMARY KEY (shortcode, kakao_place_id)""",
    "raw_sd_partial_new": """
        shortcode VARCHAR(64) NOT NULL,
        kakao_place_id VARCHAR(64) NOT NULL,
        PRIMARY KEY (shortcode, kakao_place_id)""",
    "raw_sd_partial_codes": """
        shortcode VARCHAR(64) NOT NULL PRIMARY KEY""",
    "raw_sd_partial_removed": """
        shortcode VARCHAR(64) NOT NULL,
        kakao_place_id VARCHAR(64) NOT NULL,
        PRIMARY KEY (shortcode, kakao_place_id)""",
    "raw_sd_rdsfailed": """
        shortcode VARCHAR(64) NOT NULL PRIMARY KEY,
        rds_media_id BIGINT NOT NULL,
        grp VARCHAR(30) NOT NULL,
        app_failure_reason VARCHAR(40)""",
    "raw_onboarding_places": """
        shortcode VARCHAR(64) NOT NULL,
        kakao_place_id VARCHAR(64) NOT NULL,
        position INT NOT NULL,
        PRIMARY KEY (shortcode, kakao_place_id)""",
    "raw_s3_keys": """
        kind VARCHAR(10) NOT NULL,
        ident VARCHAR(64) NOT NULL,
        PRIMARY KEY (kind, ident)""",
    "export_meta": """
        k VARCHAR(64) NOT NULL PRIMARY KEY,
        v TEXT""",
}


def literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    text = str(value)
    for old, new in (("\\", "\\\\"), ("'", "\\'"), ("\n", "\\n"), ("\r", "\\r"), ("\x00", "\\0"), ("\x1a", "\\Z")):
        text = text.replace(old, new)
    return "'" + text + "'"


def insert_rows(out, table, columns, rows):
    for start in range(0, len(rows), INSERT_CHUNK):
        chunk = rows[start:start + INSERT_CHUNK]
        values = ",\n".join("(" + ", ".join(literal(row.get(c)) for c in columns) + ")" for row in chunk)
        out.write(f"INSERT INTO {table} ({', '.join(columns)}) VALUES\n{values};\n")


def read_supabase(excluded):
    q = lambda sql: m.query_supabase(PROJECT_REF, sql)
    ts = lambda col: TS.format(col=col)
    real_reels = f"select id from public.reels where user_id not in ({excluded})"
    real_codes = f"select instagram_shortcode from public.reels where user_id not in ({excluded}) and instagram_shortcode is not null"
    data = {}
    data["raw_sb_users"] = q(f"""
        select u.id::text as id, u.email, u.raw_app_meta_data->>'provider' as primary_provider, {ts('u.created_at')} as created_at
        from auth.users u
        where u.id not in ({excluded}) and u.deleted_at is null and coalesce(u.is_anonymous, false) = false""")
    data["raw_sb_identities"] = q(f"""
        select i.user_id::text as user_id, i.provider, i.provider_id, {ts('i.created_at')} as created_at
        from auth.identities i where i.user_id not in ({excluded})""")
    data["raw_sb_profiles"] = q(f"""
        select p.id::text as id, p.nickname, p.avatar_url from public.profiles p where p.id not in ({excluded})""")
    data["raw_sb_reels"] = q(f"""
        select r.id::text as id, r.user_id::text as user_id, r.instagram_url, r.instagram_shortcode as shortcode,
               r.instagram_description as description, r.instagram_author_username as author,
               r.processing_status, r.failure_reason, r.request_id::text as request_id,
               {ts('r.created_at')} as created_at, {ts('r.updated_at')} as updated_at
        from public.reels r where r.user_id not in ({excluded})""")
    data["raw_sb_reel_places"] = q(f"""
        select rp.id::text as id, rp.reel_id::text as reel_id, rp.place_id::text as place_id, rp.position,
               rp.review_status, {ts('rp.created_at')} as created_at, {ts('rp.reviewed_at')} as reviewed_at
        from public.reel_places rp where rp.reel_id in ({real_reels})""")
    data["raw_sb_extractions"] = q(f"""
        select e.id::text as id, e.instagram_shortcode as shortcode, e.processing_status, e.failure_reason,
               case when e.cacheable then 1 else 0 end as cacheable, e.instagram_description as description,
               e.instagram_author_username as author, {ts('e.created_at')} as created_at, {ts('e.updated_at')} as updated_at
        from public.reel_extractions e where e.instagram_shortcode in ({real_codes})""")
    data["raw_sb_extraction_places"] = q(f"""
        select ep.id::text as id, ep.extraction_id::text as extraction_id, ep.place_id::text as place_id, ep.position
        from public.reel_extraction_places ep
        where ep.extraction_id in (select id from public.reel_extractions where instagram_shortcode in ({real_codes}))""")
    data["raw_sb_saved_places"] = q(f"""
        select s.id::text as id, s.user_id::text as user_id, s.place_id::text as place_id,
               {ts('s.created_at')} as created_at, {ts('s.last_saved_at')} as last_saved_at
        from public.saved_places s where s.user_id not in ({excluded})""")
    data["raw_sb_reports"] = q(f"""
        select rr.id::text as id, rr.user_id::text as user_id, rr.reel_id::text as reel_id, {ts('rr.created_at')} as created_at
        from public.reel_reports rr where rr.reel_id in ({real_reels})""")
    data["raw_sb_places"] = q(f"""
        select p.id::text as id, p.kakao_place_id, p.name, p.category, p.road_address, p.address,
               p.latitude::text as latitude, p.longitude::text as longitude, p.telephone, {ts('p.created_at')} as created_at
        from public.places p
        where p.id in (select place_id from public.saved_places where user_id not in ({excluded}))
           or p.id in (select place_id from public.reel_places where reel_id in ({real_reels}))
           or p.id in (select place_id from public.reel_extraction_places where extraction_id in
                       (select id from public.reel_extractions where instagram_shortcode in ({real_codes})))""")
    return data


def read_seed(seed_dir):
    """시드 회차 파일을 읽어 늦은 회차가 이기는 게시물, 장소, 게시물의 장소를 돌려준다."""
    media, places, files = {}, {}, []
    for path in sorted(glob.glob(os.path.join(seed_dir, "zones", "*", "rounds", "*", "seed_data.json"))):
        with open(os.path.join(os.path.dirname(path), "round.json"), encoding="utf-8") as f:
            rank = (json.load(f).get("loaded_at", ""), path)   # 아직 적재하지 않은 회차는 loaded_at이 없거나 비어 있다
        raw = open(path, "rb").read()
        files.append({"path": os.path.relpath(path, seed_dir), "sha256": hashlib.sha256(raw).hexdigest()})
        data = json.loads(raw)
        for reel in data["reels"]:
            if reel["shortcode"] not in media or rank >= media[reel["shortcode"]][0]:
                media[reel["shortcode"]] = (rank, reel)
        for place in data["places"]:
            if place["kakao_place_id"] not in places or rank >= places[place["kakao_place_id"]][0]:
                places[place["kakao_place_id"]] = (rank, place)
    return {k: v for k, (_, v) in media.items()}, {k: v for k, (_, v) in places.items()}, files


def epoch_to_utc(value):
    """시드의 taken_at(유닉스 초)을 UTC 날짜 문자열로 바꾼다."""
    if value in (None, ""):
        return None
    return datetime.datetime.fromtimestamp(float(value), datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")


def place_row(place, source):
    return {
        "kakao_place_id": place["kakao_place_id"], "source": source, "name": place.get("name"),
        "category": place.get("category"), "address": place.get("address"), "road_address": place.get("road_address"),
        "telephone": place.get("telephone"), "latitude": place.get("latitude"), "longitude": place.get("longitude"),
    }


def build_seed_rows(seed_dir):
    media, places, files = read_seed(seed_dir)
    rows = {"raw_sd_media": [], "raw_sd_media_places": [], "raw_sd_places": [], "raw_sd_partial_places": [],
            "raw_sd_partial_new": [], "raw_sd_partial_codes": [], "raw_sd_partial_removed": [], "raw_sd_rdsfailed": []}
    for shortcode, reel in sorted(media.items()):
        rows["raw_sd_media"].append({"shortcode": shortcode, "source": "seed", "caption": reel.get("description"),
                                     "author": reel.get("author_username"), "taken_at": epoch_to_utc(reel.get("taken_at"))})
        for position, kakao_id in enumerate(dict.fromkeys(reel["kakao_place_ids"])):
            rows["raw_sd_media_places"].append({"shortcode": shortcode, "kakao_place_id": kakao_id, "position": position})
    for kakao_id, place in sorted(places.items()):
        rows["raw_sd_places"].append(place_row(place, "seed"))
    known_places = set(places)
    extra = {}
    zone_codes = {}
    # _rdsfailed(2026-10-26)는 운영 RDS에서 실패로 남은 게시물을 seed-data가 앱 2.0.0 기준으로 다시 뽑은 결과다. _usershare처럼
    # 시드 규칙(SEEDED, 성공, 버전 0)으로 넣고, 운영 게시물 번호와 원래 실패 사유를 raw_sd_rdsfailed에 남긴다.
    for zone, source in (("_usershare", "usershare"), ("_userpartial", "userpartial"), ("_rdsfailed", "rdsfailed")):
        path = os.path.join(seed_dir, "zones", zone, "seed_data.json")
        if not os.path.exists(path):
            continue
        raw = open(path, "rb").read()
        files.append({"path": os.path.relpath(path, seed_dir), "sha256": hashlib.sha256(raw).hexdigest()})
        data = json.loads(raw)
        for place in data["places"]:
            if place["kakao_place_id"] not in known_places:
                known_places.add(place["kakao_place_id"])
                rows["raw_sd_places"].append(place_row(place, source))
        for reel in data["reels"]:
            ids = list(dict.fromkeys(reel["kakao_place_ids"]))
            if reel["shortcode"] in media:
                raise SystemExit(f"{zone} 게시물이 시드에도 있습니다: {reel['shortcode']}")
            if reel["shortcode"] in zone_codes:
                raise SystemExit(f"{zone} 게시물이 {zone_codes[reel['shortcode']]}에도 있습니다: {reel['shortcode']}")
            zone_codes[reel["shortcode"]] = zone
            if source in ("usershare", "rdsfailed"):
                rows["raw_sd_media"].append({"shortcode": reel["shortcode"], "source": source, "caption": reel.get("description"),
                                             "author": reel.get("author_username"),
                                             "taken_at": epoch_to_utc(reel.get("taken_at"))})
                target = "raw_sd_media_places"
                if source == "rdsfailed":
                    rows["raw_sd_rdsfailed"].append({"shortcode": reel["shortcode"], "rds_media_id": reel["rds_media_id"],
                                                     "grp": reel["group"], "app_failure_reason": reel.get("app_failure_reason")})
            else:
                # 장소를 모두 뺀 게시물(2026-10-26 DedubjHk7Le)도 seed-data 결과가 있는 게시물로 남겨, 10_build.sql이 Supabase 분석의
                # 장소로 돌아가지 않게 한다. seed-data가 잘못 붙었다고 본 장소는 raw_sd_partial_removed에 따로 둔다.
                target = "raw_sd_partial_places"
                rows["raw_sd_partial_codes"].append({"shortcode": reel["shortcode"]})
                for kakao_id in dict.fromkeys(reel.get("new_place_ids") or []):
                    rows["raw_sd_partial_new"].append({"shortcode": reel["shortcode"], "kakao_place_id": kakao_id})
                for kakao_id in dict.fromkeys(reel.get("removed_place_ids") or []):
                    if kakao_id in ids:
                        raise SystemExit(f"_userpartial {reel['shortcode']}의 뺀 장소가 장소 목록에 남아 있습니다: {kakao_id}")
                    rows["raw_sd_partial_removed"].append({"shortcode": reel["shortcode"], "kakao_place_id": kakao_id})
            for position, kakao_id in enumerate(ids):
                rows[target].append({"shortcode": reel["shortcode"], "kakao_place_id": kakao_id, "position": position})
        extra[source] = len(data["reels"])
    return rows, files, extra


def read_onboarding(ref):
    """Backend의 data-onboarding.sql에서 온보딩 게시물 shortcode와 장소의 카카오 id를 순서대로 읽는다."""
    for path in ONBOARDING_SQL_PATHS:
        result = subprocess.run(["git", "-C", BACKEND_REPO, "show", f"{ref}:{path}"], capture_output=True, text=True)
        if result.returncode == 0:
            break
    else:
        raise SystemExit(f"{ref}의 data-onboarding.sql을 읽지 못했습니다: {result.stderr.strip()[:200]}")
    found = re.search(r"WHERE media\.media_shortcode = '([^']+)'\s+AND places\.kakao_place_id IN \(([^)]*)\)", result.stdout)
    if not found:
        raise SystemExit("data-onboarding.sql에서 온보딩 게시물의 장소 목록을 찾지 못했습니다.")
    ids = re.findall(r"'([0-9]+)'", found.group(2))
    commit = subprocess.run(["git", "-C", BACKEND_REPO, "rev-parse", ref], capture_output=True, text=True).stdout.strip()
    rows = [{"shortcode": found.group(1), "kakao_place_id": kakao_id, "position": position}
            for position, kakao_id in enumerate(dict.fromkeys(ids))]
    return rows, commit


def read_s3_keys(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        key = line.strip()
        if not key.endswith(".webp"):
            continue
        if key.startswith("yeogidam/prod/place-thumbnails/"):
            rows.append({"kind": "place", "ident": key.rsplit("/", 1)[1][:-5]})
        elif key.startswith("yeogidam/prod/instagram-thumbnails/"):
            rows.append({"kind": "cover", "ident": key.rsplit("/", 1)[1][:-5]})
    return list({(r["kind"], r["ident"]): r for r in rows}.values())


def read_supabase_inserts(export_dir):
    """앞선 내보내기 staging.sql의 raw_sb_* INSERT 문을 그대로 읽는다. 표마다 행 수가 그 내보내기의 meta.json과 같아야 한다."""
    with open(os.path.join(export_dir, "meta.json"), encoding="utf-8") as f:
        old_meta = json.load(f)
    expected = {t: n for t, n in json.loads(old_meta["counts"]).items() if t.startswith("raw_sb_")}
    lines, counts, table = [], {}, None
    with open(os.path.join(export_dir, "staging.sql"), encoding="utf-8") as f:
        for line in f:
            if table is None:
                if not line.startswith("INSERT INTO raw_sb_"):
                    continue
                table = line.split()[2]
            else:
                counts[table] = counts.get(table, 0) + 1   # INSERT 다음 줄부터 한 줄이 한 행이다(값 안의 줄바꿈은 \n으로 적혀 있다)
            lines.append(line)
            if line.rstrip("\n").endswith(";"):
                table = None
    if counts != {t: n for t, n in expected.items() if n}:
        raise SystemExit(f"{export_dir}의 Supabase 행 수가 meta.json과 다릅니다: {counts} / {expected}")
    return "".join(lines), expected, old_meta


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-dir", default=SEED_DIR)
    parser.add_argument("--s3-keys", default=os.path.join(ROOT, "work", "upload", "uploaded_keys.txt"))
    parser.add_argument("--out")
    parser.add_argument("--onboarding-ref", default="origin/be-dev", help="온보딩 게시물과 장소를 읽을 Backend 판")
    parser.add_argument("--supabase-from", help="Supabase를 다시 읽지 않고 이 내보내기 폴더의 raw_sb_* 행을 그대로 쓴다")
    args = parser.parse_args()

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = args.out or os.path.join(ROOT, "work", "export", stamp)
    os.makedirs(out_dir, exist_ok=True)
    os.chmod(out_dir, 0o700)

    _, _, _, seed_users = m.read_seed(args.seed_dir)
    if not seed_users or not all(m.UUID.match(u) for u in seed_users):
        raise SystemExit("시드 계정 id를 읽지 못했습니다.")
    excluded = ", ".join(f"'{u}'" for u in sorted(seed_users))
    seed_commit = subprocess.run(["git", "-C", args.seed_dir, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    seed_dirty = subprocess.run(["git", "-C", args.seed_dir, "status", "--porcelain", "zones"], capture_output=True, text=True).stdout.strip() != ""

    seed_rows, seed_files, extra = build_seed_rows(args.seed_dir)
    reused_sql, supabase_counts, supabase_from = "", {}, ""
    if args.supabase_from:
        reused_sql, supabase_counts, old_meta = read_supabase_inserts(args.supabase_from)
        supabase_rows, supabase_from = {}, old_meta["export_stamp"]
        read_started_at, read_finished_at = old_meta["read_started_at"], old_meta["read_finished_at"]
        supabase_note = f"Supabase는 다시 읽지 않고 {supabase_from}의 행을 씀"
        old_files = {f["path"]: f["sha256"] for f in old_meta.get("seed_files", [])}
        for f in seed_files:
            if old_files.get(f["path"]) != f["sha256"]:
                print(f"  {supabase_from} 뒤 {'바뀐' if f['path'] in old_files else '새'} 시드 파일: {f['path']}")
    else:
        read_started = datetime.datetime.now(datetime.timezone.utc)
        supabase_rows = read_supabase(excluded)
        read_finished = datetime.datetime.now(datetime.timezone.utc)
        read_started_at = read_started.strftime("%Y-%m-%d %H:%M:%S.%f")
        read_finished_at = read_finished.strftime("%Y-%m-%d %H:%M:%S.%f")
        supabase_note = f"Supabase 읽기 {(read_finished - read_started).total_seconds():.0f}초"
    s3_rows = read_s3_keys(args.s3_keys)
    onboarding_rows, onboarding_commit = read_onboarding(args.onboarding_ref)

    tables = {**supabase_rows, **seed_rows, "raw_onboarding_places": onboarding_rows, "raw_s3_keys": s3_rows}
    meta = {
        "export_stamp": stamp, "seed_commit": seed_commit, "seed_dirty": seed_dirty,
        "read_started_at": read_started_at, "read_finished_at": read_finished_at, "supabase_from": supabase_from,
        "seed_extra_files": json.dumps(extra), "s3_keys_file": os.path.relpath(args.s3_keys, ROOT),
        "onboarding_ref": f"{args.onboarding_ref} {onboarding_commit[:7]}",
        "counts": json.dumps({**supabase_counts, **{t: len(r) for t, r in tables.items()}}),
    }

    path = os.path.join(out_dir, "staging.sql")
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as out:
        out.write("-- export_data.py가 만든 원본 SQL. 개인정보가 들어 있어 커밋하지 않는다.\n")
        out.write("SET NAMES utf8mb4;\nSET time_zone = '+00:00';\n")
        out.write("SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';\n")
        out.write("CREATE DATABASE IF NOT EXISTS {{STAGE}} CHARACTER SET utf8mb4 COLLATE {{COLLATION}};\nUSE {{STAGE}};\n")
        for table, ddl in RAW_TABLES.items():
            out.write(f"DROP TABLE IF EXISTS {table};\nCREATE TABLE {table} ({ddl}\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE={{{{COLLATION}}}};\n")
        out.write(reused_sql)
        for table, rows in tables.items():
            if not rows:
                continue
            columns = [line.strip().split()[0] for line in RAW_TABLES[table].strip().split("\n")
                       if not line.strip().startswith(("PRIMARY", "KEY", "UNIQUE"))]
            insert_rows(out, table, columns, rows)
        insert_rows(out, "export_meta", ["k", "v"], [{"k": k, "v": v} for k, v in meta.items()])
    with open(os.open(os.path.join(out_dir, "meta.json"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({**meta, "seed_files": seed_files}, f, ensure_ascii=False, indent=1)

    print(f"내보내기 {stamp}: seed {seed_commit[:7]}{' (zones에 커밋하지 않은 변경 있음)' if seed_dirty else ''}, {supabase_note}")
    for table, count in json.loads(meta["counts"]).items():
        print(f"  {table:28s} {count:6d}")
    print(f"결과 {os.path.relpath(path, ROOT)}")


if __name__ == "__main__":
    main()
