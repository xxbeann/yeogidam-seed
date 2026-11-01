-- 조회 시각과 표 크기. 읽기만 한다.
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-%d %H:%i:%s') AS read_at_utc,
       (SELECT COUNT(*) FROM yeogidam.members) AS members,
       (SELECT COUNT(*) FROM yeogidam.shared_media) AS shared_media,
       (SELECT COUNT(*) FROM yeogidam.shared_media_reports) AS reports;
COMMIT;
