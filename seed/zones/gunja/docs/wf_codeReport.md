# save-instagram-reel 엣지 함수 정독 결과

베이스 경로: `/private/tmp/claude-501/-Users-bean-Desktop-Repository-woowa-prototype/e87ec8a2-e853-4c40-872f-9e9d12da41a4/scratchpad/yeogidam/supabase/functions/save-instagram-reel/` (이하 파일명만 표기)

파이프라인 상수: `STALE_PROCESSING_MS = 15분`, `PIPELINE_VERSION = 9` (index.ts:96-97), 부분성공 예약값 `PARTIAL_PROCESSING_VERSION = 2_147_483_647` (reel.ts:64).

---

## 1. 요청→응답 전체 플로우

1. **CORS/메서드**: OPTIONS는 즉시 ok, POST 외에는 `METHOD_NOT_ALLOWED` (index.ts:127-132).
2. **JWT 인증**: `Authorization: Bearer` 토큰을 떼어 ANON 키 클라이언트로 `auth.getUser(token)` 호출. 실패 시 `AUTH_REQUIRED`/`AUTH_SESSION_EXPIRED`. `userId = userData.user.id` (index.ts:138-157).
3. **입력 검증**: body `{instagramUrl, source}`. `parseInstagramReelURL()`로 shortcode·canonicalUrl 추출, 실패 시 `INVALID_INSTAGRAM_URL`. `source`는 `"url_input"`이 아니면 전부 `"instagram_share"` (index.ts:159-181). 이후 파이프라인은 항상 `canonicalUrl`을 사용 (index.ts:181).
4. **같은 유저의 기존 reels 조회**: service role 클라이언트(`admin`)로 `reels`에서 `user_id + instagram_shortcode`로 `maybeSingle()` (index.ts:184-193).
5. **단락 판정**: `shouldRetryReel()`이 false면 `cachedReelResponse()`로 즉시 반환 — AI/IG/Kakao 전부 건너뜀 (index.ts:195-207). 자세한 조건은 §2.
6. **재시도 리셋**: 기존 행이 있는데 재시도 대상이면 같은 행을 `updated_at` 낙관적 잠금(`eq("updated_at", existing.updated_at)`)으로 `processing_status='PROCESSING'`, `processing_version=9`, `place_id=null`, `failure_reason=null`, `instagram_url`, `source` 갱신 후 `reel_places`·`reel_place_match_failures`를 삭제하고 파이프라인 재실행 (index.ts:210-249). 낙관적 잠금에 지면(다른 요청이 먼저) 그 행을 다시 읽어 `cachedReelResponse` (index.ts:252-261).
7. **타 사용자 완료본 조회**: 기존 행이 없으면 `reels`에서 `instagram_shortcode + processing_status='COMPLETED' + processing_version=9(정확히 현재 버전)` 인 가장 오래된 행 1개를 찾는다 (index.ts:265-276). 부분성공(버전 2147483647)은 이 조건에 안 걸려 전파되지 않음.
8. **신규 reels INSERT**: `user_id, instagram_url(canonical), instagram_shortcode, processing_version=9, source, processing_status='PROCESSING'` (index.ts:279-290). 유니크 충돌(23505, partial unique index `reels_user_instagram_shortcode_key`)이면 경쟁 행을 읽어 `cachedReelResponse` (index.ts:291-302).
9. **완료본 복사**: 7에서 찾았으면 `copyCompletedReel()` — 외부 API 호출 없이 DB 복사만으로 200 `{reelId, status:"COMPLETED", placeId, placeIds, reused:true}` (index.ts:308-318, 423-464). 실패하면 로그 후 `reel_places` 정리하고 정상 파이프라인으로 진행 (index.ts:319-328).
10. **비동기 파이프라인 스케줄**: `scheduleOrProcess()` — `PIPELINE_SYNC=1`이면 동기 실행 후 200, 아니면 `EdgeRuntime.waitUntil(processReel(...))` 걸고 즉시 **202** `{reelId, status:"PROCESSING", reused:false}` (index.ts:342-356).
11. **백그라운드 `processReel()`** (index.ts:496-708):
    a. `fetchInstagramMeta(canonicalUrl)` — IG HTML og:* 파싱 (index.ts:507, instagram.ts:119-137). 실패 → `fail(…, "IG_FETCH_FAILED")`.
    b. `/p/` 게시물이면 `fetchEmbedDisplayUrl()`로 원본비율 URL 시도 (index.ts:517-525).
    c. 릴스 썸네일을 `rehostThumbnail(admin, "reels/{reelId}", src)`로 스토리지 재호스팅, 실패 시 IG 직링크 그대로 (index.ts:528-532).
    d. `reels` UPDATE: `instagram_description`, `instagram_author_username`(있을 때만), `instagram_thumbnail_url` (index.ts:533-543).
    e. 캡션(=og:description) 없으면 `fail("IG_CAPTION_NOT_FOUND")` (index.ts:545-554).
    f. 정규식 주소 추출(관측+보강용) `extractKoreanAddresses(caption)` (index.ts:558-563, address.ts:20-31).
    g. `KAKAO_REST_API_KEY` 없으면 `fail("PROVIDER_CONFIG_MISSING")` (index.ts:567-570).
    h. AI 클라이언트 생성(`createPlaceAiClient`, Gemini 기본/OpenAI 폴백, ai/factory.ts:85-129) → `ai.extractPlaces(caption)` → `sanitizePlaceGuesses`(캡션 실존 문자열만) → `withCaptionAddresses`(정규식 주소를 주소 없는 게스에만 귀속) (index.ts:585-611, matching.ts:724-832). 0개면 `fail("GEMINI_PLACE_NOT_FOUND")` (index.ts:624-626).
    i. `resolvePlacesFromKakao()` — Kakao 검색+분류+1회 AI 판단+선택적 재검색 (index.ts:628-642, place_resolution.ts:177-381). §5.
    j. `persistPlaceMatchFailures()` — 실패 upsert (index.ts:643, 710-722). 매치 0개면 `fail("KAKAO_PLACE_NOT_FOUND")` (index.ts:644-646).
    k. 매치별 `persistMatchedPlace()` — places upsert → 썸네일 해석 → saved_places → reel_places (index.ts:649-662, 724-803). §6.
    l. 최종 `reels` UPDATE: `place_id=placeIds[0]`, `processing_version = completedProcessingVersion(9, failures.length)`(실패 0이면 9, 아니면 2147483647), `processing_status='COMPLETED'`, `failure_reason=null` (index.ts:665-679, reel.ts:66-71).
    m. 예외: `AiProvidersExhaustedError`면 `aiFailureReason()`(AUTH/BAD_REQUEST→`PROVIDER_CONFIG_MISSING`, CONTENT_BLOCKED/CANCELLED→`GEMINI_PLACE_NOT_FOUND`, 나머지→`UNKNOWN`) (index.ts:81-94, 686-700), 그 외 → `fail("UNKNOWN")`. `fail()`은 `reels`를 `FAILED`+사유로 UPDATE (index.ts:943-953).

