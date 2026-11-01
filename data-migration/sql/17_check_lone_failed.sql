-- 10_build.sql 뒤, 20_apply.sql 앞에 성공한 실사용자 게시물의 실패 공유(t_lone_failed, 2026-10-26 정콩 결정)를 성공으로 바꾸면
-- 무엇이 바뀌는지 센다. 운영 DB는 읽기만 한다. 정콩님께 이 숫자를 보이고 확인을 받은 뒤 넣는다.
-- member_ok_in_app은 같은 회원이 같은 게시물을 운영에서 성공으로 공유한 수다(Spring 공유 포함). 0이 아닌 공유가 있으면 넣기 전에 정한다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};

SELECT x.id AS shared_media_id, x.member_id, x.media_id, sh.shortcode, x.extraction_status AS status, x.failure_reason,
       x.extraction_version AS v, x.created_at,
       ms.snap = SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) AS dm_unchanged,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media o
        WHERE o.member_id = x.member_id AND o.media_id = x.media_id AND o.extraction_status = 'SUCCEEDED') AS member_ok_in_app,
       (SELECT COUNT(*) FROM t_media_places mp WHERE mp.shortcode = sh.shortcode) AS places,
       (SELECT COUNT(*) FROM t_media_places mp
        JOIN {{TARGET}}.places p ON p.kakao_place_id = mp.kakao_place_id
        JOIN {{TARGET}}.saved_places sp ON sp.member_id = x.member_id AND sp.place_id = p.id
        WHERE mp.shortcode = sh.shortcode) AS already_saved,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media_saved_places l WHERE l.shared_media_id = x.id) AS links_now
FROM t_lone_failed lf
JOIN t_shares sh ON sh.src_reel_id = lf.src_reel_id
JOIN map_share ms ON ms.src_reel_id = lf.src_reel_id AND ms.gone = 0
JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
ORDER BY x.id;

-- 넣을 보관과 연결: 20_apply.sql이 t_saved와 t_links의 lonefail 행 가운데 운영에 없는 것만 넣는다.
SELECT (SELECT COUNT(*) FROM t_lone_failed) AS shares_to_succeed,
       (SELECT COUNT(*) FROM t_saved s WHERE s.origin = 'lonefail'
          AND NOT EXISTS (SELECT 1 FROM map_saved m WHERE m.src_user_id = s.src_user_id AND m.kakao_place_id = s.kakao_place_id)) AS saved_new,
       (SELECT COUNT(*) FROM t_links l WHERE l.origin = 'lonefail') AS links_rule,
       (SELECT COUNT(*) FROM t_links l
        JOIN map_share msh ON msh.src_reel_id = l.src_reel_id
        JOIN map_saved msv ON msv.src_user_id = l.src_user_id AND msv.kakao_place_id = l.kakao_place_id
        WHERE l.origin = 'lonefail'
          AND EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places x
                      WHERE x.saved_place_id = msv.saved_place_id AND x.shared_media_id = msh.shared_media_id)) AS links_already;
