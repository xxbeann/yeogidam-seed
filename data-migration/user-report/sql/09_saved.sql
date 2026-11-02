-- 지금 보관함(2026-11-02). saved_places에는 처음 저장한 시각이 없고 지우면 행이 사라지므로, 「지금 남은 장소」를 셀 때만 쓴다.
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT sp.id AS saved_id, sp.member_id, sp.place_id, DATE_FORMAT(sp.last_saved_at, '%Y-%m-%d %H:%i:%s') AS last_saved_utc,
       EXISTS (SELECT 1 FROM yeogidam_migration.mg_conv_row r
               WHERE r.table_name = 'saved_places' AND r.row_id = sp.id AND r.batch_id >= 9) AS by_batch,
       (SELECT DATE_FORMAT(MIN(l.created_at), '%Y-%m-%d %H:%i:%s') FROM yeogidam.shared_media_saved_places l WHERE l.saved_place_id = sp.id) AS first_link_utc
FROM yeogidam.saved_places sp
ORDER BY sp.id;
COMMIT;
