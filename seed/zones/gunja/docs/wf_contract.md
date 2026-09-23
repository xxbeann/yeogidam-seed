# 여기담 군자역 사전 적재 데이터 계약 (v1)

근거: 코드 실측 보고서(save-instagram-reel 정독), 라이브 DB 실측 보고서(프로젝트 hbbrgudsbvnwuylxqlta, 2026-09-02), 문서·스크립트 보고서. 보고서에 없는 사실은 전부 "미확인"으로 표기했다.

---

## 1. 단락 경로 성립 조건 — 공유 시 AI를 건너뛰게 하려면

사전 적재가 노리는 경로는 **"타 사용자 완료본 재사용"**(index.ts:265-276 → `copyCompletedReel()` index.ts:423-464)이다. 시드 계정이 만든 완료본을, 처음 공유하는 실사용자가 그대로 복사받는다. 이 경로에서 IG fetch·AI·Kakao 호출은 0회다.

### 필수 조건 체크리스트 (reels 시드 행 1건 기준)

| # | 조건 | 값 | 코드 근거 |
|---|---|---|---|
| 1 | `instagram_shortcode` | 원본 URL의 shortcode **대소문자 그대로** (`^[A-Za-z0-9_-]+$`) | reel.ts:14-44 (정규화 없음, 보존) |
| 2 | `processing_status` | `'COMPLETED'` | index.ts:265-276 |
| 3 | `processing_version` | **정확히 9** (현행 `PIPELINE_VERSION`). 2147483647(부분성공)은 조회 조건에 안 걸려 전파 안 됨 | index.ts:96-97, 272; reel.ts:64 |
| 4 | `reel_places` 행 ≥ 1 | `(reel_id, place_id, position)` — position 0부터 압축 순번. **0개면 copyCompletedReel이 null을 반환하고 정상 파이프라인(AI 포함)으로 떨어진다** | index.ts:382-399, 423-464 |
| 5 | `place_id` | position 0 장소의 places.id (reel_places가 없을 때의 폴백이자, 라이브 DB에서 176/176 일치하는 관례) | index.ts:382-399; DB 실측 §9 |
| 6 | `instagram_description` | 캡션 텍스트 — 새 유저의 reel 행으로 **복사됨** | index.ts:423-464 |
| 7 | `instagram_author_username` | 작성자 계정명 — 복사됨. DB CHECK `NULL OR ~ '^[a-z0-9._]{1,30}$'` | index.ts:423-464; DB CHECK |
| 8 | `instagram_thumbnail_url` | 스토리지 공개 URL — 복사됨 | index.ts:423-464 |
| 9 | `user_id` | **auth.users에 실존하는 시드 계정 uuid** (NOT NULL, ON DELETE CASCADE — 계정 삭제 시 시드 전부 소멸) | DB FK |
| 10 | `instagram_url` | canonical 형식 `https://www.instagram.com/{reel\|p\|tv}/{shortcode}/` (`reels`→`reel` 접기, 쿼리스트링 제거) | reel.ts:14-44 |
| 11 | `failure_reason` | `null` | index.ts:665-679 관례 |
| 12 | `source` | `'instagram_share'` 또는 `'url_input'` (CHECK). 복사 시 새 행은 요청 값을 쓰므로 시드 값은 기능에 무관 — 시드 식별용으로 `'url_input'` 권장 | DB CHECK; index.ts:423-464 |

연결 테이블 쪽 조건:

- **places**: `kakao_place_id` 채움(유일 자연키, `places_kakao_place_id_key` UNIQUE). `thumbnail_url`을 채워야 공유 시 `saved_places.thumbnail_url`까지 복사된다(`savePlacesForUser()`가 places.thumbnail_url을 읽음, index.ts:466-489). null이면 saved_places 썸네일도 null.
- **같은 유저 단락**(시드 계정이 재공유하는 경우)은 `shouldRetryReel()`(reel.ts:46-61)로 판정 — COMPLETED+버전 9면 단락. 사전 적재 목적에는 부차적.
- 조회는 조건 일치 행 중 **가장 오래된 행 1개**를 쓴다(index.ts:265-276). 시드가 먼저 들어가면 시드가 계속 정본 노릇을 한다 — 시드 데이터 품질 검수가 그만큼 중요하다.

주의: `/share/...` 단축링크는 파서가 거부한다(reel.ts:12, CONTENT_PATHS에 없음). 허용 hostname은 `instagram.com`/`www.instagram.com`뿐.

