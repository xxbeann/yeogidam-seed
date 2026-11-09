-- batch가 실패에서 성공으로 바꾼 공유와 그 게시물의 장소를 읽는다. 읽기만 한다. 앞에 SET @batch = <번호>; 가 붙는다(make_mail.py).
-- 회원이 보관함에서 지운 게시글의 공유(Flyway V5의 deleted_at이 있는 공유)는 보관함에 장소가 들어가지 않으므로 읽지 않는다.
-- 닉네임, 이메일 같은 회원 정보는 꺼내지 않는다. 메일의 이름은 정콩이 make_mail.py에 직접 넘긴다.
SET time_zone = '+09:00';
START TRANSACTION READ ONLY;
SELECT s.member_id,
       s.id AS share_id,
       DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i') AS shared_kst,
       md.media_shortcode,
       p.kakao_place_id,
       p.name AS place_name,
       COALESCE(p.road_address, p.land_lot_address) AS address,
       COALESCE(p.category, '') AS category,
       (SELECT COUNT(*) FROM yeogidam.shared_media s2 JOIN yeogidam.media m2 ON m2.id = s2.media_id
        WHERE s2.member_id = s.member_id AND m2.media_shortcode <> 'Db4gRWqkuUg') AS member_shares,
       (SELECT DATE_FORMAT(MIN(s2.created_at), '%Y-%m-%d') FROM yeogidam.shared_media s2 JOIN yeogidam.media m2 ON m2.id = s2.media_id
        WHERE s2.member_id = s.member_id AND m2.media_shortcode <> 'Db4gRWqkuUg') AS member_first_day,
       (SELECT DATE_FORMAT(MAX(s2.created_at), '%Y-%m-%d') FROM yeogidam.shared_media s2 JOIN yeogidam.media m2 ON m2.id = s2.media_id
        WHERE s2.member_id = s.member_id AND m2.media_shortcode <> 'Db4gRWqkuUg') AS member_last_day
FROM yeogidam_migration.mg_conv_share cs
JOIN yeogidam.shared_media s ON s.id = cs.shared_media_id
JOIN yeogidam.media md ON md.id = s.media_id
JOIN yeogidam.media_places mp ON mp.media_id = md.id
JOIN yeogidam.places p ON p.id = mp.place_id
WHERE cs.batch_id = @batch
  AND s.extraction_status = 'SUCCEEDED'
  AND s.deleted_at IS NULL
ORDER BY s.member_id, s.created_at, mp.id;
COMMIT;
