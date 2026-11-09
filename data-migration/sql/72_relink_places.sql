-- 게시물에 잘못 붙은 장소를 캡션이 소개한 옳은 장소로 바꾼다(2026-11-09 정콩 결정: 연결을 빼지 말고 옳은 가게로 바꾸고,
-- 카카오에서 찾지 못한 가게만 빼며, 장소가 하나도 남지 않는 게시물만 실패로 바꾼다).
-- 직접 돌리지 않고 batch/make_relink.py로 만든다. 스크립트가 맨 앞에 연결 콜레이션과 @fix를 붙이고, RELINK_ROWS 자리에
-- 바꿀 짝마다 (shortcode, 잘못 붙은 place_id, 옳은 kakao_place_id와 장소 값, 영업시간, 메뉴)를 채운다. 옳은 장소를 못 찾았으면
-- kakao_place_id와 장소 값이 NULL이다.
--
-- 규칙
-- - 게시물의 장소: 잘못 붙은 행의 place_id를 옳은 장소로 바꿔 순서를 지킨다. 옳은 장소를 못 찾았거나 같은 게시물에 이미 붙어
--   있으면 잘못 붙은 행만 지운다.
-- - 옳은 장소가 운영에 없으면 batch처럼 넣는다(사진은 게시물 표지 INSTAGRAM). 있으면 영업시간과 메뉴가 비어 있을 때만 채운다.
-- - 회원 보관함(이 게시물의 공유와 이어진 잘못 붙은 장소 보관)
--   update: 다른 게시물의 지우지 않은 공유와 이어져 있지 않으면 보관 행의 장소를 옳은 장소로 바꾼다(보관 시각과 폴더는 그대로).
--   new: 다른 공유로도 이어져 있으면 그 보관은 두고, 옳은 장소를 새로 보관해 이 게시물의 연결만 옮긴다.
--   merge: 옳은 장소를 이미 보관했으면 연결을 있던 보관으로 옮기고, 잘못 붙은 장소 보관은 남은 연결이 없을 때만 지운다.
--   drop: 옳은 장소를 못 찾았거나 이미 붙어 있으면 70, 71과 같은 규칙으로 연결과 보관을 뺀다.
-- - 장소가 하나도 남지 않는 성공 게시물과 그 성공 공유는 실패(PLACE_NOT_MATCHED)로 바꾼다. 장소 행(places)은 지우지 않는다.
-- 확인이 끝나기 전에는 쓰지 않고, 쓰기는 트랜잭션 하나다. 바꾸거나 지우거나 넣은 행은 작업용 DB의 mg_fix_backup에 원래 값(JSON)을
-- 남긴다. 작업 표(rl_*)는 작업용 DB의 보통 표라 한 쿼리에서 여러 번 읽을 수 있고, 끝에서 지운다.

-- ==== head ====
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};

DROP TABLE IF EXISTS rl_input, rl_target, rl_saved, rl_links, rl_empty, rl_del;
CREATE TABLE rl_input
(
    shortcode              VARCHAR(64)  NOT NULL,
    wrong_place_id         BIGINT       NOT NULL,
    correct_kakao_place_id VARCHAR(64),
    name                   VARCHAR(255),
    category               VARCHAR(100),
    land_lot_address       VARCHAR(255),
    road_address           VARCHAR(255),
    latitude               DECIMAL(13, 10),
    longitude              DECIMAL(13, 10),
    telephone              VARCHAR(30),
    opening_hours          JSON,
    menus                  JSON,
    PRIMARY KEY (shortcode, wrong_place_id)
);
INSERT INTO rl_input (shortcode, wrong_place_id, correct_kakao_place_id, name, category, land_lot_address, road_address, latitude,
                      longitude, telephone, opening_hours, menus)
VALUES
{{RELINK_ROWS}};