---

## 2. 수집 필드 명세 — 브라우저에서 릴스 1건당 캡처할 것

| 수집 필드 | 캡처 방법·규칙 | 저장 위치 |
|---|---|---|
| 원본 URL | 주소창에서 **복사**(재타이핑 금지 — shortcode 대소문자 구분). `/share/` 링크면 브라우저에서 열어 리디렉트된 `/reel/{sc}/` 또는 `/p/{sc}/` URL을 받아쓸 것 | 정규화 후 `reels.instagram_url` |
| shortcode | URL 두 번째 경로 세그먼트. 검증 `^[A-Za-z0-9_-]+$`, 대소문자 보존 | `reels.instagram_shortcode` |
| 게시물 타입 | 경로 첫 세그먼트: `/reel/`·`/reels/`(영상), `/p/`(사진), `/tv/`. canonical은 `reels`→`reel` | canonical URL 결정 + 썸네일 전략 분기 |
| 작성자 username | 프로필 표기 그대로. `^[a-z0-9._]{1,30}$` 위반이면 null로 | `reels.instagram_author_username` |
| 캡션 전문 | 게시물 캡션 텍스트 전체 | `reels.instagram_description` |
| display_url (사진만) | `{canonical}/embed/` 페이지 HTML에서 이중 이스케이프 `display_url` 추출 (backfill 스크립트 방식) | 다운로드→리사이즈→스토리지 → `reels.instagram_thumbnail_url` |
| 프레임 캡처 (영상만) | 브라우저에서 대표 프레임을 jpg로 캡처 | 리사이즈→스토리지 → `reels.instagram_thumbnail_url` |
| 캡션 속 장소명 후보들 | 캡션에 실제 등장하는 문자열 그대로(파이프라인의 sanitize 원칙과 동일) + 노출 순서 | §3 입력 + `reel_places.position` 순서 |
| 캡션 속 주소(있으면) | 원문 그대로 | `places.source_address` (선택) |
| (선택) 장소별 대표 이미지 | 릴스 프레임/사진 재사용 가능 | `places.thumbnail_url` |

참고: `reels.instagram_title` 컬럼은 존재하지만 파이프라인이 쓰지 않는다(flow.md §3, 코드 보고서 §6) — null로 둔다. 라이브 DB의 instagram_description은 og:description 형식("N likes, M comments - author - date: "…"")인데, 브라우저 캡처 캡션은 원문뿐이라 형식이 다르다. 앱 UI가 이 형식에 의존하는지는 **미확인**(§7).

---

## 3. 장소 확정 절차 — places 행 채우기

엣지 함수와 동일한 방식으로 Kakao Local API를 수동 조회한다.

1. **검색**: 파이프라인과 동일하게 **장소명 단독 1쿼리** — `GET https://dapi.kakao.com/v2/local/search/keyword.json?query={장소명}&size=15&sort=accuracy`, 헤더 `Authorization: KakaoAK {KAKAO_REST_API_KEY}` (kakao.ts:209-249 준거). 사람이 직접 후보 중 정답을 고른다(AI 판정 대체 — 사전 적재는 사람이 최종 가드).
2. **정체성 키**: 선택한 문서의 `id` → `places.kakao_place_id`. 이것이 places의 유일한 자연키이며 upsert 기준이다(`onConflict: kakao_place_id`, index.ts:733-752).
3. **컬럼 매핑**:
   - `name` ← Kakao `place_name`
   - `category` ← Kakao `category_name`
   - `road_address` / `address` ← Kakao 응답의 도로명/지번 주소 (코드가 읽는 정확한 응답 필드명은 보고서에 명시 안 됨 — 통상 `road_address_name`/`address_name`이나 로더 작성 전 kakao.ts:141-175 확인 요망, **미확인**)
   - `latitude`/`longitude` ← Kakao `y`/`x`. **검증: 위도 33–39, 경도 124–132** (kakao.ts:141-175)
   - `kakao_place_url` ← **생성값** `https://map.kakao.com/link/map/{kakao_place_id}` — Kakao 응답의 place_url이 아님(kakao.ts:205-207)
   - `telephone` ← Kakao `phone`
   - `source_address` ← 캡션 주소 원문(있을 때만), 없으면 null
   - `thumbnail_url`/`thumbnail_source` ← §5. 수동 적재는 `thumbnail_source='manual'`(CHECK 허용값)
   - `google_place_id`, `photo_attribution` ← null (Google 미사용)