---

## 2. 중복 릴스 단락(short-circuit) 경로 — 핵심

**게이트 함수 `shouldRetryReel(state, currentVersion=9, staleMs=15분)`** (reel.ts:46-61):
- `processing_version !== 9` → **재실행** (버전이 다르면 상태 불문. 부분성공 2147483647도 여기 걸려 같은 유저 재공유 시 재실행됨)
- `processing_status === "FAILED"` → **재실행**
- `COMPLETED`(버전 9) → **재실행 안 함(단락)**
- `PENDING`/`PROCESSING`(버전 9) → `updated_at`이 15분 이상 지났으면 재실행, 아니면 단락(진행 중 취급)

**단락 시 동작 `cachedReelResponse()`** (index.ts:401-421):
- status가 `COMPLETED`일 때만 `reelPlaceIds()`로 `reel_places`를 `position` 오름차순 조회, 비어 있으면 `reels.place_id` 폴백 (index.ts:382-399).
- placeIds가 있으면 **`savePlacesForUser()`로 요청 유저의 `saved_places`를 upsert** — `places.thumbnail_url`을 읽어 `{user_id, place_id, thumbnail_url}`을 `onConflict:"user_id,place_id", ignoreDuplicates:true`로 삽입 (index.ts:466-489). 즉 같은 유저가 다시 공유해도 saved_places 연결이 보장된다. **AI/IG/Kakao 호출은 전혀 없음.**
- 응답: `{reelId, status, failureReason?(FAILED 캐시는 위 게이트상 도달 불가하지만 코드상 포함), placeId: placeIds[0], placeIds, reused:true}`; HTTP는 `PENDING|PROCESSING`이면 202, 아니면 200 (index.ts:414-421).

