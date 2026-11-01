-- 중간 표(t_*)를 앱 DB({{TARGET}})에 넣는다. 본 실행과 보충 실행에 같은 파일을 쓴다.
-- 실행 전에 @kind('main' 또는 'delta')와 @final(0 또는 1)을 정한다. @note는 남길 메모다.
--
-- 규칙(결정 10)
-- - 자연키(제공자와 제공자 id, kakao_place_id, shortcode, 회원과 장소)가 운영에 이미 있으면 새로 만들지 않고 붙인다(inserted = 0).
--   붙인 행의 값은 바꾸지 않는다. 장소 썸네일이 비어 있을 때만 채우고, 채운 값은 mg_touched에 남겨 되돌릴 수 있게 한다.
-- - 새로 넣은 행은 대응 표에 inserted = 1과 snap(쓴 값의 해시)으로 남긴다.
-- - 대응 표에 있는데 운영에서 사라진 행은 2.0.0 사용자가 지운 것으로 보고 gone = 1로 표시한 뒤 다시 넣지 않는다.
-- - 보충 실행에서 바뀐 값은 운영 행이 snap과 같을 때만 고친다. 다르면 2.0.0 사용자가 바꾼 것이라 덮어쓰지 않는다.
-- - Supabase에서 지워진 행은 data migration이 넣었고, snap과 같고, 기록하지 않은 행이 가리키지 않을 때만 지운다.
-- 한 표씩 트랜잭션으로 묶는다. 중간에 멈추면 같은 파일을 다시 돌리면 되고, 이미 넣은 행은 대응 표 때문에 건너뛴다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION group_concat_max_len = 1048576;
USE {{STAGE}};

-- 막아야 할 모양이 있으면 멈춘다(두 줄을 돌려주는 하위 쿼리로 오류를 일으킨다).
SELECT IF((SELECT COALESCE(SUM(n), 0) FROM t_problems) > 0, (SELECT 'stop' UNION SELECT 'problems'), 'ok') AS assert_no_problems;
SELECT IF(@kind IN ('main', 'delta') AND @final IN (0, 1), 'ok', (SELECT 'stop' UNION SELECT 'set @kind and @final')) AS assert_variables;

CREATE TABLE IF NOT EXISTS mg_touched
(
    batch_id   INT          NOT NULL,
    table_name VARCHAR(40)  NOT NULL,
    row_id     BIGINT       NOT NULL,
    old_key    VARCHAR(255),
    old_source VARCHAR(30),
    PRIMARY KEY (batch_id, table_name, row_id)
);
-- 5절이 보충으로 바꾸는 공유의 바꾸기 전 값(25_convert_failed.sql과 같은 표). 트랜잭션 안에서 표를 만들면 암묵적 커밋이 되므로 여기서 만든다.
CREATE TABLE IF NOT EXISTS mg_conv_share
(
    batch_id        INT         NOT NULL,
    shared_media_id BIGINT      NOT NULL,
    old_status      VARCHAR(20) NOT NULL,
    old_reason      VARCHAR(40),
    old_version     INT         NOT NULL,
    PRIMARY KEY (batch_id, shared_media_id)
);

INSERT INTO mg_batch (kind, final, export_stamp, seed_commit, read_started_at, note)
SELECT @kind, @final,
       (SELECT v FROM export_meta WHERE k = 'export_stamp'),
       (SELECT v FROM export_meta WHERE k = 'seed_commit'),
       (SELECT v FROM export_meta WHERE k = 'read_started_at'),
       @note;
SET @b = LAST_INSERT_ID();

