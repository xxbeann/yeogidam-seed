-- 비우기 전 사본({{PREWIPE}})에서 운영 회원의 로그인 수단(제공자와 제공자 id)을 작업용 DB에 옮겨 둔다. 사본을 지운 뒤에도 남는다.
-- 결정 3(2026-10-17 보완): 로그인 수단이 둘인 사용자는 비우기 전 운영(2.0.0)에서 이미 쓰던 수단이 있으면 그 수단의 회원으로 옮긴다.
-- 10_build.sql이 이 표를 보고 회원의 제공자를 고르므로 본 실행 전에 한 번 돌리고, 보충 실행에서도 같은 표를 쓴다.
SET NAMES utf8mb4;
USE {{STAGE}};
CREATE TABLE IF NOT EXISTS pw_login_identity
(
    provider    VARCHAR(20)  NOT NULL,
    provider_id VARCHAR(255) NOT NULL,
    PRIMARY KEY (provider, provider_id)
);
INSERT INTO pw_login_identity (provider, provider_id)
SELECT DISTINCT o.oauth_provider, CONVERT(o.provider_user_id USING utf8mb4)
FROM {{PREWIPE}}.members o
WHERE NOT EXISTS (SELECT 1 FROM pw_login_identity p WHERE p.provider = o.oauth_provider
                                                     AND p.provider_id = CONVERT(o.provider_user_id USING utf8mb4));
SELECT COUNT(*) AS prewipe_logins FROM pw_login_identity;