4. **중복 판정**: 군자·광진권에 이미 30행이 존재한다(DB 보고서 §8 목록 — 툭툭탁 1474074427, 사이사이 1319395321, 보난자커피 군자점 1928816021 등). 판정 기준은 오직 `kakao_place_id` 일치. INSERT는 반드시 `ON CONFLICT (kakao_place_id) DO UPDATE`로 쓰되 기존 데이터는 보존하고 **빈 썸네일만 채우는** coalesce 패턴을 쓴다(§4 템플릿). 기존 행에 이미 thumbnail_url이 있으면 그대로 둔다 — 파이프라인도 기존 썸네일을 재사용한다(index.ts:754-761).

---

## 4. INSERT SQL 템플릿

FK 순서: 시드 유저(auth.users 실존 확인) → places → reels(place_id 참조) → reel_places. `reel_uuid`는 **로더가 미리 생성**한다(스토리지 경로와 reels.id에 같은 값을 써야 하므로). CHECK 제약: `processing_version > 0`, `position >= 0`, status·source·failure_reason·username 패턴은 §1 표 값이면 통과.

### 영상 릴스 + 장소 2곳 (완전판)

```sql
begin;

with
p0 as (
  insert into public.places
    (kakao_place_id, name, category, road_address, address,
     latitude, longitude, kakao_place_url, telephone, source_address,
     thumbnail_url, thumbnail_source)
  values
    ('1474074427', '툭툭탁', '음식점 > 아시아음식 > 태국음식',
     '서울 광진구 (도로명주소)', '서울 광진구 군자동 49-1',
     37.5500000, 127.0790000,
     'https://map.kakao.com/link/map/1474074427', '02-000-0000', null,
     'https://hbbrgudsbvnwuylxqlta.supabase.co/storage/v1/object/public/place-thumbnails/<REEL_UUID>-0-manual.jpg',
     'manual')
  on conflict (kakao_place_id) do update
    set thumbnail_url    = coalesce(public.places.thumbnail_url, excluded.thumbnail_url),
        thumbnail_source = coalesce(public.places.thumbnail_source, excluded.thumbnail_source)
  returning id
),
p1 as (
  insert into public.places
    (kakao_place_id, name, category, road_address, address,
     latitude, longitude, kakao_place_url, telephone, source_address,
     thumbnail_url, thumbnail_source)
  values
    ('1928816021', '보난자커피 군자점', '음식점 > 카페',
     '서울 광진구 (도로명주소)', '서울 광진구 군자동 270',
     37.5500000, 127.0790000,
     'https://map.kakao.com/link/map/1928816021', null, null,
     null, null)
  on conflict (kakao_place_id) do update
    set thumbnail_url    = coalesce(public.places.thumbnail_url, excluded.thumbnail_url),
        thumbnail_source = coalesce(public.places.thumbnail_source, excluded.thumbnail_source)
  returning id
),
r as (
  insert into public.reels
    (id, user_id, instagram_url, instagram_shortcode, source,
     processing_status, processing_version, failure_reason,
     instagram_description, instagram_author_username, instagram_thumbnail_url,
     place_id)
  values
    ('<REEL_UUID>', '<SEED_USER_UUID>',
     'https://www.instagram.com/reel/DcXxXxXxXxX/', 'DcXxXxXxXxX', 'url_input',
     'COMPLETED', 9, null,
     '캡션 전문 …', 'author_username',
     'https://hbbrgudsbvnwuylxqlta.supabase.co/storage/v1/object/public/place-thumbnails/reels/<REEL_UUID>.jpg',
     (select id from p0))
  on conflict (user_id, instagram_shortcode) where instagram_shortcode is not null
    do nothing
  returning id
)
insert into public.reel_places (reel_id, place_id, position)
select r.id, p.id, p.pos
from r
cross join lateral (
  select id, 0 as pos from p0
  union all
  select id, 1 as pos from p1
) p
on conflict (reel_id, place_id) do nothing;

commit;
```

- 사진 게시물 버전은 두 값만 다르다: `instagram_url = 'https://www.instagram.com/p/{shortcode}/'`, 썸네일 원본이 embed display_url(§5a).
- `on conflict (user_id, instagram_shortcode) where instagram_shortcode is not null`은 partial unique index(`reels_user_instagram_shortcode_key`) 추론 문법이다(PG 17). 재실행 시 reels가 do nothing으로 스킵되면 reel_places도 안 들어가므로, **같은 shortcode 재적재는 지원하지 않는 단순 멱등**이다 — 수정이 필요하면 해당 시드 행을 지우고 다시 넣는다.
- `created_at`/`updated_at`은 DB 기본값(now()) 사용. COMPLETED 행은 updated_at 신선도 검사를 받지 않는다(reel.ts:46-61).

