-- 옮긴 결과를 중간 표(t_*)와 나란히 놓고 확인한다. 운영 DB는 읽기만 한다. ok가 0인 줄이 있으면 마지막 줄의 failed가 0보다 크다.
-- 계획 07절 확인 목록의 순서를 따른다. 기대값에서 2.0.0 사용자가 운영에서 지운 행(대응 표의 gone)은 빼고, 실제값은
-- data migration이 넣거나 붙인 행만 센다. Spring이 새로 만든 행과 다시 넣은 팀원 기록은 세지 않는다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION group_concat_max_len = 1048576;
USE {{STAGE}};
CREATE TABLE IF NOT EXISTS mg_restored_run (id INT NOT NULL AUTO_INCREMENT PRIMARY KEY, started_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), undone_at DATETIME(6));
CREATE TABLE IF NOT EXISTS mg_restored (run_id INT NOT NULL, table_name VARCHAR(40) NOT NULL, row_id BIGINT NOT NULL, old_value VARCHAR(64), PRIMARY KEY (run_id, table_name, row_id));

DROP TEMPORARY TABLE IF EXISTS v_checks;
CREATE TEMPORARY TABLE v_checks
(
    seq      INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name     VARCHAR(100) NOT NULL,
    expected BIGINT,
    actual   BIGINT,
    ok       TINYINT      NOT NULL
);

-- 1. 회원별 보관 수(사이클 14의 성공 조건)
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'members_with_wrong_saved_count', 0, COUNT(*), COUNT(*) = 0
FROM (SELECT mm.src_user_id,
             (SELECT COUNT(*) FROM t_saved s
              LEFT JOIN map_saved g ON g.src_user_id = s.src_user_id AND g.kakao_place_id = s.kakao_place_id
              WHERE s.src_user_id = mm.src_user_id AND COALESCE(g.gone, 0) = 0) AS expected_saved,
             (SELECT COUNT(*) FROM map_saved ms
              JOIN t_saved s ON s.src_user_id = ms.src_user_id AND s.kakao_place_id = ms.kakao_place_id
              JOIN {{TARGET}}.saved_places sp ON sp.id = ms.saved_place_id
              WHERE ms.src_user_id = mm.src_user_id AND ms.gone = 0 AND sp.member_id = mm.member_id) AS actual_saved
      FROM map_member mm WHERE mm.gone = 0) per_member
WHERE expected_saved <> actual_saved;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'saved_left_after_source_removed', 0, COUNT(*), COUNT(*) = 0
FROM map_saved ms JOIN {{TARGET}}.saved_places sp ON sp.id = ms.saved_place_id
WHERE ms.inserted = 1 AND ms.gone = 0
  AND NOT EXISTS (SELECT 1 FROM t_saved s WHERE s.src_user_id = ms.src_user_id AND s.kakao_place_id = ms.kakao_place_id);

-- 2. 회원 수와 제공자별 수
INSERT INTO v_checks (name, expected, actual, ok)
SELECT CONCAT('members_', p.oauth_provider), p.n,
       (SELECT COUNT(*) FROM map_member mm JOIN {{TARGET}}.members x ON x.id = mm.member_id
        JOIN t_members t ON t.src_user_id = mm.src_user_id WHERE t.oauth_provider = p.oauth_provider AND x.oauth_provider = p.oauth_provider),
       0
FROM (SELECT oauth_provider, COUNT(*) AS n FROM t_members GROUP BY oauth_provider) p;
UPDATE v_checks SET ok = (expected = actual) WHERE name LIKE 'members\_%' AND name <> 'members_with_wrong_saved_count';
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'identity_extra_recorded', (SELECT COUNT(*) FROM t_identity_extra), COUNT(*), 0 FROM map_identity_extra;
UPDATE v_checks SET ok = (expected = actual) WHERE name = 'identity_extra_recorded';

