-- 10_build.sql 뒤, 20_apply.sql 앞에 이번 보충 실행이 새로 넣거나 붙일 게시물과 장소를 본다(읽기만 한다).
-- 운영에 같은 shortcode가 이미 있으면(2.0.0에서 누가 먼저 공유했으면) 20_apply.sql은 그 행을 붙이기만 하고 시드 값과 장소를 넣지 않는다.
-- 그래서 시드 게시물만 먼저 넣을 때(2026-10-19 공식 계정 게시물) existing_media_id가 비어 있는지 보고 넣는다.
SET NAMES utf8mb4;
USE {{STAGE}};

SELECT t.shortcode, t.source_type, t.extraction_status, t.extraction_version, t.author, t.thumbnail_key,
       (SELECT COUNT(*) FROM t_media_places mp WHERE mp.shortcode = t.shortcode) AS places,
       x.id AS existing_media_id, x.source_type AS existing_source_type
FROM t_media t
LEFT JOIN {{TARGET}}.media x ON x.media_shortcode = t.shortcode
WHERE NOT EXISTS (SELECT 1 FROM map_media mm WHERE mm.shortcode = t.shortcode)
ORDER BY t.shortcode;

SELECT COUNT(*) AS new_places,
       COALESCE(SUM(x.id IS NOT NULL), 0) AS already_in_app,
       COALESCE(SUM(t.thumbnail_source = 'KAKAO'), 0) AS kakao_thumbnail,
       COALESCE(SUM(t.thumbnail_source = 'INSTAGRAM'), 0) AS cover_thumbnail,
       COALESCE(SUM(t.thumbnail_key IS NULL), 0) AS no_thumbnail
FROM t_places t
LEFT JOIN {{TARGET}}.places x ON x.kakao_place_id = t.kakao_place_id
WHERE NOT EXISTS (SELECT 1 FROM map_place mm WHERE mm.kakao_place_id = t.kakao_place_id);
