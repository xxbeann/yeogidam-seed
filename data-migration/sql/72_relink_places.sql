-- 게시물에 잘못 붙은 장소를 캡션이 소개한 옳은 장소로 바꾼다(2026-11-09 정콩 결정: 연결을 빼지 말고 옳은 가게로 바꾸고,
-- 카카오에서 찾지 못한 가게만 빼며, 장소가 하나도 남지 않는 게시물만 실패로 바꾼다).
-- 직접 돌리지 않고 batch/make_relink.py로 만든다. 스크립트가 맨 앞에 연결 콜레이션과 @fix를 붙이고, RELINK_ROWS 자리에
-- 바꿀 짝마다 (shortcode, 잘못 붙은 place_id, 옳은 장소의 지도 제공자와 외부 ID와 나라, 운영에 있다고 본 place_id, 장소 값,
-- 영업시간, 메뉴)를 채운다. 옳은 장소를 못 찾았으면 지도 제공자부터 장소 값까지 NULL이다.
--
-- 규칙
-- - 게시물의 장소: 잘못 붙은 행의 place_id를 옳은 장소로 바꿔 순서를 지킨다. 옳은 장소를 못 찾았거나 같은 게시물에 이미 붙어
--   있으면 잘못 붙은 행만 지운다.
-- - 옳은 장소가 운영에 없으면 batch처럼 넣는다(사진은 카카오 대표 사진 KAKAO, 없으면 게시물 표지 INSTAGRAM). 있으면 영업시간과 메뉴가 비어 있을 때만 채운다.
-- - 장소는 26_fill_batch.sql처럼 Flyway V7의 map_provider와 external_place_id로 찾는다. 카카오 장소는 'KAKAO'와 카카오 ID이고,
--   새 장소에는 country_code 'KR'과 kakao_place_id도 채운다.
-- - 옳은 장소가 해외라 Google에만 있으면(2026-11-19 정콩 결정) 'GOOGLE'과 Places API 장소 ID로 찾는다. 새 장소는 앱이 넣는 Google
--   장소처럼 kakao_place_id, 카카오 주소, 전화번호, 영업시간, 메뉴 없이 Places API 값(이름, 주소, 나라, 좌표, 업종)으로 넣는다.
--   운영에 있다고 본 장소(expected_place_id)는 찾은 장소가 그 장소인지 확인에서 본다.
-- - 회원 보관함(이 게시물의 공유와 이어진 잘못 붙은 장소 보관)
--   update: 다른 게시물의 지우지 않은 공유와 이어져 있지 않으면 보관 행의 장소를 옳은 장소로 바꾼다(보관 시각과 폴더는 그대로).
--   new: 다른 공유로도 이어져 있으면 그 보관은 두고, 옳은 장소를 새로 보관해 이 게시물의 연결만 옮긴다.
--   merge: 옳은 장소를 이미 보관했으면 연결을 있던 보관으로 옮기고, 잘못 붙은 장소 보관은 남은 연결이 없을 때만 지운다.
--   drop: 옳은 장소를 못 찾았거나 이미 붙어 있으면 70, 71과 같은 규칙으로 연결과 보관을 뺀다.
-- - 장소가 하나도 남지 않는 성공 게시물과 그 성공 공유는 실패(PLACE_NOT_MATCHED)로 바꾼다. 장소 행(places)은 지우지 않는다.
-- - 새로 붙이기(ADD_ROWS, 2026-11-10 정콩 결정으로 서촌과 성수 게시물에 소개한 가게를 붙인다): 게시물의 기존 연결을 이번에 모두
--   빼는 게시물에만 붙이고, 칸 순서(ord)대로 넣어 id 순서가 칸 순서가 된다. 장소가 운영에 없으면 바꾸기와 같이 넣고, 지우지 않은
--   성공 공유의 회원마다 보관(없을 때만, 시각은 그 회원의 마지막 공유)과 공유 연결을 batch(26)처럼 만든다. 붙이는 게시물은 실패로
--   바꾸지 않는다.
-- - 칸 순서(LIST_ROWS, 2026-11-11 정콩 결정 「게시물 순서대로」): 기존 연결을 두고 그 사이에 칸을 붙이는 게시물은 게시물마다 칸 순서
--   (position)와 칸마다 지금 연결(link_id)이나 붙일 장소(add_key, 'KAKAO:<카카오 ID>'나 'GOOGLE:<장소 ID>')를 받는다. 바꾸기와 빼기를 한 뒤 그 게시물의 연결을 모두
--   지우고 칸 순서대로 다시 넣어 id 순서가 칸 순서가 되게 한다. 바뀌는 것은 media_places 행 번호뿐이고 장소, 보관, 공유 연결은
--   그대로다(앱은 게시물의 장소를 id 순서로 보여 주고, media_places.id를 가리키는 표는 없다).
-- 확인이 끝나기 전에는 쓰지 않고, 쓰기는 트랜잭션 하나다. 바꾸거나 지우거나 넣은 행은 작업용 DB의 mg_fix_backup에 원래 값(JSON)을
-- 남긴다. 작업 표(rl_*)는 작업용 DB의 보통 표라 한 쿼리에서 여러 번 읽을 수 있고, 끝에서 지운다.

