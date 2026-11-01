-- 원본 표(raw_*)에서 운영 표 모양의 중간 표(t_*)를 만든다. 결정 1~10의 규칙은 모두 이 파일에 있다.
-- 운영 DB는 읽지도 쓰지도 않으므로 몇 번을 돌려도 된다. 실행 전에 @final을 정한다(0: 본 실행과 첫 보충, 1: 마지막 보충).
-- @final = 0이면 분석 중인 공유는 넣지 않고 다음 실행을 기다리며, 1이면 실패(UNEXPECTED)로 넣는다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};
SET @final = COALESCE(@final, 0);

-- 2026-10-26에 더한 원본 표다. 그 전 내보내기(rehearsal/replay_fix.sh 등)로 돌려도 멈추지 않게 빈 표를 만들어 둔다.
CREATE TABLE IF NOT EXISTS raw_sd_partial_codes (shortcode VARCHAR(64) NOT NULL PRIMARY KEY);
CREATE TABLE IF NOT EXISTS raw_sd_partial_removed
(
    shortcode      VARCHAR(64) NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    PRIMARY KEY (shortcode, kakao_place_id)
);
CREATE TABLE IF NOT EXISTS raw_sd_rdsfailed
(
    shortcode          VARCHAR(64) NOT NULL PRIMARY KEY,
    rds_media_id       BIGINT      NOT NULL,
    grp                VARCHAR(30) NOT NULL,
    app_failure_reason VARCHAR(40)
);

-- 실패 사유: Supabase 사유를 Spring 사유로 바꾼다. 표에 없는 사유와 빈 사유는 UNEXPECTED다.
DROP TABLE IF EXISTS t_reason_map;
CREATE TABLE t_reason_map
(
    src VARCHAR(64) NOT NULL PRIMARY KEY,
    dst VARCHAR(40) NOT NULL
);
INSERT INTO t_reason_map (src, dst)
VALUES ('KAKAO_PLACE_NOT_FOUND', 'PLACE_NOT_MATCHED'),
       ('GEMINI_PLACE_NOT_FOUND', 'PLACE_NOT_EXTRACTED'),
       ('IG_CAPTION_NOT_FOUND', 'CONTENT_UNAVAILABLE'),
       ('IG_FETCH_FAILED', 'CONTENT_UNAVAILABLE');

-- 장소 별칭(2026-10-17 정콩 결정): 1.1.x 온보딩은 온보딩 게시물을 Supabase 분석에 다시 보냈고, 10월 13일 첫 분석이 본문의 "윤숲"을
-- 다른 지점(47375196)으로 찾아 캐시했다. 보관함의 옛 윤숲은 온보딩 게시물 본문의 윤숲 후르츠산도점(1775568752)으로 바꾸고,
-- 두 곳을 모두 보관한 회원은 옛 윤숲만 뺀다.
DROP TABLE IF EXISTS t_place_alias;
CREATE TABLE t_place_alias
(
    old_kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY,
    new_kakao_place_id VARCHAR(64) NOT NULL
);
INSERT INTO t_place_alias (old_kakao_place_id, new_kakao_place_id) VALUES ('47375196', '1775568752');

-- 회원(결정 3): Supabase 사용자 한 명을 회원 하나로 넣는다. 로그인 수단이 둘이면 비우기 전 운영(2.0.0)에서 이미 쓰던 수단
-- (07_snapshot_prewipe.sql의 pw_login_identity)을 먼저 쓰고, 없으면 Supabase가 가입 수단으로 기록한 수단을 쓴다.
-- 나머지 수단은 t_identity_extra에 남긴다. 닉네임이 비면 Spring 기본 닉네임 모양(담이 1000~9999)을 사용자 id로 정해 넣는다.
DROP TABLE IF EXISTS t_members;
CREATE TABLE t_members
(
    src_user_id      CHAR(36)     NOT NULL PRIMARY KEY,
    oauth_provider   VARCHAR(20)  NOT NULL,
    provider_user_id VARCHAR(255) NOT NULL,
    nickname         VARCHAR(255),
    email            VARCHAR(320),
    image_url        VARCHAR(512),
    created_at       DATETIME(6)  NOT NULL,
    UNIQUE KEY uk_t_members_account (oauth_provider, provider_user_id)
);
DROP TABLE IF EXISTS t_identity_ranked;
CREATE TABLE t_identity_ranked
(
    user_id     CHAR(36)     NOT NULL,
    provider    VARCHAR(20)  NOT NULL,
    provider_id VARCHAR(255) NOT NULL,
    rn          INT          NOT NULL,
    PRIMARY KEY (user_id, provider)
);
CREATE TABLE IF NOT EXISTS pw_login_identity
(
    provider    VARCHAR(20)  NOT NULL,
    provider_id VARCHAR(255) NOT NULL,
    PRIMARY KEY (provider, provider_id)
);
INSERT INTO t_identity_ranked (user_id, provider, provider_id, rn)
SELECT i.user_id, UPPER(i.provider), i.provider_id,
       ROW_NUMBER() OVER (PARTITION BY i.user_id
           ORDER BY EXISTS (SELECT 1 FROM pw_login_identity pl WHERE pl.provider = UPPER(i.provider) AND pl.provider_id = i.provider_id) DESC,
                    (i.provider = u.primary_provider) DESC, i.created_at, i.provider)
FROM raw_sb_identities i
JOIN raw_sb_users u ON u.id = i.user_id
WHERE UPPER(i.provider) IN ('KAKAO', 'GOOGLE', 'APPLE');
INSERT INTO t_members (src_user_id, oauth_provider, provider_user_id, nickname, email, image_url, created_at)
SELECT u.id, r.provider, r.provider_id,
       COALESCE(NULLIF(TRIM(p.nickname), ''), CONCAT('담이 ', 1000 + MOD(CRC32(u.id), 9000))),
       NULLIF(u.email, ''),
       CASE WHEN CHAR_LENGTH(p.avatar_url) <= 512 THEN NULLIF(p.avatar_url, '') END,
       u.created_at
