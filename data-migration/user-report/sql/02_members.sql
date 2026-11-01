-- 회원: 해시, 가입 시각, 로그인 수단, 팀원 판단용 표시만 꺼낸다.
-- 이메일, 닉네임, provider_user_id, image_url은 꺼내지 않는다(이메일은 SQL 안에서 팀원 계정과 같은지만 본다).
-- h_src: data migration으로 들어온 회원은 Supabase id의 md5 앞 6자리(스프린트 1~3 리포트와 같은 값), Spring에서 처음 생긴 회원은 'spring:'+id의 md5 앞 6자리.
-- h_id: LEFT(MD5(CAST(id AS CHAR)), 6). 2.x 앱이 PostHog에 Spring member id로 identify하므로 PostHog와 맞출 때 쓴다.
SET time_zone = '+00:00';
START TRANSACTION READ ONLY;
WITH src AS (
    SELECT member_id, src_user_id FROM yeogidam_migration.map_member
    UNION
    SELECT member_id, src_user_id FROM yeogidam_migration.map_identity_extra
),
team_src AS (  -- 팀원 7명의 Supabase id(스프린트 1 리포트 2절). 7616ccaa는 Spring DB에 없다.
    SELECT 'd73045bc-9135-4cd0-8e6c-799c17d4c014' AS id UNION ALL SELECT '3f9b635e-631e-46a1-8dfa-3010b62d87cc'
    UNION ALL SELECT '23d5e7c1-94e1-4261-8ae2-3229b6688aef' UNION ALL SELECT '421a0174-9caa-45ef-8719-925c9e366dff'
    UNION ALL SELECT '416a24fe-412d-40ba-b621-5a545875f855' UNION ALL SELECT 'ad7c0580-1c7e-491d-9180-8153e9433fb5'
    UNION ALL SELECT '7616ccaa-786f-48d9-aa43-0a35dd06762e'
),
team_member AS (  -- 팀원 Supabase id로 옮긴 회원과, 비우기 전 2.0.0을 쓰던 팀원(pw_members)
    SELECT s.member_id FROM src s JOIN team_src t ON t.id = s.src_user_id
    UNION
    SELECT new_id FROM yeogidam_migration.pw_members
),
team_email AS (
    SELECT DISTINCT LOWER(m.email) AS e FROM yeogidam.members m JOIN team_member t ON t.member_id = m.id
    WHERE m.email IS NOT NULL AND m.email <> ''
)
SELECT m.id AS member_id,
       LEFT(MD5(COALESCE((SELECT MIN(s.src_user_id) FROM src s WHERE s.member_id = m.id), CONCAT('spring:', m.id))), 6) AS h_src,
       LEFT(MD5(CAST(m.id AS CHAR)), 6) AS h_id,
       m.oauth_provider AS provider,
       DATE_FORMAT(m.created_at, '%Y-%m-%d %H:%i:%s') AS created_utc,
       EXISTS (SELECT 1 FROM src s WHERE s.member_id = m.id) AS migrated,
       (m.id IN (SELECT member_id FROM team_member)) AS team,
       (m.email IS NOT NULL AND LOWER(m.email) IN (SELECT e FROM team_email)
            AND m.id NOT IN (SELECT member_id FROM team_member)) AS same_email_as_team
FROM yeogidam.members m
ORDER BY m.id;
COMMIT;