-- 3. 공유 수와 상태
INSERT INTO v_checks (name, expected, actual, ok)
SELECT CONCAT('shares_', s.extraction_status), s.n,
       (SELECT COUNT(*) FROM map_share ms JOIN t_shares t ON t.src_reel_id = ms.src_reel_id
        JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
        WHERE ms.gone = 0 AND x.extraction_status = s.extraction_status), 0
FROM (SELECT t.extraction_status, COUNT(*) AS n FROM t_shares t LEFT JOIN map_share ms ON ms.src_reel_id = t.src_reel_id
      WHERE COALESCE(ms.gone, 0) = 0 GROUP BY t.extraction_status) s;
-- 상태별 수는 참고용이다. 2.0.0에서 바뀐 공유(해시가 다른 행)를 빼고 값이 중간 표와 다른 공유가 0이어야 한다.
UPDATE v_checks SET ok = 1 WHERE name LIKE 'shares\_%';
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'shares_status_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_share ms JOIN t_shares t ON t.src_reel_id = ms.src_reel_id JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
WHERE ms.gone = 0
  AND SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) = ms.snap
  AND NOT (x.extraction_status <=> t.extraction_status AND x.failure_reason <=> t.failure_reason
           AND x.extraction_version <=> t.extraction_version);
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'shares_changed_in_app', NULL, COUNT(*), 1
FROM map_share ms JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
WHERE ms.gone = 0 AND SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) <> ms.snap;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'shares_per_member_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_member mm
WHERE (SELECT COUNT(*) FROM t_shares t LEFT JOIN map_share g ON g.src_reel_id = t.src_reel_id
       WHERE t.src_user_id = mm.src_user_id AND COALESCE(g.gone, 0) = 0)
   <> (SELECT COUNT(*) FROM map_share ms JOIN t_shares t ON t.src_reel_id = ms.src_reel_id
       WHERE t.src_user_id = mm.src_user_id AND ms.gone = 0);
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'seeded_post_shares_succeeded_v0',
       (SELECT COUNT(*) FROM t_shares t JOIN t_media m ON m.shortcode = t.shortcode AND m.source_type = 'SEEDED'
        LEFT JOIN map_share g ON g.src_reel_id = t.src_reel_id WHERE COALESCE(g.gone, 0) = 0),
       COUNT(*), 0
FROM map_share ms JOIN t_shares t ON t.src_reel_id = ms.src_reel_id JOIN t_media m ON m.shortcode = t.shortcode AND m.source_type = 'SEEDED'
JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
WHERE ms.gone = 0 AND x.extraction_status = 'SUCCEEDED' AND x.extraction_version = 0 AND x.failure_reason IS NULL;
UPDATE v_checks SET ok = (expected = actual) WHERE name = 'seeded_post_shares_succeeded_v0';

-- 4. 게시물: SEEDED는 모두 성공과 버전 0, EXTRACTED는 버전 1
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'media_seeded_ok_v0', (SELECT COUNT(*) FROM t_media WHERE source_type = 'SEEDED'),
       (SELECT COUNT(*) FROM map_media mm JOIN {{TARGET}}.media x ON x.id = mm.media_id
        WHERE mm.inserted = 1 AND x.source_type = 'SEEDED' AND x.extraction_status = 'SUCCEEDED' AND x.extraction_version = 0)
       + (SELECT COUNT(*) FROM map_media mm JOIN t_media t ON t.shortcode = mm.shortcode
          WHERE mm.inserted = 0 AND t.source_type = 'SEEDED'), 0;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT CONCAT('media_extracted_', t.extraction_status), t.n,
       (SELECT COUNT(*) FROM map_media mm JOIN {{TARGET}}.media x ON x.id = mm.media_id
        WHERE mm.inserted = 1 AND x.source_type = 'EXTRACTED' AND x.extraction_version = 1 AND x.extraction_status = t.extraction_status), 0
FROM (SELECT tm.extraction_status, COUNT(*) AS n FROM t_media tm JOIN map_media mm ON mm.shortcode = tm.shortcode AND mm.inserted = 1
      WHERE tm.source_type = 'EXTRACTED' GROUP BY tm.extraction_status) t;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'media_attached_existing', NULL, COUNT(*), 1 FROM map_media WHERE inserted = 0;
