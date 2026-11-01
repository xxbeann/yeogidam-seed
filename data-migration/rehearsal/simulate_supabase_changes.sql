-- 리허설 전용: 본 실행 뒤 Supabase에서 생길 변화를 원본 표(raw_sb_*)에 흉내 내고, 보충 실행 뒤 확인할 기대값을 sim_expect에 남긴다.
-- simulate_review.sql을 먼저 돌려 2.0.0 사용자가 바꾼 행이 있는 상태에서 쓴다. 운영에서는 돌리지 않는다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};

DROP TABLE IF EXISTS sim_expect;
CREATE TABLE sim_expect
(
    name     VARCHAR(60) NOT NULL PRIMARY KEY,
    ref      VARCHAR(80),
    expected VARCHAR(255)
);

-- a. 새 공유: 공유가 가장 적은 옮긴 회원 A가 시드 게시물을 새로 공유했고, 1.1.0이 장소 하나를 보관함에 넣었다.
SET @a_user = (SELECT mm.src_user_id FROM map_member mm WHERE mm.inserted = 1
               ORDER BY (SELECT COUNT(*) FROM raw_sb_reels r WHERE r.user_id = mm.src_user_id), mm.src_user_id LIMIT 1);
SET @a_code = (SELECT s.shortcode FROM raw_sd_media s WHERE s.source = 'seed'
               AND NOT EXISTS (SELECT 1 FROM raw_sb_reels r WHERE r.shortcode = s.shortcode) ORDER BY s.shortcode LIMIT 1);
SET @a_kakao = (SELECT mp.kakao_place_id FROM raw_sd_media_places mp WHERE mp.shortcode = @a_code ORDER BY mp.position LIMIT 1);
SET @a_place = (SELECT p.id FROM raw_sb_places p WHERE p.kakao_place_id = @a_kakao LIMIT 1);
INSERT INTO raw_sb_places (id, kakao_place_id, name, created_at)
SELECT '00000000-0000-0000-0000-00000000aa01', @a_kakao, 'sim', CURRENT_TIMESTAMP(6) FROM DUAL WHERE @a_place IS NULL;
SET @a_place = COALESCE(@a_place, '00000000-0000-0000-0000-00000000aa01');
INSERT INTO raw_sb_reels (id, user_id, instagram_url, shortcode, processing_status, created_at, updated_at)
VALUES ('00000000-0000-0000-0000-00000000a001', @a_user, CONCAT('https://www.instagram.com/p/', @a_code, '/'), @a_code, 'COMPLETED',
        CURRENT_TIMESTAMP(6), CURRENT_TIMESTAMP(6));
INSERT INTO raw_sb_reel_places (id, reel_id, place_id, position, review_status, created_at)
VALUES ('00000000-0000-0000-0000-00000000a002', '00000000-0000-0000-0000-00000000a001', @a_place, 0, 'PENDING', CURRENT_TIMESTAMP(6));
INSERT INTO raw_sb_saved_places (id, user_id, place_id, created_at, last_saved_at)
SELECT '00000000-0000-0000-0000-00000000a003', @a_user, @a_place, CURRENT_TIMESTAMP(6), CURRENT_TIMESTAMP(6)
FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM raw_sb_saved_places s JOIN raw_sb_places p ON p.id = s.place_id
                            WHERE s.user_id = @a_user AND p.kakao_place_id = @a_kakao);
INSERT INTO sim_expect VALUES ('new_share_inserted', '00000000-0000-0000-0000-00000000a001', '1'),
                              ('new_share_link', CONCAT(@a_user, ':', @a_kakao), '1');

-- b. 보관 취소: 연결이 하나뿐이고 2.0.0에서 손대지 않은 옮긴 보관 하나를 Supabase에서 지웠다.
SET @b_saved = (SELECT s.id FROM raw_sb_saved_places s JOIN raw_sb_places p ON p.id = s.place_id
                JOIN map_saved ms ON ms.src_user_id = s.user_id AND ms.kakao_place_id = p.kakao_place_id AND ms.inserted = 1 AND ms.gone = 0
                JOIN {{TARGET}}.saved_places x ON x.id = ms.saved_place_id
                WHERE SHA2(CAST(x.last_saved_at AS CHAR), 256) = ms.snap AND s.user_id <> @a_user
                  AND NOT EXISTS (SELECT 1 FROM t_saved t WHERE t.src_user_id = s.user_id AND t.kakao_place_id = p.kakao_place_id AND t.origin = 'decision7')
                ORDER BY s.id LIMIT 1);