-- 운영에서 사라진 행 표시
UPDATE map_member mm LEFT JOIN {{TARGET}}.members x ON x.id = mm.member_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
UPDATE map_place mm LEFT JOIN {{TARGET}}.places x ON x.id = mm.place_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
UPDATE map_media mm LEFT JOIN {{TARGET}}.media x ON x.id = mm.media_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
UPDATE map_share mm LEFT JOIN {{TARGET}}.shared_media x ON x.id = mm.shared_media_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
UPDATE map_saved mm LEFT JOIN {{TARGET}}.saved_places x ON x.id = mm.saved_place_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
DELETE mm FROM map_media_place mm LEFT JOIN {{TARGET}}.media_places x ON x.id = mm.row_id WHERE x.id IS NULL;
DELETE mm FROM map_link mm LEFT JOIN {{TARGET}}.shared_media_saved_places x ON x.id = mm.row_id WHERE x.id IS NULL;
DELETE mm FROM map_report mm LEFT JOIN {{TARGET}}.shared_media_reports x ON x.id = mm.report_id WHERE x.id IS NULL;

-- 1. 회원
START TRANSACTION;
INSERT INTO map_member (src_user_id, member_id, inserted, batch_id, snap)
SELECT t.src_user_id, x.id, 0, @b, SHA2(CONCAT_WS('|', x.nickname, x.email, x.image_url), 256)
FROM t_members t
JOIN {{TARGET}}.members x ON x.oauth_provider = t.oauth_provider AND x.provider_user_id = CAST(t.provider_user_id AS BINARY)
WHERE NOT EXISTS (SELECT 1 FROM map_member mm WHERE mm.src_user_id = t.src_user_id);
INSERT INTO {{TARGET}}.members (oauth_provider, provider_user_id, nickname, email, image_url, created_at)
SELECT t.oauth_provider, CAST(t.provider_user_id AS BINARY), t.nickname, t.email, t.image_url, t.created_at
FROM t_members t
WHERE NOT EXISTS (SELECT 1 FROM map_member mm WHERE mm.src_user_id = t.src_user_id)
ORDER BY t.created_at, t.src_user_id;
INSERT INTO map_member (src_user_id, member_id, inserted, batch_id, snap)
SELECT t.src_user_id, x.id, 1, @b, SHA2(CONCAT_WS('|', x.nickname, x.email, x.image_url), 256)
FROM t_members t
JOIN {{TARGET}}.members x ON x.oauth_provider = t.oauth_provider AND x.provider_user_id = CAST(t.provider_user_id AS BINARY)
WHERE NOT EXISTS (SELECT 1 FROM map_member mm WHERE mm.src_user_id = t.src_user_id);
-- 보충: Supabase에서 바뀐 프로필은 운영 값이 우리가 쓴 그대로일 때만 맞춘다.
UPDATE {{TARGET}}.members x
JOIN map_member mm ON mm.member_id = x.id AND mm.inserted = 1 AND mm.gone = 0
JOIN t_members t ON t.src_user_id = mm.src_user_id
SET x.nickname = t.nickname, x.email = t.email, x.image_url = t.image_url
WHERE SHA2(CONCAT_WS('|', x.nickname, x.email, x.image_url), 256) = mm.snap
  AND NOT (x.nickname <=> t.nickname AND x.email <=> t.email AND x.image_url <=> t.image_url);
UPDATE map_member mm
JOIN {{TARGET}}.members x ON x.id = mm.member_id
JOIN t_members t ON t.src_user_id = mm.src_user_id
SET mm.snap = SHA2(CONCAT_WS('|', x.nickname, x.email, x.image_url), 256)
WHERE mm.inserted = 1 AND mm.gone = 0
  AND x.nickname <=> t.nickname AND x.email <=> t.email AND x.image_url <=> t.image_url;
INSERT INTO map_identity_extra (src_user_id, provider, provider_id, member_id, batch_id)
SELECT x.src_user_id, x.provider, x.provider_id, mm.member_id, @b
FROM t_identity_extra x
JOIN map_member mm ON mm.src_user_id = x.src_user_id
WHERE NOT EXISTS (SELECT 1 FROM map_identity_extra e WHERE e.src_user_id = x.src_user_id AND e.provider = x.provider);
COMMIT;

-- 2. 장소
START TRANSACTION;
INSERT INTO map_place (kakao_place_id, place_id, inserted, batch_id, snap)
SELECT t.kakao_place_id, x.id, 0, @b,
       SHA2(CONCAT_WS('|', x.name, x.category, x.land_lot_address, x.road_address, x.latitude, x.longitude, x.telephone,
                      x.thumbnail_key, x.thumbnail_source), 256)
