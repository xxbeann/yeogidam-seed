-- 공유마다 게시물 id와 공유 당시 상태를 읽는다(2026-11-02 마케팅 실험 점검). batch 9~13이 바꾼 공유는 mg_conv_share의 바꾸기 전 값을 같이 준다.
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT s.id AS share_id, s.member_id, DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s') AS created_utc,
       s.extraction_status AS status_now, s.media_id, (m.media_shortcode = 'Db4gRWqkuUg') AS onboarding,
       COALESCE((SELECT v.old_status FROM yeogidam_migration.mg_conv_share v
                 WHERE v.shared_media_id = s.id AND v.batch_id >= 9 ORDER BY v.batch_id LIMIT 1), '') AS old_status,
       COALESCE((SELECT MIN(v.batch_id) FROM yeogidam_migration.mg_conv_share v
                 WHERE v.shared_media_id = s.id AND v.batch_id >= 9), '') AS conv_batch
FROM yeogidam.shared_media s
JOIN yeogidam.media m ON m.id = s.media_id
ORDER BY s.id;
COMMIT;
