-- 운영 실패 게시물을 seed-data가 찾은 장소로 채우는 batch 하나를 만든다(2026-11-01 정콩 결정: 데이터 클렌징으로 운영에 넣는 일은
-- 게시물 수와 상관없이 한 번에 batch 하나로 넣고, batch 번호로 무엇을 넣었는지 팀이 함께 관리한다).
-- 직접 돌리지 않고 batch/make_batch.py로 만든다. 스크립트가 맨 앞에 연결 콜레이션과 @seed_commit, @note를 붙이고, 아래 다섯 절을
-- 이어 붙이며, check 절과 apply 절은 게시물마다 @shortcode와 @media_id를 앞에 붙여 되풀이한다. PLACE_ROWS 자리에는 seed 파일의
-- 장소를 게시물마다 순서대로 채운다.
-- 20_apply.sql과 25_convert_failed.sql이 하는 일을 이 게시물들에 대해 하고, 같은 기록(mg_batch, map_place, map_media,
-- mg_place_found_at, mg_conv_*)을 남겨 40_rollback.sql(@batch = 이 batch)로 되돌릴 수 있다.
--
-- 규칙은 25_convert_failed.sql과 같다.
-- - 게시물은 SEEDED, 성공, 버전 0이다. 캡션, 작성자, 표지는 운영 값을 그대로 두고(Spring이 메타데이터를
--   먼저 저장한다), 캡션과 작성자가 비어 있으면 seed 값으로 채운다(2026-12-26, 앱은 캡션 없는 게시물을 「저장한 콘텐츠」로 보여 준다).
--   빈 표지는 make_cover_fix.py가 S3에 올린 뒤 채운다.
-- - 장소가 운영에 없으면 넣고, 만든 시각은 그 게시물의 첫 공유 시각(공유가 없으면 게시물 시각)이다. 사진은 앱처럼
--   카카오 대표 사진(KAKAO, make_place_photos.py)을 먼저 쓰고 없으면 게시물 표지(INSTAGRAM)를 쓴다. 운영에 이미 있으면 그 행을 쓴다.
-- - 장소는 Flyway V7의 지도 제공자와 제공자 장소 ID(map_provider, external_place_id)로 찾는다. 카카오 장소는 'KAKAO'와 카카오
--   ID이고, 새 장소에는 나라(country_code 'KR')와 kakao_place_id도 채우며, contract 버전이 kakao_place_id 컬럼을 지울 때 넣는
--   컬럼에서도 뺀다.
-- - 해외 장소(2026-11-19 정콩 지시 「구글 Places API로 못 찾으면 웹에서 검색하든지 해서 찾아내」)는 'GOOGLE'과 Places API 장소
--   ID로 찾고, 새 장소는 앱이 넣는 Google 장소처럼 kakao_place_id, 카카오 주소, 전화번호, 영업시간, 메뉴 없이 Places API 값으로
--   넣는다. 작업용 DB의 map_place와 mg_place_found_at은 카카오 ID 칸(kakao_place_id)을 장소 키로 쓰므로, Google 장소는
--   'GOOGLE:<장소 ID>'를 키로 넣는다(카카오 장소는 그대로 카카오 ID).
-- - 영업시간과 메뉴(Flyway V6의 opening_hours, menus)는 seed 값을 새 장소에 넣고, 운영에 있던 장소는 컬럼이 비어 있을 때만
--   채운다(2026-11-07 정콩 결정). 채운 값은 mg_conv_place_info에 남겨 40_rollback.sql이 지금 값이 그대로일 때만 비운다.
-- - 게시물의 장소는 seed 순서대로 넣는다.
-- - 게시물의 실패 공유는 모두 성공과 버전 0이고, 공유한 회원의 보관함에 장소를 모두 넣고(이미 있으면 그대로) 공유마다 잇는다.
--   보관 시각은 그 회원이 그 게시물을 마지막으로 공유한 시각이다.
-- - 회원이 보관함에서 지운 게시글의 공유(Flyway V5의 deleted_at이 있는 공유)는 앱이 추출을 마칠 때처럼 상태만 성공으로 바꾸고,
--   보관과 연결은 지우지 않은 공유로만 넣는다.
-- 모든 게시물의 확인이 끝나기 전에는 쓰지 않고, 쓰기는 트랜잭션 하나다. 다시 돌리면 게시물이 실패가 아니어서 첫 확인에서 멈춘다.
-- 넣었는지는 ROW_COUNT()로 보지 않는다(--show-warnings가 SHOW WARNINGS를 끼워 -1이 된다). 임시 테이블은 한 쿼리에서 두 번 읽지 않는다.

