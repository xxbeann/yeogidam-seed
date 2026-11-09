-- 1.1.x 앱이 잘못 붙인 장소 5곳을 운영에서 뺀다(2026-10-26 정콩 결정). 규칙과 지울 행은 70_wrong_places_check.sql과 같고,
-- 먼저 70으로 숫자를 본 뒤 돌린다. 한 트랜잭션이라 중간에 멈추면 아무것도 바뀌지 않는다. 다시 돌리면 지울 행이 없어 0행이다.
-- 지우거나 바꾸는 행은 작업용 DB의 mg_fix_backup에 원래 값(JSON)을 남긴다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};

CREATE TABLE IF NOT EXISTS mg_fix_backup
(
    id         BIGINT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
    fix        VARCHAR(40) NOT NULL,
    table_name VARCHAR(40) NOT NULL,
    row_id     BIGINT      NOT NULL,
    action     VARCHAR(10) NOT NULL,
    payload    JSON        NOT NULL,
    saved_at   DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
);
SET @fix = 'wrong_places_1026';

-- 지울 행(70_wrong_places_check.sql과 같은 규칙)
DROP TEMPORARY TABLE IF EXISTS wp_pair;
CREATE TEMPORARY TABLE wp_pair
(
    shortcode      VARCHAR(64) NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    PRIMARY KEY (shortcode, kakao_place_id)
);
INSERT INTO wp_pair (shortcode, kakao_place_id)
VALUES ('DedubjHk7Le', '1642739129'), ('DedubjHk7Le', '15850195'), ('DRjkcdJkg4C', '21344837'), ('Ddin_vqE5VE', '459267599'),
       ('Degg1dYsQ0g', '1717847014');

START TRANSACTION;
DROP TEMPORARY TABLE IF EXISTS wp_target;
CREATE TEMPORARY TABLE wp_target
(
    shortcode      VARCHAR(64) NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    media_id       BIGINT      NOT NULL,
    place_id       BIGINT      NOT NULL,
    PRIMARY KEY (media_id, place_id)
);
INSERT INTO wp_target (shortcode, kakao_place_id, media_id, place_id)
SELECT w.shortcode, w.kakao_place_id, m.id, p.id
FROM wp_pair w
JOIN {{TARGET}}.media m ON m.media_shortcode = w.shortcode
JOIN {{TARGET}}.places p ON p.kakao_place_id = w.kakao_place_id;
-- 고치는 동안 Spring이 같은 게시물과 공유를 바꾸지 못하게 행을 잠근다.
SELECT COUNT(*) INTO @locked_media FROM {{TARGET}}.media m WHERE m.id IN (SELECT media_id FROM wp_target) FOR UPDATE;
SELECT COUNT(*) INTO @locked_shares FROM {{TARGET}}.shared_media s WHERE s.media_id IN (SELECT media_id FROM wp_target) FOR UPDATE;
DROP TEMPORARY TABLE IF EXISTS wp_mp;
CREATE TEMPORARY TABLE wp_mp (id BIGINT NOT NULL PRIMARY KEY, media_id BIGINT NOT NULL);
INSERT INTO wp_mp (id, media_id)
SELECT mp.id, mp.media_id FROM wp_target t JOIN {{TARGET}}.media_places mp ON mp.media_id = t.media_id AND mp.place_id = t.place_id;
DROP TEMPORARY TABLE IF EXISTS wp_links;
CREATE TEMPORARY TABLE wp_links (id BIGINT NOT NULL PRIMARY KEY, saved_place_id BIGINT NOT NULL);
INSERT INTO wp_links (id, saved_place_id)
SELECT DISTINCT l.id, l.saved_place_id
FROM wp_target t
JOIN {{TARGET}}.shared_media s ON s.media_id = t.media_id
JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = t.place_id
JOIN {{TARGET}}.shared_media_saved_places l ON l.saved_place_id = sp.id AND l.shared_media_id = s.id;
DROP TEMPORARY TABLE IF EXISTS wp_saved;
CREATE TEMPORARY TABLE wp_saved (id BIGINT NOT NULL PRIMARY KEY, member_id BIGINT NOT NULL, place_id BIGINT NOT NULL);
INSERT INTO wp_saved (id, member_id, place_id)
SELECT DISTINCT sp.id, sp.member_id, sp.place_id
FROM wp_target t
JOIN {{TARGET}}.shared_media s ON s.media_id = t.media_id
JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = t.place_id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l
                  JOIN {{TARGET}}.shared_media os ON os.id = l.shared_media_id AND os.deleted_at IS NULL
                  WHERE l.saved_place_id = sp.id AND l.id NOT IN (SELECT id FROM wp_links));
