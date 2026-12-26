# woowa-prototype 작업 지침

이 저장소의 일은 여기담 시드 데이터(`seed/`)를 모아 운영 DB에 미리 넣는 것이다. 회차를 맡으면 작업 전에 `seed/README.md`(구조), `seed/RUNBOOK.md`(회차 순서), `seed/STATUS.md`(zone별 현황과 할 일)를 읽고, 결정의 근거가 필요하면 `seed/adr-seed-account-collection.md`를 본다. zone별 계획과 지난 회차 판단은 `seed/zones/<zone>/zone.json`의 registry 블록과 `collection-log.md`에 있다.

## 회차 진행

- 파싱은 노트북이나 클라우드 세션에서 서브에이전트로 한다. 클라우드 회차는 `.claude/skills/data-cleansing/references/cloud.md`를 따른다(2026-12-26 사용자 결정). 캡션 파싱은 Sonnet, 표본 대조와 이미지 판독과 감사는 Opus 로 돌리고, 규칙은 `seed/PARSE_GUIDE.md`를 따른다. 사용자가 정한 판단 기준의 원본은 `.claude/skills/data-cleansing/references/decisions.md` 하나다.
- 장소 확정 키는 "이름 | 지역"이다(ADR 결정 8). 지역은 게시물의 주소나 힌트에서 zone.json 의 `region_terms`로 뽑고, 지역이 없으면 이름만 키가 된다. 파싱 때 주소가 없고 캡션에 시, 군, 구 이름이 있으면 hint 에 그 이름을 그대로 적는다.
- 같은 이름의 다른 지점이 의심되면(감사의 `region_miss`, 캡션 지점과 확정 지점이 다름) 감사에서 판정하고, 추측으로 지점을 고르지 않는다. 옛 이름 키의 지역 어긋남 점검은 `scripts/region_mismatch.py`로 뽑는다.
- 해외 여행 게시물은 빼지 않는다(2026-12-25 사용자 결정). 카카오로 찾으면 국내 동명 지점에 잘못 붙으므로 카카오 확정에서는 떼어 놓고 Google 장소로 붙인다(RUNBOOK 3단계). 권역 밖 장소를 수십 곳 늘어놓은 전국 모음(휴게소, 벚꽃 명소)은 zone 권역으로 찾는 회차에서만 카카오 확정 전에 `relevant: false`로 뺀다.

## 장소 오매칭 막기(2026-10-10)

지점 정정, 골든셋 검증, 주소 거리 점검에서 시드의 틀린 장소가 대부분 아래 여섯 가지에서 나왔다. 회차를 돌릴 때 이 규칙을 지키고, 자세한 순서는 RUNBOOK 3~5단계와 PARSE_GUIDE 5, 8~12번에 있다.

- zone 회차(광주, 부산, 서울)는 먹고 마시는 가게만 뽑는다. 관광지, 전시, 상가 건물, 축제 칸을 뽑으면 같은 건물이나 근처의 다른 음식점이 대신 붙는다. 다만 실사용자 공유 결과(`seed/zones/_usershare`, `_userpartial`, `_rdsfailed`)와 모든 종류를 넣는 회차(`_expo`, `_reco`, `_reco2`)는 앱처럼 장소 유형을 가리지 않고 게시물이 소개한 장소를 모두 넣는다(사용자 결정 2026-10-19, 2026-11-19, 2026-12-25).
- 목록 이미지는 맥 OCR 이 아니라 Claude 가 직접 읽고, 같은 칸 안의 이름과 주소를 짝짓는다.
- 카카오 확정은 이름이 겹치는 후보만 고르고, zone 회차는 음식점 분류 후보만 본다. 같은 이름 지점이 여럿인데 주소 단서가 없으면 가장 가까운 곳을 고르지 않고 미확정으로 둔다.
- 캡션에 주소가 있으면 그 주소에서 먼 후보는 이름이 하나뿐이어도 고르지 않고, 주소가 서로 다른 게시물끼리는 확정 결과를 나눠 쓰지 않는다(`kakao_resolve.py` 의 `far:` 와 `by_address`).
- 검색 API 에서 못 찾은 이름은 크롬의 카카오맵 화면 「검색」 탭으로 다시 찾는다(`seed/zones/_reco/SCREEN.md`). 스크립트 검색(`scripts/kakaomap_web.py search`)은 2026-12-25 부터 막혔고 우회하지 않는다. 모든 종류를 넣는 회차와 데이터 클렌징은 카카오에 없는 국내 장소를 앱처럼 Google 에서 한 번 더 찾는다.
- 적재 전에 위치 태그 거리 점검(`scripts/location_tag_check.py`), 캡션 주소 거리 점검(`scripts/addr_distance_check.py`), 표본 원본 대조를 한다.