-- ==== head ====
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};
SET @seed_commit = NULLIF(@seed_commit, '');

DROP TEMPORARY TABLE IF EXISTS fo_all;
CREATE TEMPORARY TABLE fo_all
(
    media_id          BIGINT          NOT NULL,
    ord               INT             NOT NULL,
    place_key         VARCHAR(64)     NOT NULL,
    map_provider      VARCHAR(20)     NOT NULL,
    external_place_id VARCHAR(255)    NOT NULL,
    country_code      CHAR(2)         NOT NULL,
    expected_place_id BIGINT,
    name             VARCHAR(255)    NOT NULL,
    category         VARCHAR(100),
    land_lot_address VARCHAR(255)    NOT NULL,
    road_address     VARCHAR(255),
    latitude         DECIMAL(13, 10) NOT NULL,
    longitude        DECIMAL(13, 10) NOT NULL,
    kakao_place_url  VARCHAR(2048),
    telephone        VARCHAR(30),
    opening_hours    JSON,
    menus            JSON,
    thumbnail_key    VARCHAR(255),
    PRIMARY KEY (media_id, ord),
    UNIQUE KEY (media_id, place_key)
);
INSERT INTO fo_all (media_id, ord, place_key, map_provider, external_place_id, country_code, expected_place_id, name, category,
                    land_lot_address, road_address, latitude, longitude, kakao_place_url, telephone, opening_hours, menus,
                    thumbnail_key)
VALUES
{{PLACE_ROWS}};
DROP TEMPORARY TABLE IF EXISTS fo_places;
CREATE TEMPORARY TABLE fo_places
(
    ord               INT             NOT NULL PRIMARY KEY,
    place_key         VARCHAR(64)     NOT NULL UNIQUE,
    map_provider      VARCHAR(20)     NOT NULL,
    external_place_id VARCHAR(255)    NOT NULL,
    country_code      CHAR(2)         NOT NULL,
    name             VARCHAR(255)    NOT NULL,
    category         VARCHAR(100),
    land_lot_address VARCHAR(255)    NOT NULL,
    road_address     VARCHAR(255),
    latitude         DECIMAL(13, 10) NOT NULL,
    longitude        DECIMAL(13, 10) NOT NULL,
    kakao_place_url  VARCHAR(2048),
    telephone        VARCHAR(30),
    opening_hours    JSON,
    menus            JSON,
    thumbnail_key    VARCHAR(255),
    existed          TINYINT         NOT NULL DEFAULT 0,
    place_id         BIGINT
);

SELECT IF(@note IS NOT NULL AND (SELECT COUNT(*) FROM fo_all) > 0, 'ok',
          (SELECT 'stop' UNION SELECT 'set note and places')) AS assert_variables;
SELECT IF((SELECT finished_at IS NOT NULL FROM mg_batch WHERE id = (SELECT MAX(id) FROM mg_batch)), 'ok',
          (SELECT 'stop' UNION SELECT 'last batch not finished')) AS assert_last_batch;
SELECT IF((SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = '{{TARGET}}'
             AND ((table_name = 'shared_media' AND column_name = 'deleted_at')
               OR (table_name = 'places' AND column_name IN ('opening_hours', 'menus')))) = 3, 'ok',
          (SELECT 'stop' UNION SELECT 'target has no V5 and V6 columns')) AS assert_v5_v6_columns;