FROM t_places t
JOIN {{TARGET}}.places x ON x.kakao_place_id = t.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM map_place mm WHERE mm.kakao_place_id = t.kakao_place_id);
INSERT INTO mg_touched (batch_id, table_name, row_id, old_key, old_source)
SELECT @b, 'places', x.id, x.thumbnail_key, x.thumbnail_source
FROM {{TARGET}}.places x
JOIN map_place mm ON mm.place_id = x.id AND mm.inserted = 0 AND mm.batch_id = @b
JOIN t_places t ON t.kakao_place_id = mm.kakao_place_id
WHERE x.thumbnail_key IS NULL AND t.thumbnail_key IS NOT NULL;
UPDATE {{TARGET}}.places x
JOIN mg_touched tt ON tt.batch_id = @b AND tt.table_name = 'places' AND tt.row_id = x.id
JOIN map_place mm ON mm.place_id = x.id
JOIN t_places t ON t.kakao_place_id = mm.kakao_place_id
SET x.thumbnail_key = t.thumbnail_key, x.thumbnail_source = t.thumbnail_source
WHERE x.thumbnail_key IS NULL;
INSERT INTO {{TARGET}}.places (kakao_place_id, name, category, land_lot_address, road_address, latitude, longitude,
                               kakao_place_url, telephone, thumbnail_key, thumbnail_source, created_at)
SELECT t.kakao_place_id, t.name, t.category, t.land_lot_address, t.road_address, t.latitude, t.longitude,
       t.kakao_place_url, t.telephone, t.thumbnail_key, t.thumbnail_source, COALESCE(t.created_at, CURRENT_TIMESTAMP(6))
FROM t_places t
WHERE NOT EXISTS (SELECT 1 FROM map_place mm WHERE mm.kakao_place_id = t.kakao_place_id)
ORDER BY t.kakao_place_id;
INSERT INTO map_place (kakao_place_id, place_id, inserted, batch_id, snap)
SELECT t.kakao_place_id, x.id, 1, @b,
       SHA2(CONCAT_WS('|', x.name, x.category, x.land_lot_address, x.road_address, x.latitude, x.longitude, x.telephone,
                      x.thumbnail_key, x.thumbnail_source), 256)
FROM t_places t
JOIN {{TARGET}}.places x ON x.kakao_place_id = t.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM map_place mm WHERE mm.kakao_place_id = t.kakao_place_id);
-- 만든 시각(2026-10-17 정콩 결정): data migration이 넣은 장소는 실사용자 공유가 처음 찾은 시각으로 맞춘다.
-- Spring은 이 열을 바꾸지 않으므로 운영 값과 비교하지 않고 맞추며, 시드에만 있는 장소는 넣은 시각을 그대로 둔다.
UPDATE {{TARGET}}.places x
JOIN map_place mm ON mm.place_id = x.id AND mm.inserted = 1 AND mm.gone = 0
JOIN t_places t ON t.kakao_place_id = mm.kakao_place_id
SET x.created_at = t.created_at
WHERE t.created_at IS NOT NULL AND x.created_at <> t.created_at;
CREATE TABLE IF NOT EXISTS mg_place_found_at
(
    kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY,
    found_at       DATETIME(6),
    batch_id       INT         NOT NULL
);
INSERT INTO mg_place_found_at (kakao_place_id, found_at, batch_id)
SELECT t.kakao_place_id, t.created_at, @b
FROM t_places t
WHERE NOT EXISTS (SELECT 1 FROM mg_place_found_at f WHERE f.kakao_place_id = t.kakao_place_id);
COMMIT;

-- 3. 게시물
START TRANSACTION;
INSERT INTO map_media (shortcode, media_id, inserted, batch_id, snap)
SELECT t.shortcode, x.id, 0, @b,
       SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption, x.source_type), 256)
FROM t_media t
JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
WHERE NOT EXISTS (SELECT 1 FROM map_media mm WHERE mm.shortcode = t.shortcode);
INSERT INTO {{TARGET}}.media (media_shortcode, caption, thumbnail_key, author, extraction_status, failure_reason,
                              extraction_version, source_type, created_at)