DROP TEMPORARY TABLE IF EXISTS wp_empty;
CREATE TEMPORARY TABLE wp_empty (media_id BIGINT NOT NULL PRIMARY KEY);
INSERT INTO wp_empty (media_id)
SELECT x.id
FROM {{TARGET}}.media x
WHERE x.id IN (SELECT media_id FROM wp_target) AND x.extraction_status = 'SUCCEEDED'
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id AND mp.id NOT IN (SELECT id FROM wp_mp));
-- 장소가 모두 빠지는 게시물이 SEEDED면 실패로 바꿀 수 없으므로(chk_media_seeded_succeeded) 멈춘다.
SELECT IF(NOT EXISTS (SELECT 1 FROM {{TARGET}}.media x JOIN wp_empty e ON e.media_id = x.id WHERE x.source_type = 'SEEDED'), 'ok',
          (SELECT 'stop' UNION SELECT 'seeded media would lose all places')) AS assert_not_seeded;

-- 원래 값 남기기
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'shared_media_saved_places', l.id, 'delete',
       JSON_OBJECT('id', l.id, 'saved_place_id', l.saved_place_id, 'shared_media_id', l.shared_media_id,
                   'created_at', DATE_FORMAT(l.created_at, '%Y-%m-%d %H:%i:%s.%f'))
FROM {{TARGET}}.shared_media_saved_places l JOIN wp_links w ON w.id = l.id;
-- 지운 공유와 이은 연결은 보관을 지울 때 외래 키(ON DELETE CASCADE)로 함께 지워지므로 따로 남긴다.
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'shared_media_saved_places', l.id, 'cascade',
       JSON_OBJECT('id', l.id, 'saved_place_id', l.saved_place_id, 'shared_media_id', l.shared_media_id,
                   'created_at', DATE_FORMAT(l.created_at, '%Y-%m-%d %H:%i:%s.%f'))
FROM {{TARGET}}.shared_media_saved_places l JOIN wp_saved w ON w.id = l.saved_place_id
WHERE l.id NOT IN (SELECT id FROM wp_links);
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'saved_places', sp.id, 'delete',
       JSON_OBJECT('id', sp.id, 'member_id', sp.member_id, 'place_id', sp.place_id,
                   'last_saved_at', DATE_FORMAT(sp.last_saved_at, '%Y-%m-%d %H:%i:%s.%f'))
FROM {{TARGET}}.saved_places sp JOIN wp_saved w ON w.id = sp.id;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media_places', mp.id, 'delete', JSON_OBJECT('id', mp.id, 'media_id', mp.media_id, 'place_id', mp.place_id)
FROM {{TARGET}}.media_places mp JOIN wp_mp w ON w.id = mp.id;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media', x.id, 'update',
       JSON_OBJECT('extraction_status', x.extraction_status, 'failure_reason', x.failure_reason, 'extraction_version', x.extraction_version)
FROM {{TARGET}}.media x JOIN wp_empty e ON e.media_id = x.id;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'shared_media', s.id, 'update',
       JSON_OBJECT('extraction_status', s.extraction_status, 'failure_reason', s.failure_reason, 'extraction_version', s.extraction_version)
FROM {{TARGET}}.shared_media s JOIN wp_empty e ON e.media_id = s.media_id
WHERE s.extraction_status = 'SUCCEEDED';

-- 고치기: 연결, 보관, 게시물의 장소 순서로 지우고, 장소가 모두 빠진 게시물과 그 성공 공유를 실패로 바꾼다.
DELETE l FROM {{TARGET}}.shared_media_saved_places l JOIN wp_links w ON w.id = l.id;
SET @links_deleted = ROW_COUNT();
DELETE sp FROM {{TARGET}}.saved_places sp JOIN wp_saved w ON w.id = sp.id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l
                  JOIN {{TARGET}}.shared_media os ON os.id = l.shared_media_id AND os.deleted_at IS NULL
                  WHERE l.saved_place_id = sp.id);
SET @saved_deleted = ROW_COUNT();
DELETE mp FROM {{TARGET}}.media_places mp JOIN wp_mp w ON w.id = mp.id;
SET @media_places_deleted = ROW_COUNT();
UPDATE {{TARGET}}.media x JOIN wp_empty e ON e.media_id = x.id
SET x.extraction_status = 'FAILED', x.failure_reason = 'PLACE_NOT_EXTRACTED'
WHERE x.extraction_status = 'SUCCEEDED'
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id);
SET @media_failed = ROW_COUNT();
UPDATE {{TARGET}}.shared_media s JOIN wp_empty e ON e.media_id = s.media_id
SET s.extraction_status = 'FAILED', s.failure_reason = 'PLACE_NOT_EXTRACTED'
WHERE s.extraction_status = 'SUCCEEDED';
SET @shares_failed = ROW_COUNT();
COMMIT;

SELECT @links_deleted AS links_deleted, @saved_deleted AS saved_deleted, @media_places_deleted AS media_places_deleted,
       @media_failed AS media_failed, @shares_failed AS shares_failed;
SELECT table_name, action, COUNT(*) AS backed_up FROM mg_fix_backup WHERE fix = @fix GROUP BY table_name, action ORDER BY table_name;