-- ==== head ====
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};
-- 아래 작업 표를 채울 때부터 V7 컬럼으로 장소를 찾으므로, V7이 없으면 맨 앞에서 멈춘다.
SELECT IF((SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = '{{TARGET}}' AND table_name = 'places'
             AND column_name IN ('map_provider', 'external_place_id', 'country_code')) = 3, 'ok',
          (SELECT 'stop' UNION SELECT 'target has no V7 place key columns')) AS assert_v7_columns;

DROP TABLE IF EXISTS rl_input, rl_target, rl_saved, rl_links, rl_empty, rl_del, rl_add, rl_add_need, rl_order;
CREATE TABLE rl_input
(
    shortcode           VARCHAR(64)  NOT NULL,
    wrong_place_id      BIGINT       NOT NULL,
    correct_provider    VARCHAR(20),
    correct_external_id VARCHAR(255),
    correct_country     CHAR(2),
    expected_place_id   BIGINT,
    name                VARCHAR(255),
    category            VARCHAR(100),
    land_lot_address    VARCHAR(255),
    road_address        VARCHAR(255),
    latitude            DECIMAL(13, 10),
    longitude           DECIMAL(13, 10),
    telephone           VARCHAR(30),
    opening_hours       JSON,
    menus               JSON,
    thumbnail_key       VARCHAR(255),
    PRIMARY KEY (shortcode, wrong_place_id)
);
INSERT INTO rl_input (shortcode, wrong_place_id, correct_provider, correct_external_id, correct_country, expected_place_id, name,
                      category, land_lot_address, road_address, latitude, longitude, telephone, opening_hours, menus,
                      thumbnail_key)
VALUES
{{RELINK_ROWS}};

CREATE TABLE rl_target
(
    media_id            BIGINT      NOT NULL,
    wrong_place_id      BIGINT      NOT NULL,
    mp_id               BIGINT      NOT NULL UNIQUE,
    correct_provider    VARCHAR(20),
    correct_external_id VARCHAR(255),
    correct_place_id    BIGINT,
    correct_new         TINYINT     NOT NULL DEFAULT 0,
    action              VARCHAR(10) NOT NULL DEFAULT 'replace',
    PRIMARY KEY (media_id, wrong_place_id)
);
INSERT INTO rl_target (media_id, wrong_place_id, mp_id, correct_provider, correct_external_id)
SELECT m.id, i.wrong_place_id, mp.id, i.correct_provider, i.correct_external_id
FROM rl_input i
JOIN {{TARGET}}.media m ON m.media_shortcode = i.shortcode
JOIN {{TARGET}}.media_places mp ON mp.media_id = m.id AND mp.place_id = i.wrong_place_id;
UPDATE rl_target t
JOIN {{TARGET}}.places c ON c.map_provider = t.correct_provider AND c.external_place_id = t.correct_external_id
SET t.correct_place_id = c.id;
UPDATE rl_target t SET t.correct_new = (t.correct_external_id IS NOT NULL AND t.correct_place_id IS NULL);
UPDATE rl_target t
SET t.action = IF(t.correct_external_id IS NULL
                      OR EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id AND mp.place_id = t.correct_place_id),
                  'drop', 'replace');

