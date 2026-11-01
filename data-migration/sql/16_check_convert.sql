-- 10_build.sql 뒤, 20_apply.sql 앞에 운영 실패 게시물을 seed-data 결과로 바꾸면(20_apply.sql과 25_convert_failed.sql) 무엇이
-- 바뀌는지 센다(2026-10-26 정콩 결정). 운영 DB는 읽기만 한다. 정콩님께 이 숫자를 보이고 확인을 받은 뒤 넣는다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};

-- 1. 게시물마다: 운영 상태, 대응 표(data migration이 넣은 행인지, 넣은 뒤 운영에서 바뀌었는지), 장소와 공유 수
SELECT t.shortcode, f.grp, f.rds_media_id, x.id AS media_id, x.source_type, x.extraction_status AS status, x.failure_reason,
       x.extraction_version AS v, x.thumbnail_key IS NOT NULL AS has_cover, t.thumbnail_key IS NOT NULL AS seed_cover,
       mm.inserted AS dm_row,
       IF(mm.inserted = 1, mm.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version,
                                                    x.thumbnail_key, x.caption, x.source_type), 256), NULL) AS dm_unchanged,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id) AS places_now,
       (SELECT COUNT(*) FROM t_media_places tp WHERE tp.shortcode = t.shortcode) AS places_seed,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id) AS shares,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id AND s.extraction_status = 'FAILED') AS shares_failed,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s JOIN map_share ms ON ms.shared_media_id = s.id
        WHERE s.media_id = x.id) AS shares_dm,
       (SELECT COUNT(DISTINCT s.member_id) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id) AS members,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s JOIN {{TARGET}}.shared_media_reports r ON r.shared_media_id = s.id
        WHERE s.media_id = x.id) AS reports
FROM t_media t
JOIN raw_sd_rdsfailed f ON f.shortcode = t.shortcode
LEFT JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
LEFT JOIN map_media mm ON mm.media_id = x.id
WHERE t.origin = 'rdsfailed'
ORDER BY f.grp, t.shortcode;

-- 2. 바꿀 공유: 아직 실패인 게시물의 공유. 분석 중인 공유가 있으면 그 게시물은 25_convert_failed.sql이 건너뛴다.
DROP TEMPORARY TABLE IF EXISTS ck_share;
CREATE TEMPORARY TABLE ck_share
(
    share_id   BIGINT      NOT NULL PRIMARY KEY,
    member_id  BIGINT      NOT NULL,
    shortcode  VARCHAR(64) NOT NULL,
    grp        VARCHAR(30) NOT NULL,
    status     VARCHAR(20) NOT NULL,
    dm_share   TINYINT     NOT NULL
);
INSERT INTO ck_share (share_id, member_id, shortcode, grp, status, dm_share)
SELECT s.id, s.member_id, t.shortcode, f.grp, s.extraction_status,
       EXISTS (SELECT 1 FROM map_share ms WHERE ms.shared_media_id = s.id)
FROM t_media t
JOIN raw_sd_rdsfailed f ON f.shortcode = t.shortcode
JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode AND x.extraction_status = 'FAILED'
JOIN {{TARGET}}.shared_media s ON s.media_id = x.id
WHERE t.origin = 'rdsfailed';
SELECT grp, status, IF(dm_share, 'data migration', 'Spring') AS share_origin, COUNT(*) AS shares, COUNT(DISTINCT member_id) AS members
FROM ck_share GROUP BY grp, status, dm_share ORDER BY grp, status, dm_share;

-- 3. 더할 보관과 연결: 성공이 될 공유(실패와 성공)를 한 회원마다 찾은 장소. 이미 보관한 장소는 연결만 더한다.
DROP TEMPORARY TABLE IF EXISTS ck_pair;
CREATE TEMPORARY TABLE ck_pair
(
    member_id      BIGINT      NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    already_saved  TINYINT     NOT NULL,
    PRIMARY KEY (member_id, kakao_place_id)
);
INSERT INTO ck_pair (member_id, kakao_place_id, already_saved)
SELECT n.member_id, n.kakao_place_id,
       EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp JOIN {{TARGET}}.places p ON p.id = sp.place_id
               WHERE sp.member_id = n.member_id AND p.kakao_place_id = n.kakao_place_id)
FROM (SELECT DISTINCT c.member_id, tp.kakao_place_id
      FROM ck_share c JOIN t_media_places tp ON tp.shortcode = c.shortcode
      WHERE c.status IN ('FAILED', 'SUCCEEDED')) n;
SELECT COUNT(*) AS member_place_pairs, SUM(already_saved = 0) AS saved_new, SUM(already_saved = 1) AS already_saved,
       COUNT(DISTINCT member_id) AS members
FROM ck_pair;
-- 임시 표는 한 쿼리에서 두 번 열 수 없어서 회원별 최댓값은 따로 센다.
SELECT MAX(n) AS max_new_per_member FROM (SELECT member_id, SUM(already_saved = 0) AS n FROM ck_pair GROUP BY member_id) pm;
SELECT COUNT(*) AS links_new
FROM ck_share c JOIN t_media_places tp ON tp.shortcode = c.shortcode
WHERE c.status IN ('FAILED', 'SUCCEEDED');

-- 4. 장소: 운영에 없어 새로 넣을 장소와 썸네일
SELECT COUNT(*) AS places, COALESCE(SUM(x.id IS NULL), 0) AS new_places,
       COALESCE(SUM(x.id IS NULL AND t.thumbnail_source = 'KAKAO'), 0) AS new_kakao_thumbnail,
       COALESCE(SUM(x.id IS NULL AND t.thumbnail_source = 'INSTAGRAM'), 0) AS new_cover_thumbnail,
       COALESCE(SUM(x.id IS NULL AND t.thumbnail_key IS NULL), 0) AS new_no_thumbnail
FROM t_places t
LEFT JOIN {{TARGET}}.places x ON x.kakao_place_id = t.kakao_place_id
WHERE t.kakao_place_id IN (SELECT tp.kakao_place_id FROM t_media_places tp JOIN t_media tm ON tm.shortcode = tp.shortcode
                           WHERE tm.origin = 'rdsfailed');