SELECT IF((SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = '{{TARGET}}' AND table_name = 'places'
             AND column_name IN ('map_provider', 'external_place_id', 'country_code')) = 3, 'ok',
          (SELECT 'stop' UNION SELECT 'target has no V7 place key columns')) AS assert_v7_columns;
-- 장소 키는 카카오 ID이거나 'GOOGLE:<장소 ID>'이고 카카오 장소는 나라 KR이어야 하며, 운영에 있다고 본 Google 장소는 그
-- 장소여야 한다. fo_all은 임시 테이블이라 둘을 따로 본다.
SELECT IF(NOT EXISTS (SELECT 1 FROM fo_all
                      WHERE NOT ((map_provider = 'KAKAO' AND country_code = 'KR' AND place_key = external_place_id)
                                 OR (map_provider = 'GOOGLE' AND place_key = CONCAT('GOOGLE:', external_place_id)))), 'ok',
          (SELECT 'stop' UNION SELECT 'place key or provider is wrong')) AS assert_place_keys;
SELECT IF(NOT EXISTS (SELECT 1 FROM fo_all f
                      WHERE f.expected_place_id IS NOT NULL
                        AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.places p
                                        WHERE p.id = f.expected_place_id AND p.map_provider = f.map_provider
                                          AND p.external_place_id = f.external_place_id)), 'ok',
          (SELECT 'stop' UNION SELECT 'expected place differs')) AS assert_expected_places;

-- ==== check ====
SELECT @shortcode AS checking, @media_id AS media_id,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media WHERE media_id = @media_id AND deleted_at IS NOT NULL) AS deleted_shares;
SELECT IF(EXISTS (SELECT 1 FROM {{TARGET}}.media WHERE id = @media_id AND media_shortcode = @shortcode
                                                   AND extraction_status = 'FAILED'), 'ok',
          (SELECT 'stop' UNION SELECT 'media is not this failed shortcode')) AS assert_media;
SELECT IF(NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places WHERE media_id = @media_id), 'ok',
          (SELECT 'stop' UNION SELECT 'media already has places')) AS assert_no_places;
SELECT IF(NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media WHERE media_id = @media_id AND extraction_status = 'EXTRACTING'), 'ok',
          (SELECT 'stop' UNION SELECT 'share is extracting again')) AS assert_not_extracting;
SELECT IF(EXISTS (SELECT 1 FROM fo_all WHERE media_id = @media_id), 'ok',
          (SELECT 'stop' UNION SELECT 'no places for this media')) AS assert_has_places;

-- ==== begin ====
CREATE TABLE IF NOT EXISTS mg_conv_media
(
    batch_id          INT          NOT NULL,
    media_id          BIGINT       NOT NULL,
    old_status        VARCHAR(20)  NOT NULL,
    old_reason        VARCHAR(40),
    old_version       INT          NOT NULL,
    old_source_type   VARCHAR(20)  NOT NULL,
    old_caption       TEXT,
    old_author        VARCHAR(100),
    old_thumbnail_key VARCHAR(255),
    PRIMARY KEY (batch_id, media_id)
);
CREATE TABLE IF NOT EXISTS mg_conv_share
(
    batch_id        INT         NOT NULL,
    shared_media_id BIGINT      NOT NULL,
    old_status      VARCHAR(20) NOT NULL,
    old_reason      VARCHAR(40),
    old_version     INT         NOT NULL,
    PRIMARY KEY (batch_id, shared_media_id)
);
CREATE TABLE IF NOT EXISTS mg_conv_row
(
    batch_id   INT         NOT NULL,
    table_name VARCHAR(40) NOT NULL,
    row_id     BIGINT      NOT NULL,
    PRIMARY KEY (batch_id, table_name, row_id)
);
CREATE TABLE IF NOT EXISTS mg_place_found_at
(
    kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY,
    found_at       DATETIME(6),
    batch_id       INT         NOT NULL
);
CREATE TABLE IF NOT EXISTS mg_conv_place_info
(
    batch_id      INT    NOT NULL,
    place_id      BIGINT NOT NULL,
    opening_hours JSON,
    menus         JSON,
    PRIMARY KEY (batch_id, place_id)
);

