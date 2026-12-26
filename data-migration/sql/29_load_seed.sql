-- 새 시드 게시물을 운영에 넣고, 정한 회원(@member)의 공유와 보관으로 붙이는 batch 하나를 만든다(2026-11-19 정콩 지시: 우형
-- 전시회 데모용으로 잠실과 서울 인기 릴스를 Bean Google 계정에 붙이고, 전시회 뒤에는 실사용자 공유 계정 기반 시드를 미리 넣는다).
-- 직접 돌리지 않고 batch/make_seed_load.py로 만든다. 스크립트가 맨 앞에 연결 콜레이션과 @note, @seed_commit, @member(회원에게
-- 붙이지 않으면 NULL)를 붙이고, REEL_ROWS와 PLACE_ROWS 자리를 채운다.
--
-- 규칙
-- - 게시물이 운영에 없으면 SEEDED, 성공, 버전 0으로 넣는다(캡션, 작성자, 표지 키는 seed 값). 장소는 seed 순서대로 붙인다.
-- - 게시물이 운영에 이미 있으면 게시물과 장소는 건드리지 않는다. 성공 게시물이 아니거나 추출 중인 공유가 있으면 멈춘다.
-- - 장소는 26_fill_batch.sql처럼 (map_provider, external_place_id)로 찾고, 없으면 넣는다(사진은 카카오 대표 사진 KAKAO를 먼저 쓰고,
--   없으면 그 장소가 나온 새 게시물 가운데 표지가 있는 첫 게시물의 표지 INSTAGRAM). 운영에 있던 장소는 영업시간과 메뉴가 비어 있을 때만 채운다.
-- - @member가 있으면 게시물마다 그 회원의 공유를 하나 넣는다(지우지 않은 공유가 이미 있으면 넘긴다). 공유한 게시물의 장소는
--   모두 보관하고(없을 때만) 공유마다 잇는다. 공유 시각은 넣는 시각에서 순서대로 1초씩 앞당겨 첫 게시물이 히스토리 맨 위에 온다.
-- - 기록은 mg_batch, map_media(넣은 게시물), map_place, map_share(넣은 공유, src_reel_id는 UUID), mg_conv_row(게시물의 장소,
--   보관, 연결), mg_conv_place_info에 남겨 40_rollback.sql(@batch = 이 batch)로 되돌린다.
-- 확인이 끝나기 전에는 쓰지 않고, 쓰기는 트랜잭션 하나다. 작업 표(sl_*)는 작업용 DB의 보통 표라 한 쿼리에서 여러 번 읽을 수 있고,
-- 끝에서 지운다.

-- ==== head ====
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};
SET @seed_commit = NULLIF(@seed_commit, '');

SELECT IF((SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = '{{TARGET}}' AND table_name = 'places'
             AND column_name IN ('map_provider', 'external_place_id', 'country_code', 'opening_hours', 'menus')) = 5, 'ok',
          (SELECT 'stop' UNION SELECT 'target has no V6 and V7 place columns')) AS assert_place_columns;
SELECT IF((SELECT finished_at IS NOT NULL FROM mg_batch WHERE id = (SELECT MAX(id) FROM mg_batch)), 'ok',
          (SELECT 'stop' UNION SELECT 'last batch not finished')) AS assert_last_batch;