UPDATE v_checks SET ok = (expected = actual) WHERE name LIKE 'media\_%' AND name <> 'media_attached_existing';

-- 5. 시드 게시물의 장소 목록과 순서(운영은 media_places.id 순서로 읽는다)
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'media_place_order_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM (SELECT mm.shortcode,
             (SELECT GROUP_CONCAT(t.kakao_place_id ORDER BY t.ord SEPARATOR ',') FROM t_media_places t WHERE t.shortcode = mm.shortcode) AS expected_list,
             (SELECT GROUP_CONCAT(p.kakao_place_id ORDER BY x.id SEPARATOR ',') FROM {{TARGET}}.media_places x
              JOIN {{TARGET}}.places p ON p.id = x.place_id WHERE x.media_id = mm.media_id) AS actual_list
      FROM map_media mm WHERE mm.inserted = 1 AND mm.gone = 0) lists
WHERE NOT (expected_list <=> actual_list);

-- 6. 장소, 게시물의 장소, 보관과 공유 연결, 제보
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'places', (SELECT COUNT(*) FROM t_places),
       (SELECT COUNT(*) FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id
        JOIN t_places t ON t.kakao_place_id = mm.kakao_place_id), 0;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'places_kept_outside_source', NULL, COUNT(*), 1
FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id
WHERE NOT EXISTS (SELECT 1 FROM t_places t WHERE t.kakao_place_id = mm.kakao_place_id);
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'places_thumbnail_instagram', (SELECT COUNT(*) FROM t_places WHERE thumbnail_source = 'INSTAGRAM'),
       (SELECT COUNT(*) FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id
        WHERE mm.inserted = 1 AND x.thumbnail_source = 'INSTAGRAM'), 0;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'media_places_for_inserted_media',
       (SELECT COUNT(*) FROM t_media_places t JOIN map_media mm ON mm.shortcode = t.shortcode AND mm.inserted = 1),
       (SELECT COUNT(*) FROM map_media_place), 0;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'links', (SELECT COUNT(*) FROM t_links l
                  JOIN map_saved msv ON msv.src_user_id = l.src_user_id AND msv.kakao_place_id = l.kakao_place_id AND msv.gone = 0
                  JOIN map_share msh ON msh.src_reel_id = l.src_reel_id AND msh.gone = 0),
       (SELECT COUNT(*) FROM map_link ml JOIN {{TARGET}}.shared_media_saved_places x ON x.id = ml.row_id), 0;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'reports', (SELECT COUNT(*) FROM t_reports r JOIN map_share msh ON msh.src_reel_id = r.src_reel_id AND msh.gone = 0),
       (SELECT COUNT(*) FROM map_report mr JOIN {{TARGET}}.shared_media_reports x ON x.id = mr.report_id), 0;
UPDATE v_checks SET ok = (expected = actual)
WHERE name IN ('places', 'places_thumbnail_instagram', 'media_places_for_inserted_media', 'links', 'reports');
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'links_member_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_link ml
JOIN {{TARGET}}.shared_media_saved_places x ON x.id = ml.row_id
JOIN {{TARGET}}.saved_places sp ON sp.id = x.saved_place_id
JOIN {{TARGET}}.shared_media s ON s.id = x.shared_media_id
WHERE sp.member_id <> s.member_id;

-- 6-1. 만든 시각과 장소 별칭(2026-10-17 정콩 결정)
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'media_created_at_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_media mm JOIN {{TARGET}}.media x ON x.id = mm.media_id JOIN t_media t ON t.shortcode = mm.shortcode
WHERE mm.inserted = 1 AND mm.gone = 0 AND t.created_at IS NOT NULL AND x.created_at <> t.created_at;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'places_created_at_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id JOIN t_places t ON t.kakao_place_id = mm.kakao_place_id
WHERE mm.inserted = 1 AND mm.gone = 0 AND t.created_at IS NOT NULL AND x.created_at <> t.created_at;
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'alias_old_place_saved', 0, COUNT(*), COUNT(*) = 0
FROM map_saved ms JOIN {{TARGET}}.saved_places sp ON sp.id = ms.saved_place_id
JOIN {{TARGET}}.places p ON p.id = sp.place_id
JOIN t_place_alias al ON al.old_kakao_place_id = p.kakao_place_id
WHERE ms.gone = 0;

