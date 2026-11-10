-- batch가 넣은 메뉴에 카카오맵의 사진 메뉴판 자리(이름이 「메뉴판」이나 「메뉴」인 항목)나 값 없는 안내 문장이 섞인 장소의 메뉴를
-- seed-data가 바로잡은 값으로 바꾼다(2026-11-09 batch 24의 5곳, 2026-11-10 안내 문장 10곳).
-- 직접 돌리지 않고 batch/make_menu_fix.py로 만든다. 스크립트가 맨 앞에 연결 콜레이션과 @fix, @batch를 붙이고, FIX_ROWS 자리에
-- 장소마다 (place_id, kakao_place_id, 넣은 메뉴, 바로잡은 메뉴, batch 기록 여부)를 채운다. 바로잡은 메뉴가 NULL이면 메뉴를 비운다.
-- batch 기록이 있는 장소는 지금 메뉴와 batch 기록(mg_conv_place_info)의 메뉴가 모두 넣은 값 그대로일 때만 바꾼다. batch가 아니라
-- 연결 바꾸기 같은 다른 고치기로 넣은 장소(batch_record 0)는 그 batch에 기록이 없어야 하고 지금 메뉴만 견준다. 아니면 확인에서 멈춘다.
-- batch 기록의 메뉴도 바로잡은 값으로 바꿔서, 그 batch를 되돌리면(40_rollback.sql) 바로잡은 메뉴까지 비워진다.
-- 바꾸기 전 값은 작업용 DB의 mg_fix_backup(fix = @fix)에 남고, 되돌리기는 make_menu_fix.py --undo가 만든다.
-- 확인이 끝나기 전에는 쓰지 않고, 쓰기는 트랜잭션 하나다.

-- ==== head ====
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};

DROP TEMPORARY TABLE IF EXISTS mf_rows;
CREATE TEMPORARY TABLE mf_rows
(
    place_id       BIGINT      NOT NULL PRIMARY KEY,
    kakao_place_id VARCHAR(64) NOT NULL,
    menus_applied  JSON        NOT NULL,
    menus_fixed    JSON,
    batch_record   BOOLEAN     NOT NULL
);
INSERT INTO mf_rows (place_id, kakao_place_id, menus_applied, menus_fixed, batch_record)
VALUES
{{FIX_ROWS}};

SELECT IF(@fix IS NOT NULL AND @batch IS NOT NULL AND (SELECT COUNT(*) FROM mf_rows) > 0, 'ok',
          (SELECT 'stop' UNION SELECT 'set fix, batch and rows')) AS assert_variables;
SELECT IF((SELECT finished_at IS NOT NULL FROM mg_batch WHERE id = @batch), 'ok',
          (SELECT 'stop' UNION SELECT 'batch missing or not finished')) AS assert_batch;
SELECT IF((SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = '{{TARGET}}' AND table_name = 'places'
             AND column_name IN ('map_provider', 'external_place_id', 'country_code')) = 3, 'ok',
          (SELECT 'stop' UNION SELECT 'target has no V7 place key columns')) AS assert_v7_columns;
-- 파일의 장소가 운영에 모두 있고, 카카오 장소이면서 카카오 ID가 같아야 한다(Flyway V7의 map_provider와 external_place_id).
SELECT IF(NOT EXISTS (SELECT 1 FROM mf_rows r LEFT JOIN {{TARGET}}.places p ON p.id = r.place_id
                      WHERE p.id IS NULL OR NOT (p.map_provider = 'KAKAO' AND p.external_place_id = r.kakao_place_id)), 'ok',
          (SELECT 'stop' UNION SELECT 'place missing or kakao id changed')) AS assert_places;
-- 파일의 batch 기록 여부가 작업용 DB와 같아야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM mf_rows r
                      LEFT JOIN mg_conv_place_info i ON i.batch_id = @batch AND i.place_id = r.place_id
                      WHERE r.batch_record <> (i.place_id IS NOT NULL)), 'ok',
          (SELECT 'stop' UNION SELECT 'batch record differs from file')) AS assert_batch_record;
