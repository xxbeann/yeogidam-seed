-- 운영 RDS에서 실패로 남은 게시물을 seed-data 결과(../seed/zones/_rdsfailed)로 바꾼다(2026-10-26 정콩 결정).
-- 20_apply.sql 바로 뒤에 같은 실행으로 돌린다(@b는 마지막 mg_batch). 20_apply.sql은 data migration이 넣은 게시물과 Supabase
-- 공유만 고치므로, 이 파일은 나머지를 맡는다. Spring이 만든 실패 게시물(붙인 행), Spring이 만든 공유, 그 공유를 한 회원의
-- 보관과 연결이다.
--
-- 규칙은 결정 7, batch 8과 같다.
-- - 게시물은 SEEDED, 성공, 버전 0이다. 캡션, 작성자, 표지는 운영 값이 비어 있을 때만 seed-data 값으로 채운다.
-- - 게시물의 장소는 seed-data 순서대로 넣는다. 붙인 게시물에 장소 행이 이미 있으면 멈춘다(순서가 섞이지 않게).
-- - 그 게시물의 실패 공유는 모두 성공과 버전 0이다.
-- - 성공 공유를 한 회원의 보관함에 찾은 장소를 모두 넣고(이미 있으면 그대로), 공유마다 잇는다. 보관 시각은 그 회원이
--   그 게시물을 마지막으로 공유한 시각이다. 회원이 보관함에서 지운 게시글의 공유(Flyway V5의 deleted_at이 있는 공유)는
--   상태만 성공으로 바꾸고, 보관과 연결은 지우지 않은 공유로만 넣는다.
-- 바꾸기 전 값과 새로 넣은 행은 mg_conv_*에 남겨 40_rollback.sql이 되돌린다. 운영 게시물이 그사이 실패가 아니게 되었으면
-- (다시 분석 중이거나 Spring이 성공시킴) 그 게시물은 건드리지 않고 마지막에 센다. 다시 돌리면 바꿀 행이 없어 0행이다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};

SET @b = (SELECT MAX(id) FROM mg_batch);
SELECT IF((SELECT finished_at IS NOT NULL AND rolled_back_at IS NULL FROM mg_batch WHERE id = @b), 'ok',
          (SELECT 'stop' UNION SELECT 'run 20_apply.sql first')) AS assert_batch;
-- seed-data가 적은 운영 게시물 번호와 지금 운영 행이 같아야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM raw_sd_rdsfailed f
                      LEFT JOIN {{TARGET}}.media x ON x.media_shortcode = f.shortcode
                      WHERE x.id IS NULL OR x.id <> f.rds_media_id), 'ok',
          (SELECT 'stop' UNION SELECT 'rds_media_id mismatch')) AS assert_media_ids;
SELECT IF(NOT EXISTS (SELECT 1 FROM t_media t
                      JOIN t_media_places tp ON tp.shortcode = t.shortcode
                      LEFT JOIN map_place mp ON mp.kakao_place_id = tp.kakao_place_id AND mp.gone = 0
                      WHERE t.origin = 'rdsfailed' AND mp.place_id IS NULL), 'ok',
          (SELECT 'stop' UNION SELECT 'place missing in map_place')) AS assert_places;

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

-- 대상: convert는 아직 실패인 게시물, done은 20_apply.sql이 이미 SEEDED로 바꾼 게시물(data migration이 넣은 행), skip은 그 밖이다.
DROP TEMPORARY TABLE IF EXISTS cv_target;
CREATE TEMPORARY TABLE cv_target
(
    media_id  BIGINT      NOT NULL PRIMARY KEY,
    shortcode VARCHAR(64) NOT NULL,
    inserted  TINYINT     NOT NULL,
    state     VARCHAR(10) NOT NULL
);
INSERT INTO cv_target (media_id, shortcode, inserted, state)
SELECT x.id, t.shortcode, COALESCE(mm.inserted, 0),
       CASE WHEN x.extraction_status = 'FAILED' THEN 'convert'
            WHEN x.source_type = 'SEEDED' AND x.extraction_status = 'SUCCEEDED' THEN 'done'
            ELSE 'skip' END
