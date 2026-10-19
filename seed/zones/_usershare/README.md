# 실사용자 공유 실패 게시물 추출 (2026-10-16)

운영 Supabase 에서 실사용자만 공유했고 마지막 공유가 실패했거나 분석 중에 멈춘 게시물을 시드와 같은 규칙으로 추출한다. data-migration 이 결과(`seed_data.json`)를 시드처럼 `SEEDED`, extraction_version 0, 성공으로 옮기고, 그 게시물을 공유한 사용자의 공유를 성공으로 바꾸며 찾은 장소를 보관함에 넣는다(사용자 결정, 2026-10-16). 처음에는 운영 Supabase 에서 다시 분석하는 안을 봤지만, 사용자가 운영 DB 에 쓰지 않고 시드처럼 처리하기로 바꿨다.

## 대상

`targets.tsv` 는 data-migration 이 만든 목록이다(shortcode, status, failure_reason, 사용자 ID 없음). 시드 계정과 시드 shortcode 를 빼고 게시물마다 마지막 공유를 기준으로 셌고, 다른 사용자의 공유가 성공한 적이 있는 게시물 2개는 이미 있는 분석 결과로 옮기므로 뺐다. FAILED 113개(KAKAO_PLACE_NOT_FOUND 54, GEMINI_PLACE_NOT_FOUND 33, UNKNOWN 15, IG_CAPTION_NOT_FOUND 9, IG_FETCH_FAILED 2)와 PROCESSING 2개다.

2026-10-19 에 data-migration 이 마지막 보충 실행 뒤 실패 게시물 3개(Denqto7j5ia, DeqR2zfk8YA, DeL4UWQElS9, 모두 GEMINI_PLACE_NOT_FOUND)를 더 넘겨 `targets.tsv` 끝에 붙였다. 1.1.x 분석이 음식점만 받아서 실패한 국내 장소 게시물이고, 나머지 실패 게시물 10개(해외 8, 장소를 정할 수 없는 국내 2)는 data-migration 이 실패로 둔다.

## 순서 (seed/ 에서)

1. `python3 scripts/usershare_fetch.py`: 인스타 공개 페이지에서 캡션, 위치 태그, 미디어 주소를 받고 이미지를 `media/<code>/` 에 둔다. 앱 서버와 같은 순서(embed 페이지, 게시물 페이지, 로그아웃 GraphQL)로 로그인 없이 읽는다.
2. `python3 scripts/usershare_chunks.py`: 캡션 파싱 입력(`data/chunks/`)을 만들고, 인스타에서 열리지 않은 게시물(지워졌거나 비공개)은 `data/unavailable.json` 에 적어 결과에서 뺀다.
3. 캡션 파싱(Sonnet, `PARSE_GUIDE.md`) → `data/parsed/chunk_NN.json`, 이미지 판독(Opus) → `data/parsed_media/<code>.json`.
4. `KAKAO_REST_API_KEY=... python3 scripts/usershare_resolve.py`: 시드의 확정 규칙을 전국용으로 옮긴 것이다. 게시물마다 캡션 주소, 가게 이름이 겹치는 위치 태그, 캡션의 지역 낱말로 정하고, 주소나 전화번호나 좌표로 맞지 않는 것은 감사로 넘긴다(`data/review_batch_NN.json`).
5. 감사(Opus) → `data/review_decisions_NN.json`(keep, replace, none).
6. `python3 scripts/usershare_build.py` → `seed_data.json`, `excluded.json`(빠진 게시물과 이유).

`usershare_frames.py` 는 영상 프레임을 뽑는다. 이번에는 앞 24초만 뽑았는데, 판독 에이전트가 뒤 구간을 따로 뽑아 상호 2곳(23.5초, 57초)을 더 찾아서 지금은 끝까지(90초) 뽑게 고쳤다. 운영 Supabase 에 남은 캡션으로 인스타에서 열리지 않는 게시물을 채우는 안은 자동 모드 안전 검사가 개인정보 처리로 막아 쓰지 않았다.

`data/posts/`(서명 URL)와 `media/` 는 git 에 넣지 않는다. 결과에는 누가 공유했는지 넣지 않는다. 운영 Supabase 에는 쓰지 않았다.

