# 시드 현황 (2026-10-12 기준, scripts/status.py 가 생성)

zone 이 늘면 zones.csv 에 한 줄 추가하고 zones/<zone_id>/ 를 만든다. 숫자는 로컬 산출물(accounts.csv, rounds/*/seed_data.json) 기준이며 운영 DB 검증은 RUNBOOK 의 SQL 로 한다.

| zone | 이름 | 상태 | 방식 | 계정 | 적재완료 | 대기 | 시드 릴스 | 시드 장소 | 회차 | 마지막 수집 | 마지막 적재 | 다음 갱신 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gunja | 서울 군자역 | archived | keyword | 0 | 0 | 0 | 110 | 160 | 1 | 2026-09-02 | 2026-09-02 |  |
| gwangju | 광주·전남 | active | account | 48 | 42 | 6 | 8489 | 4046 | 6 | 2026-10-06 | 2026-10-06 | 2026-10-13 |
| busan | 부산·경남동부 | active | account | 187 | 9 | 178 | 2566 | 3701 | 3 | 2026-10-06 | 2026-10-06 | 2026-10-13 |
| seoul | 서울 수도권 | active | account | 130 | 8 | 122 | 2178 | 1562 | 1 | 2026-10-07 | 2026-10-07 | 2026-10-14 |
| **합계** | | | | 365 | 59 | 306 | 13,343 | 9,431 (zone 간 중복 제거) | | | | |

꺼 둔 시드 릴스(운영 DB 에서 분석 결과 cacheable = false, seed_data.json 에는 없음): busan 22(+DB 반영 대기 16), gwangju 56(+DB 반영 대기 56), seoul 0(+DB 반영 대기 4). 목록과 이유는 zones/_review/DISABLED_REELS.md.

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
| 01-shared-1 | 서울 1차: 실사용자 공유 이력이 가장 많은 8개 계정 백필(12개월) | 2026-10-07 | 2026-10-07 | 2,178 | 1,562 |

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
- Supabase 상태(2026-10-10): 저장 용량 초과(`exceed_storage_size_quota`, 무료 플랜 1GB 한도에 사용 1.6GB)로 REST, Storage 공개 주소, 업로드가 모두 402 를 돌려준다. 운영 1.1.0 앱의 썸네일도 같은 주소라 지금 내려오지 않는다. Pro 결제 여부는 팀이 논의 중이다.
- 운영 DB 는 Supabase 가 아니라 RDS 로 옮겨 가므로, 2026-10-10 에 시드 파일에만 반영한 정정(사람 판정, 목록 게시물 점검, 위치 태그 점검, 못 찾은 이름 다시 찾기, 카카오에서 사라진 장소)은 Supabase 에 넣지 않고 컷오버 때 이관이 seed_data.json 을 읽어 RDS 에 넣는다(2026-10-10 사용자 결정, data-migration 세션에 알림). 아래 목록은 컷오버 전에 Supabase 를 다시 써야 할 때만 쓴다.
- [ ] (Supabase 를 다시 쓸 때만) 막힘이 풀리면 운영 DB 에 넣기(2026-10-10 대기분, seed/ 에서 `set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co` 후 차례대로, 각 단계는 --dry-run 을 먼저 본다).
  1. `node scripts/fix_place_links.mjs --zone gwangju --changes human_changes.json --places human_new_places.json --log human_fix_log.json`, busan 도 같은 명령.
  2. `node scripts/fix_place_links.mjs --zone busan --changes listaudit_changes.json --places listaudit_new_places.json --log listaudit_fix_log.json`
  3. `node scripts/add_place_links.mjs --zone busan --changes listaudit_add_changes.json --places listaudit_new_places.json --log listaudit_add_fix_log.json`
  3-1. 위치 태그 점검(부산): `node scripts/fix_place_links.mjs --zone busan --changes tagcheck_changes.json --places tagcheck_new_places.json --log tagcheck_fix_log.json`
  3-2. 못 찾은 이름 다시 찾기(광주, 부산, 서울): `node scripts/add_place_links.mjs --zone <zone> --changes unres_add_changes.json --places unres_new_places.json --log unres_add_fix_log.json`
  3-3. 카카오에서 사라진 장소(광주, 부산): `node scripts/fix_place_links.mjs --zone <zone> --changes kakao404_changes.json --places kakao404_new_places.json --log kakao404_fix_log.json`
  3-4. 캡션 주소 거리 점검(광주, 부산, 서울)과 정가네(광주): `node scripts/fix_place_links.mjs --zone <zone> --changes addrcheck_changes.json --places addrcheck_new_places.json --log addrcheck_fix_log.json` 뒤에 `add_place_links.mjs --changes addrcheck_add_changes.json`, 광주는 `misc_changes.json` 도 같은 방법으로 넣는다.
  3-5. 지역 낱말 때문에 놓친 이름(광주, 부산)과 허브원(광주): `node scripts/add_place_links.mjs --zone <zone> --changes unres2_add_changes.json --places unres2_new_places.json --log unres2_add_fix_log.json`, 광주는 `golden2_add_changes.json` 도 넣는다. 군자 시드의 음식점 아닌 5곳은 운영 DB 에서 지우지 않는다.
  4. 새 장소 썸네일(Supabase 1.1.0 앱용, 이관은 Supabase Storage 를 쓰지 않는다): `node scripts/fill_place_thumbs.mjs --zone <zone> --ids <새 장소 카카오 ID>`(이제 릴스 썸네일 주소를 같이 쓴다).
  5. 썸네일 복사본 정리(Supabase 1.1.0 앱용): `node scripts/dedup_place_thumbs.mjs --dry-run` 을 보고 `node scripts/dedup_place_thumbs.mjs`(약 0.71GB 줄어든다).
  6. RUNBOOK 의 검증 SQL 과 cacheable 점검(장소 없는 재사용 캐시 0, 장소 있는 꺼진 캐시는 파이프라인 캐시가 있는 2건뿐), 그리고 `python3 scripts/disabled_reels.py` 로 꺼 둔 릴스 목록을 다시 뽑는다(대기 5건이 꺼진다).
- [x] 격자형 목록 이미지의 OCR 칸 어긋남: 부산 OCR 목록 게시물 135개를 이미지로 다시 읽어 바꾸기 21, 빼기 30, 덧붙이기 388 을 시드 파일에 반영했고(운영 DB 대기), PARSE_GUIDE 8번과 RUNBOOK 3단계에 칸 위치로 짝짓는 규칙을 넣었다(2026-10-10).
- [x] 캡션 주소 거리 점검(2026-10-10): 캡션 주소에서 300m 넘게 떨어진 연결 275개(광주 164, 부산 83, 서울 28)를 판정해 바꾸기 74, 덧붙이기 5, 빼기 27 을 시드 파일에 반영했고, 지역 낱말 때문에 놓친 이름 123묶음에서 게시물 연결 91개를 덧붙였다. 군자 시드의 음식점이 아닌 5곳(연결 6개)도 뺐다(sprint2 세션을 거친 사용자 결정, 운영 Supabase 의 군자 행은 그대로). 확정 규칙에 캡션 주소 거리 막이(`far:`)와 주소별 확정(`by_address`)을 넣었다.
- [x] 네이버로 확인할 31건(`zones/_review/NAVER_CHECK.md`, 2026-10-12): 네이버 검색 API(NAVER API HUB, 키는 `seed/.env.local` 의 `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`)로 확인했다. 바뀐 건은 꽃달다 연결 하나를 뺀 것뿐이고, 다시 확인한 14건은 모두 앞선 판정이 맞았다. 크롬 확장은 naver.com 을 막으므로 네이버는 `scripts/naver_search.py` 로만 본다.
- [x] 사람 판정 10건(2026-10-12, `zones/_review/HUMAN_REVIEW.md`): 그대로 둠 4(으뜸브루어스, 삼희불낙 상무본점, 꼬케키, 하루쿠키하나), 다시 붙임 2(담미옥, 베르크로스터스), 폐업으로 뺌 2(중앙동갈비 게시물 10개, 샤브온당 광주충장로점), 비워 둠 1(몬스터치즈랩, 카카오에 없는 가게를 카페 시랑으로 대신하지 않음)이다. 신안왕새우직판장은 카카오에 왕새우랑굴이랑(1747591427)으로 등록된 주월동 가게라서, 장소가 없어 빠져 있던 두 게시물을 되살려 붙였다(`apply_manual_fixes.py` 가 git 기록에서 게시물 줄을 되살린다). 두 게시물의 표지는 data-migration 이 `yeogidam/prod/instagram-thumbnails/` 에 올렸다(2026-10-12).

## 컷오버(Supabase → RDS)

- 이관은 `woowa-prototype/data-migration/` 에서 한다. 별도 git 프로젝트이고 data-migration 세션이 맡으며, 바깥 저장소는 `.git/info/exclude` 로 이 폴더를 무시한다. 이관은 `seed/` 를 읽기만 하고, 작업 규칙은 `data-migration/CLAUDE.md` 에 있다.
- [x] 2026-10-10 주소 거리 점검 뒤 시드 파일에 새로 붙은 장소 60곳(`zones/_review/places_added_after_photo_fetch_2.json`)의 대표 사진도 data-migration 이 받아 S3 에 올렸다. 59곳은 사진이 있고(이번에 받은 58곳과 앞서 받아 둔 1곳), 부산 뜨라레2(980091782)는 카카오에 대표 사진이 없어 컷오버 때 처음 연결된 게시물 표지를 쓴다. place-thumbnails 는 이제 9,898장이다. 2026-10-10 밤 PR #329 로 S3 객체가 `yeogidam/prod/` 아래로 옮겨져 장소 사진은 `yeogidam/prod/place-thumbnails/`, 게시물 표지 13,770장은 `yeogidam/prod/instagram-thumbnails/` 에 있다. 사람 판정과 네이버 확인(2026-10-12 완료)에서는 사진을 새로 받을 장소가 생기지 않아 더 보낼 목록이 없다.
- [ ] 컷오버 날 이관이 `zones/*/rounds/*/seed_data.json` 을 전부 다시 읽고 seed 커밋 해시와 파일별 sha256 을 남긴다. 그래서 컷오버 직전에 seed 작업 트리를 커밋해 둔다.
- [x] 이관이 대표 사진을 받은 뒤 시드 파일에 새로 붙은 장소 165곳(`zones/_review/places_added_after_photo_fetch.json`)의 대표 사진도 받아 S3 에 올렸다(2026-10-10). 160곳은 받았고, 5곳은 카카오에 대표 사진이 없어서 컷오버 때 처음 연결된 게시물 표지를 쓰며, place-thumbnails 는 이제 9,840장이다. 그 뒤 사진을 새로 받을 장소는 주소 거리 점검의 60곳이 마지막이었다(사람 판정과 네이버 확인은 2026-10-12 완료).
- Spring 에는 시드 계정 행(reels, saved_places, reel_places 등)을 옮기지 않는다. 시드 게시물은 `source_type=SEEDED` 게시물과 media_places, places 로만 들어간다.
- [x] 꺼 둔 시드 릴스(`zones/_review/DISABLED_REELS.md`, 운영 DB 에서 `cacheable = false`)는 이관에서 옮기지 않는다(2026-10-10 data-migration 결정). 시드 파일에 없고 실사용자 공유도 없으며, SEEDED 게시물은 스키마상 SUCCEEDED 여야 해서 장소 없는 SEEDED 게시물을 둘 수 없다. 컷오버 뒤 누가 공유하면 Spring 파이프라인이 새로 분석한다.
- [ ] 컷오버 뒤 새 회차는 RUNBOOK 6번(Supabase 적재)을 RDS 적재로 바꾼다. data-migration 의 시드 내보내기와 변환 단계를 다시 쓸 계획이다.