FROM t_media t
JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
LEFT JOIN map_media mm ON mm.media_id = x.id
WHERE t.origin = 'rdsfailed';
-- 붙인 게시물(Spring이 만든 행)에 장소 행이 있으면 순서를 맞출 수 없으므로 멈춘다.
SELECT IF(NOT EXISTS (SELECT 1 FROM cv_target c JOIN {{TARGET}}.media_places x ON x.media_id = c.media_id
                      WHERE c.state = 'convert' AND c.inserted = 0), 'ok',
          (SELECT 'stop' UNION SELECT 'attached failed media already has places')) AS assert_no_places;

START TRANSACTION;
-- 1. 게시물
INSERT INTO mg_conv_media (batch_id, media_id, old_status, old_reason, old_version, old_source_type, old_caption, old_author,
                           old_thumbnail_key)
SELECT @b, x.id, x.extraction_status, x.failure_reason, x.extraction_version, x.source_type, x.caption, x.author, x.thumbnail_key
FROM {{TARGET}}.media x
JOIN cv_target c ON c.media_id = x.id AND c.state = 'convert'
WHERE NOT EXISTS (SELECT 1 FROM mg_conv_media v WHERE v.batch_id = @b AND v.media_id = x.id);
UPDATE {{TARGET}}.media x
JOIN cv_target c ON c.media_id = x.id AND c.state = 'convert'
JOIN t_media t ON t.shortcode = c.shortcode
SET x.source_type = 'SEEDED', x.extraction_status = 'SUCCEEDED', x.failure_reason = NULL, x.extraction_version = 0,
    x.caption = COALESCE(NULLIF(x.caption, ''), t.caption),
    x.author = COALESCE(NULLIF(x.author, ''), t.author),
    x.thumbnail_key = COALESCE(x.thumbnail_key, t.thumbnail_key)
WHERE x.extraction_status = 'FAILED';
-- 대응 표의 해시를 바꾼 값으로 맞춘다. 30_verify.sql의 붙인 행 확인과 다음 실행이 이 값을 기준으로 본다.
UPDATE map_media mm
JOIN mg_conv_media v ON v.batch_id = @b AND v.media_id = mm.media_id
JOIN {{TARGET}}.media x ON x.id = mm.media_id
SET mm.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption,
                             x.source_type), 256);

-- 2. 게시물의 장소: data migration이 넣은 게시물은 20_apply.sql이 넣었으므로 붙인 게시물만 넣는다.
SET @mp_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.media_places);
INSERT INTO {{TARGET}}.media_places (media_id, place_id)
SELECT c.media_id, mp.place_id
FROM cv_target c
JOIN t_media_places t ON t.shortcode = c.shortcode
JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id AND mp.gone = 0
WHERE c.state = 'convert' AND c.inserted = 0
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places x WHERE x.media_id = c.media_id AND x.place_id = mp.place_id)
ORDER BY c.media_id, t.ord;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'media_places', x.id
FROM {{TARGET}}.media_places x
JOIN cv_target c ON c.media_id = x.media_id AND c.state = 'convert' AND c.inserted = 0
WHERE x.id > @mp_before;

-- 3. 공유: 대상 게시물의 실패 공유를 모두 성공으로 바꾼다. data migration이 넣은 공유면 대응 표의 해시도 맞춘다.
INSERT INTO mg_conv_share (batch_id, shared_media_id, old_status, old_reason, old_version)
SELECT @b, s.id, s.extraction_status, s.failure_reason, s.extraction_version
FROM {{TARGET}}.shared_media s
JOIN cv_target c ON c.media_id = s.media_id AND c.state IN ('convert', 'done')
WHERE s.extraction_status = 'FAILED'
  AND NOT EXISTS (SELECT 1 FROM mg_conv_share v WHERE v.batch_id = @b AND v.shared_media_id = s.id);
UPDATE {{TARGET}}.shared_media s
JOIN mg_conv_share v ON v.batch_id = @b AND v.shared_media_id = s.id
SET s.extraction_status = 'SUCCEEDED', s.failure_reason = NULL, s.extraction_version = 0
WHERE s.extraction_status = 'FAILED';
UPDATE map_share ms
JOIN mg_conv_share v ON v.batch_id = @b AND v.shared_media_id = ms.shared_media_id
JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
SET ms.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256);

