-- 옮기기와 검증 뒤에, 비우기 전 사본({{PREWIPE}}, 비우기 직전 덤프를 되살린 DB)에서 팀원이 2.0.0으로 만든 기록을 다시 넣는다(2026-10-17 정콩 결정).
-- 대상 회원은 비우기 전 운영 회원 가운데 Supabase에도 있어서 옮기기로 다시 들어온 회원이고, 부하 테스트 회원(ydlt 게시물을 공유한 회원)은 뺀다.
-- 운영에만 있던 회원(정콩님 구글 계정)과 로그인 세션은 다시 넣지 않는다.
-- 회원은 제공자와 제공자 id, 게시물은 shortcode, 장소는 kakao_place_id로 새 행에 맞추고, 옮기기로 이미 들어온 게시물과 장소는 그 행을 쓴다.
-- 같은 (회원, 장소)를 이미 보관했으면 last_saved_at만 더 늦은 값으로 맞춘다. 넣은 행과 고친 행은 mg_restored에 남겨 이 단계만 되돌릴 수 있다.
-- 다시 넣은 행은 대응 표(map_*)에 넣지 않으므로, 보충 실행과 되돌리기는 이런 행을 심사 중에 생긴 행처럼 건드리지 않는다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};

CREATE TABLE IF NOT EXISTS mg_restored_run
(
    id         INT         NOT NULL AUTO_INCREMENT PRIMARY KEY,
    started_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    undone_at  DATETIME(6)
);
CREATE TABLE IF NOT EXISTS mg_restored
(
    run_id     INT          NOT NULL,
    table_name VARCHAR(40)  NOT NULL,
    row_id     BIGINT       NOT NULL,
    old_value  VARCHAR(64),
    PRIMARY KEY (run_id, table_name, row_id)
);
SELECT IF(NOT EXISTS (SELECT 1 FROM mg_restored_run WHERE undone_at IS NULL), 'ok',
          (SELECT 'stop' UNION SELECT 'already restored; undo first')) AS assert_not_restored;
INSERT INTO mg_restored_run () VALUES ();
SET @r = LAST_INSERT_ID();

-- 대상 회원: 옛 번호와 새 번호
DROP TABLE IF EXISTS pw_members;
CREATE TABLE pw_members
(
    old_id BIGINT NOT NULL PRIMARY KEY,
    new_id BIGINT NOT NULL
);
INSERT INTO pw_members (old_id, new_id)
SELECT o.id, n.id
FROM {{PREWIPE}}.members o
JOIN {{TARGET}}.members n ON n.oauth_provider = o.oauth_provider AND n.provider_user_id = o.provider_user_id
WHERE NOT EXISTS (SELECT 1 FROM {{PREWIPE}}.shared_media s JOIN {{PREWIPE}}.media m ON m.id = s.media_id
                  WHERE s.member_id = o.id AND m.media_shortcode LIKE 'ydlt%');

-- 다시 넣을 공유와 보관
DROP TABLE IF EXISTS pw_shares;
CREATE TABLE pw_shares
(
    old_id        BIGINT       NOT NULL PRIMARY KEY,
    new_member_id BIGINT       NOT NULL,
    old_media_id  BIGINT       NOT NULL,
    shortcode     VARCHAR(64)  NOT NULL,
    new_media_id  BIGINT,
    new_id        BIGINT
);
INSERT INTO pw_shares (old_id, new_member_id, old_media_id, shortcode)
SELECT s.id, pm.new_id, s.media_id, m.media_shortcode
FROM {{PREWIPE}}.shared_media s
JOIN pw_members pm ON pm.old_id = s.member_id
JOIN {{PREWIPE}}.media m ON m.id = s.media_id;

-- 장소: 공유한 게시물 가운데 새로 넣을 게시물의 장소와, 다시 넣을 보관의 장소. 이미 있는 장소는 그 행을 쓴다.
DROP TABLE IF EXISTS pw_places;
CREATE TABLE pw_places
(
    old_id         BIGINT      NOT NULL PRIMARY KEY,
    kakao_place_id VARCHAR(64) NOT NULL,
    new_id         BIGINT
);
INSERT INTO pw_places (old_id, kakao_place_id)
SELECT p.id, p.kakao_place_id
FROM {{PREWIPE}}.places p
WHERE p.id IN (SELECT mp.place_id FROM {{PREWIPE}}.media_places mp
               WHERE mp.media_id IN (SELECT ps.old_media_id FROM pw_shares ps
                                     WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.media x WHERE x.media_shortcode = ps.shortcode)))
   OR p.id IN (SELECT sp.place_id FROM {{PREWIPE}}.saved_places sp JOIN pw_members pm ON pm.old_id = sp.member_id);

START TRANSACTION;
SET @places_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.places);
INSERT INTO {{TARGET}}.places (kakao_place_id, name, category, land_lot_address, road_address, latitude, longitude,
                               kakao_place_url, telephone, thumbnail_key, thumbnail_source, created_at)