CREATE TABLE rl_target
(
    media_id               BIGINT      NOT NULL,
    wrong_place_id         BIGINT      NOT NULL,
    mp_id                  BIGINT      NOT NULL UNIQUE,
    correct_kakao_place_id VARCHAR(64),
    correct_place_id       BIGINT,
    correct_new            TINYINT     NOT NULL DEFAULT 0,
    action                 VARCHAR(10) NOT NULL DEFAULT 'replace',
    PRIMARY KEY (media_id, wrong_place_id)
);
INSERT INTO rl_target (media_id, wrong_place_id, mp_id, correct_kakao_place_id)
SELECT m.id, i.wrong_place_id, mp.id, i.correct_kakao_place_id
FROM rl_input i
JOIN {{TARGET}}.media m ON m.media_shortcode = i.shortcode
JOIN {{TARGET}}.media_places mp ON mp.media_id = m.id AND mp.place_id = i.wrong_place_id;
UPDATE rl_target t JOIN {{TARGET}}.places c ON c.kakao_place_id = t.correct_kakao_place_id SET t.correct_place_id = c.id;
UPDATE rl_target t SET t.correct_new = (t.correct_kakao_place_id IS NOT NULL AND t.correct_place_id IS NULL);
UPDATE rl_target t
SET t.action = IF(t.correct_kakao_place_id IS NULL
                      OR EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id AND mp.place_id = t.correct_place_id),
                  'drop', 'replace');

CREATE TABLE rl_empty (media_id BIGINT NOT NULL PRIMARY KEY);
INSERT INTO rl_empty (media_id)
SELECT DISTINCT t.media_id
FROM rl_target t
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp
                  WHERE mp.media_id = t.media_id AND mp.id NOT IN (SELECT d.mp_id FROM rl_target d WHERE d.action = 'drop'));

-- other_live는 같은 잘못 붙은 장소를 같은 옳은 장소로 바꾸는(또는 같이 빼는) 다른 게시물의 공유는 세지 않는다. 그런 공유만 있으면
-- 한 보관 행을 한 번 바꾸면 되기 때문이다.
CREATE TABLE rl_saved
(
    wrong_saved_id         BIGINT      NOT NULL,
    media_id               BIGINT      NOT NULL,
    member_id              BIGINT      NOT NULL,
    wrong_place_id         BIGINT      NOT NULL,
    correct_kakao_place_id VARCHAR(64),
    correct_place_id       BIGINT,
    correct_saved_id       BIGINT,
    other_live             TINYINT     NOT NULL,
    other_deleted          INT         NOT NULL,
    folder_links           INT         NOT NULL,
    action                 VARCHAR(10) NOT NULL,
    rule                   VARCHAR(10),
    new_saved_at           DATETIME(6),
    PRIMARY KEY (wrong_saved_id, media_id)
);
INSERT INTO rl_saved (wrong_saved_id, media_id, member_id, wrong_place_id, correct_kakao_place_id, correct_place_id, other_live,
                      other_deleted, folder_links, action, new_saved_at)
SELECT sp.id, t.media_id, sp.member_id, t.wrong_place_id, t.correct_kakao_place_id, t.correct_place_id,
       EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l JOIN {{TARGET}}.shared_media os ON os.id = l.shared_media_id
               WHERE l.saved_place_id = sp.id AND os.deleted_at IS NULL
                 AND os.media_id NOT IN (SELECT g.media_id FROM rl_target g
                                         WHERE g.wrong_place_id = t.wrong_place_id AND g.action = t.action
                                           AND g.correct_kakao_place_id <=> t.correct_kakao_place_id)),
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media_saved_places l JOIN {{TARGET}}.shared_media os ON os.id = l.shared_media_id
        WHERE l.saved_place_id = sp.id AND os.media_id <> t.media_id AND os.deleted_at IS NOT NULL),
       (SELECT COUNT(*) FROM {{TARGET}}.folder_saved_places f WHERE f.saved_place_id = sp.id),
       t.action,
       (SELECT MAX(s2.created_at) FROM {{TARGET}}.shared_media s2 WHERE s2.media_id = t.media_id AND s2.member_id = sp.member_id)
FROM rl_target t
JOIN {{TARGET}}.saved_places sp ON sp.place_id = t.wrong_place_id
WHERE EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s
              JOIN {{TARGET}}.shared_media_saved_places l ON l.shared_media_id = s.id
              WHERE s.media_id = t.media_id AND l.saved_place_id = sp.id);
UPDATE rl_saved r JOIN {{TARGET}}.saved_places c ON c.member_id = r.member_id AND c.place_id = r.correct_place_id
SET r.correct_saved_id = c.id;
UPDATE rl_saved
SET rule = CASE WHEN action = 'drop' THEN 'drop'
                WHEN correct_saved_id IS NOT NULL THEN 'merge'
                WHEN other_live = 1 THEN 'new'
                ELSE 'update' END;

