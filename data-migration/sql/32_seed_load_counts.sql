-- 시드 적재 앞뒤 확인(읽기 전용, README 「새 시드 회차 넣기」). 회원 번호와 캡션은 찍지 않는다.
SET SESSION TRANSACTION READ ONLY;
SET @b = (SELECT MAX(id) FROM yeogidam_migration.mg_batch);
SELECT (SELECT COUNT(*) FROM shared_media) AS shared_media, (SELECT COUNT(*) FROM saved_places) AS saved_places,
       (SELECT COUNT(*) FROM shared_media_saved_places) AS shared_media_saved_places,
       (SELECT COUNT(*) FROM media) AS media, (SELECT COUNT(*) FROM places) AS places, (SELECT COUNT(*) FROM media_places) AS media_places;
SELECT @b AS batch_id, p.map_provider, p.thumbnail_source, COUNT(*) AS new_places, SUM(p.thumbnail_key IS NULL) AS without_photo
FROM yeogidam_migration.map_place m JOIN places p ON p.id = m.place_id
WHERE m.batch_id = @b AND m.inserted = 1 AND m.gone = 0
GROUP BY p.map_provider, p.thumbnail_source ORDER BY 2, 3;
SELECT @b AS batch_id, COUNT(*) AS new_media, SUM(x.thumbnail_key IS NULL) AS without_cover
FROM yeogidam_migration.map_media m JOIN media x ON x.id = m.media_id
WHERE m.batch_id = @b AND m.inserted = 1 AND m.gone = 0;