FROM raw_sb_users u
JOIN t_identity_ranked r ON r.user_id = u.id AND r.rn = 1
LEFT JOIN raw_sb_profiles p ON p.id = u.id;
DROP TABLE IF EXISTS t_identity_extra;
CREATE TABLE t_identity_extra
(
    src_user_id CHAR(36)     NOT NULL,
    provider    VARCHAR(20)  NOT NULL,
    provider_id VARCHAR(255) NOT NULL,
    PRIMARY KEY (src_user_id, provider)
);
INSERT INTO t_identity_extra (src_user_id, provider, provider_id)
SELECT user_id, provider, provider_id FROM t_identity_ranked WHERE rn > 1;

-- 게시물(결정 1, 2, 7): 로컬 시드와 결정 7 게시물은 SEEDED, 성공, 버전 0이다. 운영 RDS에서 실패로 남은 게시물을
-- seed-data가 다시 뽑은 결과(origin rdsfailed, 2026-10-26 정콩 결정)도 같다.
DROP TABLE IF EXISTS t_media;
CREATE TABLE t_media
(
    shortcode          VARCHAR(64)  NOT NULL PRIMARY KEY,
    origin             VARCHAR(20)  NOT NULL,
    source_type        VARCHAR(20)  NOT NULL,
    extraction_status  VARCHAR(20)  NOT NULL,
    failure_reason     VARCHAR(40),
    extraction_version INT          NOT NULL,
    caption            TEXT,
    author             VARCHAR(100),
    thumbnail_key      VARCHAR(255),
    first_seen_at      DATETIME(6),
    created_at         DATETIME(6),
    emptied            TINYINT      NOT NULL DEFAULT 0
);
INSERT INTO t_media (shortcode, origin, source_type, extraction_status, failure_reason, extraction_version, caption, author,
                     thumbnail_key, first_seen_at)
SELECT s.shortcode, s.source, 'SEEDED', 'SUCCEEDED', NULL, 0, s.caption,
       NULLIF(LOWER(TRIM(LEADING '@' FROM TRIM(s.author))), ''),
       IF(k.ident IS NULL, NULL, CONCAT('yeogidam/prod/instagram-thumbnails/', s.shortcode, '.webp')),
       COALESCE(s.taken_at, (SELECT MIN(r.created_at) FROM raw_sb_reels r WHERE r.shortcode = s.shortcode))
FROM raw_sd_media s
LEFT JOIN raw_s3_keys k ON k.kind = 'cover' AND k.ident = s.shortcode;

-- 실사용자만 공유한 게시물: 성공한 공유나 성공한 분석이 하나라도 있으면 성공이다(일부만 찾은 분석도 성공, 결정 5).
-- 실패면 마지막 실패 공유의 사유를 Spring 사유로 바꾼다. 버전은 1이다(결정 7).
DROP TABLE IF EXISTS t_real_codes;
CREATE TABLE t_real_codes
(
    shortcode          VARCHAR(64) NOT NULL PRIMARY KEY,
    share_ok           TINYINT     NOT NULL,
    ext_ok             TINYINT     NOT NULL,
    all_processing     TINYINT     NOT NULL,
    first_share_at     DATETIME(6),
    last_failed_reason VARCHAR(64),
    best_extraction_id CHAR(36),
    last_ok_reel_id    CHAR(36)
);
INSERT INTO t_real_codes (shortcode, share_ok, ext_ok, all_processing, first_share_at)
SELECT r.shortcode,
       MAX(r.processing_status = 'COMPLETED'),
       EXISTS (SELECT 1 FROM raw_sb_extractions e WHERE e.shortcode = r.shortcode AND e.processing_status = 'COMPLETED'),
       MIN(r.processing_status = 'PROCESSING'),
       MIN(r.created_at)
FROM raw_sb_reels r
WHERE r.shortcode IS NOT NULL
  AND r.shortcode NOT IN (SELECT shortcode FROM raw_sd_media)
GROUP BY r.shortcode;
UPDATE t_real_codes c
SET c.last_failed_reason = (SELECT r.failure_reason FROM raw_sb_reels r
                            WHERE r.shortcode = c.shortcode AND r.processing_status = 'FAILED'
                            ORDER BY r.created_at DESC, r.id LIMIT 1),
    c.best_extraction_id = (SELECT e.id FROM raw_sb_extractions e
                            WHERE e.shortcode = c.shortcode AND e.processing_status = 'COMPLETED'
                            ORDER BY e.cacheable DESC, e.updated_at DESC, e.id LIMIT 1),
    c.last_ok_reel_id    = (SELECT r.id FROM raw_sb_reels r
                            WHERE r.shortcode = c.shortcode AND r.processing_status = 'COMPLETED'
                            ORDER BY r.created_at DESC, r.id LIMIT 1);
INSERT INTO t_media (shortcode, origin, source_type, extraction_status, failure_reason, extraction_version, caption, author,
                     thumbnail_key, first_seen_at)
SELECT c.shortcode, 'extracted', 'EXTRACTED',
       IF(c.share_ok OR c.ext_ok, 'SUCCEEDED', 'FAILED'),
       IF(c.share_ok OR c.ext_ok, NULL,
          COALESCE((SELECT m.dst FROM t_reason_map m WHERE m.src = c.last_failed_reason), 'UNEXPECTED')),
       1,
       COALESCE((SELECT e.description FROM raw_sb_extractions e WHERE e.id = c.best_extraction_id),
                (SELECT r.description FROM raw_sb_reels r WHERE r.shortcode = c.shortcode AND r.description IS NOT NULL
                 ORDER BY r.created_at DESC, r.id LIMIT 1)),
       NULLIF(LEFT(LOWER(TRIM(LEADING '@' FROM TRIM(COALESCE(
           (SELECT e.author FROM raw_sb_extractions e WHERE e.id = c.best_extraction_id),
           (SELECT r.author FROM raw_sb_reels r WHERE r.shortcode = c.shortcode AND r.author IS NOT NULL
            ORDER BY r.created_at DESC, r.id LIMIT 1),
           '')))), 100), ''),
       IF(k.ident IS NULL, NULL, CONCAT('yeogidam/prod/instagram-thumbnails/', c.shortcode, '.webp')),
       c.first_share_at