SELECT t.shortcode, t.caption, t.thumbnail_key, t.author, t.extraction_status, t.failure_reason, t.extraction_version,
       t.source_type, COALESCE(t.created_at, CURRENT_TIMESTAMP(6))
FROM t_media t
WHERE NOT EXISTS (SELECT 1 FROM map_media mm WHERE mm.shortcode = t.shortcode)
ORDER BY t.origin, t.shortcode;
INSERT INTO map_media (shortcode, media_id, inserted, batch_id, snap)
SELECT t.shortcode, x.id, 1, @b,
       SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption, x.source_type), 256)
FROM t_media t
JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
WHERE NOT EXISTS (SELECT 1 FROM map_media mm WHERE mm.shortcode = t.shortcode);
-- 보충: 실패였던 게시물이 Supabase에서 성공하는 등 바뀐 값은 운영 값이 우리가 쓴 그대로일 때만 맞춘다.
UPDATE {{TARGET}}.media x
JOIN map_media mm ON mm.media_id = x.id AND mm.inserted = 1 AND mm.gone = 0
JOIN t_media t ON t.shortcode = mm.shortcode
SET x.extraction_status = t.extraction_status, x.failure_reason = t.failure_reason,
    x.extraction_version = t.extraction_version, x.thumbnail_key = t.thumbnail_key, x.caption = t.caption,
    x.source_type = t.source_type
WHERE SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption, x.source_type), 256) = mm.snap
  AND NOT (x.extraction_status <=> t.extraction_status AND x.failure_reason <=> t.failure_reason
           AND x.extraction_version <=> t.extraction_version AND x.thumbnail_key <=> t.thumbnail_key AND x.caption <=> t.caption
           AND x.source_type <=> t.source_type);
UPDATE map_media mm
JOIN {{TARGET}}.media x ON x.id = mm.media_id
JOIN t_media t ON t.shortcode = mm.shortcode
SET mm.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption, x.source_type), 256)
WHERE mm.inserted = 1 AND mm.gone = 0
  AND x.extraction_status <=> t.extraction_status AND x.failure_reason <=> t.failure_reason
  AND x.extraction_version <=> t.extraction_version AND x.thumbnail_key <=> t.thumbnail_key AND x.caption <=> t.caption
  AND x.source_type <=> t.source_type;
-- 만든 시각(2026-10-17 정콩 결정): data migration이 넣은 실사용자 게시물은 첫 공유 시각으로 맞추고, 시드 게시물은 넣은 시각을 그대로 둔다.
UPDATE {{TARGET}}.media x
JOIN map_media mm ON mm.media_id = x.id AND mm.inserted = 1 AND mm.gone = 0
JOIN t_media t ON t.shortcode = mm.shortcode
SET x.created_at = t.created_at
WHERE t.created_at IS NOT NULL AND x.created_at <> t.created_at;
COMMIT;

-- 4. 게시물의 장소: data migration이 넣은 게시물에만 넣는다. 붙인 게시물(온보딩, 심사 중 Spring이 만든 게시물)의 장소는 그대로 둔다.
START TRANSACTION;
-- 보충 실행이 장소를 더하면 새 행이 뒤에 붙어 순서가 시드와 달라진다(2026-10-17 시드 6d235ba, 0cb5176). data migration이 넣은
-- 행만 있는 게시물은 장소 행을 지우고 아래에서 시드 순서대로 다시 넣는다. media_places를 가리키는 외래 키는 없고,
-- Spring이 더한 행이 있는 게시물은 건드리지 않는다.
DROP TEMPORARY TABLE IF EXISTS tmp_reorder;
CREATE TEMPORARY TABLE tmp_reorder (media_id BIGINT NOT NULL PRIMARY KEY);
INSERT INTO tmp_reorder (media_id)
SELECT mm.media_id
FROM map_media mm
WHERE mm.inserted = 1 AND mm.gone = 0
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places x
                  WHERE x.media_id = mm.media_id AND NOT EXISTS (SELECT 1 FROM map_media_place y WHERE y.row_id = x.id))
  AND NOT ((SELECT GROUP_CONCAT(t.kakao_place_id ORDER BY t.ord SEPARATOR ',')
            FROM t_media_places t JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id AND mp.gone = 0
            WHERE t.shortcode = mm.shortcode)
           <=> (SELECT GROUP_CONCAT(p.kakao_place_id ORDER BY x.id SEPARATOR ',')
                FROM {{TARGET}}.media_places x JOIN {{TARGET}}.places p ON p.id = x.place_id
                WHERE x.media_id = mm.media_id));