SELECT o.kakao_place_id, o.name, o.category, o.land_lot_address, o.road_address, o.latitude, o.longitude,
       o.kakao_place_url, o.telephone, o.thumbnail_key, o.thumbnail_source, o.created_at
FROM pw_places pp
JOIN {{PREWIPE}}.places o ON o.id = pp.old_id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.places x WHERE x.kakao_place_id = pp.kakao_place_id)
ORDER BY o.id;
INSERT INTO mg_restored (run_id, table_name, row_id)
SELECT @r, 'places', x.id
FROM pw_places pp
JOIN {{TARGET}}.places x ON x.kakao_place_id = pp.kakao_place_id
WHERE x.id > @places_before;
UPDATE pw_places pp JOIN {{TARGET}}.places x ON x.kakao_place_id = pp.kakao_place_id SET pp.new_id = x.id;
COMMIT;

-- 게시물: shortcode가 운영에 없을 때만 덤프의 값으로 넣고, 게시물의 장소도 옛 순서대로 넣는다.
START TRANSACTION;
SET @media_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.media);
INSERT INTO {{TARGET}}.media (media_shortcode, caption, thumbnail_key, author, extraction_status, failure_reason,
                              extraction_version, created_at, source_type)
SELECT o.media_shortcode, o.caption, o.thumbnail_key, o.author, o.extraction_status, o.failure_reason,
       o.extraction_version, o.created_at, o.source_type
FROM {{PREWIPE}}.media o
WHERE o.id IN (SELECT old_media_id FROM pw_shares)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media x WHERE x.media_shortcode = o.media_shortcode)
ORDER BY o.id;
INSERT INTO mg_restored (run_id, table_name, row_id)
SELECT DISTINCT @r, 'media', x.id
FROM pw_shares ps
JOIN {{TARGET}}.media x ON x.media_shortcode = ps.shortcode
WHERE x.id > @media_before;
SET @media_places_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.media_places);
INSERT INTO {{TARGET}}.media_places (media_id, place_id)
SELECT x.id, pp.new_id
FROM {{PREWIPE}}.media_places omp
JOIN {{PREWIPE}}.media om ON om.id = omp.media_id
JOIN {{TARGET}}.media x ON x.media_shortcode = om.media_shortcode
JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'media' AND rr.row_id = x.id
JOIN pw_places pp ON pp.old_id = omp.place_id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places y WHERE y.media_id = x.id AND y.place_id = pp.new_id)
ORDER BY omp.id;
INSERT INTO mg_restored (run_id, table_name, row_id)
SELECT @r, 'media_places', y.id
FROM {{TARGET}}.media_places y
JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'media' AND rr.row_id = y.media_id
WHERE y.id > @media_places_before;
UPDATE pw_shares ps JOIN {{TARGET}}.media x ON x.media_shortcode = ps.shortcode SET ps.new_media_id = x.id;
COMMIT;

-- 공유: (새 회원, 새 게시물, 공유 시각)으로 새 번호를 맞춘다.
START TRANSACTION;
SET @shares_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.shared_media);
INSERT INTO {{TARGET}}.shared_media (member_id, media_id, shared_url, created_at, extraction_status, failure_reason,
                                     extraction_version)
SELECT ps.new_member_id, ps.new_media_id, o.shared_url, o.created_at, o.extraction_status, o.failure_reason, o.extraction_version
FROM pw_shares ps
JOIN {{PREWIPE}}.shared_media o ON o.id = ps.old_id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media x
                  WHERE x.member_id = ps.new_member_id AND x.media_id = ps.new_media_id AND x.created_at = o.created_at)
ORDER BY o.id;
UPDATE pw_shares ps
JOIN {{PREWIPE}}.shared_media o ON o.id = ps.old_id
JOIN {{TARGET}}.shared_media x ON x.member_id = ps.new_member_id AND x.media_id = ps.new_media_id AND x.created_at = o.created_at
SET ps.new_id = x.id;
INSERT INTO mg_restored (run_id, table_name, row_id)
SELECT @r, 'shared_media', ps.new_id FROM pw_shares ps WHERE ps.new_id > @shares_before;
COMMIT;

