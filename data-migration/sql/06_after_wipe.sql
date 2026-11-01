-- schema.sql로 운영 표를 다시 만든 직후, data-onboarding.sql보다 먼저 돌린다.
-- 05_before_wipe.sql이 남긴 값으로 members의 AUTO_INCREMENT를 올리고, 표가 비어 있는지 확인한다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};
SELECT IF((SELECT COUNT(*) FROM {{TARGET}}.members) = 0 AND (SELECT COUNT(*) FROM {{TARGET}}.shared_media) = 0, 'ok',
          (SELECT 'stop' UNION SELECT 'tables are not empty')) AS assert_wiped;
SET @to = (SELECT member_auto_inc_to FROM mg_wipe ORDER BY id DESC LIMIT 1);
SELECT IF(@to IS NOT NULL, 'ok', (SELECT 'stop' UNION SELECT 'run 05_before_wipe.sql first')) AS assert_recorded;
SET @ddl = CONCAT('ALTER TABLE {{TARGET}}.members AUTO_INCREMENT = ', @to);
PREPARE bump FROM @ddl;
EXECUTE bump;
DEALLOCATE PREPARE bump;
SET SESSION information_schema_stats_expiry = 0;
SELECT auto_increment AS members_next_id FROM information_schema.tables
WHERE table_schema = '{{TARGET}}' AND table_name = 'members';