**타 사용자 완료본 재사용 `copyCompletedReel()`** (index.ts:423-464): 소스 reel의 placeIds를 읽어 (1) 내 `saved_places` upsert, (2) 새 reel에 `reel_places` INSERT(position 유지), (3) 새 reel UPDATE(`place_id=placeIds[0]`, `instagram_description/author_username/thumbnail_url`을 소스에서 복사, `COMPLETED`) 후 200 `{reelId, status:"COMPLETED", placeId, placeIds, reused:true}`. placeIds가 0개면 null 반환하고 정상 파이프라인 진행.

**이 경로가 성립하려면 기존 reels 행에 필요한 것**:
- 같은 유저 단락: `user_id`, `instagram_shortcode`, `processing_status='COMPLETED'`, `processing_version=9`, 그리고 `reel_places` 행(또는 최소 `place_id`). `saved_places.thumbnail_url`까지 채우려면 `places.thumbnail_url`.
- 타 유저 재사용: `instagram_shortcode`, `processing_status='COMPLETED'`, **`processing_version=9` 정확히 일치**(index.ts:272), `reel_places`(또는 `place_id`), 그리고 메타 복사용 `instagram_description`, `instagram_author_username`, `instagram_thumbnail_url`. **사전 적재로 이 컬럼들을 버전 9로 채워두면 모든 유저의 첫 공유가 AI 없이 즉시 완료된다.**

---

## 3. shortcode 추출·정규화 (reel.ts:14-44)

- `new URL()` 파싱 → hostname이 `instagram.com` 또는 `www.instagram.com`만 허용(소문자화, `l.instagram.com`·share 도메인 미지원), http/https만.
- pathname 첫 세그먼트가 `reel|reels|p|tv`(대소문자 무시)여야 하고 두 번째 세그먼트가 shortcode. 즉 `/reel/ABC/`, `/reels/ABC/`, `/p/ABC/`, `/tv/ABC/`, `/username/...` 형태 아님. **`/share/...` 링크는 처리하지 않음** (CONTENT_PATHS에 없음, reel.ts:12).
- shortcode 검증: `/^[A-Za-z0-9_-]+$/`. **대소문자 보존, 정규화 없음** — DB의 `instagram_shortcode`는 URL에 있던 그대로.
- canonicalUrl: `reels`→`reel`로 접고 `https://www.instagram.com/{reel|p|tv}/{shortcode}/`. 쿼리스트링(`igsh=` 등) 제거.
- 사전 적재 시: shortcode는 원문 그대로(대소문자 구분), `instagram_url`은 위 canonical 형식으로 맞추면 동일.

---

## 4. 썸네일 플로우

**릴스 썸네일**:
- 기본 소스는 IG HTML의 `og:image`(폴백 `twitter:image`) (instagram.ts:109-112). IG fetch는 `User-Agent: Twitterbot/1.0`, `Accept-Language: ko` (instagram.ts:123-126).
- URL에 `/p/`가 포함된 사진 게시물만 `fetchEmbedDisplayUrl()`로 `{canonical}/embed/` 페이지를 모바일 UA로 받아 이중 이스케이프 JSON에서 `display_url`을 정규식 추출(원본 비율) — 성공 시 og:image 대체 (index.ts:517-525, thumbnail.ts:36-60). 릴( `/reel/`)은 embed 시도 안 함.
- `rehostThumbnail(admin, "reels/{reelId}", url)`로 재호스팅 성공 시 스토리지 공개 URL, 실패 시 **IG CDN 직링크가 그대로** `reels.instagram_thumbnail_url`에 저장 (index.ts:528-543).