-- 7. 썸네일 키는 모두 S3에 있다(data migration이 넣은 행)
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'media_thumbnail_not_in_s3', 0, COUNT(*), COUNT(*) = 0
FROM map_media mm JOIN {{TARGET}}.media x ON x.id = mm.media_id
WHERE mm.inserted = 1 AND x.thumbnail_key IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM raw_s3_keys k WHERE k.kind = 'cover'
                  AND CONCAT('yeogidam/prod/instagram-thumbnails/', k.ident, '.webp') = x.thumbnail_key);
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'place_thumbnail_not_in_s3', 0, COUNT(*), COUNT(*) = 0
FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id
WHERE mm.inserted = 1 AND x.thumbnail_key IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM raw_s3_keys k WHERE
                  (k.kind = 'place' AND CONCAT('yeogidam/prod/place-thumbnails/', k.ident, '.webp') = x.thumbnail_key)
                  OR (k.kind = 'cover' AND CONCAT('yeogidam/prod/instagram-thumbnails/', k.ident, '.webp') = x.thumbnail_key));

-- 8. 한글과 이모지가 바이트 그대로 들어갔다
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'utf8_place_name_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id JOIN t_places t ON t.kakao_place_id = mm.kakao_place_id
WHERE mm.inserted = 1 AND HEX(x.name) <> HEX(t.name);
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'utf8_caption_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_media mm JOIN {{TARGET}}.media x ON x.id = mm.media_id JOIN t_media t ON t.shortcode = mm.shortcode
WHERE mm.inserted = 1 AND NOT (HEX(x.caption) <=> HEX(t.caption));
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'utf8_nickname_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM map_member mm JOIN {{TARGET}}.members x ON x.id = mm.member_id JOIN t_members t ON t.src_user_id = mm.src_user_id
WHERE mm.inserted = 1 AND NOT (HEX(x.nickname) <=> HEX(t.nickname));

-- 9. 붙인 행(온보딩, 실행 전부터 있던 행)은 붙일 때 남긴 해시와 값이 같다. 비어 있던 장소 썸네일을 채운 행만 mg_touched에 남아 있다.
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'attached_rows_changed_outside_record', 0, COUNT(*), COUNT(*) = 0
FROM (SELECT x.id FROM map_place mm JOIN {{TARGET}}.places x ON x.id = mm.place_id
      WHERE mm.inserted = 0 AND mm.snap IS NOT NULL
        AND SHA2(CONCAT_WS('|', x.name, x.category, x.land_lot_address, x.road_address, x.latitude, x.longitude, x.telephone,
                           x.thumbnail_key, x.thumbnail_source), 256) <> mm.snap
        AND NOT EXISTS (SELECT 1 FROM mg_touched tt WHERE tt.table_name = 'places' AND tt.row_id = x.id)
      UNION ALL
      SELECT x.id FROM map_media mm JOIN {{TARGET}}.media x ON x.id = mm.media_id
      WHERE mm.inserted = 0 AND mm.snap IS NOT NULL
        AND SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version, x.thumbnail_key, x.caption, x.source_type), 256) <> mm.snap) changed;

