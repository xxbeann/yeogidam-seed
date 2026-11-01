-- 제보 행
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT r.id AS report_id, r.shared_media_id AS share_id, DATE_FORMAT(r.created_at, '%Y-%m-%d %H:%i:%s') AS created_utc
FROM yeogidam.shared_media_reports r ORDER BY r.id;
COMMIT;