DROP TABLE IF EXISTS sl_reel, sl_place, sl_need;
CREATE TABLE sl_reel
(
    ord            INT           NOT NULL PRIMARY KEY,
    shortcode      VARCHAR(64),
    given_media_id BIGINT,
    caption        TEXT,
    author         VARCHAR(100),
    thumbnail_key  VARCHAR(255),
    shared_url     VARCHAR(2048),
    media_id       BIGINT,
    existed        TINYINT       NOT NULL DEFAULT 0,
    media_status   VARCHAR(20),
    media_version  INT,
    share_new      TINYINT       NOT NULL DEFAULT 0,
    share_id       BIGINT,
    shared_at      DATETIME(6),
    UNIQUE KEY uk_sl_reel_shortcode (shortcode),
    UNIQUE KEY uk_sl_reel_given (given_media_id)
);
INSERT INTO sl_reel (ord, shortcode, given_media_id, caption, author, thumbnail_key, shared_url)
VALUES
{{REEL_ROWS}};
CREATE TABLE sl_place
(
    reel_ord          INT             NOT NULL,
    slot              INT             NOT NULL,
    place_key         VARCHAR(64)     NOT NULL,
    map_provider      VARCHAR(20)     NOT NULL,
    external_place_id VARCHAR(255)    NOT NULL,
    country_code      CHAR(2)         NOT NULL,
    expected_place_id BIGINT,
    name              VARCHAR(255)    NOT NULL,
    category          VARCHAR(100),
    land_lot_address  VARCHAR(255)    NOT NULL,
    road_address      VARCHAR(255),
    latitude          DECIMAL(13, 10) NOT NULL,
    longitude         DECIMAL(13, 10) NOT NULL,
    kakao_place_url   VARCHAR(2048),
    telephone         VARCHAR(30),
    opening_hours     JSON,
    menus             JSON,
    thumbnail_key     VARCHAR(255),
    place_id          BIGINT,
    place_new         TINYINT         NOT NULL DEFAULT 0,
    PRIMARY KEY (reel_ord, slot),
    UNIQUE KEY uk_sl_place_key (reel_ord, place_key)
);
{{PLACE_ROWS}}

-- 게시물: shortcode나 운영 게시물 번호로 찾는다. 번호로 받은 게시물은 운영 shortcode로 공유 주소를 만든다.
UPDATE sl_reel r JOIN {{TARGET}}.media m ON m.media_shortcode = r.shortcode
SET r.media_id = m.id, r.existed = 1
WHERE r.shortcode IS NOT NULL;
UPDATE sl_reel r JOIN {{TARGET}}.media m ON m.id = r.given_media_id
SET r.media_id = m.id, r.existed = 1, r.shortcode = m.media_shortcode
WHERE r.given_media_id IS NOT NULL;
UPDATE sl_reel r JOIN {{TARGET}}.media m ON m.id = r.media_id
SET r.media_status = m.extraction_status, r.media_version = m.extraction_version;
UPDATE sl_reel SET shared_url = CONCAT('https://www.instagram.com/p/', shortcode, '/') WHERE shared_url IS NULL AND shortcode IS NOT NULL;
-- 장소: 운영에 없는 장소는 place_new로 표시한다. 운영에 있던 게시물의 seed 장소 줄은 쓰지 않는다.
UPDATE sl_place p
JOIN {{TARGET}}.places c ON c.map_provider = p.map_provider AND c.external_place_id = p.external_place_id
SET p.place_id = c.id;
UPDATE sl_place SET place_new = (place_id IS NULL);
-- 회원이 그 게시물의 지우지 않은 공유를 이미 가졌으면 공유를 넣지 않는다.
UPDATE sl_reel r
SET r.share_new = (@member IS NOT NULL
                   AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s
                                   WHERE s.member_id = @member AND s.media_id = r.media_id AND s.deleted_at IS NULL));

SELECT IF(@note IS NOT NULL AND (SELECT COUNT(*) FROM sl_reel) > 0, 'ok',
          (SELECT 'stop' UNION SELECT 'set note and reels')) AS assert_variables;
SELECT IF(@member IS NULL OR EXISTS (SELECT 1 FROM {{TARGET}}.members WHERE id = @member), 'ok',
          (SELECT 'stop' UNION SELECT 'member not found')) AS assert_member;
SELECT IF(NOT EXISTS (SELECT 1 FROM sl_reel WHERE given_media_id IS NOT NULL AND media_id IS NULL), 'ok',
          (SELECT 'stop' UNION SELECT 'given media not found')) AS assert_given_media;
-- 운영에 있던 게시물은 성공 게시물이어야 하고 추출 중인 공유가 없어야 한다. 걸린 게시물은 멈추기 전에 표로 보여 주니
-- make_seed_load.py --exclude로 빼고 다시 만든다.
SELECT r.shortcode AS blocked_shortcode, r.media_id, r.media_status,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = r.media_id AND s.extraction_status = 'EXTRACTING') AS extracting_shares
FROM sl_reel r
WHERE r.existed = 1
  AND (r.media_status <> 'SUCCEEDED'
       OR EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s WHERE s.media_id = r.media_id AND s.extraction_status = 'EXTRACTING'))