CREATE TABLE rl_links
(
    link_id        BIGINT  NOT NULL PRIMARY KEY,
    share_id       BIGINT  NOT NULL,
    wrong_saved_id BIGINT  NOT NULL,
    media_id       BIGINT  NOT NULL,
    dup            TINYINT NOT NULL DEFAULT 0
);
INSERT INTO rl_links (link_id, share_id, wrong_saved_id, media_id)
SELECT l.id, l.shared_media_id, l.saved_place_id, r.media_id
FROM rl_saved r
JOIN {{TARGET}}.shared_media s ON s.media_id = r.media_id
JOIN {{TARGET}}.shared_media_saved_places l ON l.shared_media_id = s.id AND l.saved_place_id = r.wrong_saved_id;
CREATE TABLE rl_del (saved_id BIGINT NOT NULL PRIMARY KEY);

SELECT IF((SELECT COUNT(*) FROM rl_target) = (SELECT COUNT(*) FROM rl_input), 'ok',
          (SELECT 'stop' UNION SELECT 'pair not found on target')) AS assert_pairs;
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_target t JOIN {{TARGET}}.media x ON x.id = t.media_id
                      WHERE x.extraction_status <> 'SUCCEEDED'
                         OR EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id AND s.extraction_status = 'EXTRACTING')),
          'ok', (SELECT 'stop' UNION SELECT 'media not succeeded or extracting')) AS assert_media;
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_input i
                      WHERE i.correct_kakao_place_id IS NOT NULL
                        AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.places c WHERE c.kakao_place_id = i.correct_kakao_place_id)
                        AND (i.name IS NULL OR i.land_lot_address IS NULL OR i.latitude IS NULL OR i.longitude IS NULL)), 'ok',
          (SELECT 'stop' UNION SELECT 'new correct place lacks fields')) AS assert_new_places;
-- 한 게시물의 두 짝이 같은 옳은 장소로 가거나, 한 회원의 서로 다른 보관이 같은 옳은 장소로 겹치면 멈춘다.
SELECT IF(NOT EXISTS (SELECT correct_kakao_place_id FROM rl_target WHERE action = 'replace'
                      GROUP BY media_id, correct_kakao_place_id HAVING COUNT(*) > 1)
              AND NOT EXISTS (SELECT member_id FROM rl_saved WHERE rule = 'update'
                              GROUP BY member_id, correct_kakao_place_id HAVING COUNT(DISTINCT wrong_saved_id) > 1)
              AND NOT EXISTS (SELECT member_id FROM rl_saved WHERE rule IN ('update', 'new')
                              GROUP BY member_id, correct_kakao_place_id HAVING COUNT(DISTINCT rule) > 1),
          'ok', (SELECT 'stop' UNION SELECT 'two pairs to one correct place')) AS assert_unique_correct;
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_empty e JOIN {{TARGET}}.media x ON x.id = e.media_id WHERE x.source_type = 'SEEDED'), 'ok',
          (SELECT 'stop' UNION SELECT 'seeded media would lose all places')) AS assert_not_seeded;
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_saved WHERE rule <> 'update' AND folder_links > 0), 'ok',
          (SELECT 'stop' UNION SELECT 'folder links would be lost')) AS assert_folders;

-- 미리 보기: 짝마다 할 일과, 보관함 규칙마다 바뀌는 보관 수
SELECT x.media_shortcode AS shortcode, t.wrong_place_id, LEFT(w.name, 16) AS wrong_name, t.action,
       t.correct_kakao_place_id AS correct_kakao, LEFT(i.name, 16) AS correct_name, t.correct_place_id, t.correct_new,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id) AS places_now,
       t.media_id IN (SELECT media_id FROM rl_empty) AS media_to_failed
FROM rl_target t
JOIN {{TARGET}}.media x ON x.id = t.media_id
JOIN {{TARGET}}.places w ON w.id = t.wrong_place_id
JOIN rl_input i ON i.shortcode = x.media_shortcode AND i.wrong_place_id = t.wrong_place_id
ORDER BY t.action, x.media_shortcode;
SELECT action, correct_new, COUNT(*) AS pairs, COUNT(DISTINCT media_id) AS media,
       COUNT(DISTINCT correct_kakao_place_id) AS correct_places
FROM rl_target GROUP BY action, correct_new ORDER BY action, correct_new;
SELECT rule, COUNT(*) AS saved_rows, COUNT(DISTINCT member_id) AS members, SUM(other_deleted) AS other_deleted_links,
       SUM(folder_links) AS folder_links
FROM rl_saved GROUP BY rule ORDER BY rule;
SELECT (SELECT COUNT(*) FROM rl_links) AS links_to_move_or_drop,
       (SELECT COUNT(*) FROM rl_empty) AS media_to_failed,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s JOIN rl_empty e ON e.media_id = s.media_id
        WHERE s.extraction_status = 'SUCCEEDED') AS shares_to_failed;