-- 10. 운영 실패 게시물 바꾸기(2026-10-26 정콩 결정, 20_apply.sql 뒤 25_convert_failed.sql). seed-data 결과의 게시물은 모두 SEEDED,
--     성공, 버전 0이고, 장소 목록과 순서가 seed-data와 같으며, 공유가 모두 성공이고, 성공 공유마다 찾은 장소가 보관과 이어져 있다.
--     data migration이 넣은 행과 Spring이 만든 행을 함께 센다.
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'rdsfailed_media_seeded', (SELECT COUNT(*) FROM t_media WHERE origin = 'rdsfailed'), COUNT(*), 0
FROM t_media t JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
WHERE t.origin = 'rdsfailed' AND x.source_type = 'SEEDED' AND x.extraction_status = 'SUCCEEDED' AND x.extraction_version = 0;
UPDATE v_checks SET ok = (expected = actual) WHERE name = 'rdsfailed_media_seeded';
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'rdsfailed_place_order_mismatch', 0, COUNT(*), COUNT(*) = 0
FROM (SELECT t.shortcode,
             (SELECT GROUP_CONCAT(tp.kakao_place_id ORDER BY tp.ord SEPARATOR ',') FROM t_media_places tp
              WHERE tp.shortcode = t.shortcode) AS expected_list,
             (SELECT GROUP_CONCAT(p.kakao_place_id ORDER BY mp.id SEPARATOR ',') FROM {{TARGET}}.media_places mp
              JOIN {{TARGET}}.places p ON p.id = mp.place_id WHERE mp.media_id = x.id) AS actual_list
      FROM t_media t JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
      WHERE t.origin = 'rdsfailed') lists
WHERE NOT (expected_list <=> actual_list);
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'rdsfailed_shares_not_succeeded', 0, COUNT(*), COUNT(*) = 0
FROM t_media t
JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
JOIN {{TARGET}}.shared_media s ON s.media_id = x.id
WHERE t.origin = 'rdsfailed'
  AND NOT (s.extraction_status = 'SUCCEEDED' AND s.failure_reason IS NULL AND s.extraction_version = 0);
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'rdsfailed_share_place_without_link', 0, COUNT(*), COUNT(*) = 0
FROM t_media t
JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
JOIN {{TARGET}}.shared_media s ON s.media_id = x.id AND s.extraction_status = 'SUCCEEDED'
JOIN t_media_places tp ON tp.shortcode = t.shortcode
JOIN {{TARGET}}.places p ON p.kakao_place_id = tp.kakao_place_id
WHERE t.origin = 'rdsfailed'
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp
                  JOIN {{TARGET}}.shared_media_saved_places l ON l.saved_place_id = sp.id AND l.shared_media_id = s.id
                  WHERE sp.member_id = s.member_id AND sp.place_id = p.id);

-- 11. 잘못 붙은 장소(2026-10-26 정콩 결정, 71_wrong_places_fix.sql)는 그 게시물의 장소와 그 게시물 공유의 연결에 남아 있지 않다.
INSERT INTO v_checks (name, expected, actual, ok)
SELECT 'removed_place_still_linked', 0, COUNT(*), COUNT(*) = 0
FROM (SELECT mp.id
      FROM raw_sd_partial_removed rm
      JOIN {{TARGET}}.media m ON m.media_shortcode = rm.shortcode
      JOIN {{TARGET}}.places p ON p.kakao_place_id = rm.kakao_place_id
      JOIN {{TARGET}}.media_places mp ON mp.media_id = m.id AND mp.place_id = p.id
      UNION ALL
      SELECT l.id
      FROM raw_sd_partial_removed rm
      JOIN {{TARGET}}.media m ON m.media_shortcode = rm.shortcode
      JOIN {{TARGET}}.places p ON p.kakao_place_id = rm.kakao_place_id
      JOIN {{TARGET}}.shared_media s ON s.media_id = m.id
      JOIN {{TARGET}}.shared_media_saved_places l ON l.shared_media_id = s.id
      JOIN {{TARGET}}.saved_places sp ON sp.id = l.saved_place_id AND sp.place_id = p.id) left_rows;

SELECT seq, name, expected, actual, IF(ok, 'ok', 'FAIL') AS result FROM v_checks ORDER BY seq;
SELECT COUNT(*) AS checks, SUM(ok = 0) AS failed FROM v_checks;
