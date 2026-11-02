-- 날짜별 공유 수(한국 시간). run.sh shares가 앞에 SET @team(accounts.tsv의 internal 회원), SET @days(볼 날 수)를 붙인다.
-- 온보딩 예시 게시물(Db4gRWqkuUg) 행은 빼고, 팀과 내부 계정은 「팀 포함」 칸에만 센다. 성공과 실패는 지금 상태라 batch로 채운 공유는 성공으로 센다.
SET time_zone = '+09:00';
START TRANSACTION READ ONLY;
SELECT DATE(s.created_at) AS `날짜`,
       SUM(FIND_IN_SET(s.member_id, @team) = 0) AS `공유(팀 제외)`,
       SUM(FIND_IN_SET(s.member_id, @team) = 0 AND s.extraction_status = 'SUCCEEDED') AS `성공`,
       SUM(FIND_IN_SET(s.member_id, @team) = 0 AND s.extraction_status = 'FAILED') AS `실패`,
       COUNT(DISTINCT CASE WHEN FIND_IN_SET(s.member_id, @team) = 0 THEN s.member_id END) AS `공유한 회원`,
       COUNT(*) AS `공유(팀 포함)`
FROM yeogidam.shared_media s
JOIN yeogidam.media m ON m.id = s.media_id
WHERE m.media_shortcode <> 'Db4gRWqkuUg'
  AND s.created_at >= CURDATE() - INTERVAL (@days - 1) DAY
GROUP BY DATE(s.created_at)
ORDER BY `날짜`;

-- 최근 7일(오늘 포함)과 그 앞 7일, 누적(팀 제외)
SELECT SUM(s.created_at >= CURDATE() - INTERVAL 6 DAY) AS `최근 7일`,
       SUM(s.created_at >= CURDATE() - INTERVAL 13 DAY AND s.created_at < CURDATE() - INTERVAL 6 DAY) AS `그 앞 7일`,
       COUNT(*) AS `누적`
FROM yeogidam.shared_media s
JOIN yeogidam.media m ON m.id = s.media_id
WHERE m.media_shortcode <> 'Db4gRWqkuUg'
  AND FIND_IN_SET(s.member_id, @team) = 0;
COMMIT;