ORDER BY r.ord;
SELECT IF(NOT EXISTS (SELECT 1 FROM sl_reel r
                      WHERE r.existed = 1
                        AND (r.media_status <> 'SUCCEEDED'
                             OR EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s
                                        WHERE s.media_id = r.media_id AND s.extraction_status = 'EXTRACTING'))), 'ok',
          (SELECT 'stop' UNION SELECT 'existing media not succeeded or extracting')) AS assert_existing_media;
-- 새로 넣을 게시물은 shortcode와 장소가 있어야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM sl_reel r
                      WHERE r.existed = 0
                        AND (r.shortcode IS NULL OR NOT EXISTS (SELECT 1 FROM sl_place p WHERE p.reel_ord = r.ord))), 'ok',
          (SELECT 'stop' UNION SELECT 'new media lacks shortcode or places')) AS assert_new_media;
-- 장소 키는 카카오 ID이거나 'GOOGLE:<장소 ID>'이고 카카오 장소는 나라 KR이어야 하며, 운영에 있다고 본 장소는 찾은 장소와 같아야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM sl_place
                      WHERE NOT ((map_provider = 'KAKAO' AND country_code = 'KR' AND place_key = external_place_id)
                                 OR (map_provider = 'GOOGLE' AND place_key = CONCAT('GOOGLE:', external_place_id)))
                         OR (expected_place_id IS NOT NULL AND NOT (place_id <=> expected_place_id))), 'ok',
          (SELECT 'stop' UNION SELECT 'place key, provider or expected place is wrong')) AS assert_place_keys;

-- 미리 보기: 게시물, 장소, 회원 공유와 보관이 얼마나 바뀌는지
SELECT COUNT(*) AS reels, SUM(existed = 0) AS new_media, SUM(existed = 1) AS existing_media, SUM(share_new) AS shares_to_add,
       SUM(@member IS NOT NULL AND share_new = 0) AS already_shared
FROM sl_reel;
-- 운영에 있는 장소인데 이름이나 도로명이 seed와 다른 곳. 값은 바꾸지 않으니, 가게가 바뀌었는지 보고 make_place_refresh.py로 고칠지 정한다.
SELECT DISTINCT c.id AS place_id, p.place_key, c.name AS name_now, p.name AS name_seed, c.road_address AS road_now, p.road_address AS road_seed
FROM sl_place p JOIN sl_reel r ON r.ord = p.reel_ord JOIN {{TARGET}}.places c ON c.id = p.place_id
WHERE r.existed = 0 AND p.place_new = 0
  AND (p.name <> c.name OR (p.road_address IS NOT NULL AND c.road_address IS NOT NULL AND p.road_address <> c.road_address))
ORDER BY c.id;
SELECT COUNT(DISTINCT CASE WHEN r.existed = 0 AND p.place_new = 1 THEN p.place_key END) AS places_to_insert,
       COUNT(DISTINCT CASE WHEN r.existed = 0 AND p.place_new = 0 THEN p.place_id END) AS existing_places_for_new_media,
       SUM(r.existed = 1) AS seed_rows_ignored_for_existing_media
FROM sl_place p JOIN sl_reel r ON r.ord = p.reel_ord;
SELECT COUNT(DISTINCT x.place_id) AS places_of_existing_media,
       COUNT(DISTINCT CASE WHEN NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp
                                            WHERE sp.member_id = @member AND sp.place_id = x.place_id) THEN x.place_id END)
           AS existing_media_places_not_saved
FROM sl_reel r JOIN {{TARGET}}.media_places x ON x.media_id = r.media_id
WHERE r.existed = 1 AND r.share_new = 1;
SELECT (SELECT COUNT(*) FROM {{TARGET}}.shared_media WHERE member_id = @member) AS member_shares_now,
       (SELECT COUNT(*) FROM {{TARGET}}.saved_places WHERE member_id = @member) AS member_saved_now;

