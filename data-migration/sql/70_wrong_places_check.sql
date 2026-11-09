-- 1.1.x 앱이 잘못 붙인 장소 5곳(seed fad9374, ../seed/zones/_userpartial/data/remove_decisions.json, 2026-10-26 정콩 결정)을
-- 운영에서 뺄 때 지우고 바꿀 행을 보여 준다. 운영 DB는 읽기만 한다. 71_wrong_places_fix.sql이 같은 규칙으로 고친다.
--
-- 규칙(seed-data 전달)
-- - 그 게시물의 장소 행(media_places)을 지운다.
-- - 그 게시물의 공유와 잘못 붙은 장소의 보관을 잇는 연결(shared_media_saved_places)을 지운다. 2.0.0 공유도 같다.
-- - 그 게시물을 공유한 회원의 잘못 붙은 장소 보관(saved_places)은 지우지 않은 다른 공유와 이어져 있지 않을 때만 지운다.
--   회원이 보관함에서 지운 게시글의 공유(Flyway V5의 deleted_at이 있는 공유)와 이은 연결은 세지 않고, 보관을 지우면 함께 지워진다.
-- - 장소가 하나도 남지 않는 성공 게시물(DedubjHk7Le)은 실패(PLACE_NOT_EXTRACTED)로 바꾸고, 그 게시물의 성공 공유도 같다.
-- - 장소 행(places)은 지우지 않는다. 가리키는 행이 없어지면 다음 보충 실행이 data migration이 넣은 장소만 지운다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};

DROP TEMPORARY TABLE IF EXISTS wp_pair;
CREATE TEMPORARY TABLE wp_pair
(
    shortcode      VARCHAR(64) NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    PRIMARY KEY (shortcode, kakao_place_id)
);
INSERT INTO wp_pair (shortcode, kakao_place_id)
VALUES ('DedubjHk7Le', '1642739129'), ('DedubjHk7Le', '15850195'), ('DRjkcdJkg4C', '21344837'), ('Ddin_vqE5VE', '459267599'),
       ('Degg1dYsQ0g', '1717847014');

DROP TEMPORARY TABLE IF EXISTS wp_target;
CREATE TEMPORARY TABLE wp_target
(
    shortcode      VARCHAR(64) NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    media_id       BIGINT      NOT NULL,
    place_id       BIGINT      NOT NULL,
    PRIMARY KEY (media_id, place_id)
);
INSERT INTO wp_target (shortcode, kakao_place_id, media_id, place_id)
SELECT w.shortcode, w.kakao_place_id, m.id, p.id
FROM wp_pair w
JOIN {{TARGET}}.media m ON m.media_shortcode = w.shortcode
JOIN {{TARGET}}.places p ON p.kakao_place_id = w.kakao_place_id;
DROP TEMPORARY TABLE IF EXISTS wp_mp;
CREATE TEMPORARY TABLE wp_mp (id BIGINT NOT NULL PRIMARY KEY, media_id BIGINT NOT NULL);
INSERT INTO wp_mp (id, media_id)
SELECT mp.id, mp.media_id FROM wp_target t JOIN {{TARGET}}.media_places mp ON mp.media_id = t.media_id AND mp.place_id = t.place_id;
DROP TEMPORARY TABLE IF EXISTS wp_links;
CREATE TEMPORARY TABLE wp_links (id BIGINT NOT NULL PRIMARY KEY, saved_place_id BIGINT NOT NULL);
INSERT INTO wp_links (id, saved_place_id)
SELECT DISTINCT l.id, l.saved_place_id
FROM wp_target t
JOIN {{TARGET}}.shared_media s ON s.media_id = t.media_id
JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = t.place_id
JOIN {{TARGET}}.shared_media_saved_places l ON l.saved_place_id = sp.id AND l.shared_media_id = s.id;
DROP TEMPORARY TABLE IF EXISTS wp_saved;
CREATE TEMPORARY TABLE wp_saved (id BIGINT NOT NULL PRIMARY KEY, member_id BIGINT NOT NULL, place_id BIGINT NOT NULL);
INSERT INTO wp_saved (id, member_id, place_id)
SELECT DISTINCT sp.id, sp.member_id, sp.place_id
FROM wp_target t
JOIN {{TARGET}}.shared_media s ON s.media_id = t.media_id
JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = t.place_id
WHERE NOT EXISTS (SELECT 1 FROM {{TARGET}}.shared_media_saved_places l
                  JOIN {{TARGET}}.shared_media os ON os.id = l.shared_media_id AND os.deleted_at IS NULL
                  WHERE l.saved_place_id = sp.id AND l.id NOT IN (SELECT id FROM wp_links));
