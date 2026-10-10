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

## 3. 시드 장소 썸네일 (구글 Places 사용 여부)

2026-09-29 조사 결과, 화면이 쓰는 필드는 이름·카테고리·주소·좌표·카카오 URL·썸네일이고 시드 장소 7,067곳은 썸네일·주소·좌표·URL·카테고리가 전부 채워져 있다(`zones/_research/client-place-fields.md`). `photo_attribution` 은 클라이언트에 렌더링 코드가 없고 `telephone` 과 `kakao_place_id` 는 API select 에 없어 화면까지 오지 않는다. 따라서 "비어서" 구글 사진을 채울 이유는 없다.

- [ ] 대신 볼 문제: 모음 게시물에서 나온 장소들이 같은 릴스 표지를 공유한다(부산 2,854곳, 광주 2,343곳이 2곳 이상과 같은 이미지). 보관함·지도 카드에서 다른 가게가 같은 그림으로 보인다.
- [ ] 판단 필요: 공유가 심한 묶음(4곳 이상)에만 구글 Places 사진을 붙일지. 붙이면 `photo_attribution` 표시 의무가 생기는데 그릴 자리가 없으므로 클라이언트 작업이 함께 필요하다.
- [ ] 참고: 구글 크레딧은 Places 전용으로 남아 있다(메모리 yeogidam-google-cloud).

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
- [ ] Supabase 막힘이 풀리면 운영 DB 에 넣기(2026-10-10 대기분, seed/ 에서 `set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co` 후 차례대로, 각 단계는 --dry-run 을 먼저 본다).
  1. `node scripts/fix_place_links.mjs --zone gwangju --changes human_changes.json --places human_new_places.json --log human_fix_log.json`, busan 도 같은 명령.
  2. `node scripts/fix_place_links.mjs --zone busan --changes listaudit_changes.json --places listaudit_new_places.json --log listaudit_fix_log.json`
  3. `node scripts/add_place_links.mjs --zone busan --changes listaudit_add_changes.json --places listaudit_new_places.json --log listaudit_add_fix_log.json`
  3-1. 위치 태그 점검(부산): `node scripts/fix_place_links.mjs --zone busan --changes tagcheck_changes.json --places tagcheck_new_places.json --log tagcheck_fix_log.json`
  3-2. 못 찾은 이름 다시 찾기(광주, 부산, 서울): `node scripts/add_place_links.mjs --zone <zone> --changes unres_add_changes.json --places unres_new_places.json --log unres_add_fix_log.json`
  4. 새 장소 썸네일: `node scripts/fill_place_thumbs.mjs --zone <zone> --ids <새 장소 카카오 ID>`(이제 릴스 썸네일 주소를 같이 쓴다).
  5. 썸네일 복사본 정리: `node scripts/dedup_place_thumbs.mjs --dry-run` 을 보고 `node scripts/dedup_place_thumbs.mjs`(약 0.71GB 줄어든다).
  6. RUNBOOK 의 검증 SQL 과 cacheable 점검(장소 없는 재사용 캐시 0, 장소 있는 꺼진 캐시는 파이프라인 캐시가 있는 2건뿐).
- [ ] 가게 이름 칸과 주소 칸이 따로 놓인 격자형 목록 이미지는 OCR 글자 순서가 칸 순서와 달라 옆 칸 주소가 붙는다. 보류 재판정(2026-10-10)에서 부산 DauhmEWEsNh, Da7Bq7jElZ_, Da9FNpqD2XH, DWsI86lDYg4, DbMh-6GkY8F, DSvzDFyCPnz, DV2EQ9clHDi 에서 확인했다. 같은 게시물의 다른 장소(금강복아구전문점, 부산돼지국밥, 소바재우재, 히떼로스터리, 커피스페이스바, 빠따슈, 차르콜, 보이브라질과 리얼브라질)도 확정이 틀렸을 수 있고 숙성고 동아대점은 빠져 있으니, 장소가 많은 목록 게시물을 이미지로 점검하고 PARSE_GUIDE 에 칸 위치로 짝짓는 규칙을 넣는다.
- [ ] 옛 이름 키 지역 어긋남 점검(2026-10-10)에서 카카오맵 웹과 이미지로도 정하지 못한 8건(광주 4, 부산 4)을 사람이 판정한다. 모두 가게 인스타그램 공지나 미쉐린, 블루리본 같은 바깥 정보가 필요하다. 목록과 다시 반영하는 방법은 `zones/_review/HUMAN_REVIEW.md`.
