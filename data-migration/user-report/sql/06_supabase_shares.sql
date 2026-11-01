-- Supabase 시절 공유(작업용 DB의 마지막 Supabase 내보내기, 2026-10-19)의 Supabase 최종 상태. 읽기만 한다.
-- 스프린트 1, 2처럼 Supabase를 쓰던 때의 실패율과 실패 사유를 당시 사용자가 겪은 상태로 셀 때 쓴다.
-- 회원과 공유 번호는 data migration 대응 표(map_share)로 Spring 번호에 맞춘다. sb_updated_utc가 리포트 시각보다 늦으면 그 뒤 상태가 바뀌었을 수 있다.
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT ms.shared_media_id AS share_id, s.member_id,
       DATE_FORMAT(r.created_at, '%Y-%m-%d %H:%i:%s') AS created_utc,
       DATE_FORMAT(r.updated_at, '%Y-%m-%d %H:%i:%s') AS sb_updated_utc,
       r.processing_status AS sb_status, COALESCE(r.failure_reason, '') AS sb_reason,
       s.extraction_status AS now_status,
       (r.shortcode = 'Db4gRWqkuUg') AS onboarding
FROM yeogidam_migration.map_share ms
JOIN yeogidam_migration.raw_sb_reels r ON r.id = ms.src_reel_id
JOIN yeogidam.shared_media s ON s.id = ms.shared_media_id
WHERE ms.gone = 0
ORDER BY r.created_at;
COMMIT;