START TRANSACTION;
INSERT INTO mg_batch (kind, final, export_stamp, seed_commit, read_started_at, note)
VALUES ('delta', 1, NULL, @seed_commit, NULL, @note);
SET @b = LAST_INSERT_ID();
SET @places_new = 0;
SET @places_existing = 0;

-- ==== apply ====
DELETE FROM fo_places;
INSERT INTO fo_places (ord, place_key, map_provider, external_place_id, country_code, name, category, land_lot_address,
                       road_address, latitude, longitude, kakao_place_url, telephone, opening_hours, menus, thumbnail_key)
SELECT ord, place_key, map_provider, external_place_id, country_code, name, category, land_lot_address, road_address, latitude,
       longitude, kakao_place_url, telephone, opening_hours, menus, thumbnail_key
FROM fo_all
WHERE media_id = @media_id;
SET @first_at = COALESCE((SELECT MIN(created_at) FROM {{TARGET}}.shared_media WHERE media_id = @media_id),
                         (SELECT created_at FROM {{TARGET}}.media WHERE id = @media_id));

-- 1. 장소
UPDATE fo_places f
SET f.existed = EXISTS (SELECT 1 FROM {{TARGET}}.places p
                        WHERE p.map_provider = f.map_provider AND p.external_place_id = f.external_place_id);
SET @places_new = @places_new + (SELECT COUNT(*) FROM fo_places WHERE existed = 0);
SET @places_existing = @places_existing + (SELECT COUNT(*) FROM fo_places WHERE existed = 1);
INSERT INTO {{TARGET}}.places (map_provider, external_place_id, country_code, kakao_place_id, name, category, land_lot_address,
                               road_address, latitude, longitude, kakao_place_url, telephone, thumbnail_key, thumbnail_source,
                               opening_hours, menus, created_at)
SELECT f.map_provider, f.external_place_id, f.country_code, IF(f.map_provider = 'KAKAO', f.external_place_id, NULL), f.name,
       f.category, f.land_lot_address, f.road_address, f.latitude, f.longitude, f.kakao_place_url, f.telephone,
       COALESCE(f.thumbnail_key, x.thumbnail_key),
       CASE WHEN f.thumbnail_key IS NOT NULL THEN 'KAKAO' WHEN x.thumbnail_key IS NOT NULL THEN 'INSTAGRAM' END,
       f.opening_hours, f.menus, @first_at
FROM fo_places f
JOIN {{TARGET}}.media x ON x.id = @media_id
WHERE f.existed = 0
ORDER BY f.ord;
UPDATE fo_places f
JOIN {{TARGET}}.places p ON p.map_provider = f.map_provider AND p.external_place_id = f.external_place_id
SET f.place_id = p.id;
-- 운영에 있던 장소의 영업시간과 메뉴는 컬럼이 비어 있을 때만 채우고, 채운 컬럼의 값을 남긴다.
INSERT INTO mg_conv_place_info (batch_id, place_id, opening_hours, menus)
SELECT @b, p.id, IF(p.opening_hours IS NULL, f.opening_hours, NULL), IF(p.menus IS NULL, f.menus, NULL)
FROM fo_places f
JOIN {{TARGET}}.places p ON p.id = f.place_id
WHERE f.existed = 1
  AND ((p.opening_hours IS NULL AND f.opening_hours IS NOT NULL) OR (p.menus IS NULL AND f.menus IS NOT NULL))
  AND NOT EXISTS (SELECT 1 FROM mg_conv_place_info i WHERE i.batch_id = @b AND i.place_id = p.id);
