# woowa-prototype 작업 지침

이 저장소의 일은 여기담 시드 데이터(`seed/`)를 모아 운영 DB에 미리 넣는 것이다. 회차를 맡으면 작업 전에 `seed/README.md`(구조), `seed/RUNBOOK.md`(회차 순서), `seed/STATUS.md`(zone별 현황과 할 일)를 읽고, 결정의 근거가 필요하면 `seed/adr-seed-account-collection.md`를 본다. zone별 계획과 지난 회차 판단은 `seed/zones/<zone>/zone.json`의 registry 블록과 `collection-log.md`에 있다.

## 회차 진행

- 파싱은 로컬에서 서브에이전트로 한다(클라우드 세션은 쓰지 않는다). 캡션 파싱은 Sonnet, 표본 대조와 이미지 판독과 감사는 Opus 로 돌리고, 규칙은 `seed/PARSE_GUIDE.md`를 따른다.
- 장소 확정 키는 "이름 | 지역"이다(ADR 결정 8). 지역은 게시물의 주소나 힌트에서 zone.json 의 `region_terms`로 뽑고, 지역이 없으면 이름만 키가 된다. 파싱 때 주소가 없고 캡션에 시, 군, 구 이름이 있으면 hint 에 그 이름을 그대로 적는다.
- 같은 이름의 다른 지점이 의심되면(감사의 `region_miss`, 캡션 지점과 확정 지점이 다름) 감사에서 판정하고, 추측으로 지점을 고르지 않는다. 옛 이름 키의 지역 어긋남 점검은 `scripts/region_mismatch.py`로 뽑는다.
- 해외 여행 게시물과 권역 밖 장소를 수십 곳 늘어놓은 전국 모음(휴게소, 벚꽃 명소)은 카카오 확정 전에 `relevant: false`로 뺀다. 국내 동명 지점에 잘못 붙기 때문이다.

## 운영 DB 안전 규칙

- 적재는 `scripts/seed_loader_v10.mjs`로만 하고, 드라이런 → 검토 권장 목록을 사용자가 확인 → 전체 순서로 돌린다. 끝나면 RUNBOOK 의 검증 SQL 로 건수를 맞춘다.
- 시드 계정(2507752c-cfe6-4c3c-bf04-3cc4c473aa8d)과 군자 시드 행을 지우지 않고, 테이블 스키마를 바꾸지 않는다. 운영 DB 를 고칠 때는 시드 계정의 행만 고치고 실사용자의 행은 건드리지 않는다.
- `seed/.env.local`의 service_role 키와 카카오 키는 출력하거나 커밋하지 않는다.

## 커밋

커밋 메시지에 Co-Authored-By, Claude-Session, "Generated with" 줄을 넣지 않는다. 문서와 커밋 메시지는 한국어로 쓴다.
