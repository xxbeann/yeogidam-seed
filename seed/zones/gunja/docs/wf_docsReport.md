# 여기담 문서·운영 스크립트 정독 결과

## 1. 파이프라인 v3 플로우와 설계 의도 (코드 리더 교차검증용)

문서 SSOT: `docs/save-instagram-reel-flow.md` (211줄, 현행 계약), `docs/architecture.md` (188줄, as-built 2026-08-11 기준). `docs/mvp-place-matching-release-report.md`(333줄)는 **2026-08-11 시점 기록**이며 문서 상단에 "2026-08-18 정책 변경" 경고 블록이 있어, 10개 상한·3쿼리 검색·이름/주소 재검증 서술은 구버전이다(mvp-place-matching-release-report.md:7). 최신 계약은 flow 문서가 우선.

### 엔드포인트·계약
- `POST /functions/v1/save-instagram-reel`, 헤더 `Authorization: Bearer <user JWT>` + `apikey: <anon key>`, 바디 `{"instagramUrl": "...", "source": "instagram_share"}` (save-instagram-reel-flow.md:3-27)
- 신규 접수 202 + `reelId`; 완료된 동일 릴스 재사용 시 200 + `status: COMPLETED, reused: true, placeIds` (flow.md:29)
- 접수는 동기, 추출·저장은 `EdgeRuntime.waitUntil()` 비동기 (architecture.md §6)

### 단계별 플로우
1. **JWT 검증 + shortcode 정규화** → `reels.instagram_shortcode` + `(user_id, instagram_shortcode)` partial unique index로 중복 수렴 (flow.md §6)
2. **중복/재사용 분기**: 같은 사용자 PROCESSING/COMPLETED→기존 반환; 다른 사용자의 같은 shortcode가 **현재 `PIPELINE_VERSION`으로 완료**→외부 API 생략, `reel_places`·`saved_places`만 복사; FAILED·15분 이상 정체·낮은 `processing_version`→같은 행 비우고 재처리; 삭제 후 재저장→기존 `reel_places`에서 `saved_places` 복원
3. **Instagram 추출**: HTML head만, description 우선순위 `og:description` → `name="description"` → `twitter:description`. `og:title`/`twitter:title`은 파싱·저장 안 함(레거시 `reels.instagram_title` 컬럼은 nullable로 남아 있으나 미사용). 실패 시 `IG_FETCH_FAILED`(non-2xx) 또는 `IG_CAPTION_NOT_FOUND`(description 없음). 보조로 `og:image`, `og:url` 저장 (flow.md §3)
4. **Gemini 1차(캡션당 1회)**: structured output `places[]` — `placeName/address/addressType(ROAD)/region`. **개수 상한 없음**(20260818에 제거). 응답 후 각 필드가 캡션 원문에 문자 그대로 있는지 재검증: 장소명이 원문에 없으면 항목 제거, 주소·지역만 없으면 해당 필드 null (flow.md §4)
5. **Kakao 검색**: 장소당 **장소명 단독 키워드 검색 1회**, 순차 실행(구버전의 3쿼리 방식 아님). 정확도순 최대 15개, Kakao place id 중복 제거. HTTP 200의 `documents: []`만 후보 0개; 401/403/429/5xx·네트워크 오류는 공급자 오류로 중단해 재시도 가능한 `UNKNOWN` + `kakao_place_search_failed` 로그 (flow.md §5)
6. **후보 선택**: 0개→`NO_KAKAO_CANDIDATE` 기록·스킵 / 1개→즉시 `AUTO_MATCH`(재비교 없음) / 2개 이상→주소·지역 **양성 일치**로 유일하면 `AUTO_MATCH`, 아니면 전체 후보를 **2차 Gemini(최대 1회 추가 호출, 모호 장소 묶어서)**에 전달. 2차 Gemini는 `candidateId` 또는 `NONE` 반환, 코드 가드는 "선택 ID가 전달 목록에 있는지"만 확인(이름·주소 재검증으로 뒤집지 않음). 구 규칙(지점 접미사, 한 글자 오타, 도로 숫자 전치, 장소명-only fallback, 선택 후 재검증)은 전부 제거됨 (flow.md §5)
7. **저장**: `places` upsert on `kakao_place_id`(UNIQUE), `saved_places(user_id, place_id)` unique, `reel_places(reel_id, place_id, position)` — position은 원문 인덱스가 아니라 **성공 결과 0부터의 압축 순서**. 호환용 `reels.place_id`=첫 장소. 다중 장소 쓰기는 **단일 트랜잭션 아님**(중간 실패 시 앞 쓰기 잔존 가능) (flow.md §6)
8. **썸네일**: 우선순위 ① `places.thumbnail_url` 캐시 ② `reserve_google_places_thumbnail()` RPC로 UTC 월 900회 원자적 예약 통과 시 Google Places 사진 ③ Instagram `og:image` ④ Kakao 장소 상세 `og:image` ⑤ placeholder. 외부 URL을 그대로 두지 않고 `place-thumbnails` 버킷에 업로드 (flow.md §7, deployment §8)
9. **상태**: `PROCESSING/COMPLETED/FAILED`. 실패 사유 7종: `IG_FETCH_FAILED`, `IG_CAPTION_NOT_FOUND`, `PROVIDER_CONFIG_MISSING`, `GEMINI_PLACE_NOT_FOUND`, `KAKAO_PLACE_NOT_FOUND`, `PLACE_NOT_FOUND`(구버전 호환), `UNKNOWN` (flow.md §8)
10. **AI 공급자 추상화**: `PlaceAiClient` 공통 계약으로 Gemini/OpenAI 전환 가능. fallback은 429·timeout·네트워크·5xx·잘못된 응답에만 실행되고, 빈 결과·인증 오류·잘못된 요청·콘텐츠 차단에는 실행 안 함. primary=fallback 또는 key/model 누락은 `PROVIDER_CONFIG_MISSING` (deployment §3)