-- 새로 붙일 칸: 게시물과 장소를 찾고, 운영에 없는 장소는 place_new로 표시한다.
CREATE TABLE rl_add
(
    shortcode        VARCHAR(64)     NOT NULL,
    ord              INT             NOT NULL,
    add_key           VARCHAR(300)    NOT NULL,
    add_provider      VARCHAR(20)     NOT NULL,
    add_external_id   VARCHAR(255)    NOT NULL,
    add_country       CHAR(2)         NOT NULL,
    expected_place_id BIGINT,
    name             VARCHAR(255)    NOT NULL,
    category         VARCHAR(100),
    land_lot_address VARCHAR(255)    NOT NULL,
    road_address     VARCHAR(255),
    latitude         DECIMAL(13, 10) NOT NULL,
    longitude        DECIMAL(13, 10) NOT NULL,
    telephone        VARCHAR(30),
    opening_hours    JSON,
    menus            JSON,
    thumbnail_key    VARCHAR(255),
    media_id         BIGINT,
    place_id         BIGINT,
    place_new        TINYINT         NOT NULL DEFAULT 0,
    PRIMARY KEY (shortcode, ord),
    UNIQUE KEY uk_rl_add_place (shortcode, add_key)
);
{{ADD_ROWS}}
UPDATE rl_add a JOIN {{TARGET}}.media m ON m.media_shortcode = a.shortcode SET a.media_id = m.id;
UPDATE rl_add a JOIN {{TARGET}}.places c ON c.map_provider = a.add_provider AND c.external_place_id = a.add_external_id
SET a.place_id = c.id;
UPDATE rl_add SET place_new = (place_id IS NULL);
-- 칸 순서: final_key는 바꾸기와 빼기를 한 뒤 그 칸에 남을 장소(지도 제공자:외부 ID)로, 미리 보기와 같은 장소가 두 칸에 남는지
-- 확인하는 데만 쓴다. place_id는 쓰기 단계에서 채운다.
CREATE TABLE rl_order
(
    shortcode      VARCHAR(64)  NOT NULL,
    position       INT          NOT NULL,
    link_id        BIGINT,
    add_key        VARCHAR(300),
    media_id       BIGINT,
    final_key      VARCHAR(300),
    place_id       BIGINT,
    PRIMARY KEY (shortcode, position),
    UNIQUE KEY uk_rl_order_link (link_id),
    UNIQUE KEY uk_rl_order_add (shortcode, add_key)
);
{{LIST_ROWS}}
UPDATE rl_order o JOIN {{TARGET}}.media m ON m.media_shortcode = o.shortcode SET o.media_id = m.id;
UPDATE rl_order o
JOIN {{TARGET}}.media_places mp ON mp.id = o.link_id AND mp.media_id = o.media_id
JOIN {{TARGET}}.places p ON p.id = mp.place_id
SET o.final_key = CONCAT(p.map_provider, ':', p.external_place_id);
UPDATE rl_order o JOIN rl_target t ON t.mp_id = o.link_id
SET o.final_key = IF(t.action = 'replace', CONCAT(t.correct_provider, ':', t.correct_external_id), NULL);
UPDATE rl_order SET final_key = add_key WHERE add_key IS NOT NULL;
CREATE TABLE rl_add_need
(
    member_id     BIGINT      NOT NULL,
    place_id      BIGINT      NOT NULL,
    ord           INT         NOT NULL,
    last_saved_at DATETIME(6) NOT NULL,
    existed       TINYINT     NOT NULL,
    PRIMARY KEY (member_id, place_id)
);

CREATE TABLE rl_empty (media_id BIGINT NOT NULL PRIMARY KEY);
INSERT INTO rl_empty (media_id)
SELECT DISTINCT t.media_id
FROM rl_target t
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp
                  WHERE mp.media_id = t.media_id AND mp.id NOT IN (SELECT d.mp_id FROM rl_target d WHERE d.action = 'drop'))
  AND NOT EXISTS (SELECT 1 FROM rl_add a WHERE a.media_id = t.media_id);

-- other_live는 같은 잘못 붙은 장소를 같은 옳은 장소로 바꾸는(또는 같이 빼는) 다른 게시물의 공유는 세지 않는다. 그런 공유만 있으면
-- 한 보관 행을 한 번 바꾸면 되기 때문이다.
CREATE TABLE rl_saved
(
    wrong_saved_id      BIGINT      NOT NULL,
    media_id            BIGINT      NOT NULL,
    member_id           BIGINT      NOT NULL,
    wrong_place_id      BIGINT      NOT NULL,
    correct_provider    VARCHAR(20),
    correct_external_id VARCHAR(255),
    correct_place_id    BIGINT,
    correct_saved_id    BIGINT,
    other_live          TINYINT     NOT NULL,
    other_deleted       INT         NOT NULL,
    folder_links        INT         NOT NULL,
    action              VARCHAR(10) NOT NULL,
    rule                VARCHAR(10),
    new_saved_at        DATETIME(6),
    PRIMARY KEY (wrong_saved_id, media_id)
);
INSERT INTO rl_saved (wrong_saved_id, media_id, member_id, wrong_place_id, correct_provider, correct_external_id, correct_place_id,
                      other_live, other_deleted, folder_links, action, new_saved_at)
SELECT sp.id, t.media_id, sp.member_id, t.wrong_place_id, t.correct_provider, t.correct_external_id, t.correct_place_id,
       EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l JOIN {{TARGET}}.shared_media os ON os.id = l.shared_media_id
               WHERE l.saved_place_id = sp.id AND os.deleted_at IS NULL
                 AND os.media_id NOT IN (SELECT g.media_id FROM rl_target g
                                         WHERE g.wrong_place_id = t.wrong_place_id AND g.action = t.action
                                           AND g.correct_provider <=> t.correct_provider
                                           AND g.correct_external_id <=> t.correct_external_id)),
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
                      WHERE i.correct_external_id IS NOT NULL
                        AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.places c
                                        WHERE c.map_provider = i.correct_provider AND c.external_place_id = i.correct_external_id)
                        AND (i.name IS NULL OR i.land_lot_address IS NULL OR i.latitude IS NULL OR i.longitude IS NULL
                             OR i.correct_country IS NULL)), 'ok',
          (SELECT 'stop' UNION SELECT 'new correct place lacks fields')) AS assert_new_places;