-- ==== begin ====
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
SELECT IF(@fix IS NOT NULL AND NOT EXISTS (SELECT 1 FROM mg_fix_backup WHERE fix = @fix), 'ok',
          (SELECT 'stop' UNION SELECT 'set a new @fix')) AS assert_fix_name;

START TRANSACTION;
-- 고치는 동안 Spring이 같은 게시물과 공유를 바꾸지 못하게 행을 잠근다.
SELECT COUNT(*) INTO @locked_media FROM {{TARGET}}.media WHERE id IN (SELECT media_id FROM rl_target) FOR UPDATE;
SELECT COUNT(*) INTO @locked_shares FROM {{TARGET}}.shared_media WHERE media_id IN (SELECT media_id FROM rl_target) FOR UPDATE;

-- ==== apply ====
-- 1. 옳은 장소: 운영에 없으면 넣고, 있으면 비어 있는 영업시간과 메뉴만 채운다. 여러 게시물이 같은 새 장소로 가면 한 번만 넣고,
--    사진은 게시물 번호가 가장 작은 게시물의 표지를 쓴다.
INSERT INTO {{TARGET}}.places (kakao_place_id, name, category, land_lot_address, road_address, latitude, longitude,
                               kakao_place_url, telephone, thumbnail_key, thumbnail_source, opening_hours, menus, created_at)
SELECT i.correct_kakao_place_id, i.name, i.category, i.land_lot_address, i.road_address, i.latitude, i.longitude,
       CONCAT('https://place.map.kakao.com/', i.correct_kakao_place_id), i.telephone, x.thumbnail_key,
       IF(x.thumbnail_key IS NULL, NULL, 'INSTAGRAM'), i.opening_hours, i.menus, CURRENT_TIMESTAMP(6)
FROM (SELECT correct_kakao_place_id, MIN(media_id) AS media_id
      FROM rl_target WHERE action = 'replace' AND correct_new = 1 GROUP BY correct_kakao_place_id) f
JOIN rl_target t ON t.correct_kakao_place_id = f.correct_kakao_place_id AND t.media_id = f.media_id
JOIN {{TARGET}}.media x ON x.id = t.media_id
JOIN rl_input i ON i.shortcode = x.media_shortcode AND i.wrong_place_id = t.wrong_place_id;
UPDATE rl_target t JOIN {{TARGET}}.places c ON c.kakao_place_id = t.correct_kakao_place_id
SET t.correct_place_id = c.id
WHERE t.correct_new = 1;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'places', c.id, 'insert', JSON_OBJECT('id', c.id, 'kakao_place_id', c.kakao_place_id)
FROM {{TARGET}}.places c
WHERE c.kakao_place_id IN (SELECT correct_kakao_place_id FROM rl_target WHERE action = 'replace' AND correct_new = 1);
UPDATE rl_saved r JOIN rl_target t ON t.media_id = r.media_id AND t.wrong_place_id = r.wrong_place_id
SET r.correct_place_id = t.correct_place_id;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'places', c.id, 'update', JSON_OBJECT('opening_hours', c.opening_hours, 'menus', c.menus)
FROM {{TARGET}}.places c
WHERE EXISTS (SELECT 1 FROM rl_target t
              JOIN {{TARGET}}.media x ON x.id = t.media_id
              JOIN rl_input i ON i.shortcode = x.media_shortcode AND i.wrong_place_id = t.wrong_place_id
              WHERE t.correct_place_id = c.id AND t.action = 'replace' AND t.correct_new = 0
                AND ((c.opening_hours IS NULL AND i.opening_hours IS NOT NULL) OR (c.menus IS NULL AND i.menus IS NOT NULL)));
UPDATE {{TARGET}}.places c
JOIN rl_target t ON t.correct_place_id = c.id AND t.action = 'replace' AND t.correct_new = 0
JOIN {{TARGET}}.media x ON x.id = t.media_id
JOIN rl_input i ON i.shortcode = x.media_shortcode AND i.wrong_place_id = t.wrong_place_id
SET c.opening_hours = COALESCE(c.opening_hours, i.opening_hours), c.menus = COALESCE(c.menus, i.menus);

-- 2. 게시물의 장소: 바꿀 행은 place_id만 바꿔 순서를 지키고, 뺄 행은 지운다.
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media_places', mp.id, IF(t.action = 'replace', 'update', 'delete'),
       JSON_OBJECT('id', mp.id, 'media_id', mp.media_id, 'place_id', mp.place_id)