### CSV로 갈 경우의 헤더 (로더 스크립트 입력용)

reels.csv (릴스 1행):
```
shortcode,post_type,author_username,caption,thumbnail_file,source
```
(post_type ∈ reel|p|tv. 로더가 reel_uuid 생성, canonical URL 조립, thumbnail_file 업로드 후 공개 URL 주입)

places.csv (장소 1행):
```
kakao_place_id,name,category,road_address,address,latitude,longitude,telephone,source_address,thumbnail_file
```
(kakao_place_url은 로더가 `https://map.kakao.com/link/map/{kakao_place_id}`로 생성)

reel_places.csv (연결 1행 — uuid 대신 자연키로 연결):
```
shortcode,kakao_place_id,position
```

---

## 5. 썸네일 전략

**공통 규격** (backfill-photo-thumbnails.mjs와 동일): 긴 변 640px 이하 리사이즈, JPEG 품질 78, 버킷 `place-thumbnails`(public, 유일 버킷), 업로드 옵션 `{ contentType: "image/jpeg", upsert: true, cacheControl: "31536000" }`, 공개 URL은 `{SUPABASE_URL}/storage/v1/object/public/place-thumbnails/{path}` 문자열 조립. 업로드는 **service role key로만 가능**(storage.objects에 INSERT 정책 0개 — 마이그레이션 20260808161619 실측).

**(a) 사진 게시물**: `{canonical}/embed/` 페이지를 모바일 UA로 fetch → 이중 이스케이프 JSON에서 정규식 `/display_url\\+"\s*:\s*\\+"(.+?)\\+"/`로 추출 → `\uXXXX` 디코드, `\/`→`/` → https 확인. 요청 간 2000ms sleep(레이트리밋 회피). 리사이즈 후 경로 `reels/{REEL_UUID}.jpg`로 업로드.

**(b) 영상 프레임 캡처**: 브라우저 캡처 jpg 파일을 같은 규격으로 리사이즈해 동일 경로 `reels/{REEL_UUID}.jpg` 업로드. 코드 예시(backfill 패턴 그대로):

```js
const supabase = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY);
const path = `reels/${reelUuid}.jpg`;   // 장소 썸네일은 `${reelUuid}-${position}-manual.jpg`
await supabase.storage.from("place-thumbnails").upload(path, jpegBuffer, {
  contentType: "image/jpeg", upsert: true, cacheControl: "31536000",
});
const publicUrl = `${process.env.SUPABASE_URL}/storage/v1/object/public/place-thumbnails/${path}`;
```

**장소 썸네일**: 릴스 프레임/사진을 재사용해 `{REEL_UUID}-{position}-manual.jpg`로 올리고 `thumbnail_source='manual'`. Google Places 사진은 쓰지 않는다 — 재호스팅이 정책 위반 소지로 출시 전 해결 과제로 명시돼 있고(deployment §9) 월 900회 쿼터도 아낀다.

**인스타 CDN URL을 DB에 그대로 넣으면 안 되는가 — 안 된다.** 근거: ① 문서 계약이 "외부 URL을 그대로 두지 않고 place-thumbnails 버킷에 업로드"(flow.md §7). ② 라이브 DB 실측에서 인스타 CDN 도메인 0행 — reels 썸네일 241행 전부 supabase.co, places 379행 전부 supabase.co. ③ 코드상 직링크는 릴스 썸네일의 **재호스팅 실패 시 폴백**일 뿐이고(index.ts:528-543) 장소 썸네일은 폴백조차 없이 null이다(index.ts:834-941). CDN URL의 만료 시점 자체는 보고서에 없어 미확인이지만, 계약·실측·코드 세 근거 모두 재호스팅이 정본이다.

**교체 시 규칙**: cacheControl 1년이므로 이미 배포된 URL의 이미지를 바꿀 때는 같은 경로 덮어쓰기가 아니라 **새 경로(-v2 등 버전 접미사)로 올리고 DB URL을 교체**한다(backfill 스크립트의 -v2 전략).

---

## 6. 적재 방법 3안 비교