-- 옳은 장소의 지도 제공자는 KAKAO(나라 KR)나 GOOGLE이고, 운영에 있다고 본 장소는 찾은 장소와 같아야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_input i
                      WHERE i.correct_external_id IS NOT NULL
                        AND NOT ((i.correct_provider = 'KAKAO' AND i.correct_country = 'KR') OR i.correct_provider = 'GOOGLE'))
              AND NOT EXISTS (SELECT 1 FROM rl_input i
                              JOIN {{TARGET}}.media m ON m.media_shortcode = i.shortcode
                              JOIN rl_target t ON t.media_id = m.id AND t.wrong_place_id = i.wrong_place_id
                              WHERE i.expected_place_id IS NOT NULL AND NOT (t.correct_place_id <=> i.expected_place_id)), 'ok',
          (SELECT 'stop' UNION SELECT 'correct place provider or expected place differs')) AS assert_correct_provider;
-- 한 게시물의 두 짝이 같은 옳은 장소로 가거나, 한 회원의 서로 다른 보관이 같은 옳은 장소로 겹치면 멈춘다.
SELECT IF(NOT EXISTS (SELECT media_id FROM rl_target WHERE action = 'replace'
                      GROUP BY media_id, correct_provider, correct_external_id HAVING COUNT(*) > 1)
              AND NOT EXISTS (SELECT member_id FROM rl_saved WHERE rule = 'update'
                              GROUP BY member_id, correct_provider, correct_external_id HAVING COUNT(DISTINCT wrong_saved_id) > 1)
              AND NOT EXISTS (SELECT member_id FROM rl_saved WHERE rule IN ('update', 'new')
                              GROUP BY member_id, correct_provider, correct_external_id HAVING COUNT(DISTINCT rule) > 1),
          'ok', (SELECT 'stop' UNION SELECT 'two pairs to one correct place')) AS assert_unique_correct;
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_empty e JOIN {{TARGET}}.media x ON x.id = e.media_id WHERE x.source_type = 'SEEDED'), 'ok',
          (SELECT 'stop' UNION SELECT 'seeded media would lose all places')) AS assert_not_seeded;
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_saved WHERE rule <> 'update' AND folder_links > 0), 'ok',
          (SELECT 'stop' UNION SELECT 'folder links would be lost')) AS assert_folders;
-- 붙이는 게시물은 운영에 있는 성공 게시물(제보가 온 시드 게시물도 됨, 2026-12-26)이고 추출 중인 공유가 없어야 하며, 기존 연결이 남으면 칸 순서(rl_order)가 있어야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_add a LEFT JOIN {{TARGET}}.media x ON x.id = a.media_id
                      WHERE x.id IS NULL OR x.extraction_status <> 'SUCCEEDED' OR x.source_type NOT IN ('EXTRACTED', 'SEEDED')
                         OR EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id AND s.extraction_status = 'EXTRACTING')),
          'ok', (SELECT 'stop' UNION SELECT 'add media missing or not succeeded')) AS assert_add_media;
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_add a JOIN {{TARGET}}.media_places mp ON mp.media_id = a.media_id
                      WHERE mp.id NOT IN (SELECT d.mp_id FROM rl_target d WHERE d.action = 'drop')
                        AND NOT EXISTS (SELECT 1 FROM rl_order o WHERE o.media_id = a.media_id)), 'ok',
          (SELECT 'stop' UNION SELECT 'add media keeps other links without list')) AS assert_add_order;
-- 칸 순서: 게시물이 운영에 있고, 칸의 연결은 그 게시물의 연결이며, 빼지 않는 연결과 붙일 장소가 모두 칸에 있고, 같은 장소가 두 칸에
-- 남지 않아야 한다. 칸에 없는 연결을 다시 넣지 않고 잃어버리는 일을 막는다.
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_order WHERE media_id IS NULL)
              AND NOT EXISTS (SELECT 1 FROM rl_order o WHERE o.link_id IS NOT NULL
                              AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.id = o.link_id AND mp.media_id = o.media_id))
              AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp
                              WHERE mp.media_id IN (SELECT media_id FROM rl_order)
                                AND mp.id NOT IN (SELECT d.mp_id FROM rl_target d WHERE d.action = 'drop')
                                AND NOT EXISTS (SELECT 1 FROM rl_order k WHERE k.link_id = mp.id))
              AND NOT EXISTS (SELECT 1 FROM rl_order o WHERE o.add_key IS NOT NULL
                              AND NOT EXISTS (SELECT 1 FROM rl_add a WHERE a.media_id = o.media_id AND a.add_key = o.add_key))
              AND NOT EXISTS (SELECT 1 FROM rl_add a WHERE a.media_id IN (SELECT media_id FROM rl_order)
                              AND NOT EXISTS (SELECT 1 FROM rl_order o WHERE o.media_id = a.media_id AND o.add_key = a.add_key))
              AND NOT EXISTS (SELECT media_id FROM rl_order WHERE final_key IS NOT NULL GROUP BY media_id, final_key HAVING COUNT(*) > 1),
          'ok', (SELECT 'stop' UNION SELECT 'list does not match links and adds')) AS assert_list;

