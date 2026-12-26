-- 배치 작업용 DB 계정 두 개. setup_accounts.sh 가 값을 채워 DB 관리자 계정으로 한 번 돌린다. 손으로 돌릴 때는 {{READ_PASSWORD}}, {{WRITE_PASSWORD}} 를 새로 만든 비밀번호로,
-- {{APP_HOST}} 를 운영 앱 서버의 사설 주소로 바꾼다(그 서버에서만 접속된다). 채운 파일은 커밋하지 않고 돌린 뒤 지운다.
-- 앱의 표는 이름을 하나씩 적었다. 구조 바꾸기(ALTER), 표 지우기(DROP), 표 비우기(DROP 이 있어야 됨)는 앱 DB 에 주지 않는다.
CREATE USER 'yeogidam_batch_read'@'{{APP_HOST}}' IDENTIFIED BY '{{READ_PASSWORD}}' REQUIRE SSL;
CREATE USER 'yeogidam_batch_write'@'{{APP_HOST}}' IDENTIFIED BY '{{WRITE_PASSWORD}}' REQUIRE SSL;

-- 1. 읽기 전용(읽기, 백업, 넣은 뒤 확인). 회원 표(members)는 볼 수 없다.
GRANT SELECT ON yeogidam.media TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.media_places TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.places TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.saved_places TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.shared_media TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.shared_media_saved_places TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.shared_media_reports TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.flyway_schema_history TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.map_media TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.map_place TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.mg_batch TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.mg_conv_media TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.mg_conv_place_info TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.mg_conv_row TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.mg_conv_share TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.mg_fix_backup TO 'yeogidam_batch_read'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam_migration.mg_place_found_at TO 'yeogidam_batch_read'@'{{APP_HOST}}';

-- 2. 넣기(확인과 넣기). 앱 표 여섯 개의 행만 고친다. 행을 지울 수 있는 표는 연결과 보관 셋뿐이다(잘못 붙은 장소를 뺄 때 쓴다).
GRANT SELECT, INSERT, UPDATE ON yeogidam.places TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, UPDATE ON yeogidam.media TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, UPDATE ON yeogidam.shared_media TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE ON yeogidam.media_places TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE ON yeogidam.saved_places TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE ON yeogidam.shared_media_saved_places TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT ON yeogidam.folder_saved_places TO 'yeogidam_batch_write'@'{{APP_HOST}}';
--    작업용 DB: 되돌릴 때 쓰는 기록 표는 더하기만 하고 지우지 못한다(map_place 만 예외: 예전에 지운 장소를 다시 쓸 때 옛 줄을 뺀다, 2026-12-26). CREATE 는 이미 있는 표에 CREATE TABLE IF NOT EXISTS 를 돌리는 데 필요하다.
GRANT CREATE TEMPORARY TABLES ON yeogidam_migration.* TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE ON yeogidam_migration.map_media TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, DELETE ON yeogidam_migration.map_place TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE ON yeogidam_migration.mg_batch TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, CREATE ON yeogidam_migration.mg_conv_media TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, CREATE ON yeogidam_migration.mg_conv_place_info TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, CREATE ON yeogidam_migration.mg_conv_row TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, CREATE ON yeogidam_migration.mg_conv_share TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, CREATE ON yeogidam_migration.mg_fix_backup TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, CREATE ON yeogidam_migration.mg_place_found_at TO 'yeogidam_batch_write'@'{{APP_HOST}}';
--    연결 고치기(sql/72)의 작업 표는 회차마다 지우고 다시 만든다.
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_input TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_target TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_saved TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_links TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_empty TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_del TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_add TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_add_need TO 'yeogidam_batch_write'@'{{APP_HOST}}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP ON yeogidam_migration.rl_order TO 'yeogidam_batch_write'@'{{APP_HOST}}';