DELETE x FROM {{TARGET}}.media_places x JOIN tmp_reorder r ON r.media_id = x.media_id;
DELETE y FROM map_media_place y JOIN tmp_reorder r ON r.media_id = y.media_id;
SET @reordered_media = (SELECT COUNT(*) FROM tmp_reorder);
SET @mp_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.media_places);
INSERT INTO {{TARGET}}.media_places (media_id, place_id)
SELECT mm.media_id, mp.place_id
FROM t_media_places t
JOIN map_media mm ON mm.shortcode = t.shortcode AND mm.inserted = 1 AND mm.gone = 0
JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id AND mp.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places x WHERE x.media_id = mm.media_id AND x.place_id = mp.place_id)
ORDER BY mm.media_id, t.ord;
INSERT INTO map_media_place (media_id, place_id, row_id, batch_id)
SELECT x.media_id, x.place_id, x.id, @b
FROM {{TARGET}}.media_places x
JOIN map_media mm ON mm.media_id = x.media_id AND mm.inserted = 1
WHERE x.id > @mp_before
  AND NOT EXISTS (SELECT 1 FROM map_media_place y WHERE y.media_id = x.media_id AND y.place_id = x.place_id);
COMMIT;

-- 5. 공유: 자연키가 없어서 (회원, 게시물, 공유 시각)으로 대응시킨다. 10_build.sql이 이 셋의 중복을 막는다.
START TRANSACTION;
INSERT INTO {{TARGET}}.shared_media (member_id, media_id, shared_url, created_at, extraction_status, failure_reason,
                                     extraction_version)
SELECT mb.member_id, md.media_id, t.shared_url, t.created_at, t.extraction_status, t.failure_reason, t.extraction_version
FROM t_shares t
JOIN map_member mb ON mb.src_user_id = t.src_user_id AND mb.gone = 0
JOIN map_media md ON md.shortcode = t.shortcode AND md.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM map_share ms WHERE ms.src_reel_id = t.src_reel_id)
ORDER BY t.created_at, t.src_reel_id;
INSERT INTO map_share (src_reel_id, shared_media_id, batch_id, snap)
SELECT t.src_reel_id, x.id, @b, SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256)
FROM t_shares t
JOIN map_member mb ON mb.src_user_id = t.src_user_id
JOIN map_media md ON md.shortcode = t.shortcode
JOIN {{TARGET}}.shared_media x ON x.member_id = mb.member_id AND x.media_id = md.media_id AND x.created_at = t.created_at
WHERE NOT EXISTS (SELECT 1 FROM map_share ms WHERE ms.src_reel_id = t.src_reel_id);
-- 보충으로 바꾸는 공유는 바꾸기 전 값을 mg_conv_share에 남겨 40_rollback.sql이 되돌릴 수 있게 한다(2026-10-26부터).
INSERT INTO mg_conv_share (batch_id, shared_media_id, old_status, old_reason, old_version)
SELECT @b, x.id, x.extraction_status, x.failure_reason, x.extraction_version
FROM {{TARGET}}.shared_media x
JOIN map_share ms ON ms.shared_media_id = x.id AND ms.gone = 0
JOIN t_shares t ON t.src_reel_id = ms.src_reel_id
WHERE SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) = ms.snap
  AND NOT (x.extraction_status <=> t.extraction_status AND x.failure_reason <=> t.failure_reason
           AND x.extraction_version <=> t.extraction_version)
  AND NOT EXISTS (SELECT 1 FROM mg_conv_share v WHERE v.batch_id = @b AND v.shared_media_id = x.id);
