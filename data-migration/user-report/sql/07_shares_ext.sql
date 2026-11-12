-- 공유마다 게시물 id와 공유 당시 상태를 읽는다(2026-11-02 마케팅 실험 점검). batch 9 뒤 batch가 실패를 성공으로 바꾼 공유는 mg_conv_share의
-- 바꾸기 전 값(old_status, old_reason)을, 연결 고치기가 성공을 실패로 바꾼 공유(2026-11-09~)는 mg_fix_backup에 남은 옛 값(fix_old_status,
-- fix_old_reason, fix)을 같이 준다(2026-11-12 hypothesis-udr 부탁으로 사유와 연결 고치기 칸을 더함).
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT s.id AS share_id, s.member_id, DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s') AS created_utc,
       s.extraction_status AS status_now, s.media_id, (m.media_shortcode = 'Db4gRWqkuUg') AS onboarding,
       COALESCE((SELECT v.old_status FROM yeogidam_migration.mg_conv_share v
                 WHERE v.shared_media_id = s.id AND v.batch_id >= 9 ORDER BY v.batch_id LIMIT 1), '') AS old_status,
       COALESCE((SELECT MIN(v.batch_id) FROM yeogidam_migration.mg_conv_share v
                 WHERE v.shared_media_id = s.id AND v.batch_id >= 9), '') AS conv_batch,
       COALESCE((SELECT v.old_reason FROM yeogidam_migration.mg_conv_share v
                 WHERE v.shared_media_id = s.id AND v.batch_id >= 9 ORDER BY v.batch_id LIMIT 1), '') AS old_reason,
       COALESCE((SELECT JSON_UNQUOTE(JSON_EXTRACT(b.payload, '$.extraction_status')) FROM yeogidam_migration.mg_fix_backup b
                 WHERE b.table_name = 'shared_media' AND b.action = 'update' AND b.row_id = s.id ORDER BY b.id LIMIT 1), '') AS fix_old_status,
       COALESCE((SELECT NULLIF(JSON_UNQUOTE(JSON_EXTRACT(b.payload, '$.failure_reason')), 'null') FROM yeogidam_migration.mg_fix_backup b
                 WHERE b.table_name = 'shared_media' AND b.action = 'update' AND b.row_id = s.id ORDER BY b.id LIMIT 1), '') AS fix_old_reason,
       COALESCE((SELECT b.fix FROM yeogidam_migration.mg_fix_backup b
                 WHERE b.table_name = 'shared_media' AND b.action = 'update' AND b.row_id = s.id ORDER BY b.id LIMIT 1), '') AS fix
FROM yeogidam.shared_media s
JOIN yeogidam.media m ON m.id = s.media_id
ORDER BY s.id;
COMMIT;