FROM t_real_codes c
LEFT JOIN raw_s3_keys k ON k.kind = 'cover' AND k.ident = c.shortcode
WHERE NOT (c.all_processing = 1 AND @final = 0);

-- 만든 시각(2026-10-17 정콩 결정): 실사용자 게시물은 첫 공유 시각을 쓴다. 시드 게시물은 원래 만든 시각이 없어 비워 두고,
-- 20_apply.sql이 넣는 시각을 쓴다.
UPDATE t_media SET created_at = first_seen_at WHERE origin = 'extracted';

-- 온보딩 게시물(2026-10-17 정콩 결정)은 Backend의 data-onboarding.sql이 만든 시드 게시물이다. Supabase에서는 실사용자 공유로만
-- 보여서 위에서 실사용자 게시물로 들어가므로 시드 규칙(SEEDED, 성공, 버전 0)으로 바꾼다. 장소는 아래에서 data-onboarding.sql 목록을 쓴다.
UPDATE t_media t
JOIN (SELECT DISTINCT shortcode FROM raw_onboarding_places) o ON o.shortcode = t.shortcode
SET t.origin = 'onboarding', t.source_type = 'SEEDED', t.extraction_status = 'SUCCEEDED', t.failure_reason = NULL,
    t.extraction_version = 0, t.created_at = NULL;

-- 게시물의 장소: 시드와 결정 7은 파일의 순서, 일부만 찾은 게시물은 seed-data 결과가 있으면 그 순서(결정 5),
-- 나머지 성공 게시물은 가장 나은 분석 결과(캐시 가능한 결과, 늦게 고친 결과 순)의 순서다.
-- 분석 기록이 없는 옛 게시물은 마지막 성공 공유의 장소를 쓴다. ord는 운영에 넣는 순서다.
DROP TABLE IF EXISTS t_media_places;
CREATE TABLE t_media_places
(
    shortcode      VARCHAR(64) NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    ord            INT         NOT NULL,
    PRIMARY KEY (shortcode, kakao_place_id),
    KEY (kakao_place_id)
);
INSERT INTO t_media_places (shortcode, kakao_place_id, ord)
SELECT mp.shortcode, mp.kakao_place_id, mp.position
FROM raw_sd_media_places mp
JOIN t_media t ON t.shortcode = mp.shortcode AND t.origin IN ('seed', 'usershare', 'rdsfailed');
INSERT INTO t_media_places (shortcode, kakao_place_id, ord)
SELECT pp.shortcode, pp.kakao_place_id, pp.position
FROM raw_sd_partial_places pp
JOIN t_media t ON t.shortcode = pp.shortcode AND t.origin = 'extracted' AND t.extraction_status = 'SUCCEEDED';
INSERT INTO t_media_places (shortcode, kakao_place_id, ord)
SELECT shortcode, kakao_place_id, ord
FROM (SELECT c.shortcode, p.kakao_place_id, ep.position AS ord,
             ROW_NUMBER() OVER (PARTITION BY c.shortcode, p.kakao_place_id ORDER BY ep.position, ep.id) AS rn
      FROM t_real_codes c
      JOIN t_media t ON t.shortcode = c.shortcode AND t.extraction_status = 'SUCCEEDED'
      JOIN raw_sb_extraction_places ep ON ep.extraction_id = c.best_extraction_id
      JOIN raw_sb_places p ON p.id = ep.place_id
      WHERE p.kakao_place_id IS NOT NULL
        AND c.shortcode NOT IN (SELECT shortcode FROM raw_sd_partial_places UNION SELECT shortcode FROM raw_sd_partial_codes)) ranked
WHERE rn = 1;
INSERT INTO t_media_places (shortcode, kakao_place_id, ord)
SELECT shortcode, kakao_place_id, ord
FROM (SELECT c.shortcode, p.kakao_place_id, rp.position AS ord,
             ROW_NUMBER() OVER (PARTITION BY c.shortcode, p.kakao_place_id ORDER BY rp.position, rp.id) AS rn
      FROM t_real_codes c
      JOIN t_media t ON t.shortcode = c.shortcode AND t.extraction_status = 'SUCCEEDED'
      JOIN raw_sb_reel_places rp ON rp.reel_id = c.last_ok_reel_id
      JOIN raw_sb_places p ON p.id = rp.place_id
      WHERE c.best_extraction_id IS NULL
        AND p.kakao_place_id IS NOT NULL
        AND c.shortcode NOT IN (SELECT shortcode FROM raw_sd_partial_places UNION SELECT shortcode FROM raw_sd_partial_codes)) ranked
WHERE rn = 1;
DELETE mp FROM t_media_places mp JOIN t_media t ON t.shortcode = mp.shortcode AND t.origin = 'onboarding';
INSERT INTO t_media_places (shortcode, kakao_place_id, ord)
SELECT o.shortcode, o.kakao_place_id, o.position
FROM raw_onboarding_places o
JOIN t_media t ON t.shortcode = o.shortcode AND t.origin = 'onboarding';