-- 붙일 장소도 지도 제공자가 KAKAO(나라 KR)나 GOOGLE이고 키가 맞아야 하며, 운영에 있다고 본 장소는 찾은 장소와 같아야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_add
                      WHERE add_key <> CONCAT(add_provider, ':', add_external_id)
                         OR NOT ((add_provider = 'KAKAO' AND add_country = 'KR') OR add_provider = 'GOOGLE')
                         OR (expected_place_id IS NOT NULL AND NOT (place_id <=> expected_place_id))), 'ok',
          (SELECT 'stop' UNION SELECT 'add place provider or expected place differs')) AS assert_add_provider;

-- 미리 보기: 짝마다 할 일과, 보관함 규칙마다 바뀌는 보관 수
SELECT x.media_shortcode AS shortcode, t.wrong_place_id, LEFT(w.name, 16) AS wrong_name, t.action,
       t.correct_provider AS provider, LEFT(t.correct_external_id, 28) AS correct_external_id, LEFT(i.name, 16) AS correct_name,
       t.correct_place_id, t.correct_new,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id) AS places_now,
       t.media_id IN (SELECT media_id FROM rl_empty) AS media_to_failed
FROM rl_target t
JOIN {{TARGET}}.media x ON x.id = t.media_id
JOIN {{TARGET}}.places w ON w.id = t.wrong_place_id
JOIN rl_input i ON i.shortcode = x.media_shortcode AND i.wrong_place_id = t.wrong_place_id
ORDER BY t.action, x.media_shortcode;
SELECT action, correct_new, COUNT(*) AS pairs, COUNT(DISTINCT media_id) AS media,
       COUNT(DISTINCT correct_provider, correct_external_id) AS correct_places
FROM rl_target GROUP BY action, correct_new ORDER BY action, correct_new;
SELECT rule, COUNT(*) AS saved_rows, COUNT(DISTINCT member_id) AS members, SUM(other_deleted) AS other_deleted_links,
       SUM(folder_links) AS folder_links
FROM rl_saved GROUP BY rule ORDER BY rule;
SELECT a.shortcode, COUNT(*) AS adds, SUM(a.place_new) AS new_places,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = a.media_id) AS places_now,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s
        WHERE s.media_id = a.media_id AND s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL) AS live_shares
FROM rl_add a GROUP BY a.shortcode, a.media_id ORDER BY a.shortcode;
SELECT o.shortcode, COUNT(*) AS slots, SUM(o.link_id IS NOT NULL) AS link_slots, SUM(o.add_key IS NOT NULL) AS add_slots,
       SUM(o.final_key IS NOT NULL) AS places_after,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = o.media_id) AS places_now
FROM rl_order o GROUP BY o.shortcode, o.media_id ORDER BY o.shortcode;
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
SELECT COUNT(*) INTO @locked_media FROM {{TARGET}}.media
WHERE id IN (SELECT media_id FROM rl_target UNION SELECT media_id FROM rl_add) FOR UPDATE;
SELECT COUNT(*) INTO @locked_shares FROM {{TARGET}}.shared_media
WHERE media_id IN (SELECT media_id FROM rl_target UNION SELECT media_id FROM rl_add) FOR UPDATE;

-- ==== apply ====
-- 1. 옳은 장소: 운영에 없으면 넣고, 있으면 비어 있는 영업시간과 메뉴만 채운다. 여러 게시물이 같은 새 장소로 가면 한 번만 넣고,
--    사진은 카카오 대표 사진을 먼저 쓰고, 없으면 게시물 번호가 가장 작은 게시물의 표지를 쓴다.
INSERT INTO {{TARGET}}.places (map_provider, external_place_id, country_code, kakao_place_id, name, category, land_lot_address,
                               road_address, latitude, longitude, kakao_place_url, telephone, thumbnail_key, thumbnail_source,
                               opening_hours, menus, created_at)
SELECT i.correct_provider, i.correct_external_id, i.correct_country,
       IF(i.correct_provider = 'KAKAO', i.correct_external_id, NULL), i.name, i.category, i.land_lot_address, i.road_address,
       i.latitude, i.longitude,
       IF(i.correct_provider = 'KAKAO', CONCAT('https://place.map.kakao.com/', i.correct_external_id), NULL), i.telephone,
       COALESCE(i.thumbnail_key, x.thumbnail_key),
       CASE WHEN i.thumbnail_key IS NOT NULL THEN 'KAKAO' WHEN x.thumbnail_key IS NOT NULL THEN 'INSTAGRAM' END,
       i.opening_hours, i.menus, CURRENT_TIMESTAMP(6)