**`rehostThumbnail()`** (thumbnail.ts:95-159):
- 버킷: `place-thumbnails`. 경로 패턴: `{key}.{jpg|png}` — key는 릴스 `reels/{reelId}`, 장소 `{reelId}-{position}-{google|instagram|kakao}` (index.ts:531, 754-767, 847-937).
- 다운로드 후 `shrinkImage()`: imagescript 1.3.0으로 긴 변 640px 이하로 리사이즈, JPEG 품질 78 재인코딩; 결과가 원본보다 작을 때만 채택 (thumbnail.ts:8-28). 리사이즈 성공 시 content-type `image/jpeg`, 실패 시 원본 content-type.
- 업로드 옵션: `upsert:true`, **`cacheControl:"31536000"`(1년)** — 최근 트래픽 이슈 반영 코멘트 있음 (thumbnail.ts:131-139). 즉 최근 리사이즈·캐시 1년 변경이 반영된 버전.
- 반환: `{PUBLIC_SUPABASE_URL|SUPABASE_URL}/storage/v1/object/public/place-thumbnails/{path}` (thumbnail.ts:62-68). 실패는 null.

**장소 썸네일 `resolveThumbnail()`** (index.ts:834-941): places에 이미 `thumbnail_url`이 있으면 재사용(source/google_place_id 갱신 없음, index.ts:754-761). 없을 때 우선순위: ① Google Places — `GOOGLE_PLACES_API_KEY` 존재 + RPC `reserve_google_places_thumbnail`이 true(월 쿼터 예약, index.ts:812-832)일 때 `findGooglePlacePhoto("이름 도로명주소")`(searchText maxResultCount 1 → photo media maxWidth/Height 800, google.ts:30-135) → rehost(`-google`), source `google_places`, googlePlaceId·attribution 저장 ② Instagram — 릴스 썸네일 소스(embed 원본 우선)를 rehost(`-instagram`), source `instagram` ③ Kakao — `place_url` 페이지 og:image 스크랩(thumbnail.ts:71-92) rehost(`-kakao`), source `kakao` ④ 전부 실패 시 null. **장소 썸네일은 rehost 실패 시 직링크 폴백 없이 null** (릴스 썸네일과 다름).

---

## 5. 장소 해석·매칭

**전처리**: AI `extractPlaces` 결과를 `sanitizePlaceGuesses`(캡션에 실제 있는 placeName만, address/region도 해당 장소에 귀속(grounding)될 때만 유지, 중복 키 제거, matching.ts:724-773) → `withCaptionAddresses`(정규식 주소를 주소 없는 게스 1곳에만 명확할 때 부여, matching.ts:781-832).

**`resolvePlacesFromKakao()`** (place_resolution.ts:177-381), 게스마다:
1. `buildKakaoQueries` = **장소명 단독 1개 쿼리** (matching.ts:838-841) → `searchKakaoPlaces`(keyword.json, size 15, sort accuracy, kakao.ts:209-249) → `deduplicateKakaoPlaces`(kakaoPlaceId 기준).
2. 상세주소 증거가 있는데 정확 후보가 없으면 `addAddressNearbyCandidates`: `searchKakaoAddressCoordinates`(address.json, exact, 층·호 접미사 제거, kakao.ts:315-356)로 좌표 1개 특정 → `searchKakaoPlacesNearAddress`(반경 300m, sort distance, kakao.ts:255-312) → 정확주소+검증 통과 후보를 앞에 병합 (place_resolution.ts:80-171).
3. `classifyKakaoCandidates` (matching.ts:1578-1604): 0개→`NO_CANDIDATE`, 1개→이름 호환+주소 비충돌+미명시 지점 추가 아님이면 `AUTO_MATCH`, 복수→위치 근거로 정확히 1개 남으면 `AUTO_MATCH`, 그 외 상위 15개를 `NEEDS_AI_REVIEW`.
4. 보류 건들을 **한 번의 `judgeKakaoCandidates` AI 호출**로 일괄 판단(SELECT/RETRY/NONE, ai/prompts.ts:19-66). SELECT는 `resolveAiSelectedKakaoPlace`(전달한 candidateId만 허용 + `validateKakaoCandidate` 최종 가드, matching.ts:1621-1650), RETRY는 `groundedRetryQueries`(캡션 근거 검증) 후 재검색 1회를 `resolveRetriedKakaoPlace`로 **결정론적으로** 종결(3번째 AI 호출 없음, matching.ts:1664-1734).
5. `orderedUniqueMatches`: guessIndex 순 정렬 + kakaoPlaceId 중복 제거 (place_resolution.ts:70-78).