-- 잘못 붙은 장소(2026-10-26 정콩 결정): seed-data가 1.1.x 앱이 잘못 붙였다고 본 장소를 빼서 장소가 하나도 남지 않은
-- 일부 성공 게시물(해외 박물관 카페에 국내 가게를 붙인 DedubjHk7Le)은 실패(PLACE_NOT_EXTRACTED, 버전 1 그대로)로 바꾼다.
-- 앱 2.0.0이 해외 게시물을 대부분 이 사유로 실패시킨다. 그 게시물의 성공 공유도 아래에서 같은 사유의 실패가 된다.
UPDATE t_media t
SET t.extraction_status = 'FAILED', t.failure_reason = 'PLACE_NOT_EXTRACTED', t.emptied = 1
WHERE t.origin = 'extracted' AND t.extraction_status = 'SUCCEEDED'
  AND t.shortcode IN (SELECT shortcode FROM raw_sd_partial_removed)
  AND NOT EXISTS (SELECT 1 FROM t_media_places mp WHERE mp.shortcode = t.shortcode);

-- 공유(결정 4, 7): Supabase 공유 한 건이 한 행이고 요청 번호는 버린다. 상태는 공유했을 때 값이고,
-- 시드 게시물(결정 7 게시물, 온보딩 게시물 포함)의 공유는 Spring처럼 성공이다(2026-10-17 정콩 결정). 분석 버전은 게시물과 같다.
DROP TABLE IF EXISTS t_shares;
CREATE TABLE t_shares
(
    src_reel_id        CHAR(36)     NOT NULL PRIMARY KEY,
    src_user_id        CHAR(36)     NOT NULL,
    shortcode          VARCHAR(64)  NOT NULL,
    shared_url         VARCHAR(512) NOT NULL,
    created_at         DATETIME(6)  NOT NULL,
    extraction_status  VARCHAR(20)  NOT NULL,
    failure_reason     VARCHAR(40),
    extraction_version INT          NOT NULL,
    KEY (src_user_id),
    KEY (shortcode)
);
INSERT INTO t_shares (src_reel_id, src_user_id, shortcode, shared_url, created_at, extraction_status, failure_reason,
                      extraction_version)
SELECT r.id, r.user_id, r.shortcode,
       IF(CHAR_LENGTH(r.instagram_url) BETWEEN 1 AND 512, r.instagram_url,
          CONCAT('https://www.instagram.com/p/', r.shortcode, '/')),
       r.created_at,
       IF(t.source_type = 'SEEDED' OR (r.processing_status = 'COMPLETED' AND t.emptied = 0), 'SUCCEEDED', 'FAILED'),
       CASE
           WHEN t.source_type = 'SEEDED' OR (r.processing_status = 'COMPLETED' AND t.emptied = 0) THEN NULL
           WHEN r.processing_status = 'COMPLETED' THEN t.failure_reason
           WHEN r.processing_status = 'PROCESSING' THEN 'UNEXPECTED'
           ELSE COALESCE((SELECT m.dst FROM t_reason_map m WHERE m.src = r.failure_reason), 'UNEXPECTED')
           END,
       t.extraction_version
FROM raw_sb_reels r
JOIN t_media t ON t.shortcode = r.shortcode
JOIN t_members mb ON mb.src_user_id = r.user_id
WHERE NOT (r.processing_status = 'PROCESSING' AND t.source_type <> 'SEEDED' AND @final = 0);

-- 성공한 실사용자 게시물의 실패 공유(2026-10-26 정콩 결정): 게시물은 성공인데 그 회원의 공유가 모두 실패라 장소를 받지 못한
-- 공유는 성공으로 바꾸고(버전은 게시물 값 그대로), 아래에서 시드 게시물의 실패 공유처럼 게시물의 장소를 그 회원의 보관에 더하고
-- 공유마다 잇는다. 같은 회원의 성공 공유가 있으면 대기함에서 고를 수 있었으므로 실패 이력으로 둔다(결정 5-2와 같다).
DROP TABLE IF EXISTS t_lone_failed;
CREATE TABLE t_lone_failed (src_reel_id CHAR(36) NOT NULL PRIMARY KEY);
INSERT INTO t_lone_failed (src_reel_id)
SELECT sh.src_reel_id
FROM t_shares sh
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin = 'extracted' AND t.extraction_status = 'SUCCEEDED'
WHERE sh.extraction_status = 'FAILED'
  AND NOT EXISTS (SELECT 1 FROM t_shares ok WHERE ok.src_user_id = sh.src_user_id AND ok.shortcode = sh.shortcode
                                              AND ok.extraction_status = 'SUCCEEDED');
UPDATE t_shares sh JOIN t_lone_failed lf ON lf.src_reel_id = sh.src_reel_id
SET sh.extraction_status = 'SUCCEEDED', sh.failure_reason = NULL;