### 설계 의도(설계 이력 대비 변화)
- 초기 스펙(superpowers/specs/2026-08-09-yeogidam-mvp-design.md)은 **네이버 지역검색 + 네이버 지도 SDK + og:image 스크래핑** 기반이었으나, 현행은 **Kakao Local API 전환**(자연키 `kakao_place_id`, 네이버 컬럼 3종 제거), 썸네일 1순위도 Google Places로 바뀜. "Edge Function 경계를 얇게 유지해 추후 Spring 포팅 용이하게", "앱은 anon+JWT만, 서버 쓰기는 전부 service_role, 읽기·삭제 권한은 RLS"가 핵심 경계 (spec §1, architecture §1).
- 관측 로그 이벤트명(코드 교차검증용): `ai_provider_call_completed`(PLACE_EXTRACTION resultCount), `ai_place_guesses_sanitized`(extractedCount/sanitizedCount/fallbackUsed), `kakao_place_candidates_classified`(candidateCount/decision), `ai_candidate_selection_guarded`, `ai_candidate_judgment_unresolved`, `kakao_retry_candidates_resolved`, `ai_provider_fallback_started/completed`, `ai_providers_exhausted`, `ai_pipeline_failed`, `kakao_place_search_failed` (deployment §10).
- `address.ts`의 도로명 정규식 `matchAll()`은 shadow log 전용, 저장 결정에 미사용 (flow.md §4, mvp report §8).

## 2. backfill-photo-thumbnails.mjs 완전 해부 (견본)

경로: `supabase/scripts/backfill-photo-thumbnails.mjs` (142줄, Node ESM).

**목적**: 사진 게시물(`/p/`)의 `reels.instagram_thumbnail_url`이 인스타 정사각 크롭 og:image로 저장된 것을, embed 페이지(로그인 불필요)의 `display_url` 원본 비율 이미지로 교체하는 일회성 백필. 멱등(-v2 행·embed 실패 행 스킵)이라 재실행 안전.

**인증 방식** (줄 21-29):
```js
const url = process.env.SUPABASE_URL;
const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
// 둘 중 하나라도 없으면 process.exit(1)
const supabase = createClient(url, serviceKey);  // @supabase/supabase-js@2
```
service role key를 **환경변수로만** 받는다. 실행법(주석, 줄 12-16):
```
npm install jimp@0.22.12 @supabase/supabase-js@2
SUPABASE_URL=https://<ref>.supabase.co SUPABASE_SERVICE_ROLE_KEY=<키> node supabase/scripts/backfill-photo-thumbnails.mjs
```