**places 정체성 키**: `kakao_place_id` — DB에 `places_kakao_place_id_key` UNIQUE 인덱스가 있고, upsert가 `onConflict: "kakao_place_id"` (index.ts:733-752). 좌표는 Kakao 문서의 y/x를 위도 33–39, 경도 124–132 범위 검증해 채움(kakao.ts:141-175). category는 Kakao `category_name`.

**reel_places 저장**: `{reel_id, place_id, position}` upsert(`onConflict:"reel_id,place_id"`) — position은 매치 배열 순번=노출 순서 (index.ts:794-799). PK `(reel_id, place_id)` + UNIQUE `(reel_id, position)`.

**match_failures 기록 조건(실패사유 7+1종, match_failure.ts:9-17)**: `reel_place_match_failures`에 `(reel_id, guess_index)` upsert (index.ts:710-722). 발생 지점:
1. `NO_KAKAO_CANDIDATE` — (타입에는 있으나 현재 코드 경로에서는 직접 생성처가 place_resolution.ts에 없음; NO_CANDIDATE는 AI 리뷰로 넘어감)
2. `NO_KAKAO_CANDIDATE_AFTER_EXPANSION` — RETRY 재검색 결과 0개 (matching.ts:1670-1676, stage `KAKAO_SEARCH`)
3. `AI_JUDGMENT_UNAVAILABLE` — AI 응답에 해당 guessIndex 판정 누락 (place_resolution.ts:251-259)
4. `AMBIGUOUS_SAME_NAME` — AI NONE 사유 또는 RETRY 후 복수 잔존 (place_resolution.ts:262-269, matching.ts:1732-1734)
5. `NAME_MISMATCH` — AI NONE 사유 또는 가드/RETRY 검증 탈락
6. `ADDRESS_CONFLICT` — 위와 동일 경로
7. `INSUFFICIENT_CONTEXT` — AI NONE(기타 사유 포함 기본값), 지점 접미사 근거 부족, RETRY 쿼리 전부 기검색과 중복 (place_resolution.ts:327-336)
8. `AI_SELECTED_UNKNOWN_CANDIDATE` — AI가 없는 candidateId 선택 (place_resolution.ts:288-291)
행 컬럼: `reel_id, guess_index, place_name, source_address, source_region, failure_stage(KAKAO_SEARCH|AI_REVIEW|FINAL_GUARD), failure_reason, search_origin(INITIAL|EXPANDED_NAME_ONLY), classifier_reason(null), candidate_count, candidate_ids` (match_failure.ts:42-62).

---

## 6. 해피패스 INSERT/UPDATE 컬럼 전체

**reels** (신규 공유, 부분 실패 0 기준):
- INSERT (index.ts:279-290): `user_id`(JWT), `instagram_url`(canonicalUrl), `instagram_shortcode`(URL 파싱), `processing_version=9`, `source`(요청 body, 기본 instagram_share), `processing_status='PROCESSING'`. `created_at/updated_at`은 DB 기본값.
- UPDATE ① 메타 (index.ts:533-543): `instagram_description`(og:description), `instagram_author_username`(twitter:title 등에서 파싱, null이면 미갱신), `instagram_thumbnail_url`(스토리지 공개 URL 또는 폴백 직링크).
- UPDATE ② 완료 (index.ts:665-679): `place_id`(첫 장소 places.id), `processing_version`(9 또는 2147483647), `processing_status='COMPLETED'`, `failure_reason=null`.
- 참고: `instagram_title` 컬럼은 존재하지만 이 함수는 쓰지 않음.

