-- 실행 하나(@batch)가 넣은 행만 지운다(결정 10). 실행은 늦은 것부터 하나씩 되돌리고, 아직 되돌리지 않은 더 늦은 실행이 있으면 멈춘다.
-- 붙인 행(inserted = 0)은 지우지 않는다. 기록하지 않은 행(심사자, 팀원, 2.0.0 사용자가 만든 행)이 가리키거나
-- 2.0.0 사용자가 바꾼 행(snap과 다른 값)은 남기고, 남긴 수를 마지막에 보여 준다. 비어 있던 장소 썸네일, 영업시간, 메뉴를 채운 것은
-- 원래대로 돌린다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};

SELECT IF(@batch IS NOT NULL AND EXISTS (SELECT 1 FROM mg_batch WHERE id = @batch AND rolled_back_at IS NULL), 'ok',
          (SELECT 'stop' UNION SELECT 'unknown or rolled back batch')) AS assert_batch;
SELECT IF(NOT EXISTS (SELECT 1 FROM mg_batch WHERE id > @batch AND rolled_back_at IS NULL), 'ok',
          (SELECT 'stop' UNION SELECT 'roll back later batches first')) AS assert_latest;
-- 25_convert_failed.sql(2026-10-26)을 돌리지 않은 작업용 DB에서도 이 파일이 돌게 기록 표를 만들어 둔다.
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
CREATE TABLE IF NOT EXISTS mg_conv_place_info
(
    batch_id      INT    NOT NULL,
    place_id      BIGINT NOT NULL,
    opening_hours JSON,
    menus         JSON,
    PRIMARY KEY (batch_id, place_id)
);

START TRANSACTION;
-- 운영 실패 게시물 바꾸기(25_convert_failed.sql)를 먼저 되돌린다. 넣은 연결과 게시물의 장소를 지우고, 보관은 남은 연결이
-- 없을 때만 지운다. 공유와 게시물은 우리가 바꾼 값 그대로일 때만 바꾸기 전 값으로 돌린다. 20_apply.sql이 같은 실행에서 바꾼
-- data migration 게시물과 공유의 상태는 이 파일이 되돌리지 않으므로, 실행 전에 남긴 덤프로 돌린다.
DELETE x FROM {{TARGET}}.shared_media_saved_places x
JOIN mg_conv_row r ON r.batch_id = @batch AND r.table_name = 'links' AND r.row_id = x.id;
DELETE x FROM {{TARGET}}.saved_places x
JOIN mg_conv_row r ON r.batch_id = @batch AND r.table_name = 'saved_places' AND r.row_id = x.id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.saved_place_id = x.id);
DELETE x FROM {{TARGET}}.media_places x
JOIN mg_conv_row r ON r.batch_id = @batch AND r.table_name = 'media_places' AND r.row_id = x.id;
-- 공유: 20_apply.sql 5절이 바꾼 data migration 공유는 지금 값이 t_shares와 같을 때, 25_convert_failed.sql이 바꾼 Spring 공유는
-- 성공과 버전 0일 때만 돌리고, data migration 공유는 대응 표의 해시도 바꾸기 전 값으로 돌린다.
UPDATE {{TARGET}}.shared_media x
JOIN mg_conv_share v ON v.batch_id = @batch AND v.shared_media_id = x.id
LEFT JOIN map_share ms ON ms.shared_media_id = x.id
LEFT JOIN t_shares t ON t.src_reel_id = ms.src_reel_id
SET x.extraction_status = v.old_status, x.failure_reason = v.old_reason, x.extraction_version = v.old_version
WHERE (t.src_reel_id IS NOT NULL AND x.extraction_status <=> t.extraction_status AND x.failure_reason <=> t.failure_reason
       AND x.extraction_version <=> t.extraction_version)
   OR (t.src_reel_id IS NULL AND x.extraction_status = 'SUCCEEDED' AND x.failure_reason IS NULL AND x.extraction_version = 0);
UPDATE map_share ms
JOIN mg_conv_share v ON v.batch_id = @batch AND v.shared_media_id = ms.shared_media_id
JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
SET ms.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256)
WHERE x.extraction_status <=> v.old_status AND x.failure_reason <=> v.old_reason AND x.extraction_version <=> v.old_version;
UPDATE {{TARGET}}.media x
JOIN mg_conv_media v ON v.batch_id = @batch AND v.media_id = x.id
SET x.source_type = v.old_source_type, x.extraction_status = v.old_status, x.failure_reason = v.old_reason,
    x.extraction_version = v.old_version, x.caption = v.old_caption, x.author = v.old_author, x.thumbnail_key = v.old_thumbnail_key