FROM {{TARGET}}.media_places mp JOIN rl_target t ON t.mp_id = mp.id;
UPDATE {{TARGET}}.media_places mp JOIN rl_target t ON t.mp_id = mp.id AND t.action = 'replace'
SET mp.place_id = t.correct_place_id;
DELETE mp FROM {{TARGET}}.media_places mp JOIN rl_target t ON t.mp_id = mp.id AND t.action = 'drop';

-- 3. 보관: update는 보관 행의 장소를 바꾸고, new는 옳은 장소를 새로 보관한다.
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'saved_places', sp.id, 'update', JSON_OBJECT('id', sp.id, 'member_id', sp.member_id, 'place_id', sp.place_id)
FROM {{TARGET}}.saved_places sp JOIN (SELECT DISTINCT wrong_saved_id FROM rl_saved WHERE rule = 'update') g ON g.wrong_saved_id = sp.id;
UPDATE {{TARGET}}.saved_places sp JOIN rl_saved r ON r.wrong_saved_id = sp.id AND r.rule = 'update'
SET sp.place_id = r.correct_place_id;
-- 같은 회원이 같은 옳은 장소로 가는 게시물을 여럿 공유했으면 보관은 하나만 넣는다.
INSERT INTO {{TARGET}}.saved_places (member_id, place_id, last_saved_at)
SELECT r.member_id, r.correct_place_id, MAX(COALESCE(r.new_saved_at, CURRENT_TIMESTAMP(6)))
FROM rl_saved r WHERE r.rule = 'new' GROUP BY r.member_id, r.correct_place_id;
UPDATE rl_saved r JOIN {{TARGET}}.saved_places c ON c.member_id = r.member_id AND c.place_id = r.correct_place_id
SET r.correct_saved_id = c.id
WHERE r.rule = 'new';
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'saved_places', g.correct_saved_id, 'insert', JSON_OBJECT('id', g.correct_saved_id, 'member_id', g.member_id)
FROM (SELECT DISTINCT correct_saved_id, member_id FROM rl_saved WHERE rule = 'new') g;

-- 4. 연결: new와 merge는 옳은 보관으로 옮기고(이미 이어져 있으면 지움), drop은 지운다. update는 보관 행이 바뀌어 그대로 둔다.
UPDATE rl_links k JOIN rl_saved r ON r.wrong_saved_id = k.wrong_saved_id AND r.media_id = k.media_id AND r.rule IN ('new', 'merge')
SET k.dup = EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places d
                    WHERE d.saved_place_id = r.correct_saved_id AND d.shared_media_id = k.share_id);
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'shared_media_saved_places', l.id, IF(r.rule = 'drop' OR k.dup = 1, 'delete', 'update'),
       JSON_OBJECT('id', l.id, 'saved_place_id', l.saved_place_id, 'shared_media_id', l.shared_media_id,
                   'created_at', DATE_FORMAT(l.created_at, '%Y-%m-%d %H:%i:%s.%f'))
FROM {{TARGET}}.shared_media_saved_places l
JOIN rl_links k ON k.link_id = l.id
JOIN rl_saved r ON r.wrong_saved_id = k.wrong_saved_id AND r.media_id = k.media_id AND r.rule IN ('new', 'merge', 'drop');
DELETE l FROM {{TARGET}}.shared_media_saved_places l
JOIN rl_links k ON k.link_id = l.id
JOIN rl_saved r ON r.wrong_saved_id = k.wrong_saved_id AND r.media_id = k.media_id
WHERE r.rule = 'drop' OR (r.rule IN ('new', 'merge') AND k.dup = 1);
UPDATE {{TARGET}}.shared_media_saved_places l
JOIN rl_links k ON k.link_id = l.id AND k.dup = 0
JOIN rl_saved r ON r.wrong_saved_id = k.wrong_saved_id AND r.media_id = k.media_id AND r.rule IN ('new', 'merge')
SET l.saved_place_id = r.correct_saved_id;