UPDATE {{TARGET}}.places p
JOIN mg_conv_place_info i ON i.batch_id = @b AND i.place_id = p.id
SET p.opening_hours = COALESCE(p.opening_hours, i.opening_hours), p.menus = COALESCE(p.menus, i.menus);
-- 예전에 지운 장소(gone = 1)를 다시 쓰면 옛 기록을 빼고 이번 batch로 적는다. 앱이 그사이 다시 만든 장소면 inserted가 0이라 되돌릴 때 지우지 않는다.
DELETE mm FROM map_place mm JOIN fo_places f ON f.place_key = mm.kakao_place_id WHERE mm.gone = 1;
INSERT INTO map_place (kakao_place_id, place_id, inserted, batch_id, snap)
SELECT f.place_key, x.id, 1 - f.existed, @b,
       SHA2(CONCAT_WS('|', x.name, x.category, x.land_lot_address, x.road_address, x.latitude, x.longitude, x.telephone,
                      x.thumbnail_key, x.thumbnail_source), 256)
FROM fo_places f
JOIN {{TARGET}}.places x ON x.id = f.place_id
WHERE NOT EXISTS (SELECT 1 FROM map_place mm WHERE mm.kakao_place_id = f.place_key);
INSERT INTO mg_place_found_at (kakao_place_id, found_at, batch_id)
SELECT f.place_key, @first_at, @b
FROM fo_places f
WHERE NOT EXISTS (SELECT 1 FROM mg_place_found_at m WHERE m.kakao_place_id = f.place_key);

-- 2. 게시물
INSERT INTO mg_conv_media (batch_id, media_id, old_status, old_reason, old_version, old_source_type, old_caption, old_author,
                           old_thumbnail_key)
SELECT @b, x.id, x.extraction_status, x.failure_reason, x.extraction_version, x.source_type, x.caption, x.author, x.thumbnail_key
FROM {{TARGET}}.media x
WHERE x.id = @media_id;
UPDATE {{TARGET}}.media x
SET x.source_type = 'SEEDED', x.extraction_status = 'SUCCEEDED', x.failure_reason = NULL, x.extraction_version = 0,
    x.caption = COALESCE(NULLIF(x.caption, ''), @seed_caption), x.author = COALESCE(NULLIF(x.author, ''), @seed_author)
WHERE x.id = @media_id AND x.extraction_status = 'FAILED';
INSERT INTO map_media (shortcode, media_id, inserted, batch_id, snap)
SELECT x.media_shortcode, x.id, 0, @b,
       SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption, x.source_type), 256)
FROM {{TARGET}}.media x
WHERE x.id = @media_id
  AND NOT EXISTS (SELECT 1 FROM map_media mm WHERE mm.shortcode = x.media_shortcode);
UPDATE map_media mm
JOIN {{TARGET}}.media x ON x.id = mm.media_id
SET mm.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption,
                             x.source_type), 256)
WHERE mm.media_id = @media_id;

-- 3. 게시물의 장소: seed 순서대로
SET @mp_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.media_places);
INSERT INTO {{TARGET}}.media_places (media_id, place_id)
SELECT @media_id, f.place_id
FROM fo_places f
ORDER BY f.ord;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'media_places', x.id
FROM {{TARGET}}.media_places x
WHERE x.media_id = @media_id AND x.id > @mp_before;

-- 4. 공유
INSERT INTO mg_conv_share (batch_id, shared_media_id, old_status, old_reason, old_version)
SELECT @b, s.id, s.extraction_status, s.failure_reason, s.extraction_version
FROM {{TARGET}}.shared_media s
WHERE s.media_id = @media_id AND s.extraction_status = 'FAILED';
UPDATE {{TARGET}}.shared_media s
JOIN mg_conv_share v ON v.batch_id = @b AND v.shared_media_id = s.id
SET s.extraction_status = 'SUCCEEDED', s.failure_reason = NULL, s.extraction_version = 0
WHERE s.extraction_status = 'FAILED';