WHERE x.source_type = 'SEEDED' AND x.extraction_status = 'SUCCEEDED' AND x.extraction_version = 0
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id);
-- 26_fill_batch.sql이 운영에 있던 장소에 채운 영업시간과 메뉴는 지금 값이 채운 값 그대로인 컬럼만 비운다.
UPDATE {{TARGET}}.places x
JOIN mg_conv_place_info i ON i.batch_id = @batch AND i.place_id = x.id
SET x.opening_hours = IF(i.opening_hours IS NOT NULL AND x.opening_hours = i.opening_hours, NULL, x.opening_hours),
    x.menus = IF(i.menus IS NOT NULL AND x.menus = i.menus, NULL, x.menus);
DROP TEMPORARY TABLE IF EXISTS rb_conv_kept;
CREATE TEMPORARY TABLE rb_conv_kept (name VARCHAR(40) NOT NULL PRIMARY KEY, n INT NOT NULL);
INSERT INTO rb_conv_kept (name, n)
SELECT 'conv_saved_kept', COUNT(*) FROM mg_conv_row r JOIN {{TARGET}}.saved_places x ON x.id = r.row_id
WHERE r.batch_id = @batch AND r.table_name = 'saved_places'
UNION ALL
SELECT 'conv_shares_not_restored', COUNT(*) FROM mg_conv_share v JOIN {{TARGET}}.shared_media x ON x.id = v.shared_media_id
WHERE v.batch_id = @batch AND NOT (x.extraction_status <=> v.old_status AND x.failure_reason <=> v.old_reason)
UNION ALL
SELECT 'conv_media_not_restored', COUNT(*) FROM mg_conv_media v JOIN {{TARGET}}.media x ON x.id = v.media_id
WHERE v.batch_id = @batch AND NOT (x.extraction_status <=> v.old_status AND x.source_type <=> v.old_source_type)
UNION ALL
SELECT 'conv_place_info_kept', COUNT(*) FROM mg_conv_place_info i JOIN {{TARGET}}.places x ON x.id = i.place_id
WHERE i.batch_id = @batch AND ((i.opening_hours IS NOT NULL AND x.opening_hours IS NOT NULL)
                               OR (i.menus IS NOT NULL AND x.menus IS NOT NULL));
DELETE FROM mg_conv_row WHERE batch_id = @batch;
DELETE FROM mg_conv_place_info WHERE batch_id = @batch;
DELETE FROM mg_conv_share WHERE batch_id = @batch;
DELETE FROM mg_conv_media WHERE batch_id = @batch;

-- 제보와 연결
DELETE x FROM {{TARGET}}.shared_media_reports x JOIN map_report mr ON mr.report_id = x.id AND mr.batch_id = @batch;
DELETE FROM map_report WHERE batch_id = @batch;
DELETE x FROM {{TARGET}}.shared_media_saved_places x JOIN map_link ml ON ml.row_id = x.id AND ml.batch_id = @batch;
DELETE FROM map_link WHERE batch_id = @batch;

-- 보관: 남은 연결이 없고 2.0.0에서 다시 보관하지 않은 행만
DELETE x FROM {{TARGET}}.saved_places x
JOIN map_saved ms ON ms.saved_place_id = x.id AND ms.batch_id = @batch AND ms.inserted = 1
WHERE SHA2(CAST(x.last_saved_at AS CHAR), 256) = ms.snap
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.saved_place_id = x.id);

-- 공유: 남은 연결과 제보가 없고 2.0.0에서 다시 시도하지 않은 행만
DELETE x FROM {{TARGET}}.shared_media x
JOIN map_share ms ON ms.shared_media_id = x.id AND ms.batch_id = @batch
WHERE SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) = ms.snap
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.shared_media_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_reports r WHERE r.shared_media_id = x.id);

-- 게시물과 게시물의 장소: 남은 공유가 없고 값이 그대로인 게시물만
DROP TEMPORARY TABLE IF EXISTS rb_media;
CREATE TEMPORARY TABLE rb_media (media_id BIGINT NOT NULL PRIMARY KEY);
INSERT INTO rb_media (media_id)
SELECT x.id
FROM {{TARGET}}.media x
JOIN map_media mm ON mm.media_id = x.id AND mm.batch_id = @batch AND mm.inserted = 1
WHERE SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption, x.source_type), 256) = mm.snap
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id);
DELETE x FROM {{TARGET}}.media_places x JOIN rb_media r ON r.media_id = x.media_id;
DELETE x FROM {{TARGET}}.media x JOIN rb_media r ON r.media_id = x.id;

-- 장소: 가리키는 게시물의 장소와 보관이 없는 행만
DELETE x FROM {{TARGET}}.places x
JOIN map_place mm ON mm.place_id = x.id AND mm.batch_id = @batch AND mm.inserted = 1
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.place_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp WHERE sp.place_id = x.id);

