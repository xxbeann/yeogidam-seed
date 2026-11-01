-- 로컬 리허설 DB(앱 DB)에 출시 뒤 운영에만 생긴 Spring 행을 흉내 낸다(2026-10-26 실패 게시물 바꾸기와 잘못 붙은 장소 빼기 리허설).
-- 운영에는 돌리지 않는다. 운영 번호를 그대로 쓰는 게시물 3개(16475, 16509, 16519)는 출시 뒤 Spring이 만든 실패 게시물이고,
-- 나머지 19개는 리허설 DB에도 운영과 같은 번호로 있다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{TARGET}};

SELECT IF(NOT EXISTS (SELECT 1 FROM members WHERE provider_user_id = 'rh-1026-new'), 'ok',
          (SELECT 'stop' UNION SELECT 'already simulated')) AS assert_once;

-- 2.0.0에서 가입한 회원(대응 표에 없음)
INSERT INTO members (oauth_provider, provider_user_id, nickname, email, image_url, created_at)
VALUES ('KAKAO', 'rh-1026-new', '담이 1026', NULL, NULL, '2026-10-20 10:00:00.000000');
SET @m_new = LAST_INSERT_ID();
-- data migration이 옮긴 회원 둘
SET @m_a = (SELECT MIN(member_id) FROM {{STAGE}}.map_member WHERE inserted = 1 AND gone = 0 AND member_id > 10);
SET @m_b = (SELECT MIN(member_id) FROM {{STAGE}}.map_member WHERE inserted = 1 AND gone = 0 AND member_id > @m_a);

-- Spring이 출시 뒤 만든 실패 게시물(운영 번호 그대로)
INSERT INTO media (id, media_shortcode, caption, thumbnail_key, author, extraction_status, failure_reason, extraction_version,
                   created_at, source_type)
VALUES (16475, 'DetVEHpSRqK', NULL, NULL, NULL, 'FAILED', 'CONTENT_UNAVAILABLE', 1, '2026-10-20 15:47:01.806654', 'EXTRACTED'),
       (16509, 'De0xN6Fkz7Z', '리허설 캡션', 'yeogidam/prod/instagram-thumbnails/De0xN6Fkz7Z.jpg', 'rh_author', 'FAILED',
        'PLACE_NOT_MATCHED', 1, '2026-10-23 13:21:57.553266', 'EXTRACTED'),
       (16519, 'Db4zSnkB0qJ', NULL, 'yeogidam/prod/instagram-thumbnails/Db4zSnkB0qJ.jpg', NULL, 'FAILED', 'PLACE_NOT_MATCHED', 1,
        '2026-10-25 06:50:44.568932', 'EXTRACTED');
INSERT INTO shared_media (member_id, media_id, shared_url, created_at, extraction_status, failure_reason, extraction_version)
VALUES (@m_new, 16475, 'https://www.instagram.com/reel/DetVEHpSRqK/', '2026-10-20 15:47:01.806654', 'FAILED', 'CONTENT_UNAVAILABLE', 1),
       (@m_a, 16509, 'https://www.instagram.com/reel/De0xN6Fkz7Z/', '2026-10-23 13:21:57.553266', 'FAILED', 'PLACE_NOT_MATCHED', 1),
       (@m_b, 16519, 'https://www.instagram.com/reel/Db4zSnkB0qJ/', '2026-10-25 06:50:44.568932', 'FAILED', 'PLACE_NOT_MATCHED', 1);
INSERT INTO shared_media_reports (shared_media_id, created_at)
SELECT id, '2026-10-25 07:00:00.000000' FROM shared_media WHERE media_id = 16519;
-- Db4zSnkB0qJ를 공유한 회원은 그 장소(노아이디어피자)를 이미 보관했다(연결만 더해져야 한다).
INSERT INTO saved_places (member_id, place_id, last_saved_at)
SELECT @m_b, p.id, '2026-10-01 00:00:00.000000' FROM places p WHERE p.kakao_place_id = '781307229';

-- data migration이 넣은 실패 게시물(C 묶음)을 2.0.0에서 다시 공유했다.
INSERT INTO shared_media (member_id, media_id, shared_url, created_at, extraction_status, failure_reason, extraction_version)
SELECT @m_new, m.id, 'https://www.instagram.com/reel/DcslCNOhlct/', '2026-10-21 09:00:00.000000', 'FAILED', 'CONTENT_UNAVAILABLE', 1
FROM media m WHERE m.media_shortcode = 'DcslCNOhlct';

-- 잘못 붙은 장소가 있는 게시물(DRjkcdJkg4C)을 2.0.0에서 공유해 Spring이 장소 40곳을 보관하고 이었다.
INSERT INTO shared_media (member_id, media_id, shared_url, created_at, extraction_status, failure_reason, extraction_version)
SELECT @m_a, m.id, 'https://www.instagram.com/reel/DRjkcdJkg4C/', '2026-10-22 12:00:00.000000', 'SUCCEEDED', NULL, 1
FROM media m WHERE m.media_shortcode = 'DRjkcdJkg4C';
SET @share_wp = LAST_INSERT_ID();
INSERT INTO saved_places (member_id, place_id, last_saved_at)
SELECT @m_a, mp.place_id, '2026-10-22 12:00:00.000000'
FROM media m JOIN media_places mp ON mp.media_id = m.id
WHERE m.media_shortcode = 'DRjkcdJkg4C'
  AND NOT EXISTS (SELECT 1 FROM saved_places sp WHERE sp.member_id = @m_a AND sp.place_id = mp.place_id);
INSERT INTO shared_media_saved_places (saved_place_id, shared_media_id, created_at)
SELECT sp.id, @share_wp, '2026-10-22 12:00:00.000000'
FROM media m JOIN media_places mp ON mp.media_id = m.id
JOIN saved_places sp ON sp.member_id = @m_a AND sp.place_id = mp.place_id
WHERE m.media_shortcode = 'DRjkcdJkg4C';

SELECT @m_new AS new_member, @m_a AS member_a, @m_b AS member_b,
       (SELECT COUNT(*) FROM shared_media_saved_places WHERE shared_media_id = @share_wp) AS spring_links_on_wrong_post;