-- 보관함(결정 7): Supabase 보관을 그대로 옮기고, 결정 7 게시물을 공유한 회원에게 찾은 장소를 더한다.
-- 더하는 보관의 시각은 그 게시물을 마지막으로 공유한 시각이고, 이미 보관한 장소는 그대로 둔다.
DROP TABLE IF EXISTS t_saved;
CREATE TABLE t_saved
(
    src_user_id    CHAR(36)    NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    last_saved_at  DATETIME(6) NOT NULL,
    origin         VARCHAR(20) NOT NULL,
    PRIMARY KEY (src_user_id, kakao_place_id)
);
INSERT INTO t_saved (src_user_id, kakao_place_id, last_saved_at, origin)
SELECT s.user_id, p.kakao_place_id, MAX(COALESCE(s.last_saved_at, s.created_at)), 'supabase'
FROM raw_sb_saved_places s
JOIN raw_sb_places p ON p.id = s.place_id
JOIN t_members mb ON mb.src_user_id = s.user_id
WHERE p.kakao_place_id IS NOT NULL
GROUP BY s.user_id, p.kakao_place_id;
DROP TABLE IF EXISTS t_alias_drop;
CREATE TABLE t_alias_drop
(
    src_user_id    CHAR(36)    NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    PRIMARY KEY (src_user_id, kakao_place_id)
);
INSERT INTO t_alias_drop (src_user_id, kakao_place_id)
SELECT s.src_user_id, s.kakao_place_id
FROM t_saved s
JOIN t_place_alias al ON al.old_kakao_place_id = s.kakao_place_id
JOIN t_saved n ON n.src_user_id = s.src_user_id AND n.kakao_place_id = al.new_kakao_place_id;
DELETE s FROM t_saved s JOIN t_alias_drop d ON d.src_user_id = s.src_user_id AND d.kakao_place_id = s.kakao_place_id;
UPDATE t_saved s JOIN t_place_alias al ON al.old_kakao_place_id = s.kakao_place_id SET s.kakao_place_id = al.new_kakao_place_id;
-- 운영 실패 게시물을 seed-data 결과로 바꾼 게시물(rdsfailed, 2026-10-26 정콩 결정)도 batch 8처럼 같은 규칙으로 더한다.
-- 여기서는 Supabase 공유만 다루고, Spring이 만든 공유의 보관은 25_convert_failed.sql이 넣는다.
INSERT INTO t_saved (src_user_id, kakao_place_id, last_saved_at, origin)
SELECT sh.src_user_id, mp.kakao_place_id, MAX(sh.created_at), IF(MIN(t.origin = 'rdsfailed'), 'rdsfailed', 'decision7')
FROM t_shares sh
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin IN ('usershare', 'rdsfailed')
JOIN t_media_places mp ON mp.shortcode = sh.shortcode
WHERE NOT EXISTS (SELECT 1 FROM t_saved s WHERE s.src_user_id = sh.src_user_id AND s.kakao_place_id = mp.kakao_place_id)
GROUP BY sh.src_user_id, mp.kakao_place_id;

-- 결정 5-1: 일부만 찾은 게시물에서 seed-data가 새로 찾은 장소도 그 게시물을 공유한 회원의 보관함에 더한다(2026-10-17 정콩 결정).
INSERT INTO t_saved (src_user_id, kakao_place_id, last_saved_at, origin)
SELECT sh.src_user_id, pn.kakao_place_id, MAX(sh.created_at), 'decision5'
FROM t_shares sh
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin = 'extracted' AND t.extraction_status = 'SUCCEEDED'
JOIN raw_sd_partial_new pn ON pn.shortcode = sh.shortcode
JOIN t_media_places mp ON mp.shortcode = pn.shortcode AND mp.kakao_place_id = pn.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM t_saved s WHERE s.src_user_id = sh.src_user_id AND s.kakao_place_id = pn.kakao_place_id)
GROUP BY sh.src_user_id, pn.kakao_place_id;

-- 시드 게시물의 실패 공유(2026-10-17 정콩 결정): Supabase에서 실패했지만 지금은 시드라서 장소가 있는 게시물이다. 그 게시물을
-- 성공적으로 공유한 적이 없는 회원에게는 결정 7처럼 장소를 더하고, 성공 공유가 있는 회원은 대기함에서 고를 수 있었으므로
-- 결정 5-2대로 더하지 않는다.
INSERT INTO t_saved (src_user_id, kakao_place_id, last_saved_at, origin)
SELECT sh.src_user_id, mp.kakao_place_id, MAX(sh.created_at), 'seedfail'
FROM t_shares sh
JOIN raw_sb_reels r ON r.id = sh.src_reel_id AND r.processing_status <> 'COMPLETED'
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin = 'seed'
JOIN t_media_places mp ON mp.shortcode = sh.shortcode
WHERE NOT EXISTS (SELECT 1 FROM raw_sb_reels ok WHERE ok.user_id = sh.src_user_id AND ok.shortcode = sh.shortcode
                                                  AND ok.processing_status = 'COMPLETED')
  AND NOT EXISTS (SELECT 1 FROM t_saved s WHERE s.src_user_id = sh.src_user_id AND s.kakao_place_id = mp.kakao_place_id)
GROUP BY sh.src_user_id, mp.kakao_place_id;

-- 성공으로 바꾼 실사용자 게시물의 실패 공유(t_lone_failed)도 게시물의 장소를 그 회원의 보관에 더한다.
INSERT INTO t_saved (src_user_id, kakao_place_id, last_saved_at, origin)
SELECT sh.src_user_id, mp.kakao_place_id, MAX(sh.created_at), 'lonefail'
FROM t_shares sh
JOIN t_lone_failed lf ON lf.src_reel_id = sh.src_reel_id
JOIN t_media_places mp ON mp.shortcode = sh.shortcode
WHERE NOT EXISTS (SELECT 1 FROM t_saved s WHERE s.src_user_id = sh.src_user_id AND s.kakao_place_id = mp.kakao_place_id)
GROUP BY sh.src_user_id, mp.kakao_place_id;

-- 보관과 공유 연결(결정 5, 7): 공유에서 나온 장소가 Supabase 보관함에 남아 있으면 대기함 상태가 저장함이든 대기든 잇고,
-- 버린 장소는 잇지 않는다. 결정 7 공유는 찾은 장소마다 잇는다.
DROP TABLE IF EXISTS t_links;
CREATE TABLE t_links
(
    src_reel_id    CHAR(36)    NOT NULL,
    src_user_id    CHAR(36)    NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    created_at     DATETIME(6) NOT NULL,
    origin         VARCHAR(20) NOT NULL,
    PRIMARY KEY (src_reel_id, kakao_place_id)
);
INSERT INTO t_links (src_reel_id, src_user_id, kakao_place_id, created_at, origin)
SELECT src_reel_id, src_user_id, kakao_place_id, created_at, 'supabase'
FROM (SELECT sh.src_reel_id, sh.src_user_id, COALESCE(al.new_kakao_place_id, p.kakao_place_id) AS kakao_place_id,
             COALESCE(rp.reviewed_at, rp.created_at, sh.created_at) AS created_at,
             ROW_NUMBER() OVER (PARTITION BY sh.src_reel_id, COALESCE(al.new_kakao_place_id, p.kakao_place_id)
                                ORDER BY rp.created_at, rp.id) AS rn
      FROM raw_sb_reel_places rp
      JOIN t_shares sh ON sh.src_reel_id = rp.reel_id
      JOIN raw_sb_places p ON p.id = rp.place_id
      LEFT JOIN t_place_alias al ON al.old_kakao_place_id = p.kakao_place_id
      JOIN t_saved sv ON sv.src_user_id = sh.src_user_id AND sv.kakao_place_id = COALESCE(al.new_kakao_place_id, p.kakao_place_id)
                     AND sv.origin = 'supabase'
      WHERE rp.review_status IN ('SAVED', 'PENDING')) ranked