**상수** (줄 30-35): `BUCKET="place-thumbnails"`, `MAX_DIMENSION=640`, `JPEG_QUALITY=78`, `FETCH_DELAY_MS=2000`(embed 요청 간 sleep, 레이트리밋 회피), `UA`=iPhone Safari 모바일 UA 문자열.

**대상 조회** (줄 56-61):
```js
supabase.from("reels").select("id, instagram_url, instagram_thumbnail_url")
  .like("instagram_url", "%/p/%").not("instagram_thumbnail_url", "is", null)
```

**Instagram embed 파싱** (`fetchEmbedDisplayUrl`, 줄 40-54): URL에서 쿼리/해시/트레일링 슬래시 제거 후 `{base}/embed/`를 UA 헤더로 fetch → HTML에서 이중 이스케이프된 `display_url\":\"...\"`을 정규식 `/display_url\\+"\s*:\s*\\+"(.+?)\\+"/`로 추출 → `\uXXXX` 디코드, `\/`→`/` → `https://` 시작인지 확인. 같은 게시물 중복은 `displayUrlCache` Map으로 embed 요청 1회만.

**이미지 리사이즈** (줄 100-113): Jimp 0.22.12로 `Jimp.read(buffer)` → 긴 변이 640 초과면 `scaleToFit(640, 640)` (비율 유지) → `quality(78).getBufferAsync(Jimp.MIME_JPEG)`. **디코딩 실패 시 원본 버퍼 그대로 업로드**(try/catch 무시).

**스토리지 업로드 패턴** (줄 115-123) — 우리가 본뜰 핵심:
```js
const path = `reels/${reel.id}-v2.jpg`;
await supabase.storage.from("place-thumbnails").upload(path, after, {
  contentType: "image/jpeg",
  upsert: true,
  cacheControl: "31536000",   // 1년
});
```
- 경로 규칙: `reels/{reelId}-v2.jpg`. **캐시 무효화 때문에 기존 경로 덮어쓰기가 아닌 새 경로(-v2)로 올리고 DB URL을 교체**한다(주소가 바뀌어야 클라이언트가 캐시를 버림) — 우리 스크립트도 버전 접미사 전략을 따라야 함.
- 공개 URL 수동 조립(줄 125): `${SUPABASE_URL}/storage/v1/object/public/place-thumbnails/${path}` (getPublicUrl API 대신 문자열 조립).
- DB 갱신(줄 126-130): `supabase.from("reels").update({ instagram_thumbnail_url: publicUrl }).eq("id", reel.id)`.
- 집계: `done/noOriginal/skipped/failed` 카운터를 루프에서 세고 마지막에 요약 출력. 행 단위 try/catch로 한 건 실패가 전체를 멈추지 않음.

## 3. 배포·운영: 마이그레이션·환경변수·service role key

출처: `docs/deployment-and-operations.md`, `supabase/functions/.env.example`, `supabase/config.toml`.

**마이그레이션 적용**:
- 로컬: `supabase start` → `supabase db reset` → `supabase db test`(pgTAP)
- 클라우드: `supabase link --project-ref hbbrgudsbvnwuylxqlta` → `supabase db push`; 확인은 `supabase migration list`
- Function 배포: `supabase functions deploy save-instagram-reel --project-ref hbbrgudsbvnwuylxqlta`; 확인 `supabase functions list`
- Function 로컬: `cp supabase/functions/.env.example supabase/functions/.env` 후 `supabase functions serve save-instagram-reel --env-file supabase/functions/.env`
- 검증: `npx -y deno@2 fmt --check / test / check` (functions/save-instagram-reel)