UPDATE {{TARGET}}.shared_media x
JOIN map_share ms ON ms.shared_media_id = x.id AND ms.gone = 0
JOIN t_shares t ON t.src_reel_id = ms.src_reel_id
SET x.extraction_status = t.extraction_status, x.failure_reason = t.failure_reason, x.extraction_version = t.extraction_version
WHERE SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) = ms.snap
  AND NOT (x.extraction_status <=> t.extraction_status AND x.failure_reason <=> t.failure_reason
           AND x.extraction_version <=> t.extraction_version);
UPDATE map_share ms
JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
JOIN t_shares t ON t.src_reel_id = ms.src_reel_id
SET ms.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256)
WHERE ms.gone = 0
  AND x.extraction_status <=> t.extraction_status AND x.failure_reason <=> t.failure_reason
  AND x.extraction_version <=> t.extraction_version;
COMMIT;

-- 6. 보관함: 이미 보관한 (회원, 장소)는 붙이기만 하고 연결만 더한다.
START TRANSACTION;
INSERT INTO map_saved (src_user_id, kakao_place_id, saved_place_id, inserted, batch_id)
SELECT t.src_user_id, t.kakao_place_id, x.id, 0, @b
FROM t_saved t
JOIN map_member mb ON mb.src_user_id = t.src_user_id AND mb.gone = 0
JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id AND mp.gone = 0
JOIN {{TARGET}}.saved_places x ON x.member_id = mb.member_id AND x.place_id = mp.place_id
WHERE NOT EXISTS (SELECT 1 FROM map_saved ms WHERE ms.src_user_id = t.src_user_id AND ms.kakao_place_id = t.kakao_place_id);
INSERT INTO {{TARGET}}.saved_places (member_id, place_id, last_saved_at)
SELECT mb.member_id, mp.place_id, t.last_saved_at
FROM t_saved t
JOIN map_member mb ON mb.src_user_id = t.src_user_id AND mb.gone = 0
JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id AND mp.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM map_saved ms WHERE ms.src_user_id = t.src_user_id AND ms.kakao_place_id = t.kakao_place_id)
ORDER BY t.last_saved_at, t.src_user_id, t.kakao_place_id;
INSERT INTO map_saved (src_user_id, kakao_place_id, saved_place_id, inserted, batch_id, snap)
SELECT t.src_user_id, t.kakao_place_id, x.id, 1, @b, SHA2(CAST(x.last_saved_at AS CHAR), 256)
FROM t_saved t
JOIN map_member mb ON mb.src_user_id = t.src_user_id
JOIN map_place mp ON mp.kakao_place_id = t.kakao_place_id
JOIN {{TARGET}}.saved_places x ON x.member_id = mb.member_id AND x.place_id = mp.place_id
WHERE NOT EXISTS (SELECT 1 FROM map_saved ms WHERE ms.src_user_id = t.src_user_id AND ms.kakao_place_id = t.kakao_place_id);
UPDATE {{TARGET}}.saved_places x
JOIN map_saved ms ON ms.saved_place_id = x.id AND ms.inserted = 1 AND ms.gone = 0
JOIN t_saved t ON t.src_user_id = ms.src_user_id AND t.kakao_place_id = ms.kakao_place_id
SET x.last_saved_at = t.last_saved_at
WHERE SHA2(CAST(x.last_saved_at AS CHAR), 256) = ms.snap AND x.last_saved_at <> t.last_saved_at;
UPDATE map_saved ms
JOIN {{TARGET}}.saved_places x ON x.id = ms.saved_place_id
JOIN t_saved t ON t.src_user_id = ms.src_user_id AND t.kakao_place_id = ms.kakao_place_id
SET ms.snap = SHA2(CAST(x.last_saved_at AS CHAR), 256)
WHERE ms.inserted = 1 AND ms.gone = 0 AND x.last_saved_at = t.last_saved_at;
COMMIT;