-- ==== begin ====
CREATE TABLE IF NOT EXISTS mg_conv_row
(
    batch_id   INT         NOT NULL,
    table_name VARCHAR(40) NOT NULL,
    row_id     BIGINT      NOT NULL,
    PRIMARY KEY (batch_id, table_name, row_id)
);
CREATE TABLE IF NOT EXISTS mg_conv_place_info
(
    batch_id      INT    NOT NULL,
    place_id      BIGINT NOT NULL,
    opening_hours JSON,
    menus         JSON,
    PRIMARY KEY (batch_id, place_id)
);
CREATE TABLE sl_need
(
    place_id      BIGINT      NOT NULL PRIMARY KEY,
    reel_ord      INT         NOT NULL,
    last_saved_at DATETIME(6) NOT NULL
);

START TRANSACTION;
INSERT INTO mg_batch (kind, final, export_stamp, seed_commit, read_started_at, note)
VALUES ('delta', 1, NULL, @seed_commit, NULL, @note);
SET @b = LAST_INSERT_ID();
SET @now = UTC_TIMESTAMP(6);
-- 고치는 동안 Spring이 같은 게시물을 바꾸지 못하게 운영에 있던 게시물 행을 잠근다.
SELECT COUNT(*) INTO @locked_media FROM {{TARGET}}.media WHERE id IN (SELECT media_id FROM sl_reel WHERE existed = 1) FOR UPDATE;

-- ==== apply ====
-- 1. 장소: 새 게시물의 장소 가운데 운영에 없는 장소를 한 번씩 넣는다. 사진은 카카오 대표 사진을 먼저 쓰고, 없으면 그 장소가 나온 새 게시물 가운데
--    표지가 있는 첫 게시물의 표지를 쓴다(앱의 PlaceThumbnailService와 같은 순서).
INSERT INTO {{TARGET}}.places (map_provider, external_place_id, country_code, kakao_place_id, name, category, land_lot_address,
                               road_address, latitude, longitude, kakao_place_url, telephone, thumbnail_key, thumbnail_source,
                               opening_hours, menus, created_at)
SELECT p.map_provider, p.external_place_id, p.country_code, IF(p.map_provider = 'KAKAO', p.external_place_id, NULL), p.name,
       p.category, p.land_lot_address, p.road_address, p.latitude, p.longitude, p.kakao_place_url, p.telephone,
       COALESCE(p.thumbnail_key, c.thumbnail_key),
       CASE WHEN p.thumbnail_key IS NOT NULL THEN 'KAKAO' WHEN c.thumbnail_key IS NOT NULL THEN 'INSTAGRAM' END, p.opening_hours, p.menus, @now
FROM (SELECT p.place_key, MIN(p.reel_ord) AS reel_ord, MIN(IF(r.thumbnail_key IS NULL, NULL, p.reel_ord)) AS cover_ord
      FROM sl_place p JOIN sl_reel r ON r.ord = p.reel_ord
      WHERE r.existed = 0 AND p.place_new = 1 GROUP BY p.place_key) f
JOIN sl_place p ON p.place_key = f.place_key AND p.reel_ord = f.reel_ord
LEFT JOIN sl_reel c ON c.ord = f.cover_ord
ORDER BY p.reel_ord, p.slot;
UPDATE sl_place p
JOIN {{TARGET}}.places c ON c.map_provider = p.map_provider AND c.external_place_id = p.external_place_id
SET p.place_id = c.id
WHERE p.place_new = 1;
-- 예전에 지운 장소(gone = 1)를 다시 쓰면 옛 기록을 빼고 이번 batch로 적는다. 앱이 그사이 다시 만든 장소면 inserted가 0이라 되돌릴 때
-- 지우지 않는다.
DELETE mm FROM map_place mm
JOIN sl_place p ON p.place_key = mm.kakao_place_id
JOIN sl_reel r ON r.ord = p.reel_ord AND r.existed = 0
WHERE mm.gone = 1;
INSERT INTO map_place (kakao_place_id, place_id, inserted, batch_id, snap)
SELECT f.place_key, x.id, f.place_new, @b,
       SHA2(CONCAT_WS('|', x.name, x.category, x.land_lot_address, x.road_address, x.latitude, x.longitude, x.telephone,
                      x.thumbnail_key, x.thumbnail_source), 256)
FROM (SELECT p.place_key, MIN(p.place_id) AS place_id, MAX(p.place_new) AS place_new
      FROM sl_place p JOIN sl_reel r ON r.ord = p.reel_ord WHERE r.existed = 0 GROUP BY p.place_key) f