**환경변수 전체 목록** (.env.example + deployment §3):
- 자동 주입(Supabase 제공): `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` — `supabase functions serve`가 자동 주입, secrets로 등록하지 않음
- 사용자 secret: `PLACE_AI_PRIMARY_PROVIDER`(기본 gemini), `PLACE_AI_FALLBACK_PROVIDER`(선택, primary와 달라야 함), `PLACE_AI_TIMEOUT_MS`(기본 10000, 1000~120000), `GEMINI_API_KEY`, `GEMINI_MODEL`(기본 **gemini-3.5-flash-lite**), `GEMINI_MATCH_MODEL`(기본 GEMINI_MODEL), `OPENAI_API_KEY`/`OPENAI_MODEL`/`OPENAI_MATCH_MODEL`, `KAKAO_REST_API_KEY`, `GOOGLE_PLACES_API_KEY`, `PUBLIC_SUPABASE_URL`(Storage 공개 URL 기준; 로컬 `http://127.0.0.1:54321`, 배포는 프로젝트 URL)
- 모니터링·계정: `DISCORD_GEMINI_ALERT_WEBHOOK_URL`, `MONITORING_WEBHOOK_USERNAME/PASSWORD`(Basic Auth), `APPLE_CLIENT_ID=com.yeogidamm.app`, `APPLE_CLIENT_SECRET`(최대 6개월마다 교체)
- 로컬 전용(프로덕션 금지): `PIPELINE_SYNC=1`(동기 처리로 최종 상태 응답), `STUB_PROVIDERS=1`(AI/Kakao 스텁)
- 등록: `supabase secrets set KEY=... --project-ref hbbrgudsbvnwuylxqlta`

**service role key 취급**: 로컬 키는 gitignore된 `supabase/functions/.env`에만; 문서·Git·앱 번들 금지. iOS에는 anon 키만(Xcode build setting→Info.plist 주입, RLS로 제한). Kakao REST 키도 iOS에 넣지 않고 Function secret만; IP 제한은 Edge Function egress가 고정이 아니라 MVP에서는 비움. `20260808170225_grant_service_role.sql`: service_role은 RLS 우회하지만 테이블 GRANT는 별도 필요해서 `profiles/places/reels/saved_places` 4개 테이블에 select/insert/update/delete 명시 부여.

**config.toml 요점**: project_id "yeogidam", api port 54321, db port 54322/major_version 17, `[functions.save-instagram-reel] verify_jwt=true`, `[functions.delete-account] verify_jwt=true`, `[functions.gemini-quota-discord] verify_jwt=false`(Basic Auth 자체 검증), `[auth] enable_anonymous_sign_ins=false`(로컬; 현재는 Apple 등 소셜 전환 후 상태), `[auth.external.apple] enabled=true, client_id="com.yeogidamm.app"`, jwt_expiry 3600, edge_runtime deno_version=2.

**비용 방어**: DB 내부 hard stop = `reserve_google_places_thumbnail()` UTC 월 900회(service_role만 실행); 외부 hard stop = Google Console quota(Text Search 30/일, Place Photo 30/일, 나머지 0). Google 사진 재호스팅은 **정책 위반 소지로 출시 전 해결 필수**(deployment §9) — 우리가 썸네일 업로드 스크립트를 짤 때도 Google 사진 소스는 피하는 게 안전.

## 4. 큐 리뷰 도입→롤백 3종 마이그레이션의 흔적

3종 요약:
- `20260827090000_add_reel_place_review_queue.sql`: `reel_places`에 `id uuid`(unique `reel_places_id_key`)·`review_status text`(PENDING/SAVED/DISCARDED, default PENDING, not null)·`reviewed_at timestamptz` 추가 + 상태-시각 정합 check 2종 + partial index `idx_reel_places_pending`. 기존 행은 saved_places 존재 여부로 SAVED/DISCARDED 백필. `resolve_queue_items(uuid[], text)` security definer 함수(SAVE/DISCARD 일괄 확정, authenticated에게만 grant) + `reel_reports` 테이블(RLS, 본인 select/insert).
- `20260828020000_harden_queue_resolution.sql`: 함수 재정의 — 부모 `reels.processing_status='COMPLETED'` 조건 추가, `for update` 전에 `order by reel_place.id`(데드락 방지). `reel_reports_insert_own` 정책을 본인 `FAILED` 릴스로만 좁힘.
- `20260828130000_rollback_queue_review.sql`: 사유 — "대기함/히스토리 기능이 운영 앱보다 먼저 배포되어 기존 saved_places 계약이 깨짐". `lock table reel_places access exclusive` 후 PENDING 관계를 saved_places로 자동 저장 이관(확정된 SAVED/DISCARDED는 존중), `drop function resolve_queue_items`, `drop table reel_reports`, index·constraint·컬럼 3개(id, review_status, reviewed_at) 전부 drop.