## 결과 (2026-10-16)

- 성공 77개, 제외 38개이고, 장소는 350곳이다(시드에 없던 장소 308곳). 345곳은 카카오 음식점 분류이고, 나머지 5곳은 2026-10-17 사용자 결정으로 넣은 떡집 4곳과 조일호다. 앱 실패 이유별 성공은 KAKAO_PLACE_NOT_FOUND 47, UNKNOWN 14, GEMINI_PLACE_NOT_FOUND 14, IG_FETCH_FAILED 1, PROCESSING 1 이다.
- 제외는 먹고 마시는 가게가 없는 게시물 19개(블로거 소개, 레시피, 기사, 광고, 기간 한정 해변 포차, 해외 영상 등), 인스타에서 두 번 열어도 열리지 않은 게시물 17개, 카카오에서 장소를 확정하지 못한 게시물 2개다. 성공한 게시물 가운데 10개는 일부 칸을 확정하지 못해 그 칸만 뺐다(`seed_data.json` 의 unresolved_places).
- 2026-10-17 에 카카오맵 웹 상세에서 온 장소 32곳의 주소를 검색 API 꼴(시도부터 쓴 지번, 층을 뺀 도로명)로 맞췄다(`scripts/kakao_form.py`). 2.0.0 장소 상세에 주소가 그대로 나가서 Spring 이 만든 장소와 꼴이 같아야 한다는 data-migration 요청이었고, 게시물과 장소 번호는 그대로다.
- 스크립트가 바로 확정한 248곳(이름이 겹치고 캡션 도로명과 번지가 같은 곳 222곳 등)에서 표본 56곳을 감사했더니 55곳이 맞았고, 1곳은 같은 가게의 대표 등록으로 바꿨다. 감사로 넘긴 136곳은 그대로 66, 바꿈 43, 뺌 27 이다. 손글씨 지번을 잘못 읽은 칸, 옆 칸 주소를 옮겨 적은 칸, 캡션의 옛 주소(가게 이전)는 감사가 이미지와 블로그로 바로잡았다.
- 판단이 갈릴 수 있는 것: 떡집 4곳(술술방앗간, 설이향 망개떡, 코오롱떡방앗간, 경기떡집 망원)과 민락 활어직판장의 조일호는 카카오 분류가 음식점이 아니라(식품가공, 제조, 식품판매) 처음에는 뺐지만, 가게가 맞으면 카카오 분류가 음식점이 아니어도 넣기로 한 사용자 결정(2026-10-17)으로 넣었다(`data/review_decisions_zz_nonfood.json`). 소부당 한옥마을점은 카카오에 한옥마을 지점이 없어 그대로 뺐다. 동탄 게시물의 국가대표짬뽕은 같은 이름의 기산동 가게(행정구역은 병점구)로, 백세삼계탕은 동탄오산점으로 정했다. 쌍둥이우육면은 같은 전화번호의 쌍둥이반점(병점)으로 옮긴 것으로 보이지만 간판과 자리가 달라 뺐다. 세종대 학생회관 푸드코트는 같은 자리의 산들푸드로, 뚝딱 문래점은 카카오 표기 뜩딱으로 정했다.
- 2026-10-19 에 더한 3개는 캡션에 이름과 주소가 있어 파싱과 카카오 확정을 직접 했다(`data/parsed/chunk_1019.json`, `data/resolved.json` 의 method manual_nonfood_1019, `data/review_decisions_zz_1019.json`). 펜션(샤또드설곡), 백화점(갤러리아백화점 WEST점과 EAST점), 문화시설(더마구)이라 음식점이 아니지만, 공유한 회원이 저장하려던 장소가 맞으면 분류와 상관없이 넣기로 한 사용자 결정(2026-10-19)으로 넣었다. 갤러리아명품관 게시물은 캡션이 서관(압구정로 343)과 동관(압구정로 407)을 함께 적어서 두 곳으로 나눴고, 같은 주소의 갤러리아 한화갤러리아 명품관(276530373)은 전화번호가 없고 두 건물을 나누지 않아 고르지 않았다. 기존 77개 게시물과 350곳은 그대로이고, 결과는 성공 80, 제외 38, 장소 354곳이다.