-- 회원: 남은 공유, 보관, 로그인 세션이 없는 행만
DELETE x FROM {{TARGET}}.members x
JOIN map_member mm ON mm.member_id = x.id AND mm.batch_id = @batch AND mm.inserted = 1
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s WHERE s.member_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp WHERE sp.member_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.refresh_sessions rs WHERE rs.member_id = x.id);

-- 비어 있던 장소 썸네일을 채운 것은 우리가 쓴 값 그대로일 때만 돌린다.
UPDATE {{TARGET}}.places x
JOIN mg_touched tt ON tt.batch_id = @batch AND tt.table_name = 'places' AND tt.row_id = x.id
JOIN map_place mm ON mm.place_id = x.id
JOIN t_places t ON t.kakao_place_id = mm.kakao_place_id
SET x.thumbnail_key = tt.old_key, x.thumbnail_source = tt.old_source
WHERE x.thumbnail_key <=> t.thumbnail_key;
DELETE FROM mg_touched WHERE batch_id = @batch;
DELETE FROM mg_place_found_at WHERE batch_id = @batch;

-- 남긴 행의 수를 세고 지운 행의 대응 기록을 정리한다.
DROP TEMPORARY TABLE IF EXISTS rb_kept;
CREATE TEMPORARY TABLE rb_kept (name VARCHAR(40) NOT NULL PRIMARY KEY, n INT NOT NULL);
INSERT INTO rb_kept (name, n)
SELECT 'members_kept', COUNT(*) FROM map_member mm JOIN {{TARGET}}.members x ON x.id = mm.member_id WHERE mm.batch_id = @batch AND mm.inserted = 1
UNION ALL SELECT 'places_kept', COUNT(*) FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id WHERE mm.batch_id = @batch AND mm.inserted = 1
UNION ALL SELECT 'media_kept', COUNT(*) FROM map_media mm JOIN {{TARGET}}.media x ON x.id = mm.media_id WHERE mm.batch_id = @batch AND mm.inserted = 1
UNION ALL SELECT 'shares_kept', COUNT(*) FROM map_share ms JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id WHERE ms.batch_id = @batch
UNION ALL SELECT 'saved_kept', COUNT(*) FROM map_saved ms JOIN {{TARGET}}.saved_places x ON x.id = ms.saved_place_id WHERE ms.batch_id = @batch AND ms.inserted = 1;
DELETE mm FROM map_member mm LEFT JOIN {{TARGET}}.members x ON x.id = mm.member_id WHERE mm.batch_id = @batch AND (x.id IS NULL OR mm.inserted = 0);
DELETE mm FROM map_place mm LEFT JOIN {{TARGET}}.places x ON x.id = mm.place_id WHERE mm.batch_id = @batch AND (x.id IS NULL OR mm.inserted = 0);
DELETE mm FROM map_media mm LEFT JOIN {{TARGET}}.media x ON x.id = mm.media_id WHERE mm.batch_id = @batch AND (x.id IS NULL OR mm.inserted = 0);
DELETE mm FROM map_media_place mm LEFT JOIN {{TARGET}}.media_places x ON x.id = mm.row_id WHERE mm.batch_id = @batch AND x.id IS NULL;
DELETE mm FROM map_share mm LEFT JOIN {{TARGET}}.shared_media x ON x.id = mm.shared_media_id WHERE mm.batch_id = @batch AND x.id IS NULL;
DELETE mm FROM map_saved mm LEFT JOIN {{TARGET}}.saved_places x ON x.id = mm.saved_place_id WHERE mm.batch_id = @batch AND (x.id IS NULL OR mm.inserted = 0);
DELETE FROM map_identity_extra WHERE batch_id = @batch
  AND NOT EXISTS (SELECT 1 FROM map_member mm WHERE mm.src_user_id = map_identity_extra.src_user_id);
UPDATE mg_batch SET rolled_back_at = CURRENT_TIMESTAMP(6) WHERE id = @batch;
COMMIT;

SELECT name, n FROM rb_kept;
SELECT name, n FROM rb_conv_kept;
SELECT (SELECT COUNT(*) FROM {{TARGET}}.members) AS members, (SELECT COUNT(*) FROM {{TARGET}}.places) AS places,
       (SELECT COUNT(*) FROM {{TARGET}}.media) AS media, (SELECT COUNT(*) FROM {{TARGET}}.media_places) AS media_places,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media) AS shares, (SELECT COUNT(*) FROM {{TARGET}}.saved_places) AS saved,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media_saved_places) AS links, (SELECT COUNT(*) FROM {{TARGET}}.shared_media_reports) AS reports;
