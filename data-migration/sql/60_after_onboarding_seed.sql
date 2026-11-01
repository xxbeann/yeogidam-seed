-- 분석 버전 0과 @ 없는 작성자를 넣는 data-onboarding.sql(Backend PR #420 판)을 앱 DB에 다시 넣은 직후 돌린다(2026-10-17 정콩 결정).
-- 1) Spring이 만든 온보딩 공유 이력(대응 표에 없는 행)의 분석 버전을 게시물 값으로 맞춘다. data migration이 넣은 공유는 20_apply.sql이 맞춘다.
-- 2) 붙인 온보딩 게시물의 해시를 새 값으로 바꿔, 30_verify.sql이 이번 변경을 기록 밖의 변경으로 보지 않게 한다.
-- 같은 파일을 다시 돌려도 바뀌는 행이 없다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};

SELECT IF((SELECT COUNT(*) FROM {{TARGET}}.media x
           JOIN (SELECT DISTINCT shortcode FROM raw_onboarding_places) o ON o.shortcode = x.media_shortcode
           WHERE x.source_type = 'SEEDED' AND x.extraction_version = 0) = 1, 'ok',
          (SELECT 'stop' UNION SELECT 'apply data-onboarding.sql with extraction_version 0 first')) AS assert_onboarding_v0;

UPDATE {{TARGET}}.shared_media s
JOIN {{TARGET}}.media x ON x.id = s.media_id
JOIN (SELECT DISTINCT shortcode FROM raw_onboarding_places) o ON o.shortcode = x.media_shortcode
SET s.extraction_version = x.extraction_version
WHERE s.extraction_version <> x.extraction_version
  AND s.id NOT IN (SELECT shared_media_id FROM map_share);
SELECT ROW_COUNT() AS spring_onboarding_shares_fixed;

UPDATE map_media mm
JOIN {{TARGET}}.media x ON x.id = mm.media_id
JOIN (SELECT DISTINCT shortcode FROM raw_onboarding_places) o ON o.shortcode = mm.shortcode
SET mm.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption,
                             x.source_type), 256)
WHERE mm.inserted = 0;

SELECT x.id, x.media_shortcode, x.source_type, x.extraction_version, x.author,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id) AS shares,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id AND s.extraction_version <> x.extraction_version)
           AS shares_with_other_version
FROM {{TARGET}}.media x
JOIN (SELECT DISTINCT shortcode FROM raw_onboarding_places) o ON o.shortcode = x.media_shortcode;