-- 5. 보관: 지우지 않은 성공 공유를 한 회원마다 장소마다 하나
DROP TEMPORARY TABLE IF EXISTS fo_need;
CREATE TEMPORARY TABLE fo_need
(
    member_id     BIGINT      NOT NULL,
    place_id      BIGINT      NOT NULL,
    ord           INT         NOT NULL,
    last_saved_at DATETIME(6) NOT NULL,
    PRIMARY KEY (member_id, place_id)
);
INSERT INTO fo_need (member_id, place_id, ord, last_saved_at)
SELECT s.member_id, f.place_id, f.ord, MAX(s.created_at)
FROM {{TARGET}}.shared_media s
JOIN fo_places f
WHERE s.media_id = @media_id AND s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL
GROUP BY s.member_id, f.place_id, f.ord;
SET @sp_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.saved_places);
INSERT INTO {{TARGET}}.saved_places (member_id, place_id, last_saved_at)
SELECT n.member_id, n.place_id, n.last_saved_at
FROM fo_need n
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places x WHERE x.member_id = n.member_id AND x.place_id = n.place_id)
ORDER BY n.last_saved_at, n.member_id, n.ord;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'saved_places', x.id
FROM {{TARGET}}.saved_places x
JOIN fo_need n ON n.member_id = x.member_id AND n.place_id = x.place_id
WHERE x.id > @sp_before;

-- 6. 보관과 공유 연결: 지우지 않은 성공 공유마다 찾은 장소를 모두 잇는다.
SET @link_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.shared_media_saved_places);
INSERT INTO {{TARGET}}.shared_media_saved_places (saved_place_id, shared_media_id, created_at)
SELECT sp.id, s.id, s.created_at
FROM {{TARGET}}.shared_media s
JOIN fo_places f
JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = f.place_id
WHERE s.media_id = @media_id AND s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.saved_place_id = sp.id AND l.shared_media_id = s.id)
ORDER BY s.created_at, s.id, f.ord;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'links', l.id
FROM {{TARGET}}.shared_media_saved_places l
JOIN {{TARGET}}.shared_media s ON s.id = l.shared_media_id
WHERE l.id > @link_before AND s.media_id = @media_id;

-- ==== tail ====
UPDATE mg_batch SET finished_at = CURRENT_TIMESTAMP(6) WHERE id = @b;
COMMIT;

-- 결과
SELECT @b AS batch_id, @places_new AS places_new, @places_existing AS places_existing,
       (SELECT COUNT(*) FROM mg_conv_media WHERE batch_id = @b) AS media_converted,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'media_places') AS media_places_new,
       (SELECT COUNT(*) FROM mg_conv_share WHERE batch_id = @b) AS shares_converted,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'saved_places') AS saved_new,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'links') AS links_new,
       (SELECT COUNT(*) FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id
        WHERE mm.batch_id = @b AND mm.inserted = 1 AND (x.opening_hours IS NOT NULL OR x.menus IS NOT NULL)) AS new_places_with_info,
       (SELECT COUNT(*) FROM mg_conv_place_info WHERE batch_id = @b) AS existing_places_info_filled;
SELECT x.id AS media_id, x.media_shortcode, x.source_type, x.extraction_status, x.extraction_version,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id) AS places,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id) AS shares,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id AND s.extraction_status = 'SUCCEEDED') AS shares_succeeded,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id AND s.deleted_at IS NOT NULL) AS shares_deleted,
       x.thumbnail_key IS NOT NULL AS has_thumbnail
FROM {{TARGET}}.media x
JOIN mg_conv_media v ON v.batch_id = @b AND v.media_id = x.id
ORDER BY x.id;
SELECT (SELECT COUNT(*) FROM {{TARGET}}.media WHERE extraction_status = 'FAILED') AS failed_media_now,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media WHERE extraction_status = 'FAILED') AS failed_shares_now;
