-- 운영 표를 비우기 직전에 돌린다. 지금 회원 번호의 최댓값을 작업용 DB(mg_wipe)에 남긴다.
-- schema.sql은 표를 지우고 다시 만들어 회원 번호가 1부터 다시 시작하는데, 옛 액세스 토큰(30분)이 새 회원 번호를 가리키지 않게
-- 06_after_wipe.sql이 이 값보다 1,000 큰 번호부터 쓰게 한다. 00_init.sql을 먼저 돌려 작업용 DB가 있어야 한다.
SET NAMES utf8mb4;
SET time_zone = '+00:00';
USE {{STAGE}};
INSERT INTO mg_wipe (old_max_member_id, member_auto_inc_to)
SELECT COALESCE(MAX(id), 0), COALESCE(MAX(id), 0) + 1000 FROM {{TARGET}}.members;
SELECT id, taken_at, old_max_member_id, member_auto_inc_to FROM mg_wipe ORDER BY id DESC LIMIT 1;