FROM (SELECT correct_provider, correct_external_id, MIN(media_id) AS media_id
      FROM rl_target WHERE action = 'replace' AND correct_new = 1 GROUP BY correct_provider, correct_external_id) f
JOIN rl_target t ON t.correct_provider = f.correct_provider AND t.correct_external_id = f.correct_external_id
                AND t.media_id = f.media_id
JOIN {{TARGET}}.media x ON x.id = t.media_id
JOIN rl_input i ON i.shortcode = x.media_shortcode AND i.wrong_place_id = t.wrong_place_id;
UPDATE rl_target t
JOIN {{TARGET}}.places c ON c.map_provider = t.correct_provider AND c.external_place_id = t.correct_external_id
SET t.correct_place_id = c.id
WHERE t.correct_new = 1;
-- 예전에 지운 장소(gone = 1)를 다시 쓰면 옛 기록을 뺀다. 남겨 두면 장소가 있는데 지웠다고 적힌 채 남는다. 새로 넣은 장소는 mg_fix_backup에 적는다.
DELETE FROM map_place
WHERE gone = 1 AND kakao_place_id IN (SELECT IF(t.correct_provider = 'KAKAO', t.correct_external_id, CONCAT('GOOGLE:', t.correct_external_id))
                                      FROM rl_target t WHERE t.action = 'replace');
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'places', c.id, 'insert', JSON_OBJECT('id', c.id, 'map_provider', c.map_provider, 'external_place_id', c.external_place_id)
FROM {{TARGET}}.places c
JOIN (SELECT DISTINCT correct_place_id FROM rl_target WHERE action = 'replace' AND correct_new = 1) n ON n.correct_place_id = c.id;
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
-- 붙일 장소도 운영에 없으면 넣고(사진은 카카오 대표 사진, 없으면 그 게시물 표지), 있으면 비어 있는 영업시간과 메뉴만 채운다.
INSERT INTO {{TARGET}}.places (map_provider, external_place_id, country_code, kakao_place_id, name, category, land_lot_address,
                               road_address, latitude, longitude, kakao_place_url, telephone, thumbnail_key, thumbnail_source,
                               opening_hours, menus, created_at)
SELECT a.add_provider, a.add_external_id, a.add_country, IF(a.add_provider = 'KAKAO', a.add_external_id, NULL), a.name, a.category,
       a.land_lot_address, a.road_address, a.latitude, a.longitude,
       IF(a.add_provider = 'KAKAO', CONCAT('https://place.map.kakao.com/', a.add_external_id), NULL), a.telephone,
       COALESCE(a.thumbnail_key, x.thumbnail_key),
       CASE WHEN a.thumbnail_key IS NOT NULL THEN 'KAKAO' WHEN x.thumbnail_key IS NOT NULL THEN 'INSTAGRAM' END,
       a.opening_hours, a.menus, CURRENT_TIMESTAMP(6)
FROM (SELECT add_key, MIN(media_id) AS media_id FROM rl_add WHERE place_new = 1 GROUP BY add_key) f
JOIN rl_add a ON a.add_key = f.add_key AND a.media_id = f.media_id
JOIN {{TARGET}}.media x ON x.id = a.media_id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.places c WHERE c.map_provider = a.add_provider AND c.external_place_id = a.add_external_id)
ORDER BY a.media_id, a.ord;
UPDATE rl_add a JOIN {{TARGET}}.places c ON c.map_provider = a.add_provider AND c.external_place_id = a.add_external_id
SET a.place_id = c.id
WHERE a.place_new = 1;
DELETE FROM map_place
WHERE gone = 1 AND kakao_place_id IN (SELECT IF(a.add_provider = 'KAKAO', a.add_external_id, CONCAT('GOOGLE:', a.add_external_id)) FROM rl_add a);
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'places', c.id, 'insert', JSON_OBJECT('id', c.id, 'map_provider', c.map_provider, 'external_place_id', c.external_place_id)
FROM {{TARGET}}.places c
JOIN (SELECT DISTINCT place_id FROM rl_add WHERE place_new = 1) n ON n.place_id = c.id
WHERE c.id NOT IN (SELECT correct_place_id FROM rl_target
                   WHERE action = 'replace' AND correct_new = 1 AND correct_place_id IS NOT NULL);
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'places', c.id, 'update', JSON_OBJECT('opening_hours', c.opening_hours, 'menus', c.menus)
FROM {{TARGET}}.places c
WHERE EXISTS (SELECT 1 FROM rl_add a
              WHERE a.place_id = c.id AND a.place_new = 0
                AND ((c.opening_hours IS NULL AND a.opening_hours IS NOT NULL) OR (c.menus IS NULL AND a.menus IS NOT NULL)));