| 방안 | 절차 | 평가 |
|---|---|---|
| A. SQL 에디터 | §4 트랜잭션 SQL을 대시보드에 붙여넣기 | 설치 불요. 단, **썸네일 업로드가 SQL로 불가능**해서 스토리지는 어차피 별도 작업. 건수 많으면 오타·누락 위험. 소량 수정용 보조 수단 |
| B. supabase CLI / psql | `psql`로 접속해 SQL 실행 또는 `\copy`로 CSV 적재 | 클라우드 접속 문자열·풀러 설정이 보고서에 없음(미확인). 스토리지 업로드 문제는 A와 동일 |
| C. Node 스크립트 (권장) | backfill-photo-thumbnails.mjs 변형: CSV 3종 읽기 → embed display_url 추출(사진)·프레임 파일 읽기(영상) → Jimp 0.22.12 리사이즈(640px/q78) → 스토리지 업로드 → supabase-js로 places upsert→reels insert→reel_places insert | **검증된 기존 패턴 그대로**: `SUPABASE_URL`+`SUPABASE_SERVICE_ROLE_KEY` 환경변수 인증, 행 단위 try/catch, done/skipped/failed 카운터, embed 요청 간 2000ms sleep, 공개 URL 문자열 조립. 썸네일과 DB를 한 번에 처리하는 유일한 방안 |

권장: **C 단독**. 이 세션의 MCP는 읽기 전용이므로 실제 삽입은 반드시 이 스크립트(또는 A)로 별도 실행해야 한다. service role key는 gitignore된 env로만 주입하고 문서·Git에 남기지 않는다(운영 문서 규칙).

---

## 7. 미확인·위험 목록

1. **PIPELINE_VERSION 드리프트 (최대 위험)**: 재사용 조회는 `processing_version=9` **정확 일치**다. 함수가 버전 10으로 재배포되는 순간 시드 전체가 무효(조회 안 됨)가 된다. 적재 직전에 배포된 index.ts의 `PIPELINE_VERSION`을 반드시 재확인하고, 버전 업 시 시드 일괄 UPDATE 계획이 필요하다.
2. **시드 계정 소멸 리스크**: `reels.user_id → auth.users ON DELETE CASCADE`. 시드 계정이 delete-account를 타거나 `reset_test_data()`(auth.users+places 전체 삭제)가 실행되면 시드가 전부 사라진다. 삭제 금지 전용 시드 계정 확보 필요 — 어느 계정을 쓸지는 미정.
3. **instagram_description 형식**: 라이브 데이터는 og:description 형식(좋아요 수·날짜 접두)이고 브라우저 캡처는 캡션 원문이다. 앱 UI가 전자의 형식을 파싱·의존하는지 미확인. 클라이언트(frontend 브랜치) 확인 전에는 표시 차이 가능성 있음.
4. **Kakao 응답→road_address/address 매핑 필드명**: 보고서에 정확한 소스 필드명이 없음. 로더 작성 전 kakao.ts:141-175 실물 확인 필요.
5. **영상 대표 프레임의 원본 커버와의 차이**: 파이프라인은 og:image를 쓰지만 우리는 임의 프레임을 캡처한다. 시각적 차이만 있고 기능 영향은 없으나, 어느 프레임이 커버인지 판별 기준은 미확인.
6. **시드가 정본이 되는 구조**: 재사용 조회는 가장 오래된 COMPLETED v9 행을 쓴다. 시드의 장소 매칭이 틀리면 이후 모든 공유자에게 틀린 데이터가 전파되고 자동 교정 경로가 없다. 적재 전 장소 매칭 전수 검수 필수.
7. **saved_places 썸네일 비정규화**: 공유 시점의 places.thumbnail_url이 saved_places로 복사되고 이후 갱신되지 않는다(ignoreDuplicates). 시드 썸네일을 나중에 교체해도 이미 저장한 유저에게는 옛 URL이 남는다.
8. **psql 클라우드 접속 정보**: 보고서 범위 밖(미확인). B안을 택할 경우 별도 확인.
9. **MCP 읽기 전용**: 이 세션에서는 검증 조회만 가능하고 삽입 불가 — 실행은 §6-C 스크립트로.
10. **reels.id 명시 삽입**: 기본값이 gen_random_uuid()인 컬럼에 로더가 생성한 uuid를 명시 삽입하는 방식 자체는 표준 동작이나, 기존 코드베이스에 선례가 없다는 점만 유의(위험 낮음).