-- 지금 메뉴와 batch 기록(있는 장소만)이 넣은 값 그대로여야 한다.
SELECT IF(NOT EXISTS (SELECT 1 FROM mf_rows r
                      LEFT JOIN mg_conv_place_info i ON i.batch_id = @batch AND i.place_id = r.place_id
                      LEFT JOIN {{TARGET}}.places p ON p.id = r.place_id
                      WHERE NOT (p.menus <=> r.menus_applied) OR (r.batch_record AND NOT (i.menus <=> r.menus_applied))), 'ok',
          (SELECT 'stop' UNION SELECT 'menus changed since batch')) AS assert_unchanged;
-- 미리 보기: 장소마다 지금 메뉴 수와 바꾼 뒤 메뉴 수(NULL이면 메뉴를 비운다)
SELECT r.place_id, LEFT(p.name, 20) AS name, r.batch_record, JSON_LENGTH(p.menus) AS menus_now, JSON_LENGTH(r.menus_fixed) AS menus_after
FROM mf_rows r
JOIN {{TARGET}}.places p ON p.id = r.place_id
ORDER BY r.place_id;
-- 운영 전체에서 이름이 「메뉴판」이나 「메뉴」인 메뉴 항목이 있는 장소 수와 그중 이번에 고치는 장소 수
SELECT COUNT(*) AS places_with_menu_board_items, SUM(p.id IN (SELECT place_id FROM mf_rows)) AS in_this_fix
FROM {{TARGET}}.places p
WHERE JSON_CONTAINS(p.menus, '{"name": "메뉴판"}') OR JSON_CONTAINS(p.menus, '{"name": "메뉴"}');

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
SELECT COUNT(*) INTO @locked_places FROM {{TARGET}}.places WHERE id IN (SELECT place_id FROM mf_rows) FOR UPDATE;

-- ==== apply ====
-- 바꾸기 전 값을 남기고, 값이 넣은 그대로인 행만 바꾼다. 운영 장소를 먼저 바꾸고 batch 기록(있는 장소만)을 뒤에 바꾼다.
-- 장소 백업에는 바로잡은 값도 남겨서, batch 기록이 없는 장소도 되돌리기가 지금 값을 견줄 수 있게 한다.
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'places', p.id, 'update', JSON_OBJECT('id', p.id, 'menus', p.menus, 'menus_fixed', r.menus_fixed)
FROM mf_rows r
JOIN {{TARGET}}.places p ON p.id = r.place_id
WHERE p.menus = r.menus_applied;
UPDATE {{TARGET}}.places p
JOIN mf_rows r ON r.place_id = p.id
SET p.menus = r.menus_fixed
WHERE p.menus = r.menus_applied;
INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)
SELECT @fix, 'mg_conv_place_info', i.place_id, 'update', JSON_OBJECT('batch_id', i.batch_id, 'place_id', i.place_id, 'menus', i.menus)
FROM mf_rows r
JOIN mg_conv_place_info i ON i.batch_id = @batch AND i.place_id = r.place_id
WHERE i.menus = r.menus_applied;
UPDATE mg_conv_place_info i
JOIN mf_rows r ON r.place_id = i.place_id
SET i.menus = r.menus_fixed
WHERE i.batch_id = @batch AND i.menus = r.menus_applied;

-- ==== tail ====
COMMIT;

-- 결과: 남긴 원래 값 수와, 장소마다 지금 메뉴와 batch 기록이 바로잡은 값과 같은지(모두 1이어야 하고, batch 기록이 없는 장소는 NULL)
SELECT table_name, action, COUNT(*) AS rows_changed FROM mg_fix_backup WHERE fix = @fix GROUP BY table_name, action ORDER BY table_name;
SELECT r.place_id, LEFT(p.name, 20) AS name, r.batch_record, JSON_LENGTH(p.menus) AS menus_now, p.menus <=> r.menus_fixed AS fixed,
       IF(r.batch_record, i.menus <=> r.menus_fixed, NULL) AS batch_record_fixed
FROM mf_rows r
JOIN {{TARGET}}.places p ON p.id = r.place_id
LEFT JOIN mg_conv_place_info i ON i.batch_id = @batch AND i.place_id = r.place_id
ORDER BY r.place_id;
SELECT COUNT(*) AS places_with_menu_board_items
FROM {{TARGET}}.places p
WHERE JSON_CONTAINS(p.menus, '{"name": "메뉴판"}') OR JSON_CONTAINS(p.menus, '{"name": "메뉴"}');
DROP TEMPORARY TABLE IF EXISTS mf_rows;
