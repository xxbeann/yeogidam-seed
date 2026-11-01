-- 실행 날 처음에 돌리는 읽기 전용 점검. 운영에는 아무것도 쓰지 않는다(작업용 DB도 만들지 않는다).
-- 권한, DB 기본 문자셋과 콜레이션, 서버 변수, 접속 문자셋, 표마다 행 수와 열 정의 해시를 본다.
-- DB 콜레이션은 run_sql.py --collation에 그대로 넘긴다. 열 해시는 리허설 DB에서 같은 파일로 낸 값과 맞춰 본다.
-- Backend PR #430(Flyway) 뒤에는 운영에만 flyway_schema_history가 있으므로 열 해시에서 뺀다(이 테이블에는 CHECK가 없다).
SET SESSION group_concat_max_len = 1048576;
SHOW GRANTS;
SHOW CREATE DATABASE {{TARGET}};
SELECT @@version AS version, @@sql_mode AS sql_mode, @@time_zone AS time_zone, @@character_set_server AS charset_server,
       @@collation_server AS collation_server, @@max_allowed_packet AS max_allowed_packet,
       @@character_set_client AS charset_client, @@collation_connection AS collation_connection,
       UTC_TIMESTAMP(6) AS utc_now;
SELECT table_name, table_rows AS approx_rows, table_collation
FROM information_schema.tables WHERE table_schema = '{{TARGET}}' ORDER BY table_name;
SELECT 'members' AS t, COUNT(*) AS n, MAX(id) AS max_id FROM {{TARGET}}.members
UNION ALL SELECT 'refresh_sessions', COUNT(*), MAX(id) FROM {{TARGET}}.refresh_sessions
UNION ALL SELECT 'media', COUNT(*), MAX(id) FROM {{TARGET}}.media
UNION ALL SELECT 'shared_media', COUNT(*), MAX(id) FROM {{TARGET}}.shared_media
UNION ALL SELECT 'places', COUNT(*), MAX(id) FROM {{TARGET}}.places
UNION ALL SELECT 'media_places', COUNT(*), MAX(id) FROM {{TARGET}}.media_places
UNION ALL SELECT 'saved_places', COUNT(*), MAX(id) FROM {{TARGET}}.saved_places
UNION ALL SELECT 'shared_media_saved_places', COUNT(*), MAX(id) FROM {{TARGET}}.shared_media_saved_places
UNION ALL SELECT 'shared_media_reports', COUNT(*), MAX(id) FROM {{TARGET}}.shared_media_reports;
SELECT SHA2(GROUP_CONCAT(CONCAT_WS(':', table_name, column_name, column_type, is_nullable, IFNULL(column_default, ''))
                         ORDER BY table_name, ordinal_position SEPARATOR '|'), 256) AS columns_hash,
       COUNT(*) AS columns
FROM information_schema.columns WHERE table_schema = '{{TARGET}}' AND table_name <> 'flyway_schema_history';
SELECT COUNT(*) AS check_constraints FROM information_schema.check_constraints WHERE constraint_schema = '{{TARGET}}';
SELECT schema_name FROM information_schema.schemata WHERE schema_name = '{{STAGE}}';