WHERE rn = 1;
INSERT INTO t_links (src_reel_id, src_user_id, kakao_place_id, created_at, origin)
SELECT sh.src_reel_id, sh.src_user_id, mp.kakao_place_id, sh.created_at, IF(t.origin = 'rdsfailed', 'rdsfailed', 'decision7')
FROM t_shares sh
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin IN ('usershare', 'rdsfailed')
JOIN t_media_places mp ON mp.shortcode = sh.shortcode
WHERE NOT EXISTS (SELECT 1 FROM t_links l WHERE l.src_reel_id = sh.src_reel_id AND l.kakao_place_id = mp.kakao_place_id);

INSERT INTO t_links (src_reel_id, src_user_id, kakao_place_id, created_at, origin)
SELECT sh.src_reel_id, sh.src_user_id, pn.kakao_place_id, sh.created_at, 'decision5'
FROM t_shares sh
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin = 'extracted' AND t.extraction_status = 'SUCCEEDED'
JOIN raw_sd_partial_new pn ON pn.shortcode = sh.shortcode
JOIN t_media_places mp ON mp.shortcode = pn.shortcode AND mp.kakao_place_id = pn.kakao_place_id
JOIN t_saved sv ON sv.src_user_id = sh.src_user_id AND sv.kakao_place_id = pn.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM t_links l WHERE l.src_reel_id = sh.src_reel_id AND l.kakao_place_id = pn.kakao_place_id);

-- 시드 게시물의 실패 공유는 성공이 되었으므로, 회원이 보관한 그 게시물의 장소마다 잇는다(2026-10-17 정콩 결정).
INSERT INTO t_links (src_reel_id, src_user_id, kakao_place_id, created_at, origin)
SELECT sh.src_reel_id, sh.src_user_id, mp.kakao_place_id, sh.created_at, 'seedfail'
FROM t_shares sh
JOIN raw_sb_reels r ON r.id = sh.src_reel_id AND r.processing_status <> 'COMPLETED'
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin = 'seed'
JOIN t_media_places mp ON mp.shortcode = sh.shortcode
JOIN t_saved sv ON sv.src_user_id = sh.src_user_id AND sv.kakao_place_id = mp.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM t_links l WHERE l.src_reel_id = sh.src_reel_id AND l.kakao_place_id = mp.kakao_place_id);

-- 성공으로 바꾼 실사용자 게시물의 실패 공유(2026-10-26)는 회원이 보관한 그 게시물의 장소마다 잇는다.
INSERT INTO t_links (src_reel_id, src_user_id, kakao_place_id, created_at, origin)
SELECT sh.src_reel_id, sh.src_user_id, mp.kakao_place_id, sh.created_at, 'lonefail'
FROM t_shares sh
JOIN t_lone_failed lf ON lf.src_reel_id = sh.src_reel_id
JOIN t_media_places mp ON mp.shortcode = sh.shortcode
JOIN t_saved sv ON sv.src_user_id = sh.src_user_id AND sv.kakao_place_id = mp.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM t_links l WHERE l.src_reel_id = sh.src_reel_id AND l.kakao_place_id = mp.kakao_place_id);

-- 온보딩 공유(2026-10-17 정콩 결정): Spring 온보딩 이관(#295)처럼, 회원이 보관한 온보딩 장소를 그 회원의 온보딩 공유에 잇는다.
-- 1.1.x 온보딩은 공유의 장소 기록 없이 보관만 만들어서 위 규칙으로는 연결이 생기지 않는다.
INSERT INTO t_links (src_reel_id, src_user_id, kakao_place_id, created_at, origin)
SELECT sh.src_reel_id, sh.src_user_id, mp.kakao_place_id, sh.created_at, 'onboarding'
FROM t_shares sh
JOIN t_media t ON t.shortcode = sh.shortcode AND t.origin = 'onboarding'
JOIN t_media_places mp ON mp.shortcode = sh.shortcode
JOIN t_saved sv ON sv.src_user_id = sh.src_user_id AND sv.kakao_place_id = mp.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM t_links l WHERE l.src_reel_id = sh.src_reel_id AND l.kakao_place_id = mp.kakao_place_id);

-- 잘못 붙은 장소(2026-10-26 정콩 결정): 그 게시물의 공유에는 잇지 않고, 그 게시물을 공유한 회원의 보관은 다른 공유와
-- 이어져 있지 않으면 넣지 않는다. 운영에서 이미 지웠거나(70, 71 SQL) 이번 실행으로 지워지므로 다음 실행에서도 되살아나지 않는다.
DELETE l FROM t_links l
JOIN t_shares sh ON sh.src_reel_id = l.src_reel_id
JOIN raw_sd_partial_removed rm ON rm.shortcode = sh.shortcode AND rm.kakao_place_id = l.kakao_place_id;
DELETE s FROM t_saved s
JOIN (SELECT DISTINCT sh.src_user_id, rm.kakao_place_id
      FROM t_shares sh
      JOIN raw_sd_partial_removed rm ON rm.shortcode = sh.shortcode) d
    ON d.src_user_id = s.src_user_id AND d.kakao_place_id = s.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM t_links l WHERE l.src_user_id = s.src_user_id AND l.kakao_place_id = s.kakao_place_id);