-- 5. 연결을 옮기거나 지운 뒤, 지우지 않은 공유와 하나도 이어지지 않은 잘못 붙은 장소 보관을 지운다(update 행은 남는다).
--    지운 공유와 이은 연결은 외래 키로 함께 지워지므로 남긴다.
INSERT INTO rl_del (saved_id)
SELECT DISTINCT r.wrong_saved_id
FROM rl_saved r
WHERE r.rule <> 'update'
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l
                  JOIN {{TARGET}}.shared_media os ON os.id = l.shared_media_id AND os.deleted_at IS NULL
                  WHERE l.saved_place_id = r.wrong_saved_id);
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'shared_media_saved_places', l.id, 'cascade',
       JSON_OBJECT('id', l.id, 'saved_place_id', l.saved_place_id, 'shared_media_id', l.shared_media_id,
                   'created_at', DATE_FORMAT(l.created_at, '%Y-%m-%d %H:%i:%s.%f'))
FROM {{TARGET}}.shared_media_saved_places l JOIN rl_del d ON d.saved_id = l.saved_place_id;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'saved_places', sp.id, 'delete',
       JSON_OBJECT('id', sp.id, 'member_id', sp.member_id, 'place_id', sp.place_id,
                   'last_saved_at', DATE_FORMAT(sp.last_saved_at, '%Y-%m-%d %H:%i:%s.%f'))
FROM {{TARGET}}.saved_places sp JOIN rl_del d ON d.saved_id = sp.id;
DELETE sp FROM {{TARGET}}.saved_places sp JOIN rl_del d ON d.saved_id = sp.id;

-- 6. 장소가 하나도 남지 않는 성공 게시물과 그 성공 공유를 실패로 바꾼다.
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media', x.id, 'update',
       JSON_OBJECT('extraction_status', x.extraction_status, 'failure_reason', x.failure_reason, 'extraction_version', x.extraction_version)
FROM {{TARGET}}.media x JOIN rl_empty e ON e.media_id = x.id;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'shared_media', s.id, 'update',
       JSON_OBJECT('extraction_status', s.extraction_status, 'failure_reason', s.failure_reason, 'extraction_version', s.extraction_version)
FROM {{TARGET}}.shared_media s JOIN rl_empty e ON e.media_id = s.media_id
WHERE s.extraction_status = 'SUCCEEDED';
UPDATE {{TARGET}}.media x JOIN rl_empty e ON e.media_id = x.id
SET x.extraction_status = 'FAILED', x.failure_reason = 'PLACE_NOT_MATCHED'
WHERE x.extraction_status = 'SUCCEEDED'
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id);
UPDATE {{TARGET}}.shared_media s JOIN rl_empty e ON e.media_id = s.media_id
SET s.extraction_status = 'FAILED', s.failure_reason = 'PLACE_NOT_MATCHED'
WHERE s.extraction_status = 'SUCCEEDED';

-- ==== tail ====
COMMIT;

-- 결과: 남긴 원래 값 수와, 짝마다 지금 게시물에 붙은 장소
SELECT table_name, action, COUNT(*) AS rows_changed FROM mg_fix_backup WHERE fix = @fix GROUP BY table_name, action ORDER BY table_name, action;
SELECT x.media_shortcode AS shortcode, t.action, t.wrong_place_id, t.correct_place_id,
       EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id AND mp.place_id = t.wrong_place_id) AS wrong_still_linked,
       EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id AND mp.place_id = t.correct_place_id) AS correct_linked,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id) AS places_now,
       x.extraction_status AS media_status
FROM rl_target t JOIN {{TARGET}}.media x ON x.id = t.media_id
ORDER BY t.action, x.media_shortcode;
-- 위 표를 할 일마다 더한 값(wrong_still_linked는 0, correct_linked는 옳은 장소가 있는 짝 수여야 한다)
SELECT t.action, COUNT(*) AS pairs,
       SUM(EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id AND mp.place_id = t.wrong_place_id)) AS wrong_still_linked,
       SUM(EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id AND mp.place_id = t.correct_place_id)) AS correct_linked,
       SUM(x.extraction_status = 'FAILED') AS media_failed
FROM rl_target t JOIN {{TARGET}}.media x ON x.id = t.media_id
GROUP BY t.action ORDER BY t.action;
-- 이 게시물의 지우지 않은 공유마다 잘못 붙은 장소 보관과 아직 이어진 연결(0이어야 한다)
SELECT COUNT(*) AS wrong_links_left
FROM rl_target t
JOIN {{TARGET}}.shared_media s ON s.media_id = t.media_id AND s.deleted_at IS NULL
JOIN {{TARGET}}.shared_media_saved_places l ON l.shared_media_id = s.id
JOIN {{TARGET}}.saved_places sp ON sp.id = l.saved_place_id AND sp.place_id = t.wrong_place_id;
DROP TABLE IF EXISTS rl_input, rl_target, rl_saved, rl_links, rl_empty, rl_del;