UPDATE {{TARGET}}.places c
JOIN rl_add a ON a.place_id = c.id AND a.place_new = 0
SET c.opening_hours = COALESCE(c.opening_hours, a.opening_hours), c.menus = COALESCE(c.menus, a.menus);

-- 2. 게시물의 장소: 바꿀 행은 place_id만 바꿔 순서를 지키고, 뺄 행은 지운다.
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media_places', mp.id, IF(t.action = 'replace', 'update', 'delete'),
       JSON_OBJECT('id', mp.id, 'media_id', mp.media_id, 'place_id', mp.place_id)
FROM {{TARGET}}.media_places mp JOIN rl_target t ON t.mp_id = mp.id;
UPDATE {{TARGET}}.media_places mp JOIN rl_target t ON t.mp_id = mp.id AND t.action = 'replace'
SET mp.place_id = t.correct_place_id;
DELETE mp FROM {{TARGET}}.media_places mp JOIN rl_target t ON t.mp_id = mp.id AND t.action = 'drop';
-- 붙이기는 뺄 행을 지운 뒤 칸 순서대로 넣는다(앱은 게시물의 장소를 id 순서로 보여 준다). 칸 순서가 있는 게시물은 아래 2-1에서 넣는다.
INSERT INTO {{TARGET}}.media_places (media_id, place_id)
SELECT a.media_id, a.place_id FROM rl_add a WHERE a.media_id NOT IN (SELECT media_id FROM rl_order) ORDER BY a.media_id, a.ord;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media_places', mp.id, 'insert', JSON_OBJECT('id', mp.id, 'media_id', mp.media_id, 'place_id', mp.place_id)
FROM {{TARGET}}.media_places mp JOIN rl_add a ON a.media_id = mp.media_id AND a.place_id = mp.place_id
WHERE a.media_id NOT IN (SELECT media_id FROM rl_order);
-- 2-1. 칸 순서가 있는 게시물: 바꾸기와 빼기를 한 지금 연결과 붙일 장소를 칸 순서대로 모으고, 연결을 모두 지운 뒤 그 순서로 다시
--      넣는다. 뺀 연결은 행이 없어 칸에서 빠진다. 지운 행과 새 행을 모두 mg_fix_backup에 남긴다.
UPDATE rl_order o JOIN {{TARGET}}.media_places mp ON mp.id = o.link_id AND mp.media_id = o.media_id SET o.place_id = mp.place_id;
UPDATE rl_order o JOIN rl_add a ON a.media_id = o.media_id AND a.add_key = o.add_key SET o.place_id = a.place_id;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media_places', mp.id, 'delete', JSON_OBJECT('id', mp.id, 'media_id', mp.media_id, 'place_id', mp.place_id)
FROM {{TARGET}}.media_places mp WHERE mp.media_id IN (SELECT media_id FROM rl_order);
DELETE FROM {{TARGET}}.media_places WHERE media_id IN (SELECT media_id FROM rl_order);
SET @list_link_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.media_places);
INSERT INTO {{TARGET}}.media_places (media_id, place_id)
SELECT o.media_id, o.place_id FROM rl_order o WHERE o.place_id IS NOT NULL ORDER BY o.media_id, o.position;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'media_places', mp.id, 'insert', JSON_OBJECT('id', mp.id, 'media_id', mp.media_id, 'place_id', mp.place_id)
FROM {{TARGET}}.media_places mp WHERE mp.id > @list_link_before AND mp.media_id IN (SELECT media_id FROM rl_order);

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

-- 5-1. 붙인 장소: 지우지 않은 성공 공유의 회원마다 장소마다 보관 하나(없을 때만), 공유마다 연결을 batch(26)처럼 만든다.
INSERT INTO rl_add_need (member_id, place_id, ord, last_saved_at, existed)
SELECT s.member_id, a.place_id, MIN(a.ord), MAX(s.created_at),
       EXISTS (SELECT 1 FROM {{TARGET}}.saved_places x WHERE x.member_id = s.member_id AND x.place_id = a.place_id)