DROP TEMPORARY TABLE IF EXISTS wp_empty;
CREATE TEMPORARY TABLE wp_empty (media_id BIGINT NOT NULL PRIMARY KEY);
INSERT INTO wp_empty (media_id)
SELECT x.id
FROM {{TARGET}}.media x
WHERE x.id IN (SELECT media_id FROM wp_target) AND x.extraction_status = 'SUCCEEDED'
  AND NOT EXISTS (SELECT 1 FROM {{TARGET}}.media_places mp WHERE mp.media_id = x.id AND mp.id NOT IN (SELECT id FROM wp_mp));

-- 장소마다 지울 행 수. found가 0이면 운영에 그 게시물이나 장소가 없다(이미 고쳤으면 media_places가 0이다).
SELECT w.shortcode, w.kakao_place_id, LEFT(p.name, 20) AS place_name, t.media_id,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.media_id = t.media_id AND mp.place_id = t.place_id) AS media_places,
       (SELECT COUNT(*) FROM {{TARGET}}.shared_media s WHERE s.media_id = t.media_id) AS post_shares,
       (SELECT COUNT(*) FROM {{TARGET}}.saved_places sp WHERE sp.place_id = t.place_id) AS place_saved_all,
       (SELECT COUNT(*) FROM {{TARGET}}.media_places mp WHERE mp.place_id = t.place_id) AS place_media_all
FROM wp_pair w
LEFT JOIN {{TARGET}}.places p ON p.kakao_place_id = w.kakao_place_id
LEFT JOIN wp_target t ON t.shortcode = w.shortcode AND t.kakao_place_id = w.kakao_place_id
ORDER BY w.shortcode, w.kakao_place_id;
-- 임시 표는 한 쿼리에서 두 번 열 수 없어서 하나씩 센다.
SET @mp_n = (SELECT COUNT(*) FROM wp_mp);
SET @links_n = (SELECT COUNT(*) FROM wp_links);
SET @saved_n = (SELECT COUNT(*) FROM wp_saved);
SET @saved_members = (SELECT COUNT(DISTINCT member_id) FROM wp_saved);
SET @links_cascade = (SELECT COUNT(*) FROM {{TARGET}}.shared_media_saved_places l JOIN wp_saved w ON w.id = l.saved_place_id
                      WHERE l.id NOT IN (SELECT id FROM wp_links));
SET @empty_n = (SELECT COUNT(*) FROM wp_empty);
SET @empty_shares = (SELECT COUNT(*) FROM {{TARGET}}.shared_media s JOIN wp_empty e ON e.media_id = s.media_id
                     WHERE s.extraction_status = 'SUCCEEDED');
SELECT @mp_n AS media_places_delete, @links_n AS links_delete, @saved_n AS saved_delete, @saved_members AS saved_members,
       @links_cascade AS deleted_share_links_cascade, @empty_n AS media_to_failed, @empty_shares AS shares_to_failed;
-- 보관은 남기는 경우: 그 게시물을 공유한 회원이 잘못 붙은 장소를 지우지 않은 다른 공유로도 보관했다.
SELECT COUNT(*) AS saved_kept_other_links
FROM (SELECT DISTINCT sp.id
      FROM wp_target t
      JOIN {{TARGET}}.shared_media s ON s.media_id = t.media_id
      JOIN {{TARGET}}.saved_places sp ON sp.member_id = s.member_id AND sp.place_id = t.place_id) shared_saved
WHERE shared_saved.id NOT IN (SELECT id FROM wp_saved);