-- 보관: 없으면 넣고, 있으면 더 늦은 보관 시각으로 맞춘다(고친 행은 옛 값을 남긴다).
DROP TABLE IF EXISTS pw_saved;
CREATE TABLE pw_saved
(
    old_id        BIGINT      NOT NULL PRIMARY KEY,
    new_member_id BIGINT      NOT NULL,
    new_place_id  BIGINT      NOT NULL,
    last_saved_at DATETIME(6) NOT NULL,
    new_id        BIGINT,
    existed       TINYINT     NOT NULL DEFAULT 0
);
INSERT INTO pw_saved (old_id, new_member_id, new_place_id, last_saved_at)
SELECT sp.id, pm.new_id, pp.new_id, sp.last_saved_at
FROM {{PREWIPE}}.saved_places sp
JOIN pw_members pm ON pm.old_id = sp.member_id
JOIN pw_places pp ON pp.old_id = sp.place_id;
UPDATE pw_saved ps JOIN {{TARGET}}.saved_places x ON x.member_id = ps.new_member_id AND x.place_id = ps.new_place_id
SET ps.existed = 1, ps.new_id = x.id;
START TRANSACTION;
INSERT INTO mg_restored (run_id, table_name, row_id, old_value)
SELECT @r, 'saved_places_touched', x.id, CAST(x.last_saved_at AS CHAR)
FROM pw_saved ps JOIN {{TARGET}}.saved_places x ON x.id = ps.new_id
WHERE ps.existed = 1 AND ps.last_saved_at > x.last_saved_at;
UPDATE {{TARGET}}.saved_places x JOIN pw_saved ps ON ps.new_id = x.id
SET x.last_saved_at = ps.last_saved_at
WHERE ps.existed = 1 AND ps.last_saved_at > x.last_saved_at;
SET @saved_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.saved_places);
INSERT INTO {{TARGET}}.saved_places (member_id, place_id, last_saved_at)
SELECT ps.new_member_id, ps.new_place_id, ps.last_saved_at FROM pw_saved ps WHERE ps.existed = 0 ORDER BY ps.old_id;
UPDATE pw_saved ps JOIN {{TARGET}}.saved_places x ON x.member_id = ps.new_member_id AND x.place_id = ps.new_place_id
SET ps.new_id = x.id WHERE ps.existed = 0;
INSERT INTO mg_restored (run_id, table_name, row_id)
SELECT @r, 'saved_places', ps.new_id FROM pw_saved ps WHERE ps.existed = 0 AND ps.new_id > @saved_before;
COMMIT;

-- 보관과 공유 연결, 제보
START TRANSACTION;
SET @links_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.shared_media_saved_places);
SET @reports_before = (SELECT COALESCE(MAX(id), 0) FROM {{TARGET}}.shared_media_reports);
INSERT INTO {{TARGET}}.shared_media_saved_places (saved_place_id, shared_media_id, created_at)
SELECT sv.new_id, sh.new_id, o.created_at
FROM {{PREWIPE}}.shared_media_saved_places o
JOIN pw_saved sv ON sv.old_id = o.saved_place_id
JOIN pw_shares sh ON sh.old_id = o.shared_media_id
WHERE sh.new_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places x WHERE x.saved_place_id = sv.new_id AND x.shared_media_id = sh.new_id)
ORDER BY o.id;
INSERT INTO mg_restored (run_id, table_name, row_id)
SELECT @r, 'shared_media_saved_places', x.id
FROM {{TARGET}}.shared_media_saved_places x
JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'shared_media' AND rr.row_id = x.shared_media_id
WHERE x.id > @links_before;
INSERT INTO {{TARGET}}.shared_media_reports (shared_media_id, created_at)
SELECT sh.new_id, o.created_at
FROM {{PREWIPE}}.shared_media_reports o
JOIN pw_shares sh ON sh.old_id = o.shared_media_id
WHERE sh.new_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_reports x WHERE x.shared_media_id = sh.new_id);
INSERT INTO mg_restored (run_id, table_name, row_id)
SELECT @r, 'shared_media_reports', x.id
FROM {{TARGET}}.shared_media_reports x
JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'shared_media' AND rr.row_id = x.shared_media_id
WHERE x.id > @reports_before;
COMMIT;

SELECT (SELECT COUNT(*) FROM pw_members) AS members_matched,
       (SELECT COUNT(*) FROM pw_shares) AS shares_in_copy,
       (SELECT COUNT(*) FROM mg_restored WHERE run_id = @r AND table_name = 'shared_media') AS shares_restored,
       (SELECT COUNT(*) FROM pw_saved) AS saved_in_copy,
       (SELECT COUNT(*) FROM mg_restored WHERE run_id = @r AND table_name = 'saved_places') AS saved_restored,
       (SELECT COUNT(*) FROM mg_restored WHERE run_id = @r AND table_name = 'saved_places_touched') AS saved_time_raised,
       (SELECT COUNT(*) FROM pw_saved WHERE existed = 1) AS saved_already_migrated,
       (SELECT COUNT(*) FROM mg_restored WHERE run_id = @r AND table_name = 'shared_media_saved_places') AS links_restored,
       (SELECT COUNT(*) FROM mg_restored WHERE run_id = @r AND table_name = 'media') AS media_restored,
       (SELECT COUNT(*) FROM mg_restored WHERE run_id = @r AND table_name = 'places') AS places_restored,
       (SELECT COUNT(*) FROM mg_restored WHERE run_id = @r AND table_name = 'shared_media_reports') AS reports_restored;