INSERT INTO sim_expect
SELECT 'unsaved_deleted', CONCAT(ms.saved_place_id), '0'
FROM raw_sb_saved_places s JOIN raw_sb_places p ON p.id = s.place_id
JOIN map_saved ms ON ms.src_user_id = s.user_id AND ms.kakao_place_id = p.kakao_place_id WHERE s.id = @b_saved;
DELETE FROM raw_sb_saved_places WHERE id = @b_saved;

-- c. 닉네임 변경: 운영 값이 그대로인 옮긴 회원의 닉네임을 Supabase에서 바꿨다.
SET @c_user = (SELECT mm.src_user_id FROM map_member mm JOIN {{TARGET}}.members x ON x.id = mm.member_id
               WHERE mm.inserted = 1 AND SHA2(CONCAT_WS('|', x.nickname, x.email, x.image_url), 256) = mm.snap ORDER BY mm.src_user_id LIMIT 1);
INSERT INTO raw_sb_profiles (id, nickname) VALUES (@c_user, '리허설 닉네임') ON DUPLICATE KEY UPDATE nickname = '리허설 닉네임';
INSERT INTO sim_expect SELECT 'nickname_updated', CONCAT(member_id), '리허설 닉네임' FROM map_member WHERE src_user_id = @c_user;

-- d. 실패에서 성공: 2.0.0에서 손대지 않은 옮긴 실패 공유 하나가 Supabase에서 다시 시도해 성공했다.
SET @d_reel = (SELECT ms.src_reel_id FROM map_share ms JOIN {{TARGET}}.shared_media x ON x.id = ms.shared_media_id
               JOIN raw_sb_reels r ON r.id = ms.src_reel_id
               WHERE x.extraction_status = 'FAILED' AND SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) = ms.snap
               ORDER BY ms.src_reel_id DESC LIMIT 1);
UPDATE raw_sb_reels SET processing_status = 'COMPLETED', failure_reason = NULL WHERE id = @d_reel;
INSERT INTO sim_expect SELECT 'retry_status_updated', CONCAT(shared_media_id), 'SUCCEEDED' FROM map_share WHERE src_reel_id = @d_reel;

-- e~g. 2.0.0 사용자가 바꾼 행(simulate_review.sql)은 Supabase 값이 그대로여도 되살리거나 덮어쓰지 않아야 한다.
INSERT INTO sim_expect
SELECT 'user_retry_kept', CONCAT(x.id), 'SUCCEEDED' FROM {{TARGET}}.shared_media x JOIN map_share ms ON ms.shared_media_id = x.id
WHERE SHA2(CONCAT_WS('|', x.extraction_status, x.failure_reason, x.extraction_version), 256) <> ms.snap LIMIT 1;
INSERT INTO sim_expect
SELECT 'user_resave_kept', CONCAT(x.id), CAST(x.last_saved_at AS CHAR) FROM {{TARGET}}.saved_places x JOIN map_saved ms ON ms.saved_place_id = x.id
WHERE SHA2(CAST(x.last_saved_at AS CHAR), 256) <> ms.snap LIMIT 1;
INSERT INTO sim_expect
SELECT 'user_delete_not_restored', CONCAT(ms.src_user_id, ':', ms.kakao_place_id), '0' FROM map_saved ms
LEFT JOIN {{TARGET}}.saved_places x ON x.id = ms.saved_place_id WHERE x.id IS NULL LIMIT 1;

-- h. 분석 중이던 공유가 끝났다.
SET @h_reel = (SELECT r.id FROM raw_sb_reels r WHERE r.processing_status = 'PROCESSING'
               AND NOT EXISTS (SELECT 1 FROM map_share ms WHERE ms.src_reel_id = r.id) ORDER BY r.id LIMIT 1);
UPDATE raw_sb_reels SET processing_status = 'FAILED', failure_reason = 'KAKAO_PLACE_NOT_FOUND' WHERE id = @h_reel;
INSERT INTO sim_expect SELECT 'processing_now_inserted', @h_reel, '1' FROM DUAL WHERE @h_reel IS NOT NULL;

SELECT name, expected FROM sim_expect ORDER BY name;