JOIN {{TARGET}}.places x ON x.id = f.place_id
WHERE NOT EXISTS (SELECT 1 FROM map_place mm WHERE mm.kakao_place_id = f.place_key);
-- 운영에 있던 장소의 영업시간과 메뉴는 컬럼이 비어 있을 때만 채우고, 채운 값을 남긴다.
INSERT INTO mg_conv_place_info (batch_id, place_id, opening_hours, menus)
SELECT @b, c.id, IF(c.opening_hours IS NULL, p.opening_hours, NULL), IF(c.menus IS NULL, p.menus, NULL)
FROM (SELECT p.place_id, MIN(p.reel_ord) AS reel_ord
      FROM sl_place p JOIN sl_reel r ON r.ord = p.reel_ord
      WHERE r.existed = 0 AND p.place_new = 0 GROUP BY p.place_id) f
JOIN sl_place p ON p.place_id = f.place_id AND p.reel_ord = f.reel_ord
JOIN {{TARGET}}.places c ON c.id = p.place_id
WHERE (c.opening_hours IS NULL AND p.opening_hours IS NOT NULL) OR (c.menus IS NULL AND p.menus IS NOT NULL);
UPDATE {{TARGET}}.places c
JOIN mg_conv_place_info i ON i.batch_id = @b AND i.place_id = c.id
SET c.opening_hours = COALESCE(c.opening_hours, i.opening_hours), c.menus = COALESCE(c.menus, i.menus);

-- 2. 게시물: 운영에 없던 게시물을 SEEDED로 넣는다.
INSERT INTO {{TARGET}}.media (media_shortcode, caption, thumbnail_key, author, extraction_status, failure_reason, extraction_version,
                              created_at, source_type)
SELECT r.shortcode, r.caption, r.thumbnail_key, r.author, 'SUCCEEDED', NULL, 0, @now, 'SEEDED'
FROM sl_reel r
WHERE r.existed = 0
ORDER BY r.ord;
UPDATE sl_reel r JOIN {{TARGET}}.media m ON m.media_shortcode = r.shortcode
SET r.media_id = m.id, r.media_version = m.extraction_version
WHERE r.existed = 0;
INSERT INTO map_media (shortcode, media_id, inserted, batch_id, snap)
SELECT m.media_shortcode, m.id, 1, @b,
       SHA2(CONCAT_WS('|', m.extraction_status, m.failure_reason, m.extraction_version, m.thumbnail_key, m.caption, m.source_type), 256)
FROM sl_reel r JOIN {{TARGET}}.media m ON m.id = r.media_id
WHERE r.existed = 0;

-- 3. 게시물의 장소: 새 게시물에만 seed 순서대로 넣는다.
SET @mp_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.media_places);
INSERT INTO {{TARGET}}.media_places (media_id, place_id)
SELECT r.media_id, p.place_id
FROM sl_place p JOIN sl_reel r ON r.ord = p.reel_ord
WHERE r.existed = 0
ORDER BY r.ord, p.slot;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'media_places', x.id
FROM {{TARGET}}.media_places x
WHERE x.id > @mp_before AND x.media_id IN (SELECT media_id FROM sl_reel WHERE existed = 0);

-- 4. 공유: 회원에게 게시물마다 공유 하나. 첫 게시물의 시각이 가장 늦다.
UPDATE sl_reel SET shared_at = @now - INTERVAL ord SECOND WHERE share_new = 1;
INSERT INTO {{TARGET}}.shared_media (member_id, media_id, shared_url, created_at, extraction_status, failure_reason, extraction_version,
                                     deleted_at)
SELECT @member, r.media_id, r.shared_url, r.shared_at, 'SUCCEEDED', NULL, r.media_version, NULL
FROM sl_reel r
WHERE r.share_new = 1
ORDER BY r.ord DESC;
UPDATE sl_reel r
JOIN {{TARGET}}.shared_media s ON s.member_id = @member AND s.media_id = r.media_id AND s.created_at = r.shared_at
SET r.share_id = s.id
WHERE r.share_new = 1;
INSERT INTO map_share (src_reel_id, shared_media_id, batch_id, snap)
SELECT UUID(), s.id, @b, SHA2(CONCAT_WS('|', s.extraction_status, s.failure_reason, s.extraction_version), 256)
FROM sl_reel r JOIN {{TARGET}}.shared_media s ON s.id = r.share_id
WHERE r.share_new = 1;

