-- 리허설 전용: simulate_supabase_changes.sql이 남긴 기대값과 보충 실행 뒤 운영 값을 맞춰 본다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};
SELECT e.name, e.expected,
       CASE e.name
           WHEN 'new_share_inserted' THEN (SELECT CONCAT(COUNT(*)) FROM map_share ms JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id WHERE ms.src_reel_id = e.ref)
           WHEN 'new_share_link' THEN (SELECT CONCAT(COUNT(*)) FROM map_link ml JOIN map_saved msv ON msv.saved_place_id = ml.saved_place_id
                                       JOIN map_share msh ON msh.shared_media_id = ml.shared_media_id
                                       WHERE CONCAT(msv.src_user_id, ':', msv.kakao_place_id) = e.ref AND msh.src_reel_id = '00000000-0000-0000-0000-00000000a001')
           WHEN 'unsaved_deleted' THEN (SELECT CONCAT(COUNT(*)) FROM {{TARGET}}.saved_places x WHERE x.id = e.ref)
           WHEN 'nickname_updated' THEN (SELECT x.nickname FROM {{TARGET}}.members x WHERE x.id = e.ref)
           WHEN 'retry_status_updated' THEN (SELECT x.extraction_status FROM {{TARGET}}.shared_media x WHERE x.id = e.ref)
           WHEN 'user_retry_kept' THEN (SELECT x.extraction_status FROM {{TARGET}}.shared_media x WHERE x.id = e.ref)
           WHEN 'user_resave_kept' THEN (SELECT CAST(x.last_saved_at AS CHAR) FROM {{TARGET}}.saved_places x WHERE x.id = e.ref)
           WHEN 'user_delete_not_restored' THEN (SELECT CONCAT(COUNT(*)) FROM map_saved ms JOIN map_member mm ON mm.src_user_id = ms.src_user_id
                                                 JOIN map_place mp ON mp.kakao_place_id = ms.kakao_place_id
                                                 JOIN {{TARGET}}.saved_places x ON x.member_id = mm.member_id AND x.place_id = mp.place_id
                                                 WHERE CONCAT(ms.src_user_id, ':', ms.kakao_place_id) = e.ref)
           WHEN 'processing_now_inserted' THEN (SELECT CONCAT(COUNT(*)) FROM map_share ms WHERE ms.src_reel_id = e.ref)
           END AS actual
FROM sim_expect e ORDER BY e.name;
