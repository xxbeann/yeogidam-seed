-- 공유 행(shared_media 1행이 공유 1회). 최종 상태, 실패 사유, 게시물 해시, 온보딩 게시물 여부, 출처만 꺼낸다. shared_url은 꺼내지 않는다.
-- origin: migration(Supabase 시절 공유를 data migration이 넣음), restored(비우기 전 팀원 2.0.0 기록을 되살림), spring(출시 뒤 Spring이 만듦)
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
SELECT s.id AS share_id, s.member_id,
       DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s') AS created_utc,
       s.extraction_status AS status, COALESCE(s.failure_reason, '') AS reason,
       LEFT(MD5(m.media_shortcode), 8) AS media_h,
       (m.media_shortcode = 'Db4gRWqkuUg') AS onboarding,
       CASE WHEN EXISTS (SELECT 1 FROM yeogidam_migration.map_share ms WHERE ms.shared_media_id = s.id AND ms.gone = 0) THEN 'migration'
            WHEN EXISTS (SELECT 1 FROM yeogidam_migration.mg_restored r WHERE r.table_name = 'shared_media' AND r.row_id = s.id) THEN 'restored'
            ELSE 'spring' END AS origin
FROM yeogidam.shared_media s
JOIN yeogidam.media m ON m.id = s.media_id
ORDER BY s.id;
COMMIT;