이 규칙의 일부는 앱 파이프라인(2026-Yeogidam `be-release`의 `KakaoDomesticPlaceSearcher`, `GoogleDomesticPlaceSearcher`, `GeminiPlaceSearchHintExtractor`)과 같다. 앱은 캡션 주소를 좌표로 바꿔 3km 안에서만 찾고, 장소 종류를 가리지 않으며, 거리순으로 고르지 않고, 카카오가 0건이면 Google 에서 한 번 더 찾으며, 근거 없는 지점명과 주소를 만들지 않는다.

## 운영 DB 안전 규칙

2026-10-19 출시 뒤로 앱은 운영 RDS 를 쓰고, Supabase 는 읽지도 쓰지도 않는다(2026-10-26 사용자 결정으로 고침).

- 시드는 seed-data 가 커밋하고 바뀐 게시물과 장소를 알리면, data-migration 세션이 `make_seed_load.py` 로 드라이런한 숫자를 사용자에게 보여 확인을 받은 뒤 운영 RDS 와 S3 에 넣고, 넣은 뒤 확인으로 맞춘다(`seed/RUNBOOK.md` 6, 7번, `data-migration/README.md` 「새 시드 회차 넣기」). seed-data 는 운영 RDS 와 S3 에 직접 쓰지 않는다.
- 회원 공유나 보관함처럼 실사용자 행이 바뀌는 변경은 data-migration 이 드라이런 숫자를 사용자에게 보여 확인을 받은 뒤 넣는다. 운영 RDS 만 손으로 고치면 seed 파일과 어긋나 다시 넣을 때 틀린 값이 돌아올 수 있으므로, seed 파일을 먼저 고친다.
- 군자 시드 게시물을 지우지 않고, 테이블 스키마를 바꾸지 않는다.
- `scripts/seed_loader_v10.mjs` 를 비롯한 Supabase 스크립트는 출시 전 기록이다. 2026-11-09 에 Supabase 프로젝트를 지워서 돌지 않는다.
- `seed/.env.local`의 키(카카오, 네이버, 남아 있는 옛 Supabase service_role)와 `data-migration/local.env`의 값은 출력하거나 커밋하지 않는다.

## data-migration 폴더(2026-11-01부터 이 저장소)

`data-migration/`은 운영 RDS에 시드를 넣고 실패 게시물을 채우는 SQL과 스크립트다. 작업 규칙은 `data-migration/CLAUDE.md`, 절차는 `data-migration/README.md`와 노션 「Data Cleansing」에 있다.

배치 작업(데이터 클렌징) 한 회차를 운영 읽기부터 seed 단계, 넣기, 기록까지 한 세션에서 도는 순서는 `.claude/skills/data-cleansing/` 스킬(`SKILL.md`, 작업자용 `RUNBOOK.md`)에 있다. 정콩과 러키 누가 돌려도 같은 도구와 판단 기준으로 같은 결과가 나오게 하려는 것이라, 회차 도구나 기준을 바꾸면 스킬 문서도 함께 고친다.

- 운영 앱 서버 접속 값은 커밋하지 않는 `data-migration/local.env`에 둔다. 덤프, 내보내기, 사진(`data-migration/work/`)과 `data-migration/supabase/`는 개인 정보라 커밋하지 않는다.
- 2026-11-01 전 기록(커밋 49개)은 운영 서버 주소와 회원 이름이 남아 있어 이 저장소에 옮기지 않았다.

## 커밋

커밋 메시지에 Co-Authored-By, Claude-Session, "Generated with" 줄을 넣지 않는다. 문서와 커밋 메시지는 한국어로 쓴다.