-- 4. 보관: 지우지 않은 성공 공유를 한 회원마다 장소 하나. Supabase 공유의 보관은 20_apply.sql이 넣었으므로 여기서는 없는 것만 넣는다.
DROP TEMPORARY TABLE IF EXISTS cv_need;
CREATE TEMPORARY TABLE cv_need
(
    member_id     BIGINT      NOT NULL,
    place_id      BIGINT      NOT NULL,
    last_saved_at DATETIME(6) NOT NULL,
    PRIMARY KEY (member_id, place_id)
);
INSERT INTO cv_need (member_id, place_id, last_saved_at)
SELECT s.member_id, mp.place_id, MAX(s.created_at)
FROM {{TARGET}}.shared_media s
JOIN cv_target c ON c.media_id = s.media_id AND c.state IN ('convert', 'done')
JOIN t_media_places t ON t.shortcode = c.shortcode
JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id AND mp.gone = 0
WHERE s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL
GROUP BY s.member_id, mp.place_id;
SET @sp_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.saved_places);
INSERT INTO {{TARGET}}.saved_places (member_id, place_id, last_saved_at)
SELECT n.member_id, n.place_id, n.last_saved_at
FROM cv_need n
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places x WHERE x.member_id = n.member_id AND x.place_id = n.place_id)
ORDER BY n.last_saved_at, n.member_id, n.place_id;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'saved_places', x.id
FROM {{TARGET}}.saved_places x
JOIN cv_need n ON n.member_id = x.member_id AND n.place_id = x.place_id AND n.last_saved_at = x.last_saved_at
WHERE x.id > @sp_before;

-- 5. 보관과 공유 연결: 지우지 않은 성공 공유마다 찾은 장소를 모두 잇는다.
SET @link_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.shared_media_saved_places);
INSERT INTO {{TARGET}}.shared_media_saved_places (saved_place_id, shared_media_id, created_at)
SELECT sp.id, s.id, s.created_at
FROM {{TARGET}}.shared_media s
JOIN cv_target c ON c.media_id = s.media_id AND c.state IN ('convert', 'done')
JOIN t_media_places t ON t.shortcode = c.shortcode
JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id AND mp.gone = 0
JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = mp.place_id
WHERE s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l
                  WHERE l.saved_place_id = sp.id AND l.shared_media_id = s.id)
ORDER BY s.created_at, s.id, t.ord;
INSERT INTO mg_conv_row (batch_id, table_name, row_id)
SELECT @b, 'links', l.id
FROM {{TARGET}}.shared_media_saved_places l
JOIN {{TARGET}}.shared_media s ON s.id = l.shared_media_id
JOIN cv_target c ON c.media_id = s.media_id AND c.state IN ('convert', 'done')
WHERE l.id > @link_before;
COMMIT;

SELECT state, IF(inserted = 1, 'data migration', 'attached') AS row_origin, COUNT(*) AS media FROM cv_target GROUP BY state, inserted
ORDER BY state, inserted;
SELECT @b AS batch_id,
       (SELECT COUNT(*) FROM mg_conv_media WHERE batch_id = @b) AS media_converted,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'media_places') AS media_places_new,
       (SELECT COUNT(*) FROM mg_conv_share WHERE batch_id = @b) AS shares_converted,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'saved_places') AS saved_new,
       (SELECT COUNT(DISTINCT x.member_id) FROM mg_conv_row r JOIN {{TARGET}}.saved_places x ON x.id = r.row_id
        WHERE r.batch_id = @b AND r.table_name = 'saved_places') AS saved_members,
       (SELECT COUNT(*) FROM mg_conv_row WHERE batch_id = @b AND table_name = 'links') AS links_new;
SELECT c.shortcode, x.id AS media_id, x.extraction_status, x.failure_reason, x.source_type
FROM cv_target c JOIN {{TARGET}}.media x ON x.id = c.media_id
WHERE c.state = 'skip';