**현재 라이브 DB 검증(실제 SQL 결과)**:
- `information_schema.columns`에서 `review_status`/`reviewed_at` 검색 + `reel_reports` 테이블 + `pg_proc`의 `resolve_queue_items` 조회 → **결과 `[]` (흔적 0건)**
- `reel_places` 현재 컬럼: `reel_id uuid, place_id uuid, position integer, created_at timestamptz` — id 컬럼도 제거 확인
- `supabase_migrations.schema_migrations` 최신 6건: `20260828130000 rollback_queue_review`, `20260828020000 harden_queue_resolution`, `20260827090000 add_reel_place_review_queue`, `20260818220000`, `20260813110000`, `20260813090000` — 3종 모두 적용됨, 롤백이 마지막.

결론: **스키마상 잔재 없음.** 다만 데이터 부작용은 남았을 수 있음 — 롤백이 PENDING이던 관계를 전부 saved_places로 밀어 넣었으므로, 사용자가 대기함에서 버리려던 장소가 보관함에 들어간 행이 존재할 수 있다(구조로는 식별 불가, reviewed 컬럼이 사라졌기 때문).

## 5. 스토리지 버킷 마이그레이션 (20260808161619_storage_buckets.sql)

전문 9줄:
```sql
insert into storage.buckets (id, name, public)
values ('place-thumbnails', 'place-thumbnails', true)
on conflict (id) do nothing;

create policy "place_thumbnails_public_read" on storage.objects
  for select
  using (bucket_id = 'place-thumbnails');
```
- 버킷 1개: `place-thumbnails`, **public=true**.
- 정책 1개: SELECT만 허용(공개 읽기, role 제한 없음). INSERT/UPDATE/DELETE 정책이 **없으므로** 업로드는 RLS를 우회하는 **service_role만 가능** — backfill 스크립트와 Edge Function이 service role key를 쓰는 이유.
- 라이브 DB 확인: `storage.buckets` → `[{"id":"place-thumbnails","public":true}]` (버킷 이거 하나뿐); `pg_policy` on `storage.objects` → `place_thumbnails_public_read`(polcmd 'r', using `bucket_id = 'place-thumbnails'`) 하나뿐.
- pgTAP 테스트는 `supabase/tests/04_storage.sql`(버킷 public 플래그 + 정책 존재, plan 문서 Task 5에 전문 수록).

**군자역 적재 스크립트에 대한 함의**: 새 버킷을 만들 필요 없이 `place-thumbnails` 버킷에 service role key로 업로드하면 되고, 공개 URL은 `{SUPABASE_URL}/storage/v1/object/public/place-thumbnails/{path}` 형식으로 즉시 접근 가능하다. 경로 컨벤션은 릴스 썸네일이 `reels/{id}[-vN].jpg`이며, 업로드 옵션은 `{ contentType: "image/jpeg", upsert: true, cacheControl: "31536000" }`, 리사이즈는 긴 변 640px JPEG q78이 기존 관례다. 캐시가 있는 URL을 교체할 때는 반드시 새 경로(버전 접미사)로 올리고 DB URL을 바꾼다.

주요 파일: `docs/save-instagram-reel-flow.md`, `docs/architecture.md`, `docs/deployment-and-operations.md`, `docs/mvp-place-matching-release-report.md`, `docs/gemini-quota-discord-alerts.md`, `docs/superpowers/specs/2026-08-09-yeogidam-mvp-design.md`, `docs/superpowers/plans/2026-08-09-yeogidam-01-supabase-foundation.md`, `supabase/scripts/backfill-photo-thumbnails.mjs`, `supabase/config.toml`, `supabase/functions/.env.example`, `supabase/migrations/20260808161619_storage_buckets.sql`, `20260808170225_grant_service_role.sql`, `20260827090000/20260828020000/20260828130000` (모두 `/private/tmp/claude-501/-Users-bean-Desktop-Repository-woowa-prototype/e87ec8a2-e853-4c40-872f-9e9d12da41a4/scratchpad/yeogidam/` 하위).