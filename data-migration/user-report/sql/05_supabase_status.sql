-- Supabase 시절 공유의 Supabase 최종 상태. data migration이 실패 공유를 성공으로 바꾼 행을 가려 옛 리포트와 다른 이유를 설명할 때 쓴다.
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT ms.shared_media_id AS share_id, r.processing_status AS sb_status,
       DATE_FORMAT(r.created_at, '%Y-%m-%d %H:%i:%s') AS sb_created_utc
FROM yeogidam_migration.map_share ms
JOIN yeogidam_migration.raw_sb_reels r ON r.id = ms.src_reel_id
WHERE ms.gone = 0
ORDER BY ms.shared_media_id;
COMMIT;
