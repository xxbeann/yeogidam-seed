-- 정콩이 그 세션에서 직접 승인했을 때만 돌린다. 고정 테스터나 시험 계정을 사람이 가를 때 쓴다.
-- 결과는 화면과 정콩에게 보낼 메시지에만 쓰고, 저장소, 리포트, 메모리에 닉네임을 남기지 않는다. 결과 파일은 work/ 아래에만 둔다.
-- 대상 id는 run.sh nick 1154,1155처럼 넘기면 앞에 SET @ids가 붙는다.
SET time_zone = '+09:00';
START TRANSACTION READ ONLY;
SELECT id, nickname, oauth_provider, DATE_FORMAT(created_at, '%m-%d %H:%i:%s') AS created_kst
FROM yeogidam.members
WHERE FIND_IN_SET(id, @ids)
ORDER BY id;
COMMIT;