-- 제보: 공유 하나에 하나다.
DROP TABLE IF EXISTS t_reports;
CREATE TABLE t_reports
(
    src_reel_id CHAR(36)    NOT NULL PRIMARY KEY,
    created_at  DATETIME(6) NOT NULL
);
INSERT INTO t_reports (src_reel_id, created_at)
SELECT rr.reel_id, MIN(COALESCE(rr.created_at, sh.created_at))
FROM raw_sb_reports rr
JOIN t_shares sh ON sh.src_reel_id = rr.reel_id
GROUP BY rr.reel_id;

-- 장소(결정 2, 6): 게시물의 장소와 보관함이 가리키는 장소만 넣는다. 시드나 seed-data 결과에 있는 장소는 그 값만 쓰고,
-- 없으면 Supabase의 마지막 값을 쓴다. 썸네일은 카카오 사진이 S3에 있으면 KAKAO, 없으면 처음 연결된 게시물 표지를 INSTAGRAM으로 쓴다.
DROP TABLE IF EXISTS t_place_ids;
CREATE TABLE t_place_ids
(
    kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY
);
INSERT INTO t_place_ids (kakao_place_id) SELECT DISTINCT kakao_place_id FROM t_media_places;
INSERT INTO t_place_ids (kakao_place_id)
SELECT DISTINCT s.kakao_place_id FROM t_saved s
WHERE NOT EXISTS (SELECT 1 FROM t_place_ids i WHERE i.kakao_place_id = s.kakao_place_id);
DROP TABLE IF EXISTS t_places;
CREATE TABLE t_places
(
    kakao_place_id   VARCHAR(64)     NOT NULL PRIMARY KEY,
    origin           VARCHAR(20)     NOT NULL,
    name             VARCHAR(255),
    category         VARCHAR(100),
    land_lot_address VARCHAR(255),
    road_address     VARCHAR(255),
    latitude         DECIMAL(13, 10),
    longitude        DECIMAL(13, 10),
    kakao_place_url  VARCHAR(512),
    telephone        VARCHAR(30),
    thumbnail_key    VARCHAR(255),
    thumbnail_source VARCHAR(30),
    created_at       DATETIME(6)
);
DROP TABLE IF EXISTS t_sb_place_latest;
CREATE TABLE t_sb_place_latest
(
    kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY,
    id             CHAR(36)    NOT NULL
);
INSERT INTO t_sb_place_latest (kakao_place_id, id)
SELECT kakao_place_id, id
FROM (SELECT kakao_place_id, id, ROW_NUMBER() OVER (PARTITION BY kakao_place_id ORDER BY created_at DESC, id) AS rn
      FROM raw_sb_places WHERE kakao_place_id IS NOT NULL) ranked
WHERE rn = 1;
INSERT INTO t_places (kakao_place_id, origin, name, category, land_lot_address, road_address, latitude, longitude,
                      kakao_place_url, telephone)
SELECT i.kakao_place_id,
       COALESCE(sd.source, 'supabase'),
       IF(sd.kakao_place_id IS NOT NULL, sd.name, sb.name),
       LEFT(IF(sd.kakao_place_id IS NOT NULL, sd.category, sb.category), 100),
       IF(sd.kakao_place_id IS NOT NULL,
          COALESCE(NULLIF(sd.address, ''), NULLIF(sd.road_address, ''), ''),
          COALESCE(NULLIF(sb.address, ''), NULLIF(sb.road_address, ''), '')),
       NULLIF(IF(sd.kakao_place_id IS NOT NULL, sd.road_address, sb.road_address), ''),
       IF(sd.kakao_place_id IS NOT NULL, sd.latitude, sb.latitude),
       IF(sd.kakao_place_id IS NOT NULL, sd.longitude, sb.longitude),
       CONCAT('https://place.map.kakao.com/', i.kakao_place_id),
       NULLIF(LEFT(IF(sd.kakao_place_id IS NOT NULL, sd.telephone, sb.telephone), 30), '')
FROM t_place_ids i
LEFT JOIN raw_sd_places sd ON sd.kakao_place_id = i.kakao_place_id
LEFT JOIN t_sb_place_latest sl ON sl.kakao_place_id = i.kakao_place_id
LEFT JOIN raw_sb_places sb ON sb.id = sl.id;
UPDATE t_places tp
JOIN raw_s3_keys k ON k.kind = 'place' AND k.ident = tp.kakao_place_id
SET tp.thumbnail_key    = CONCAT('yeogidam/prod/place-thumbnails/', tp.kakao_place_id, '.webp'),
    tp.thumbnail_source = 'KAKAO';
UPDATE t_places tp
JOIN (SELECT mp.kakao_place_id, t.thumbnail_key,
             ROW_NUMBER() OVER (PARTITION BY mp.kakao_place_id
                 ORDER BY t.first_seen_at IS NULL, t.first_seen_at, t.shortcode) AS rn
      FROM t_media_places mp
      JOIN t_media t ON t.shortcode = mp.shortcode
      WHERE t.thumbnail_key IS NOT NULL) first_cover
    ON first_cover.kakao_place_id = tp.kakao_place_id AND first_cover.rn = 1
SET tp.thumbnail_key    = first_cover.thumbnail_key,
    tp.thumbnail_source = 'INSTAGRAM'
WHERE tp.thumbnail_key IS NULL;
UPDATE t_places tp
JOIN (SELECT l.kakao_place_id, t.thumbnail_key,
             ROW_NUMBER() OVER (PARTITION BY l.kakao_place_id ORDER BY sh.created_at, sh.src_reel_id) AS rn
      FROM t_links l
      JOIN t_shares sh ON sh.src_reel_id = l.src_reel_id
      JOIN t_media t ON t.shortcode = sh.shortcode
      WHERE t.thumbnail_key IS NOT NULL) linked_cover
    ON linked_cover.kakao_place_id = tp.kakao_place_id AND linked_cover.rn = 1
