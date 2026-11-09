# 시드 현황 (2026-10-26 기준, scripts/status.py 가 생성)

zone 이 늘면 zones.csv 에 한 줄 추가하고 zones/<zone_id>/ 를 만든다. 숫자는 로컬 산출물(accounts.csv, rounds/*/seed_data.json) 기준이며 운영 DB 검증은 RUNBOOK 의 SQL 로 한다.

| zone | 이름 | 상태 | 방식 | 계정 | 적재완료 | 대기 | 시드 릴스 | 시드 장소 | 회차 | 마지막 수집 | 마지막 적재 | 다음 갱신 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gunja | 서울 군자역 | archived | keyword | 0 | 0 | 0 | 110 | 160 | 1 | 2026-09-02 | 2026-09-02 |  |
| gwangju | 광주·전남 | active | account | 48 | 42 | 6 | 8489 | 4046 | 6 | 2026-10-06 | 2026-10-06 | 2026-10-13 (지남) |
| busan | 부산·경남동부 | active | account | 187 | 9 | 178 | 2566 | 3701 | 3 | 2026-10-06 | 2026-10-06 | 2026-10-13 (지남) |
| seoul | 서울 수도권 | active | account | 130 | 8 | 122 | 2179 | 1572 | 2 | 2026-10-19 | 2026-10-19 | 2026-10-26 |
| **합계** | | | | 365 | 59 | 306 | 13,344 | 9,441 (zone 간 중복 제거) | | | | |

꺼 둔 시드 릴스(운영 DB 에서 분석 결과 cacheable = false, seed_data.json 에는 없음): busan 37, gwangju 109, seoul 4. 목록과 이유는 zones/_review/DISABLED_REELS.md.

## gunja (서울 군자역)

| 회차 | 내용 | 수집 | 적재 | 릴스 | 장소 |
|---|---|---|---|---|---|
| 01-keyword | 군자역 1차: 키워드 4개 검색 | 2026-09-02 | 2026-09-02 | 110 | 160 |

## gwangju (광주·전남)

| 회차 | 내용 | 수집 | 적재 | 릴스 | 장소 |
|---|---|---|---|---|---|
| 01-shared | 광주 1차: 실사용자 공유 이력 계정 4개 | 2026-09-15 | 2026-09-15 | 1,216 | 2,080 |
| 02-tierA | 광주 2차: tier A 13개 계정 | 2026-09-15 | 2026-09-15 | 2,710 | 1,787 |
| 03-tierB-refresh | 광주 3차: tier B 12개 계정 + 17계정 증분 갱신 1 | 2026-09-21 | 2026-09-21 | 2,560 | 1,751 |
| 04-gomgom | 광주 4차: gwangju__gomgom 신규 백필 + chyo.eun 증분(실패 릴스 2건 대응) | 2026-09-23 | 2026-09-23 | 258 | 246 |
| 05-refresh-1006 | 광주 5차: 적재 완료 29개 계정 증분 갱신(9/21~10/6), chyo.eun → chyo.eun_ 개명 반영 | 2026-10-06 | 2026-10-06 | 246 | 272 |
| 06-tierCD | 광주 6차: tier C, D 남은 계정 12개 백필(12개월), 휴면 6개 제외 | 2026-10-06 | 2026-10-06 | 1,499 | 1,347 |

계정: tier A 14/14, tier B 16/16, tier C 6/8, tier D 6/10 (적재완료/전체). 목록은 zones/gwangju/accounts.csv, 회차 기록은 collection-log.md.

## busan (부산·경남동부)

| 회차 | 내용 | 수집 | 적재 | 릴스 | 장소 |
|---|---|---|---|---|---|
| 01-shared | 부산 1차: 실사용자 공유 이력 3개 계정 백필(12개월) | 2026-09-22 | 2026-09-22 | 697 | 1,815 |
| 02-tierA-1 | 부산 2차: tier A 팔로워 상위 6개 계정 백필(12개월) | 2026-09-22 | 2026-09-22 | 1,783 | 2,655 |
| 03-refresh-1006 | 부산 3차: 적재 완료 9개 계정 증분 갱신(9/22~10/6) | 2026-10-06 | 2026-10-06 | 86 | 197 |

계정: tier A 7/53, tier B 1/42, tier C 1/51, tier D 0/41 (적재완료/전체). 목록은 zones/busan/accounts.csv, 회차 기록은 collection-log.md.

## seoul (서울 수도권)

| 회차 | 내용 | 수집 | 적재 | 릴스 | 장소 |
|---|---|---|---|---|---|
| 01-shared-1 | 서울 1차: 실사용자 공유 이력이 가장 많은 8개 계정 백필(12개월) | 2026-10-07 | 2026-10-07 | 2,178 | 1,564 |
| 02-yeogidamm-promo | 서울 2차: 여기담 공식 계정(@yeogidamm)이 올린 홍보 게시물 1개(성시경 먹을텐데 서울 맛집 10곳) | 2026-10-19 | 2026-10-19 | 1 | 10 |

계정: tier A 4/52, tier B 2/19, tier C 2/22, tier D 0/37 (적재완료/전체). 목록은 zones/seoul/accounts.csv, 회차 기록은 collection-log.md.

---

# 할 일

STATUS.md 아래에 붙는다(scripts/status.py 가 이 파일을 읽어 이어 붙인다). 끝난 항목은 지우지 말고 `- [x]` 로 바꾸고 날짜를 적는다.

## 1. 미확정 장소 회수 (카카오맵 웹 경로)

카카오 REST 로컬 API(dapi)와 카카오맵 웹은 색인이 다르다. API 가 이름·반경·카테고리 어느 방법으로도 못 찾는 신상 가게를 웹은 알고 있다. 2026-09-29 표본 6건 중 3건 회수(리코리카 부산 광안리 카페, 몽돈화로 광주 운암동, 시오시오베이커리 광주 봉선동). 나머지 3건은 웹에도 없어 실제 미등록(만우장, 트라이브레코드바, 불란서그로서리).

- [ ] 1단계: 게시물 2회 이상 언급된 미확정 이름부터 돌려 실제 회수율을 잰다(부산 275, 광주 240, 합계 515건, 한 건 4~5초라 약 40분).
- [ ] 2단계: 회수율이 쓸 만하면 주소가 있는 미확정 이름으로 넓힌다(부산 1,103, 광주 1,161).
- [ ] 스크립트화: `scripts/kakao_web_resolve.py`(가칭). 브라우저로 `map.kakao.com/?q=<이름>` 을 열어 결과 링크에서 장소 id 를 읽고, `place-api.map.kakao.com/places/panel3/<id>` 에 헤더 `pf: web` 을 붙여 이름·카테고리·도로명·지번·좌표·전화·대표사진을 받는다.
- [ ] 확정 결과의 `method` 에 `kakaomap_web:<id>` 처럼 경로를 남겨 REST 확정과 구분한다.
- [ ] 주의: 공개 API 가 아니라 카카오맵 화면용이라 형식이 바뀌거나 막힐 수 있고, 로그인된 로컬 크롬 세션에서만 부를 수 있다. 회수한 장소는 기존 감사 기준으로 한 번 더 본다.

현재 미확정(드롭 제외): 부산 1,905, 광주 1,854. 그중 주소가 있는 것 부산 1,103, 광주 1,161.

## 2. 회차 산출물에 빠진 게시물 기록

- [ ] `build_seed.py` 가 `rounds/<round>/unresolved_posts.json` 을 쓰게 한다. 내용은 relevant 인데 장소가 전부 미확정이라 시드에서 빠진 게시물(shortcode, handle, 장소 이름 목록, 주소·힌트).
- [ ] 지난 회차분도 한 번 만들어 둔다. 재구성한 수는 부산 1차 302, 2차 580, 광주 1차 355, 2차 608, 3차 485, 4차 54.

## 3. 시드 장소 썸네일

2026-10-10 사용자 결정(data-migration 세션 기록 기준). 구글 Places 사진은 쓰지 않는다. Spring 스키마에 출처 표기 열(`photo_attribution`)이 없기 때문이다. 2026-09-29 조사(시드 장소 썸네일이 비어 있지 않아 구글 사진을 채울 이유가 없다)는 `zones/_research/client-place-fields.md` 에 있다.

- Spring(RDS)으로 옮기는 장소 썸네일은 이관(data-migration)이 카카오 대표 사진으로 채운다. panel3 의 `summary.main_photo_url` 을 카카오 CDN 의 C800x400.q50 형식으로 받는데, 장소 공개 페이지의 og:image 와 같고 Spring 의 `KakaoPlaceMetaReader` 가 운영에서 받는 사진과도 같다. Spring 규칙(긴 변 640px, JPEG 품질 0.78, 긴 변 400px 미만은 버림)으로 줄여 S3 `yeogidam/prod/place-thumbnails/{kakao_place_id}.jpg` 에 올리고 `thumbnail_source` 를 KAKAO 로 둔다. 대표 사진이 없거나 받지 못한 장소만 처음 연결된 게시물 표지(INSTAGRAM)를 쓴다.
- 표본 100곳 가운데 99곳에 대표 사진이 있었고, 시드 장소 9,279곳과 시드에 없는 실사용자 쪽 장소 520곳(모두 9,799곳)을 받는 중이다. 결과는 `data-migration/work/images/kakao.jsonl` 에 쌓이며 커밋하지 않는다.
- 모음 게시물 장소들이 같은 표지를 공유하는 문제(부산 2,854곳, 광주 2,343곳이 2곳 이상과 같은 이미지)는 컷오버 뒤 Spring 쪽에서 풀린다. Supabase(1.1.0 앱) 쪽 표지는 그대로 둔다.
- 결과(2026-10-10 20:08, data-migration 세션 보고): 대상 9,799곳 가운데 9,680곳의 대표 사진을 받았다(출처는 t1.kakaocdn.net 7,212곳, 네이버 블로그 2,426곳, 그 밖 42곳). 대표 사진이 없는 곳 74곳과 panel3 가 404 인 곳 45곳, 모두 119곳은 컷오버 때 처음 연결된 게시물 표지를 쓴다. 받은 9,680장은 Spring 규칙으로 줄여 S3 `yeogidam/prod/place-thumbnails/` 에 올렸다(363MB). 게시물 표지는 시드 13,411장과 실사용자 공유 358장을 `yeogidam/prod/instagram-thumbnails/{shortcode}.jpg` 에 올렸다(694MB, 실사용자 공유 13개는 게시물이 지워져 받지 못함). 0.7초 간격 프로세스 둘로 3시간 받는 동안 403, 429 는 없었다.
- [x] 카카오에서 사라진 장소(panel3 404) 41곳을 이름과 주소로 다시 찾아 판정했다(2026-10-10, `zones/_review/kakao_404_decisions.json`). 다시 등록된 곳은 1곳(조개대표 광안본점을 같은 건물의 별관 1879065189 로 바꿈)이고, 38곳은 폐업으로 보고 연결 77개(광주 53, 부산 24)를 시드 파일에서 뺐으며 `closed_place_ids.json` 에 넣어 다음 회차부터 붙지 않게 했다. 2곳(중앙동갈비, 샤브온당 광주충장로점)은 사람 판정으로 넘겼다. 운영 DB 반영은 대기 중이고, 넣으면 장소가 다 빠지는 릴스 40개가 꺼진다(`zones/_review/DISABLED_REELS.md`).

## 4. 남은 수집

- [ ] 부산 03-tierA-2: busansomang, muk_jeong, busan_sources, busan_.eats, busan_manna, damni_ee, love747812, muk.seori, busan_gaja_ (추정 4,122개). 이후 04~06 회차는 `zones/busan/data/round_plan-2026-09-22.json`.
- [ ] 광주 tier C 8개, tier D 10개.
- [ ] 증분 갱신: 광주 2026-09-30, 부산 2026-09-29(7일 주기, ADR 결정 7).

## 5. 파이프라인 쪽에 넘길 것

- [ ] 운영 AI 호출에 재시도나 폴백이 없다. 2026-09-22 실패 3건 중 2건이 Gemini 30초 타임아웃(`PLACE_AI_TIMEOUT_MS`), 재시도했으면 성공했을 건이다(실제로 9/23 재시도로 1건 성공). `PLACE_AI_FALLBACK_PROVIDER` 를 채우거나 같은 모델 1회 재시도를 넣는다.
- [ ] `failure_reason` 에 타임아웃·응답형식 오류 코드가 없어 UNKNOWN 으로 뭉뚱그려진다.

## 6. 장소 확정 키의 지역 토큰 (ADR 결정 8)

키는 검색 이름 + 지역이고, 지역은 게시물의 주소나 힌트에서 zone.json 의 `region_terms` 로 뽑는다. 광주는 2026-10-09 에 넣었고, 목록이 없는 zone 은 예전처럼 이름만 키로 돈다. 파싱 에이전트는 주소가 없고 캡션에 시, 군, 구 이름이 있으면 hint 에 그 이름을 그대로 적는다(PARSE_GUIDE 규칙 1).

- 같은 이름의 구가 zone 안팎 여러 도시에 있으면(중구, 동구, 서구, 남구, 북구, 강서구) 구 이름만 넣지 말고 "부산 중구", "울산 중구"처럼 도시와 묶어 넣는다. 도시 없이 "중구"만 적힌 게시물은 zone.json 의 `region_default_city`(부산 zone 은 "부산", 서울 zone 은 "서울")의 구로 본다. 해운대구, 마포구처럼 한 도시에만 있는 구는 그대로 넣는다(zonelib.region_of, in_region, 2026-10-10).
- [ ] 부산 zone.json 에 `region_terms` 넣기. 후보는 부산 16개 구군(중구, 서구, 동구, 영도구, 부산진구, 동래구, 남구, 북구, 해운대구, 사하구, 금정구, 강서구, 연제구, 수영구, 사상구, 기장군)과 양산, 김해, 창원, 울산이다. 부산과 경남은 zone 자체라 넣지 않는다.
- [ ] 서울 zone.json 에 `region_terms` 넣기. 후보는 서울 25개 구와 성남, 수원, 고양, 용인, 인천이다. 서울과 경기는 넣지 않는다.
- [ ] 넣은 뒤 첫 회차는 지역 붙은 키를 한 번 다시 조회한다(증분 회차 약 400건, 백필 약 1,800건). 그 뒤로는 새 키가 누적된다.
- [x] Supabase 동기화(2026-10-12, 사용자 요청): Supabase 는 Pro 플랜으로 풀렸고(저장소 한도 100GB, 사용 1.6GB, DB 114MB), 앱은 컷오버 전까지 1~2주 더 Supabase 를 쓴다(api-migration 세션). `scripts/db_seed_diff.mjs`(읽기 전용 대조)로 시드 파일과 운영 DB 시드 계정 행의 차이를 세고, `scripts/db_sync_changes.py` 로 변경 목록(zone 마다 sync_changes.json, sync_add_changes.json, sync_new_places.json)을 만들어 `fix_place_links.mjs` 와 `add_place_links.mjs` 로 넣었다. 바꾸기 148, 빼기 111, 덧붙이기 783, 새 장소 347곳(썸네일은 모두 시드 릴스 썸네일을 같이 써서 새로 올린 파일 없음)이고, 다시 대조해 시드 파일과 같음을 확인했다. 8월 19일에 따로 넣은 옛 시드 게시물 6개(v8 캐시, 시드 파일에 원래 없음)는 건드리지 않았고, 실사용자 캐시가 먼저 있어 시드 계정 행이 없는 게시물 18개는 그대로다. 실사용자 행은 건드리지 않았다.
- [x] 시드 캐시를 앱의 분석 버전으로 올림(2026-10-12): `save-instagram-reel` 이 2026-10-10 04:37 KST 에 PIPELINE_VERSION 11 로 재배포된 뒤 v10 시드 캐시가 한 번도 쓰이지 않아서, 배포한 러키에게 캐시 행 모양이 같다는 확인을 받고(사용자 전달) `scripts/bump_seed_pipeline.mjs --from 10 --to 11 --turn-on` 으로 시드 캐시 13,474개를 v11 로 올렸다. 같은 게시물의 v10 파이프라인 캐시와 겹쳐 꺼 두었던 2개(DSW2pMuEhZA, DU-AnaaAA39)도 v11 에서 켰다. 지금 시드 캐시는 v11 켜짐 13,324개(모두 장소 있음), 꺼짐 150개(장소 없음), 옛 v8 6개다. 앱의 PIPELINE_VERSION 이 다시 바뀌면 배포한 사람에게 캐시 행 모양을 확인한 뒤 같은 스크립트로 올린다.
- [x] (Supabase 를 닫을 때) 썸네일 복사본 정리: `dedup_place_thumbs.mjs` 로 place-thumbnails/seed/(약 0.68GB)를 지우려고 미뤄 뒀는데, 2026-10-25 에 사용자가 Supabase Storage 의 place-thumbnails 버킷을 통째로 지워서(24,355개, 1,627MB) 남은 일이 없다(api-migration 이 전함).
- 운영 RDS 의 시드는 Supabase 를 거치지 않고 data-migration 이 로컬 시드 파일에서 넣는다(시드 계정 행은 이관하지 않음). 출시 전에는 data-migration 이 Supabase 를 읽는 동안("내보내기 시작"과 "내보내기 끝" 알림 사이) Supabase 쓰기를 멈췄고, 출시 뒤(2026-10-19 부터)에는 Supabase 를 읽지도 쓰지도 않는다(RUNBOOK 6).
- [x] 격자형 목록 이미지의 OCR 칸 어긋남: 부산 OCR 목록 게시물 135개를 이미지로 다시 읽어 바꾸기 21, 빼기 30, 덧붙이기 388 을 시드 파일에 반영했고(운영 DB 대기), PARSE_GUIDE 8번과 RUNBOOK 3단계에 칸 위치로 짝짓는 규칙을 넣었다(2026-10-10).
- [x] 캡션 주소 거리 점검(2026-10-10): 캡션 주소에서 300m 넘게 떨어진 연결 275개(광주 164, 부산 83, 서울 28)를 판정해 바꾸기 74, 덧붙이기 5, 빼기 27 을 시드 파일에 반영했고, 지역 낱말 때문에 놓친 이름 123묶음에서 게시물 연결 91개를 덧붙였다. 군자 시드의 음식점이 아닌 5곳(연결 6개)도 뺐다(sprint2 세션을 거친 사용자 결정, 운영 Supabase 의 군자 행은 그대로). 확정 규칙에 캡션 주소 거리 막이(`far:`)와 주소별 확정(`by_address`)을 넣었다.
- [x] 네이버로 확인할 31건(`zones/_review/NAVER_CHECK.md`, 2026-10-12): 네이버 검색 API(NAVER API HUB, 키는 `seed/.env.local` 의 `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`)로 확인했다. 바뀐 건은 꽃달다 연결 하나를 뺀 것뿐이고, 다시 확인한 14건은 모두 앞선 판정이 맞았다. 크롬 확장은 naver.com 을 막으므로 네이버는 `scripts/naver_search.py` 로만 본다.
- [x] 사람 판정 10건(2026-10-12, `zones/_review/HUMAN_REVIEW.md`): 그대로 둠 4(으뜸브루어스, 삼희불낙 상무본점, 꼬케키, 하루쿠키하나), 다시 붙임 2(담미옥, 베르크로스터스), 폐업으로 뺌 2(중앙동갈비 게시물 10개, 샤브온당 광주충장로점), 비워 둠 1(몬스터치즈랩, 카카오에 없는 가게를 카페 시랑으로 대신하지 않음)이다. 신안왕새우직판장은 카카오에 왕새우랑굴이랑(1747591427)으로 등록된 주월동 가게라서, 장소가 없어 빠져 있던 두 게시물을 되살려 붙였다(`apply_manual_fixes.py` 가 git 기록에서 게시물 줄을 되살린다). 두 게시물의 표지는 data-migration 이 `yeogidam/prod/instagram-thumbnails/` 에 올렸다(2026-10-12).

## 컷오버(Supabase → RDS)

- 이관은 `woowa-prototype/data-migration/` 에서 한다. 별도 git 프로젝트이고 data-migration 세션이 맡으며, 바깥 저장소는 `.git/info/exclude` 로 이 폴더를 무시한다. 이관은 `seed/` 를 읽기만 하고, 작업 규칙은 `data-migration/CLAUDE.md` 에 있다.
- [x] 2026-10-10 주소 거리 점검 뒤 시드 파일에 새로 붙은 장소 60곳(`zones/_review/places_added_after_photo_fetch_2.json`)의 대표 사진도 data-migration 이 받아 S3 에 올렸다. 59곳은 사진이 있고(이번에 받은 58곳과 앞서 받아 둔 1곳), 부산 뜨라레2(980091782)는 카카오에 대표 사진이 없어 컷오버 때 처음 연결된 게시물 표지를 쓴다. place-thumbnails 는 이제 9,898장이다. 2026-10-10 밤 PR #329 로 S3 객체가 `yeogidam/prod/` 아래로 옮겨져 장소 사진은 `yeogidam/prod/place-thumbnails/`, 게시물 표지 13,770장은 `yeogidam/prod/instagram-thumbnails/` 에 있다. 사람 판정과 네이버 확인(2026-10-12 완료)에서는 사진을 새로 받을 장소가 생기지 않아 더 보낼 목록이 없다.
- [x] 컷오버 날 이관이 `zones/*/rounds/*/seed_data.json` 을 전부 다시 읽고 seed 커밋 해시와 파일별 sha256 을 남긴다. 그래서 컷오버 직전에 seed 작업 트리를 커밋해 둔다. 2026-10-19 에 data-migration 이 seed 0c01768 기준으로 마지막 보충 실행(batch 6, final=1)을 마쳤다.
- [x] 이관이 대표 사진을 받은 뒤 시드 파일에 새로 붙은 장소 165곳(`zones/_review/places_added_after_photo_fetch.json`)의 대표 사진도 받아 S3 에 올렸다(2026-10-10). 160곳은 받았고, 5곳은 카카오에 대표 사진이 없어서 컷오버 때 처음 연결된 게시물 표지를 쓰며, place-thumbnails 는 이제 9,840장이다. 그 뒤 사진을 새로 받을 장소는 주소 거리 점검의 60곳이 마지막이었다(사람 판정과 네이버 확인은 2026-10-12 완료).
- Spring 에는 시드 계정 행(reels, saved_places, reel_places 등)을 옮기지 않는다. 시드 게시물은 `source_type=SEEDED` 게시물과 media_places, places 로만 들어간다.
- [x] 꺼 둔 시드 릴스(`zones/_review/DISABLED_REELS.md`, 운영 DB 에서 `cacheable = false`)는 이관에서 옮기지 않는다(2026-10-10 data-migration 결정). 시드 파일에 없고 실사용자 공유도 없으며, SEEDED 게시물은 스키마상 SUCCEEDED 여야 해서 장소 없는 SEEDED 게시물을 둘 수 없다. 컷오버 뒤 누가 공유하면 Spring 파이프라인이 새로 분석한다.
- [x] S3 썸네일을 WebP 로 바꿨다(2026-10-15). 사용자 지시로 data-migration 이 컷오버 전에 앞당겨 했다. 10월 10일 JPEG 를 만든 것과 같은 원본에서 cwebp 품질 75 로 23,599장(시드 표지 13,342장, 실사용자 표지 359장, 카카오 장소 사진 9,898장)을 만들어 `yeogidam/prod/place-thumbnails/{kakao_place_id}.webp` 와 `yeogidam/prod/instagram-thumbnails/{shortcode}.webp` 에 올렸다. 공개 주소를 모두 열어 200 과 image/webp 와 크기 일치를 확인했고, seed-data 도 표본 8개를 다시 열어 봤다. 해상도는 JPEG 와 같고 합계는 1,061MB 에서 705MB 로 34% 줄었으며, 표본 240장을 무손실 기준과 비교한 SSIM 은 JPEG 보다 조금 높았다. 카카오 사진은 다시 받지 않았는데, 지금 JPEG 도 같은 카카오 원본(C800x400.q50)을 한 번 더 인코딩해 만든 것이라 조건이 같기 때문이다. 이관은 처음부터 .webp 키로 RDS 에 넣어 키를 나중에 바꿀 일이 없고, 실행 날 보충하는 사진도 WebP 로 만든다. 10월 10일 JPEG 23,670개와 운영 온보딩 SQL 6행의 .jpg 키는 그대로 둔다. Supabase 에는 하지 않는다(Pro 플랜, 곧 종료).
- [ ] (컷오버 전, FE) 안드로이드와 iOS 실제 기기에서 .webp 썸네일이 뜨는지 확인한다. 이관이 처음부터 .webp 키를 넣으므로 컷오버 전에 끝내야 한다. infra 는 안드로이드의 React Native 기본 Image 에 Fresco WebP 모듈이 필요할 수 있다고 봤다.
- [ ] (BE) Spring 이 새로 만드는 썸네일(카카오 장소 사진, 게시물 표지)도 WebP 로 만든다. JDK ImageIO 에는 WebP 인코더가 없어서 운영 서버(arm64, t4g)에서 도는 libwebp 라이브러리가 필요하고, 라이브러리를 붙이기 전까지는 컷오버 뒤에 새로 생기는 썸네일이 .jpg 라서 두 형식이 섞인다. ImageIO 는 WebP 와 AVIF 를 읽지도 못해서 지금도 원본이 그런 형식으로 오면 줄이지 않고 그대로 저장한다. WebP 원본이면 카카오 사진의 긴 변 400px 검사도 건너뛰고(infra 확인), 썸네일 다운로드 요청의 Accept 에 image/avif 가 들어 있어 AVIF 로 받을 수도 있다(api-migration 확인). 두 문제를 컷오버 전에 고칠지는 사용자가 정한다.
- [ ] (나중에) 옛 .jpg 를 지운다면 먼저 `Backend/src/main/resources/data-onboarding.sql` 의 .jpg 키 6개(게시물 표지 1개, 장소 5개)를 .webp 로 바꾼다. 공용 버킷(techcourse-project-2026)이라 수명 주기 규칙은 쓰지 않고 운영 서버의 ec2-project 역할로 지운다. 사람 IAM 계정에는 지울 권한이 없다(infra 확인).
- [x] 실사용자 공유가 실패한 게시물 115개(data-migration 목록, 시드 계정과 시드 shortcode 제외, 게시물마다 마지막 공유 기준)를 시드 규칙으로 추출해 `zones/_usershare/seed_data.json` 에 두었다(2026-10-16, 사용자 결정). 성공 77, 제외 38(먹고 마시는 가게 없음 19, 인스타에서 열리지 않음 17, 카카오 확정 못 함 2), 장소 350곳이다(2026-10-17 사용자 결정으로 카카오 분류가 음식점이 아닌 떡집 4곳과 조일호를 더함). data-migration 이 시드처럼 SEEDED, extraction_version 0 으로 옮기고 공유한 사용자의 공유를 성공으로 바꾼다. 운영 Supabase 에는 쓰지 않았다(`zones/_usershare/README.md`). 2026-10-19 에 data-migration 이 넘긴 실패 게시물 3개(1.1.x 분석이 음식점만 받아 실패한 국내 장소 게시물)를 사용자 결정으로 카카오 분류와 상관없이 더해 대상 118개, 성공 80, 장소 354곳이 됐다(샤또드설곡, 갤러리아백화점 WEST점과 EAST점, 더마구). 운영 RDS 에는 batch 7 로 들어갔다(07:17 UTC, 검증 33개 통과).
- [x] 실사용자 공유에서 운영 Supabase 가 장소를 일부만 찾은 게시물 35개(data-migration 목록)를 시드 규칙으로 다시 분석해 `zones/_userpartial/seed_data.json` 에 두었다(2026-10-17, 사용자 결정 5-1). 29개를 다시 분석해 새 장소 40곳(게시물 18개)을 찾았고, 끝내 못 찾은 가게 10곳은 이유와 함께 적었으며, 인스타에서 열리지 않은 6개는 Supabase 장소만 두었다. Supabase 장소 199곳은 모두 남기되 감사가 시드 규칙으로 틀렸다고 본 19곳은 disputed 에 따로 적었다(`zones/_userpartial/README.md`).
- [x] 실사용자 공유 결과(`_usershare`, `_userpartial`)를 앱 2.0.0 기준(장소 유형 제한 없음)으로 다시 봐서, 먹고 마시는 가게만 뽑던 규칙 때문에 빠진 장소를 더했다(2026-10-19, 사용자 결정). `_usershare` 는 장소 32곳을 넣어 성공 83, 장소 386곳이 됐고(제외였던 서울 도서관 모음, 네일숍 모음, 이호테우 해변 포차가 성공), `_userpartial` 은 19곳을 넣고 예전 감사의 비음식 판정 5곳을 맞다고 바꿔 장소 254곳이 됐다. 이미 넣은 장소는 빼지 않았다(`scripts/appstd_resolve.py`, 두 README 의 2026-10-19 절). 운영 RDS 에는 data-migration 이 사용자 확인을 받아 batch 8 로 넣었다(2026-10-19 08:10 UTC, 검증 33개 통과, 새 장소 46곳, 회원 11명에게 보관 53건과 연결 72건).
- [x] 실사용자 공유 재분석 결과(`_usershare`, `_userpartial`)를 운영 Supabase 에도 반영해 운영 RDS 와 같게 맞췄다(2026-10-17 13:32 UTC, 사용자 결정으로 CLAUDE.md 의 실사용자 행 규칙에 대한 예외다). data-migration 이 운영 RDS 보정 뒤 만든 차이 목록(`data-migration/work/supabase_sync/20261017T132433Z`, 회원 id 가 있어 work/ 밖으로 옮기지 않는다)을 `scripts/supabase_sync_rds.mjs` 로 썼다. 공유 144개를 완료로 바꾸고, 보관 407개, 연결 678개, 장소 304곳을 넣고, 옛 윤숲 보관 15개를 후르츠산도점으로 정리하고, 대표 사진이 빈 공유 2개에 S3 표지를 넣었다. 쓴 뒤 검증에서 빠지거나 다른 행은 0이었다.
- [x] 출시 뒤 시드 적재 순서를 RUNBOOK 6번에 적었다(2026-10-19, 사용자 지시를 data-migration 이 전함). seed-data 가 커밋하고 바뀐 게시물과 장소를 알리면 data-migration 이 S3 사진을 올리고 시드만 새로 읽는 보충 실행(final=1)으로 운영 RDS 에 넣으며, Supabase 는 읽지도 쓰지도 않는다. 새 회차는 커밋하는 날 round.json 의 loaded_at 을 넣는다.
- [x] 운영 RDS 실패 게시물 추출(2026-10-26, 사용자 요청): 운영 `media` 의 실패 게시물 59개 중 `_usershare` 에서 다루지 않은 24개와, 로그아웃 페이지가 열리지 않아 뺐던 17개를 앱 2.0.0 기준으로 추출해 `zones/_rdsfailed/seed_data.json` 에 두었다. 41개 중 22개가 성공했고 장소는 59곳(시드 파일 어디에도 없는 곳 47곳)이며, 요청한 24개에서는 7개만 성공하고 나머지 17개는 해외, 장소 없음, 폐업이라 서버의 실패 판단이 맞았다. 로그아웃 페이지가 열리지 않던 17개는 로그인한 크롬에서 16개가 열려 15개가 성공했다. 원래 실패 사유는 targets.tsv 와 결과의 `app_failure_reason` 에 남겼다. 공유한 회원의 공유도 성공으로 바꾸고 보관함에 장소를 넣기로 사용자가 정했고, data-migration 이 운영에 이미 있는 실패 게시물을 시드 결과로 바꾸는 단계를 만들어 운영 RDS 에 넣었다(2026-10-26 batch 9, 검증 38개 통과, 공유 33건 성공, 회원 9명에게 보관 64곳, `zones/_rdsfailed/README.md`).
- [x] 잘못 붙은 Supabase 장소 5곳 빼기(2026-10-26 사용자 결정): `_userpartial` 에서 1.1.x 앱이 붙인 구미 루체, 창원 오데뜨과자점(해외 박물관 카페 모음), 롯데호텔부산 도림, 김천 오롯이, 미쁘동 연남2호점을 kakao_place_ids 에서 빼고 removed_place_ids 에 적었다(`data/remove_decisions.json`). data-migration 이 운영 RDS 에서 게시물의 장소 5, 공유 연결 2, 보관 2를 지우고 DedubjHk7Le 게시물과 공유를 PLACE_NOT_EXTRACTED 실패로 바꿨다(2026-10-26 batch 9).
- [x] 게시물은 성공인데 회원 공유만 실패로 남은 3건 고치기(2026-10-26 사용자 결정): 다른 회원의 공유로 게시물이 나중에 성공해도 앱은 먼저 실패한 공유를 고치지 않아서, 같은 회원의 성공 공유가 없는 실패 공유 3건이 남아 있었다. data-migration 이 공유를 성공으로 바꾸고 회원 2명의 보관함에 15곳과 연결 17건을 넣었다(batch 10, 검증 38개 통과). 같은 회원의 성공 공유가 있는 53건은 이력으로 두었다. 다음부터 실패 게시물을 점검할 때 `zones/_review/FAILED_POSTS.md` 의 조회문 두 개를 함께 돌린다.
- [x] 운영 RDS 실패 게시물 10-29 회차(2026-10-29, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): `zones/_review/FAILED_POSTS.md` 의 기준 시각(2026-10-26 04:23:47 UTC) 뒤에 마지막 공유가 들어온 실패 게시물 8개(모두 B_spring)를 10-26 과 같은 방법으로 추출해 `zones/_rdsfailed` 에 이어 붙였다. 4개가 성공해 장소 4곳(산리지 성수점, 설우정가든, 오내찜 평택고덕점, 텍사스바베큐 파이어우드 평택)을 찾았고, 문 닫은 가게, 꽃 사진, 집 요리 레시피, 기간 한정 팝업 모음 4개는 뺐다. data-migration 이 정콩 승인을 받아 운영에 넣었고(2026-10-29 batch 11, 검증 38개 통과, 공유 4건 성공, 회원 2명에게 보관 4곳), FAILED_POSTS 기준 시각을 2026-10-28 14:12:21 UTC 로 옮기고 빠진 4개의 이유를 적었다(`zones/_rdsfailed/README.md`).
- [x] 운영 RDS 실패 게시물 10-31 회차(2026-10-31, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): PROCESSING_FAILED 로 실패한 DfEwP0iAQF8 은 캡션 단계 Gemini 호출이 400 too_many_tool_calls 로 거절된 경우였다. 다시 뽑아 온오쿠리(979382691)를 `zones/_rdsfailed` 에 이어 붙였고, 정콩이 SSM 으로 data-migration 의 batch 12 를 돌려 운영에 넣었다(`zones/_rdsfailed/README.md`). 10-29 뒤 새로 실패한 6개는 다시 뽑을지 정콩이 정한다.
- [x] 운영 RDS 실패 게시물 11-01 회차(2026-11-01, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): 10-28 기준 시각 뒤 새로 실패한 6개를 추출해 DSHfMZFiQCY(홍대, 연남동 실내 데이트 모음)에서 장소 14곳을 찾았고(도토리캐리커쳐 연남본점은 정콩 결정으로 넣음), 문 닫은 가게 2개와 장소가 없는 영상과 사진 3개는 뺐다(`zones/_rdsfailed/README.md`). 정콩이 SSM 으로 data-migration 의 batch 13 을 돌려 운영에 넣었고(보관 11곳, 연결 14건), FAILED_POSTS 를 47개로 늘리고 기준 시각을 2026-10-31 06:08:07 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-03 회차(2026-11-03, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): 10-31 기준 시각 뒤 새로 실패한 10개를 추출해 아롱이네(평택 통복시장), 부안수산(노량진수산시장), 더휴엠(광주 첨단 스파) 3곳을 찾았고, 이름이 나오지 않는 숙소 영상 3개, 오사카 숙소 2개, AI 소식 카드뉴스, 에폭시 테이블 영상은 뺐다(`zones/_rdsfailed/README.md`, seed 0d52084). data-migration 이 정콩 확인 뒤 batch 14 로 운영에 넣었고(보관 3곳, 연결 3건), FAILED_POSTS 를 54개로 늘리고 기준 시각을 2026-11-03 05:02:13 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-03-2 회차(2026-11-03, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 14 뒤 새로 실패한 1개(De6l8a2GDl-)를 추출해 수원 행궁동 카페 키(1472897233)를 찾았다(`zones/_rdsfailed/README.md`, seed b27a9b9). 카카오에는 한 글자 상호 「키」로 등록되어 있어서, 운영 서버는 해시태그 그대로 「카페키」를 찾다가 못 맞춘 것으로 본다. data-migration 이 정콩 지시로 batch 15 로 운영에 넣었고(보관 1곳, 연결 1건), 빠진 게시물이 없어 FAILED_POSTS 는 54개 그대로 두고 기준 시각을 2026-11-03 07:44:36 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-04 회차(2026-11-04, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 15 뒤 새로 실패한 1개(DfTY0IhhRwm)를 추출해 성수동에 새로 연 카페 팀홀튼 밴프타운성수점(720425122)을 찾았다(`zones/_rdsfailed/README.md`, seed 4a6e747). 지금은 카카오 검색 API 가 캡션 이름 그대로 팀홀튼 밴프타운성수점을 돌려주고 카카오의 장소 정보가 공유 1시간 11분 뒤에 갱신되어서, 운영 서버가 찾을 때는 카카오에 팀홀튼 이름이 아직 없었다고 본다. data-migration 이 정콩 확인 뒤 batch 16 으로 운영에 넣었고(보관 1곳, 연결 1건), 빠진 게시물이 없어 FAILED_POSTS 는 54개 그대로 두고 기준 시각을 2026-11-04 05:37:43 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-05 회차(2026-11-05, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 16 뒤 새로 실패한 5개를 추출해 남해 창선면 풀빌라 「남해 프라이빗 풀빌라 담해」(905363169)를 찾았고, 대만 타이베이 게시물 3개(해외)와 장소 이름이 없는 인도네시아어 갯가재 영상 1개는 뺐다(`zones/_rdsfailed/README.md`, seed f1c08e6). 담해는 카카오 검색 API 에 없고 카카오맵 웹에만 있어서 운영 서버가 못 맞춘 것으로 본다. data-migration 이 정콩 확인 뒤 batch 17 로 운영에 넣었고(보관 1곳, 연결 1건), FAILED_POSTS 를 58개로 늘리고 기준 시각을 2026-11-05 06:53:58 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-06 회차(2026-11-06, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 17 뒤 새로 실패한 5개를 추출해 대전 관저동 수제버거 가게 「투웨이」(1800605798, 투웨이버거 관저점)를 찾았고, 대만 신베이시 게시물 1개와 일본 후쿠오카 게시물 1개(해외), 장소 이름이 없는 앱 소개 영상과 개발자 밈 영상 2개는 뺐다(`zones/_rdsfailed/README.md`, seed 8746253). 투웨이는 카카오 검색 API 에 없고 카카오맵 웹에만 있어서 운영 서버가 못 맞춘 것으로 본다. data-migration 이 정콩 확인 뒤 batch 18 로 운영에 넣었고(보관 1곳, 연결 1건), FAILED_POSTS 를 62개로 늘리고 기준 시각을 2026-11-05 23:39:27 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-06-2 회차(2026-11-06, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 18 뒤 새로 실패한 1개를 추출해 부산 전포동 중식 면 가게 「누들스트릿」(1217489016)을 찾았다(`zones/_rdsfailed/README.md`, seed e08b57b). 누들스트릿은 카카오 검색 API 에 없고 카카오맵 웹에만 있어서 운영 서버가 못 맞춘 것으로 본다. data-migration 이 정콩 확인 뒤 batch 19 로 운영에 넣었고(보관 1곳, 연결 1건), FAILED_POSTS 는 62개 그대로이며 기준 시각을 2026-11-06 07:48:18 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-06-3 회차(2026-11-06, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 19 뒤 새로 실패한 1개를 추출해 서울 용산구 한강로3가 고깃집 「태용불고기용산」(1599557691)을 찾았다(`zones/_rdsfailed/README.md`, seed 4f27d88). 태용불고기는 2026-03 에 문을 연 가게인데도 카카오 검색 API 에 없고 카카오맵 웹에만 있어서 운영 서버가 못 맞춘 것으로 본다. data-migration 이 정콩 확인 뒤 batch 20 으로 운영에 넣었고(보관 1곳, 연결 1건), FAILED_POSTS 는 62개 그대로이며 기준 시각을 2026-11-06 10:21:05 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-06-4 회차(2026-11-06, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 20 뒤 새로 실패한 1개를 추출했다(`zones/_rdsfailed/README.md`, seed 5f733e5). 프랜차이즈 유미카츠의 새 메뉴 홍보 글이 「구매 가능한 매장」 12곳을 적었고, 사용자가 적힌 지점을 모두 넣기로 정해서 카카오에서 찾은 11곳(유미카츠 개포점 1644229339 외 10곳)을 붙였으며 오산동점은 어느 지점인지 정하지 못해 뺐다. data-migration 이 정콩 확인 뒤 batch 21 로 운영에 넣었고(새 장소 10곳, 보관 11곳, 연결 11건), FAILED_POSTS 는 62개 그대로이며 기준 시각을 2026-11-06 12:38:04 UTC 로 옮겼다. 그 뒤 12:48:57 UTC 에 16881(DfZXbXmHSDq)이 새로 실패해서, 정콩이 정하면 다음 회차로 다룬다.
- [x] 운영 RDS 실패 게시물 11-06-5 회차(2026-11-06, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): batch 21 뒤 새로 실패한 16881(DfZXbXmHSDq)을 받아 사이드 프로젝트 커뮤니티 SYDE 의 블로그 홍보 글이고 장소가 없는 것을 확인했다(`zones/_rdsfailed/README.md`). 정콩이 운영에 넣지 않기로 해서 batch 없이 excluded.json 과 FAILED_POSTS 에 「장소가 없는 글」로 적었고, FAILED_POSTS 는 63개가 되었으며 기준 시각을 2026-11-06 12:48:57 UTC 로 옮겼다.
- [x] V6 영업시간과 메뉴(2026-11-07 정콩 결정, data-migration 이 전함): 다음 `_rdsfailed` 회차부터 게시물의 캡션과 영상에 나온 영업시간과 메뉴를 `seed_data.json` 장소 항목의 `opening_hours`, `menus`(조회 API PR #610 형식)로 적도록 `scripts/usershare_build.py` 와 `PARSE_GUIDE.md` 13번, `zones/_rdsfailed/README.md` 를 고쳤다. 지난 회차 장소에는 두 키를 만들지 않았고, data-migration 은 V6 이 운영에 들어간 뒤 `make_batch.py` 로 새 장소에 넣는다.
- [x] 운영 RDS 실패 게시물 11-09 회차(2026-11-09, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): 기준 시각 뒤 새로 실패한 4개를 추출했다(`zones/_rdsfailed/README.md`, seed e5ce183, 423dcd9). 홍대 한국식 중화요리 가게 「서담헌」(561283453)과, 망원 나들이 영상이 목록으로 적은 깃시리(1043068736), 올웨이즈어거스트(879138848), 메종 키티버니포니 합정(1958048471), 오무스(665788882), 뽀요베리(1158460117), 망원한강공원(8126939), 한강버스 망원선착장(234611728, 정콩 결정으로 더함)을 붙였고, 칭다오 맛집 모음(해외)과 가게 이름을 적지 않은 인천 방어회 영상은 뺐다. 정콩 결정으로 이번 회차에는 영업시간과 메뉴를 적지 않았다. data-migration 이 정콩 확인 뒤 batch 22 로 운영에 넣었고(새 장소 5곳, 보관 8곳, 연결 8건), FAILED_POSTS 는 65개가 되었으며 기준 시각을 2026-11-08 16:03:07 UTC 로 옮겼다.
- [x] 운영 RDS 실패 게시물 11-09-2 회차(2026-11-09, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): 기준 시각 뒤 새로 실패한 2개를 추출했다(`zones/_rdsfailed/README.md`, seed f9788c2). 대전 봉명동 코스 요리 가게 「킹랩73」(792204847)을 붙이고 카카오맵 상세에서 읽은 영업시간(매일 17:00~22:00)을 적었으며, 장소 이름이 없는 약사 인터뷰 캐러셀은 뺐다. 킹랩73 은 카카오 검색 API 에 없고 카카오맵 웹에만 있어서 운영 서버가 못 맞춘 것으로 본다. data-migration 이 정콩 확인 뒤 batch 23 으로 넣었고(새 장소 1곳, 영업시간 함께), FAILED_POSTS 는 66개가 되었으며 기준 시각을 2026-11-09 10:24:44 UTC 로 옮겼다.
- [x] 운영 장소 영업시간과 메뉴 채우기(2026-11-09, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): 정콩과 페어가 나눈 우리 몫 place_id 10291~17769 의 1,282곳 가운데 1,177곳의 값을 카카오맵 상세를 먼저 쓰고 빈 칸은 연결 게시물 캡션으로 채워 `zones/_placeinfo/place_info_20261109.json` 에 적었다(영업시간 1,155곳, 메뉴 940곳). data-migration 이 정콩 확인 뒤 batch 24 로 넣었고(2026-11-09 11:09:27 UTC, 빈 칸만 채움, 다시 읽은 값이 파일과 같음), 게시물에 잘못 붙은 것으로 보이는 연결 11개는 `zones/_placeinfo/README.md` 에 적어 넘겼으며 뺄지는 정콩이 정한다.
- [x] 잘못 붙은 연결 11개의 옳은 가게 찾기(2026-11-09, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): 9개는 캡션이 소개한 가게를 카카오에서 찾아 영업시간과 메뉴까지 적었고, 2개(누데이크 성수이로 매장, 우미노식탁 사당 매장)는 문을 닫은 것으로 보여 null 로 두었다(`zones/_placeinfo/wrong_links_20261109.json`). data-migration 이 정콩 확인 뒤 relink_20261109 로 바꿨고(2026-11-09 11:35:48 UTC, 새 장소 8곳, 몽탄은 운영에 있던 place 6201), 장소가 남지 않은 CyIGincSOL8 이 실패로 바뀌어 FAILED_POSTS 는 67개가 되었다.
- [x] 더 찾은 잘못 붙은 연결 2개의 옳은 가게 찾기(2026-11-09, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): Da-cXW8BegI 의 「용산삼계탕」 칸은 용산삼계탕(12642629), 「용산막창」 칸은 용산막창(171581695)으로 영업시간과 메뉴까지 `zones/_placeinfo/wrong_links_20261109-2.json` 에 적었다. data-migration 이 정콩 확인 뒤 relink_20261109_2 로 바꿨다(2026-11-09 11:41:15 UTC, 용산삼계탕은 새 place 17787, 용산막창은 운영에 있던 place 3927).
- [x] 게시물과 장소 연결 감사(2026-11-09, 정콩 지시를 data-migration 이 전했고 사용자가 seed-data 세션에서 허락): 회원 공유에서 앱이 뽑은 게시물 723개의 연결 2,244건 가운데 1,516건은 맞고, 65건은 다른 가게가 붙어 42건은 옳은 가게를 찾고 4건은 옳은 가게가 이미 붙어 있으며 19건은 못 찾았다(`zones/_linkaudit/wrong_links_20261109.json`). 지점을 가를 수 없는 29건과 캡션으로 확인 못 한 627건은 목록으로만 두었고, 다음 감사 기준은 media_places.id 34822 다. data-migration 이 정콩 확인 뒤 49건을 relink_linkaudit_20261109 로 넣었고(판단이 갈리는 16건은 보류), 장소가 남지 않은 2개가 실패로 바뀌어 FAILED_POSTS 는 69개가 되었다. 확실하지 않은 연결 656건은 사용자 지시로 사진까지 읽어 본다.
- Supabase 정리 상황(2026-10-25 와 2026-11-09, api-migration 이 전함): 2026-10-20 뒤로 Supabase 에 들어온 요청은 1.1.x 앱의 게시물 조회, 토큰 갱신, app-update-policy 호출을 합쳐 13건이고(마지막은 10-21 17:18 KST), 10-19 마지막 내보내기 뒤로 DB 와 Storage 에 새로 쓰인 데이터는 없다. 사용자가 10-25 에 Storage 의 place-thumbnails 버킷을 지웠고 DB 덤프는 남기지 않기로 했다. 2026-11-09 에 Supabase 운영 프로젝트와 개발 프로젝트가 삭제되어(같은 날 seed-data 가 운영 프로젝트 주소의 DNS 가 없는 것을 확인) Supabase 를 읽거나 쓰는 스크립트(`seed_loader_v10.mjs`, `db_seed_diff.mjs`, `shared_authors.py` 등)는 더 돌지 않는다. 같은 공유 데이터는 운영 RDS 에 있으므로 회차에 필요하면 data-migration 에 운영 조회를 부탁하고, 운영 조회는 정콩 승인을 받은 뒤 읽기 전용으로만 한다. 시드를 운영 RDS 에 넣는 data-migration 의 보충 실행은 10-19 내보내기(`--supabase-from 20261019T070246Z`)를 읽으므로 Supabase 프로젝트가 없어진 뒤에도 돌아간다.

