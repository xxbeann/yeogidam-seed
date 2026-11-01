-- 리허설 전용: 본 실행 뒤 심사 기간에 생길 법한 행을 흉내 낸다. 운영에서는 돌리지 않는다.
-- 1) 새 심사자 회원이 시드 게시물을 공유하고 장소를 보관한다.
-- 2) 옮긴 회원 M이 2.0.0에서 새 게시물을 공유하고 새 장소를 보관하며, 로그인 세션도 생긴다.
-- 3) 옮긴 실패 공유 하나를 다시 시도해 성공하고 장소를 보관한다(재시도는 같은 공유 행을 고친다).
-- 4) 옮긴 보관 하나를 2.0.0에서 다시 보관해 last_saved_at이 바뀐다.
-- 5) 옮긴 보관 하나를 2.0.0에서 지운다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{TARGET}};

INSERT INTO members (oauth_provider, provider_user_id, nickname) VALUES ('APPLE', CAST('rehearsal-reviewer-1' AS BINARY), '심사자');
SET @reviewer = LAST_INSERT_ID();
SET @seed_media = (SELECT m.id FROM media m WHERE m.source_type = 'SEEDED' AND m.media_shortcode <> 'Db4gRWqkuUg' ORDER BY m.id LIMIT 1);
SET @seed_place = (SELECT mp.place_id FROM media_places mp WHERE mp.media_id = @seed_media ORDER BY mp.id LIMIT 1);
INSERT INTO shared_media (member_id, media_id, shared_url, extraction_status, extraction_version)
VALUES (@reviewer, @seed_media, 'https://www.instagram.com/p/rehearsal1/', 'SUCCEEDED', 0);
SET @reviewer_share = LAST_INSERT_ID();
INSERT INTO saved_places (member_id, place_id) VALUES (@reviewer, @seed_place);
INSERT INTO shared_media_saved_places (saved_place_id, shared_media_id) VALUES (LAST_INSERT_ID(), @reviewer_share);

SET @m = (SELECT s.member_id FROM shared_media s WHERE s.member_id <> @reviewer GROUP BY s.member_id ORDER BY COUNT(*) DESC, s.member_id LIMIT 1);
SET @other_media = (SELECT m.id FROM media m WHERE m.source_type = 'SEEDED'
                    AND NOT EXISTS (SELECT 1 FROM shared_media s WHERE s.media_id = m.id) ORDER BY m.id DESC LIMIT 1);
SET @other_place = (SELECT mp.place_id FROM media_places mp WHERE mp.media_id = @other_media
                    AND NOT EXISTS (SELECT 1 FROM saved_places sp WHERE sp.member_id = @m AND sp.place_id = mp.place_id)
                    ORDER BY mp.id LIMIT 1);
INSERT INTO shared_media (member_id, media_id, shared_url, extraction_status, extraction_version)
VALUES (@m, @other_media, 'https://www.instagram.com/p/rehearsal2/', 'SUCCEEDED', 0);
SET @m_share = LAST_INSERT_ID();
INSERT INTO saved_places (member_id, place_id) VALUES (@m, @other_place);
INSERT INTO shared_media_saved_places (saved_place_id, shared_media_id) VALUES (LAST_INSERT_ID(), @m_share);
INSERT INTO refresh_sessions (session_id, member_id, token_hash, expires_at)
VALUES (UUID(), @m, REPEAT('a', 64), TIMESTAMPADD(DAY, 14, CURRENT_TIMESTAMP(6)));

SET @failed_share = (SELECT s.id FROM shared_media s JOIN media m ON m.id = s.media_id
                     WHERE s.extraction_status = 'FAILED' AND m.source_type = 'EXTRACTED' AND s.member_id <> @m
                     ORDER BY s.id LIMIT 1);
SET @failed_member = (SELECT member_id FROM shared_media WHERE id = @failed_share);
UPDATE shared_media SET extraction_status = 'SUCCEEDED', failure_reason = NULL WHERE id = @failed_share;
SET @retry_place = (SELECT p.id FROM places p WHERE NOT EXISTS (SELECT 1 FROM saved_places sp WHERE sp.member_id = @failed_member AND sp.place_id = p.id)
                    ORDER BY p.id LIMIT 1);
INSERT INTO saved_places (member_id, place_id) VALUES (@failed_member, @retry_place);
INSERT INTO shared_media_saved_places (saved_place_id, shared_media_id) VALUES (LAST_INSERT_ID(), @failed_share);

SET @resaved = (SELECT sp.id FROM saved_places sp WHERE sp.member_id NOT IN (@m, @failed_member, @reviewer) ORDER BY sp.id LIMIT 1);
UPDATE saved_places SET last_saved_at = CURRENT_TIMESTAMP(6) WHERE id = @resaved;
SET @removed = (SELECT sp.id FROM saved_places sp WHERE sp.member_id NOT IN (@m, @failed_member, @reviewer) AND sp.id <> @resaved ORDER BY sp.id DESC LIMIT 1);
DELETE FROM saved_places WHERE id = @removed;

SELECT @reviewer AS reviewer, @m AS member_m, @failed_share AS retried_share, @resaved AS resaved, @removed AS removed;