-- 7. 보관과 공유 연결
START TRANSACTION;
INSERT INTO {{TARGET}}.shared_media_saved_places (saved_place_id, shared_media_id, created_at)
SELECT msv.saved_place_id, msh.shared_media_id, t.created_at
FROM t_links t
JOIN map_saved msv ON msv.src_user_id = t.src_user_id AND msv.kakao_place_id = t.kakao_place_id AND msv.gone = 0
JOIN map_share msh ON msh.src_reel_id = t.src_reel_id AND msh.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places x
                  WHERE x.saved_place_id = msv.saved_place_id AND x.shared_media_id = msh.shared_media_id)
ORDER BY t.created_at, t.src_reel_id, t.kakao_place_id;
INSERT INTO map_link (saved_place_id, shared_media_id, row_id, batch_id)
SELECT x.saved_place_id, x.shared_media_id, x.id, @b
FROM t_links t
JOIN map_saved msv ON msv.src_user_id = t.src_user_id AND msv.kakao_place_id = t.kakao_place_id
JOIN map_share msh ON msh.src_reel_id = t.src_reel_id
JOIN {{TARGET}}.shared_media_saved_places x
     ON x.saved_place_id = msv.saved_place_id AND x.shared_media_id = msh.shared_media_id AND x.created_at = t.created_at
WHERE NOT EXISTS (SELECT 1 FROM map_link ml WHERE ml.saved_place_id = x.saved_place_id AND ml.shared_media_id = x.shared_media_id);
COMMIT;

-- 8. 제보
START TRANSACTION;
INSERT INTO {{TARGET}}.shared_media_reports (shared_media_id, created_at)
SELECT msh.shared_media_id, t.created_at
FROM t_reports t
JOIN map_share msh ON msh.src_reel_id = t.src_reel_id AND msh.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_reports x WHERE x.shared_media_id = msh.shared_media_id);
INSERT INTO map_report (src_reel_id, report_id, batch_id)
SELECT t.src_reel_id, x.id, @b
FROM t_reports t
JOIN map_share msh ON msh.src_reel_id = t.src_reel_id
JOIN {{TARGET}}.shared_media_reports x ON x.shared_media_id = msh.shared_media_id AND x.created_at = t.created_at
WHERE NOT EXISTS (SELECT 1 FROM map_report mr WHERE mr.src_reel_id = t.src_reel_id);
COMMIT;

-- 9. 보충: Supabase에서 지워진 행. data migration이 넣었고 운영에서 바뀌지 않았으며 기록하지 않은 행이 가리키지 않을 때만 지운다.
--    보관 취소는 보관 행을, 히스토리 삭제는 공유 행을, 탈퇴는 회원 행을 지우고 딸린 연결은 ON DELETE CASCADE가 지운다.
START TRANSACTION;
DELETE x FROM {{TARGET}}.shared_media_reports x
JOIN map_report mr ON mr.report_id = x.id
WHERE NOT EXISTS (SELECT 1 FROM t_reports t WHERE t.src_reel_id = mr.src_reel_id);
DELETE mr FROM map_report mr LEFT JOIN {{TARGET}}.shared_media_reports x ON x.id = mr.report_id WHERE x.id IS NULL;
DELETE x FROM {{TARGET}}.shared_media_saved_places x
JOIN map_link ml ON ml.row_id = x.id
JOIN map_saved msv ON msv.saved_place_id = ml.saved_place_id
JOIN map_share msh ON msh.shared_media_id = ml.shared_media_id
WHERE NOT EXISTS (SELECT 1 FROM t_links t WHERE t.src_reel_id = msh.src_reel_id AND t.src_user_id = msv.src_user_id
                                           AND t.kakao_place_id = msv.kakao_place_id);
DELETE ml FROM map_link ml LEFT JOIN {{TARGET}}.shared_media_saved_places x ON x.id = ml.row_id WHERE x.id IS NULL;
DELETE x FROM {{TARGET}}.saved_places x
JOIN map_saved ms ON ms.saved_place_id = x.id AND ms.inserted = 1 AND ms.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM t_saved t WHERE t.src_user_id = ms.src_user_id AND t.kakao_place_id = ms.kakao_place_id)
  AND SHA2(CAST(x.last_saved_at AS CHAR), 256) = ms.snap
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l
                  WHERE l.saved_place_id = x.id AND l.id NOT IN (SELECT row_id FROM map_link));