SET tp.thumbnail_key    = linked_cover.thumbnail_key,
    tp.thumbnail_source = 'INSTAGRAM'
WHERE tp.thumbnail_key IS NULL;

-- 만든 시각(2026-10-17 정콩 결정): 실사용자 공유가 찾은 장소는 그 장소를 찾은 공유 가운데 가장 이른 공유 시각을 쓴다.
-- 실사용자 게시물의 장소도 그 게시물의 첫 공유 시각으로 본다. 시드에만 있는 장소는 비워 두고 20_apply.sql이 넣는 시각을 쓴다.
UPDATE t_places tp
JOIN (SELECT kakao_place_id, MIN(found_at) AS found_at
      FROM (SELECT p.kakao_place_id, r.created_at AS found_at
            FROM raw_sb_reel_places rp
            JOIN raw_sb_reels r ON r.id = rp.reel_id
            JOIN t_members mb ON mb.src_user_id = r.user_id
            JOIN raw_sb_places p ON p.id = rp.place_id
            WHERE p.kakao_place_id IS NOT NULL
            UNION ALL
            SELECT mp.kakao_place_id, t.created_at
            FROM t_media_places mp
            JOIN t_media t ON t.shortcode = mp.shortcode
            WHERE t.created_at IS NOT NULL) found_rows
      GROUP BY kakao_place_id) found ON found.kakao_place_id = tp.kakao_place_id
SET tp.created_at = found.found_at;
-- 한 번 정한 장소 시각은 고정한다. Supabase 맞추기(결정 15)가 공유에 장소 기록을 더해도 시각이 바뀌지 않게,
-- 20_apply.sql이 처음 넣을 때 기록한 mg_place_found_at 값을 그대로 쓴다.
CREATE TABLE IF NOT EXISTS mg_place_found_at
(
    kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY,
    found_at       DATETIME(6),
    batch_id       INT         NOT NULL
);
UPDATE t_places tp JOIN mg_place_found_at f ON f.kakao_place_id = tp.kakao_place_id SET tp.created_at = f.found_at;

-- 넣기 전에 막아야 할 모양을 센다. 0이 아닌 줄이 있으면 20_apply.sql이 멈춘다.
DROP TABLE IF EXISTS t_problems;
CREATE TABLE t_problems
(
    name VARCHAR(80) NOT NULL PRIMARY KEY,
    n    INT         NOT NULL
);
INSERT INTO t_problems (name, n)
SELECT 'place_without_name_or_coordinates', COUNT(*) FROM t_places WHERE name IS NULL OR latitude IS NULL OR longitude IS NULL
UNION ALL
SELECT 'member_without_identity', COUNT(*) FROM raw_sb_users u WHERE NOT EXISTS (SELECT 1 FROM t_members t WHERE t.src_user_id = u.id)
UNION ALL
SELECT 'share_duplicate_natural_key', COUNT(*) FROM (SELECT src_user_id, shortcode, created_at FROM t_shares
                                                     GROUP BY src_user_id, shortcode, created_at HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'share_without_media_or_member', COUNT(*) FROM raw_sb_reels r
WHERE r.shortcode IS NOT NULL AND r.processing_status <> 'PROCESSING'
  AND NOT EXISTS (SELECT 1 FROM t_shares s WHERE s.src_reel_id = r.id)
UNION ALL
SELECT 'link_without_saved', COUNT(*) FROM t_links l
WHERE NOT EXISTS (SELECT 1 FROM t_saved s WHERE s.src_user_id = l.src_user_id AND s.kakao_place_id = l.kakao_place_id)
UNION ALL
SELECT 'seeded_media_not_succeeded', COUNT(*) FROM t_media WHERE source_type = 'SEEDED' AND (extraction_status <> 'SUCCEEDED' OR failure_reason IS NOT NULL)
UNION ALL
SELECT 'alias_old_place_left', (SELECT COUNT(*) FROM t_saved s JOIN t_place_alias al ON al.old_kakao_place_id = s.kakao_place_id)
                             + (SELECT COUNT(*) FROM t_links l JOIN t_place_alias al ON al.old_kakao_place_id = l.kakao_place_id)
                             + (SELECT COUNT(*) FROM t_media_places mp JOIN t_place_alias al ON al.old_kakao_place_id = mp.kakao_place_id)
UNION ALL
SELECT 'removed_place_left', (SELECT COUNT(*) FROM t_media_places mp
                              JOIN raw_sd_partial_removed rm ON rm.shortcode = mp.shortcode AND rm.kakao_place_id = mp.kakao_place_id)
                           + (SELECT COUNT(*) FROM t_links l JOIN t_shares sh ON sh.src_reel_id = l.src_reel_id
                              JOIN raw_sd_partial_removed rm ON rm.shortcode = sh.shortcode AND rm.kakao_place_id = l.kakao_place_id)
UNION ALL
SELECT 'rdsfailed_without_places', (SELECT COUNT(*) FROM t_media t WHERE t.origin = 'rdsfailed'
                                    AND NOT EXISTS (SELECT 1 FROM t_media_places mp WHERE mp.shortcode = t.shortcode));

SELECT 't_members' AS t, COUNT(*) AS n FROM t_members
UNION ALL SELECT 't_identity_extra', COUNT(*) FROM t_identity_extra
UNION ALL SELECT 't_media', COUNT(*) FROM t_media
UNION ALL SELECT 't_media_places', COUNT(*) FROM t_media_places
UNION ALL SELECT 't_places', COUNT(*) FROM t_places
UNION ALL SELECT 't_shares', COUNT(*) FROM t_shares
UNION ALL SELECT 't_saved', COUNT(*) FROM t_saved
UNION ALL SELECT 't_links', COUNT(*) FROM t_links
UNION ALL SELECT 't_reports', COUNT(*) FROM t_reports;
SELECT name, n FROM t_problems WHERE n > 0;
