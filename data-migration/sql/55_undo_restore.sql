-- 50_restore_prewipe.sql로 다시 넣은 팀원 기록만 지운다. 옮기기로 넣은 행과 그 밖의 운영 행은 건드리지 않는다.
-- 보관 시각을 올린 행은 우리가 올린 값 그대로일 때만 옛 값으로 돌린다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
USE {{STAGE}};
SET @r = (SELECT MAX(id) FROM mg_restored_run WHERE undone_at IS NULL);
SELECT IF(@r IS NOT NULL, 'ok', (SELECT 'stop' UNION SELECT 'nothing to undo')) AS assert_restored;

START TRANSACTION;
DELETE x FROM {{TARGET}}.shared_media_reports x JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'shared_media_reports' AND rr.row_id = x.id;
DELETE x FROM {{TARGET}}.shared_media_saved_places x JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'shared_media_saved_places' AND rr.row_id = x.id;
DELETE x FROM {{TARGET}}.saved_places x JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'saved_places' AND rr.row_id = x.id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.saved_place_id = x.id);
UPDATE {{TARGET}}.saved_places x
JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'saved_places_touched' AND rr.row_id = x.id
JOIN pw_saved ps ON ps.new_id = x.id
SET x.last_saved_at = CAST(rr.old_value AS DATETIME(6))
WHERE x.last_saved_at = ps.last_saved_at;
DELETE x FROM {{TARGET}}.shared_media x JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'shared_media' AND rr.row_id = x.id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l WHERE l.shared_media_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_reports r WHERE r.shared_media_id = x.id);
DELETE x FROM {{TARGET}}.media_places x JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'media_places' AND rr.row_id = x.id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s WHERE s.media_id = x.media_id);
DELETE x FROM {{TARGET}}.media x JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'media' AND rr.row_id = x.id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media s WHERE s.media_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id);
DELETE x FROM {{TARGET}}.places x JOIN mg_restored rr ON rr.run_id = @r AND rr.table_name = 'places' AND rr.row_id = x.id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.place_id = x.id)
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.saved_places sp WHERE sp.place_id = x.id);
UPDATE mg_restored_run SET undone_at = CURRENT_TIMESTAMP(6) WHERE id = @r;
COMMIT;

SELECT rr.table_name, COUNT(*) AS recorded,
       SUM(CASE rr.table_name
               WHEN 'shared_media' THEN EXISTS (SELECT 1 FROM {{TARGET}}.shared_media x WHERE x.id = rr.row_id)
               WHEN 'saved_places' THEN EXISTS (SELECT 1 FROM {{TARGET}}.saved_places x WHERE x.id = rr.row_id)
               WHEN 'shared_media_saved_places' THEN EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places x WHERE x.id = rr.row_id)
               WHEN 'media' THEN EXISTS (SELECT 1 FROM {{TARGET}}.media x WHERE x.id = rr.row_id)
               WHEN 'media_places' THEN EXISTS (SELECT 1 FROM {{TARGET}}.media_places x WHERE x.id = rr.row_id)
               WHEN 'places' THEN EXISTS (SELECT 1 FROM {{TARGET}}.places x WHERE x.id = rr.row_id)
               WHEN 'shared_media_reports' THEN EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_reports x WHERE x.id = rr.row_id)
               ELSE 0 END) AS still_there
FROM mg_restored rr WHERE rr.run_id = @r GROUP BY rr.table_name;
