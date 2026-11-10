-- 운영 장소의 비어 있는 영업시간과 메뉴(Flyway V6의 opening_hours, menus)를 seed 결과 파일 값으로 채우는 batch 하나를 만든다
-- (2026-11-09 정콩 지시: #587 폴러를 기다리지 않고 정콩과 페어가 장소를 반반 나눠 SQL로 먼저 채운다).
-- 직접 돌리지 않고 batch/make_place_info.py로 만든다. 스크립트가 맨 앞에 연결 콜레이션과 @seed_commit, @note를 붙이고,
-- INFO_ROWS 자리에 장소마다 (place_id, kakao_place_id, opening_hours, menus)를 채운다. 값은 조회 API PR #610 형식 JSON 글자다.
-- 컬럼이 비어 있을 때만 채우고 이미 값이 있는 컬럼은 그대로 둔다. 채운 값은 mg_conv_place_info에 남겨 40_rollback.sql(@batch = 이
-- batch)이 지금 값이 채운 값 그대로일 때만 비운다. 확인이 끝나기 전에는 쓰지 않고, 쓰기는 트랜잭션 하나다.
-- 다시 돌리면 채울 컬럼이 없어 0곳을 채우고 끝난다.

-- ==== head ====
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};
SET @seed_commit = NULLIF(@seed_commit, '');

DROP TEMPORARY TABLE IF EXISTS pi_rows;
CREATE TEMPORARY TABLE pi_rows
(
    place_id       BIGINT      NOT NULL PRIMARY KEY,
    kakao_place_id VARCHAR(64) NOT NULL,
    opening_hours  JSON,
    menus          JSON
);
INSERT INTO pi_rows (place_id, kakao_place_id, opening_hours, menus)
VALUES
{{INFO_ROWS}};

SELECT IF(@note IS NOT NULL AND (SELECT COUNT(*) FROM pi_rows) > 0, 'ok',
          (SELECT 'stop' UNION SELECT 'set note and rows')) AS assert_variables;
SELECT IF((SELECT finished_at IS NOT NULL FROM mg_batch WHERE id = (SELECT MAX(id) FROM mg_batch)), 'ok',
          (SELECT 'stop' UNION SELECT 'last batch not finished')) AS assert_last_batch;
SELECT IF((SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = '{{TARGET}}' AND table_name = 'places' AND column_name IN ('opening_hours', 'menus')) = 2, 'ok',
          (SELECT 'stop' UNION SELECT 'target has no V6 columns')) AS assert_v6_columns;
SELECT IF((SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = '{{TARGET}}' AND table_name = 'places'
             AND column_name IN ('map_provider', 'external_place_id', 'country_code')) = 3, 'ok',
          (SELECT 'stop' UNION SELECT 'target has no V7 place key columns')) AS assert_v7_columns;
-- 파일의 장소가 운영에 모두 있고, 카카오 장소이면서 카카오 ID가 같아야 한다(Flyway V7의 map_provider와 external_place_id).
SELECT IF(NOT EXISTS (SELECT 1 FROM pi_rows r LEFT JOIN {{TARGET}}.places p ON p.id = r.place_id
                      WHERE p.id IS NULL OR NOT (p.map_provider = 'KAKAO' AND p.external_place_id = r.kakao_place_id)), 'ok',
          (SELECT 'stop' UNION SELECT 'place missing or kakao id changed')) AS assert_places;
-- 채울 컬럼 수와 이미 값이 있어 두는 컬럼 수
SELECT COUNT(*) AS rows_in_file,
       SUM(r.opening_hours IS NOT NULL) AS hours_in_file,
       SUM(r.menus IS NOT NULL) AS menus_in_file,
       SUM(r.opening_hours IS NOT NULL AND p.opening_hours IS NULL) AS hours_to_fill,
       SUM(r.menus IS NOT NULL AND p.menus IS NULL) AS menus_to_fill,
       SUM(r.opening_hours IS NOT NULL AND p.opening_hours IS NOT NULL) AS hours_kept,
       SUM(r.menus IS NOT NULL AND p.menus IS NOT NULL) AS menus_kept
FROM pi_rows r
JOIN {{TARGET}}.places p ON p.id = r.place_id;

-- ==== begin ====
CREATE TABLE IF NOT EXISTS mg_conv_place_info
(
    batch_id      INT    NOT NULL,
    place_id      BIGINT NOT NULL,
    opening_hours JSON,
    menus         JSON,
    PRIMARY KEY (batch_id, place_id)
);

START TRANSACTION;
INSERT INTO mg_batch (kind, final, export_stamp, seed_commit, read_started_at, note)
VALUES ('delta', 1, NULL, @seed_commit, NULL, @note);
SET @b = LAST_INSERT_ID();

-- ==== apply ====
-- 비어 있는 컬럼만 채우고, 채운 컬럼의 값을 남긴다.
INSERT INTO mg_conv_place_info (batch_id, place_id, opening_hours, menus)
SELECT @b, p.id, IF(p.opening_hours IS NULL, r.opening_hours, NULL), IF(p.menus IS NULL, r.menus, NULL)
FROM pi_rows r
JOIN {{TARGET}}.places p ON p.id = r.place_id
WHERE (p.opening_hours IS NULL AND r.opening_hours IS NOT NULL) OR (p.menus IS NULL AND r.menus IS NOT NULL);
UPDATE {{TARGET}}.places p
JOIN mg_conv_place_info i ON i.batch_id = @b AND i.place_id = p.id
SET p.opening_hours = COALESCE(p.opening_hours, i.opening_hours), p.menus = COALESCE(p.menus, i.menus);

-- ==== tail ====
UPDATE mg_batch SET finished_at = CURRENT_TIMESTAMP(6) WHERE id = @b;
COMMIT;

-- 결과
SELECT @b AS batch_id,
       (SELECT COUNT(*) FROM mg_conv_place_info WHERE batch_id = @b) AS places_filled,
       (SELECT COUNT(*) FROM mg_conv_place_info WHERE batch_id = @b AND opening_hours IS NOT NULL) AS hours_filled,
       (SELECT COUNT(*) FROM mg_conv_place_info WHERE batch_id = @b AND menus IS NOT NULL) AS menus_filled;
SELECT COUNT(*) AS not_matching_filled
FROM mg_conv_place_info i
JOIN {{TARGET}}.places p ON p.id = i.place_id
WHERE i.batch_id = @b
  AND ((i.opening_hours IS NOT NULL AND NOT (p.opening_hours <=> i.opening_hours))
    OR (i.menus IS NOT NULL AND NOT (p.menus <=> i.menus)));
SELECT (SELECT COUNT(*) FROM {{TARGET}}.places WHERE opening_hours IS NOT NULL) AS places_with_hours_now,
       (SELECT COUNT(*) FROM {{TARGET}}.places WHERE menus IS NOT NULL) AS places_with_menus_now;