-- 5. 보관: 공유한 게시물의 장소를 회원마다 하나씩(없을 때만). 보관 시각은 그 장소가 나온 공유 가운데 가장 늦은 시각이다.
INSERT INTO sl_need (place_id, reel_ord, last_saved_at)
SELECT mp.place_id, MIN(r.ord), MAX(r.shared_at)
FROM sl_reel r JOIN {{TARGET}}.media_places mp ON mp.media_id = r.media_id
WHERE r.share_new = 1
GROUP BY mp.place_id;
SET @sp_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.saved_places);
INSERT INTO {{TARGET}}.saved_places (member_id, place_id, last_saved_at)
SELECT @member, n.place_id, n.last_saved_at
FROM sl_need n
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places x WHERE x.member_id = @member AND x.place_id = n.place_id)
ORDER BY n.last_saved_at, n.reel_ord;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'saved_places', x.id
FROM {{TARGET}}.saved_places x JOIN sl_need n ON n.place_id = x.place_id
WHERE x.member_id = @member AND x.id > @sp_before;

-- 6. 보관과 공유 연결: 넣은 공유마다 게시물의 장소를 모두 잇는다.
SET @link_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.shared_media_saved_places);
INSERT INTO {{TARGET}}.shared_media_saved_places (saved_place_id, shared_media_id, created_at)
SELECT sp.id, r.share_id, r.shared_at
FROM sl_reel r
JOIN {{TARGET}}.media_places mp ON mp.media_id = r.media_id
JOIN {{TARGET}}.saved_places sp ON sp.member_id = @member AND sp.place_id = mp.place_id
WHERE r.share_new = 1
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.saved_place_id = sp.id AND l.shared_media_id = r.share_id)
ORDER BY r.ord DESC, mp.id;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'links', l.id
FROM {{TARGET}}.shared_media_saved_places l JOIN sl_reel r ON r.share_id = l.shared_media_id
WHERE l.id > @link_before AND r.share_new = 1;

-- ==== tail ====
UPDATE mg_batch SET finished_at = CURRENT_TIMESTAMP(6) WHERE id = @b;
COMMIT;

-- 결과
SELECT @b AS batch_id,
       (SELECT COUNT(*) FROM sl_reel) AS reels,
       (SELECT COUNT(*) FROM map_media WHERE batch_id = @b AND inserted = 1) AS media_new,
       (SELECT COUNT(*) FROM sl_reel WHERE existed = 1) AS media_existing,
       (SELECT COUNT(*) FROM map_place WHERE batch_id = @b AND inserted = 1) AS places_new,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'media_places') AS media_places_new,
       (SELECT COUNT(*) FROM map_share WHERE batch_id = @b) AS shares_new,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'saved_places') AS saved_new,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'links') AS links_new,
       (SELECT COUNT(*) FROM mg_conv_place_info WHERE batch_id = @b) AS existing_places_info_filled;
-- 넣은 공유마다 게시물의 장소가 모두 보관과 이어졌는지(0이어야 한다)와 새 게시물마다 장소 수가 seed와 같은지(0이어야 한다)
SELECT (SELECT COUNT(*)
        FROM sl_reel r JOIN {{TARGET}}.media_places mp ON mp.media_id = r.media_id
        WHERE r.share_new = 1
          AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp
                          JOIN {{TARGET}}.shared_media_saved_places l ON l.saved_place_id = sp.id AND l.shared_media_id = r.share_id
                          WHERE sp.member_id = @member AND sp.place_id = mp.place_id)) AS share_places_unlinked,
       (SELECT COUNT(*)
        FROM sl_reel r
        WHERE r.existed = 0
          AND (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = r.media_id)
              <> (SELECT COUNT(*) FROM sl_place p WHERE p.reel_ord = r.ord)) AS new_media_place_count_mismatch;
SELECT (SELECT COUNT(*) FROM {{TARGET}}.shared_media WHERE member_id = @member) AS member_shares_now,
       (SELECT COUNT(*) FROM {{TARGET}}.saved_places WHERE member_id = @member) AS member_saved_now;
DROP TABLE IF EXISTS sl_reel, sl_place, sl_need;