**places** upsert `onConflict:kakao_place_id` (index.ts:733-752): `kakao_place_id`(Kakao id), `name`(Kakao place_name), `category`(category_name), `road_address`, `address`, `source_address`(AI 게스 주소, 있을 때만), `latitude`/`longitude`(Kakao y/x), `kakao_place_url`(`https://map.kakao.com/link/map/{id}` 생성, kakao.ts:205-207 — Kakao 응답 place_url이 아님), `telephone`. 썸네일 최초 확보 시 UPDATE (index.ts:769-780): `google_place_id`, `thumbnail_url`(스토리지 URL), `thumbnail_source`(google_places|instagram|kakao), `photo_attribution`.

**reel_places** upsert `onConflict:reel_id,place_id` (index.ts:794-799): `reel_id`, `place_id`, `position`(매치 순번).

**saved_places** upsert `onConflict:user_id,place_id, ignoreDuplicates:true` (index.ts:782-792, 466-489): `user_id`(JWT 유저), `place_id`, `thumbnail_url`(방금 해석한 썸네일 URL; 캐시 경로에서는 `places.thumbnail_url` 복사, null 가능). 기존 행은 갱신 안 함(ignoreDuplicates).

**reel_place_match_failures** upsert `onConflict:reel_id,guess_index` — §5의 행 구조.

---

## 7. 인증·권한

- `supabase/config.toml:385-386`에 `[functions.save-instagram-reel] verify_jwt = true` — 게이트웨이가 JWT를 1차 검증.
- 함수 내부에서 다시 ANON 키 클라이언트로 `auth.getUser(token)`을 호출해 유저를 확정하고 `userId`를 얻는다 (index.ts:146-157). **`saved_places.user_id`와 `reels.user_id`는 전부 이 JWT 유저 id** — body에는 유저 식별자가 없음.
- 그 이후 **모든 DB/Storage 작업은 `SUPABASE_SERVICE_ROLE_KEY`로 만든 `admin` 클라이언트** (index.ts:136, 184): reels/places/reel_places/saved_places/reel_place_match_failures CRUD, `place-thumbnails` 업로드, RPC `reserve_google_places_thumbnail`. RLS를 우회하므로 사전 적재 시 동일하게 service role로 쓰면 됨.

**DB 실측 확인(supabase MCP)**: 위 §6 컬럼 목록은 information_schema와 일치. 핵심 인덱스 — `reels_user_instagram_shortcode_key` UNIQUE `(user_id, instagram_shortcode) WHERE instagram_shortcode IS NOT NULL`(동시요청 방어), `idx_reels_instagram_shortcode_completed` `(instagram_shortcode, created_at) WHERE processing_status='COMPLETED'`(타 유저 완료본 조회용), `places_kakao_place_id_key` UNIQUE, `saved_places_user_id_place_id_key` UNIQUE, `reel_places_pkey(reel_id,place_id)` + `reel_places_reel_id_position_key(reel_id,position)` UNIQUE, `reel_place_match_failures_pkey(reel_id,guess_index)`.

**사전 적재 관련 함의 요약**: 임의 시드 유저로 shortcode를 버전 9 `COMPLETED`(+`reel_places`, `instagram_description/author_username/thumbnail_url`, places에 `kakao_place_id`·`thumbnail_url`)로 채워 두면, 이후 어떤 유저가 같은 shortcode를 공유해도 index.ts:265-318 경로(AI·IG·Kakao 0회)로 즉시 200 완료 응답을 받는다. shortcode는 대소문자 그대로, `/share/` 단축링크는 파싱 불가이므로 canonical `reel|p|tv` 경로 기준으로 적재해야 한다.