FROM rl_add a
JOIN {{TARGET}}.shared_media s ON s.media_id = a.media_id AND s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL
GROUP BY s.member_id, a.place_id;
INSERT INTO {{TARGET}}.saved_places (member_id, place_id, last_saved_at)
SELECT n.member_id, n.place_id, n.last_saved_at
FROM rl_add_need n
WHERE n.existed = 0
ORDER BY n.last_saved_at, n.member_id, n.ord;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'saved_places', x.id, 'insert', JSON_OBJECT('id', x.id, 'member_id', x.member_id, 'place_id', x.place_id)
FROM {{TARGET}}.saved_places x JOIN rl_add_need n ON n.member_id = x.member_id AND n.place_id = x.place_id AND n.existed = 0;
SET @add_link_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.shared_media_saved_places);
INSERT INTO {{TARGET}}.shared_media_saved_places (saved_place_id, shared_media_id, created_at)
SELECT sp.id, s.id, s.created_at
FROM rl_add a
JOIN {{TARGET}}.shared_media s ON s.media_id = a.media_id AND s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL
JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = a.place_id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.saved_place_id = sp.id AND l.shared_media_id = s.id)
ORDER BY s.created_at, s.id, a.ord;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'shared_media_saved_places', l.id, 'insert', JSON_OBJECT('id', l.id, 'saved_place_id', l.saved_place_id, 'shared_media_id', l.shared_media_id)
FROM {{TARGET}}.shared_media_saved_places l
JOIN {{TARGET}}.shared_media s ON s.id = l.shared_media_id
JOIN {{TARGET}}.saved_places sp ON sp.id = l.saved_place_id
JOIN rl_add a ON a.media_id = s.media_id AND a.place_id = sp.place_id
WHERE l.id > @add_link_before;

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

-- 7. 커밋 전에 칸 순서 게시물의 연결이 칸과 같은지 본다. 칸의 장소가 빠졌거나, 칸에 없는 연결이 남았거나, id 순서가 칸 순서와
--    다르면 멈춰서 트랜잭션이 커밋되지 않는다.
SELECT IF(NOT EXISTS (SELECT 1 FROM rl_order o WHERE o.place_id IS NOT NULL
                      AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = o.media_id AND mp.place_id = o.place_id))
              AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id IN (SELECT media_id FROM rl_order)
                              AND NOT EXISTS (SELECT 1 FROM rl_order o WHERE o.media_id = mp.media_id AND o.place_id = mp.place_id))
              AND NOT EXISTS (SELECT 1 FROM rl_order a
                              JOIN rl_order b ON b.media_id = a.media_id AND b.position > a.position
                              JOIN {{TARGET}}.media_places ma ON ma.media_id = a.media_id AND ma.place_id = a.place_id
                              JOIN {{TARGET}}.media_places mb ON mb.media_id = b.media_id AND mb.place_id = b.place_id
                              WHERE mb.id < ma.id),
          'ok', (SELECT 'stop' UNION SELECT 'list order not applied')) AS assert_list_order;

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
-- 붙이기: 게시물마다 붙인 칸 수와 지금 장소 수(같아야 한다), 칸 순서와 id 순서가 어긋난 짝(0), 보관이나 연결이 빠진 공유와 장소 짝(0)
SELECT a.shortcode, COUNT(*) AS adds,
       SUM(EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = a.media_id AND mp.place_id = a.place_id)) AS linked,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = a.media_id) AS places_now,
       (SELECT x.extraction_status FROM {{TARGET}}.media x WHERE x.id = a.media_id) AS media_status
FROM rl_add a GROUP BY a.shortcode, a.media_id ORDER BY a.shortcode;
SELECT (SELECT COUNT(*)
        FROM rl_add a
        JOIN rl_add b ON b.media_id = a.media_id AND b.ord > a.ord
        JOIN {{TARGET}}.media_places ma ON ma.media_id = a.media_id AND ma.place_id = a.place_id
        JOIN {{TARGET}}.media_places mb ON mb.media_id = b.media_id AND mb.place_id = b.place_id
        WHERE mb.id < ma.id) AS adds_out_of_order,
       (SELECT COUNT(*)
        FROM rl_add a
        JOIN {{TARGET}}.shared_media s ON s.media_id = a.media_id AND s.extraction_status = 'SUCCEEDED' AND s.deleted_at IS NULL
        WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp
                          JOIN {{TARGET}}.shared_media_saved_places l ON l.saved_place_id = sp.id AND l.shared_media_id = s.id
                          WHERE sp.member_id = s.member_id AND sp.place_id = a.place_id)) AS add_links_missing;
-- 칸 순서: 게시물마다 칸의 장소 수와 지금 연결 수(같아야 한다)
SELECT o.shortcode, SUM(o.place_id IS NOT NULL) AS slots_with_place,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = o.media_id) AS places_now
FROM rl_order o GROUP BY o.shortcode, o.media_id ORDER BY o.shortcode;
-- 이 게시물의 지우지 않은 공유마다 잘못 붙은 장소 보관과 아직 이어진 연결(0이어야 한다)
SELECT COUNT(*) AS wrong_links_left
FROM rl_target t
JOIN {{TARGET}}.shared_media s ON s.media_id = t.media_id AND s.deleted_at IS NULL
JOIN {{TARGET}}.shared_media_saved_places l ON l.shared_media_id = s.id
JOIN {{TARGET}}.saved_places sp ON sp.id = l.saved_place_id AND sp.place_id = t.wrong_place_id;
DROP TABLE IF EXISTS rl_input, rl_target, rl_saved, rl_links, rl_empty, rl_del, rl_add, rl_add_need, rl_order;
