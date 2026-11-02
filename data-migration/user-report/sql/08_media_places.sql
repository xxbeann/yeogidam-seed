-- 공유된 게시물의 장소 목록(2026-11-02). batch가 넣은 행인지 표시해, 공유 당시 보관함에 들어간 장소를 셀 때 뺄 수 있게 한다.
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT mp.media_id, mp.place_id, mp.id AS mp_id,
       EXISTS (SELECT 1 FROM yeogidam_migration.mg_conv_row r
               WHERE r.table_name = 'media_places' AND r.row_id = mp.id AND r.batch_id >= 9) AS by_batch
FROM yeogidam.media_places mp
WHERE mp.media_id IN (SELECT DISTINCT media_id FROM yeogidam.shared_media)
ORDER BY mp.media_id, mp.id;
COMMIT;