DELETE x FROM {{TARGET}}.shared_media x
JOIN map_share ms ON ms.shared_media_id = x.id AND ms.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM t_shares t WHERE t.src_reel_id = ms.src_reel_id)
  AND SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) = ms.snap
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l
                  WHERE l.shared_media_id = x.id AND l.id NOT IN (SELECT row_id FROM map_link))
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_reports r
                  WHERE r.shared_media_id = x.id AND r.id NOT IN (SELECT report_id FROM map_report));
DELETE x FROM {{TARGET}}.members x
JOIN map_member mm ON mm.member_id = x.id AND mm.inserted = 1 AND mm.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM t_members t WHERE t.src_user_id = mm.src_user_id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s
                  WHERE s.member_id = x.id AND s.id NOT IN (SELECT shared_media_id FROM map_share))
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp
                  WHERE sp.member_id = x.id AND sp.id NOT IN (SELECT saved_place_id FROM map_saved))
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.refresh_sessions rs WHERE rs.member_id = x.id);
-- 장소: data migration이 넣었고 이제 중간 표에 없으며(장소 별칭으로 바꾼 옛 장소 등) 어떤 행도 가리키지 않는 장소를 지운다.
DELETE x FROM {{TARGET}}.places x
JOIN map_place mm ON mm.place_id = x.id AND mm.inserted = 1 AND mm.gone = 0
WHERE NOT EXISTS (SELECT 1 FROM t_places t WHERE t.kakao_place_id = mm.kakao_place_id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.place_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp WHERE sp.place_id = x.id);
UPDATE map_member mm LEFT JOIN {{TARGET}}.members x ON x.id = mm.member_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
UPDATE map_share mm LEFT JOIN {{TARGET}}.shared_media x ON x.id = mm.shared_media_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
UPDATE map_saved mm LEFT JOIN {{TARGET}}.saved_places x ON x.id = mm.saved_place_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
UPDATE map_place mm LEFT JOIN {{TARGET}}.places x ON x.id = mm.place_id SET mm.gone = 1 WHERE x.id IS NULL AND mm.gone = 0;
DELETE mm FROM map_link mm LEFT JOIN {{TARGET}}.shared_media_saved_places x ON x.id = mm.row_id WHERE x.id IS NULL;
DELETE mm FROM map_report mm LEFT JOIN {{TARGET}}.shared_media_reports x ON x.id = mm.report_id WHERE x.id IS NULL;
COMMIT;

UPDATE mg_batch SET finished_at = CURRENT_TIMESTAMP(6) WHERE id = @b;
SELECT @b AS batch_id,
       (SELECT COUNT(*) FROM map_member WHERE batch_id = @b AND inserted = 1) AS members_new,
       (SELECT COUNT(*) FROM map_member WHERE batch_id = @b AND inserted = 0) AS members_attached,
       (SELECT COUNT(*) FROM map_place WHERE batch_id = @b AND inserted = 1) AS places_new,
       (SELECT COUNT(*) FROM map_place WHERE batch_id = @b AND inserted = 0) AS places_attached,
       (SELECT COUNT(*) FROM map_media WHERE batch_id = @b AND inserted = 1) AS media_new,
       (SELECT COUNT(*) FROM map_media WHERE batch_id = @b AND inserted = 0) AS media_attached,
       (SELECT COUNT(*) FROM map_media_place WHERE batch_id = @b) AS media_places_new,
       @reordered_media AS media_reordered,
       (SELECT COUNT(*) FROM map_share WHERE batch_id = @b) AS shares_new,
       (SELECT COUNT(*) FROM map_saved WHERE batch_id = @b AND inserted = 1) AS saved_new,
       (SELECT COUNT(*) FROM map_saved WHERE batch_id = @b AND inserted = 0) AS saved_attached,
       (SELECT COUNT(*) FROM map_link WHERE batch_id = @b) AS links_new,
       (SELECT COUNT(*) FROM map_report WHERE batch_id = @b) AS reports_new;
