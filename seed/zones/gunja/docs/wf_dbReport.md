# 여기담 라이브 DB 실측 결과 (프로젝트 hbbrgudsbvnwuylxqlta, 2026-09-02 새벽 기준)

모든 결과는 mcp__supabase__execute_sql 실행 실측값. 마이그레이션 파일이 아니라 실제 DB 상태다.

## 1. 전체 DDL (information_schema.columns, public 스키마)

실행 SQL: `SELECT table_name, ordinal_position, column_name, data_type, udt_name, is_nullable, column_default FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name, ordinal_position;`

### reels
| # | 컬럼 | 타입 | NULL | 기본값 |
|---|---|---|---|---|
| 1 | id | uuid | NO | gen_random_uuid() |
| 2 | user_id | uuid | NO | — |
| 3 | place_id | uuid | YES | — |
| 4 | instagram_url | text | NO | — |
| 5 | instagram_title | text | YES | — |
| 6 | instagram_description | text | YES | — |
| 7 | instagram_thumbnail_url | text | YES | — |
| 8 | source | text | NO | 'instagram_share'::text |
| 9 | processing_status | text | NO | 'PENDING'::text |
| 10 | failure_reason | text | YES | — |
| 11 | created_at | timestamptz | NO | now() |
| 12 | updated_at | timestamptz | NO | now() |
| 13 | instagram_shortcode | text | YES | — |
| 14 | processing_version | int4 | NO | 1 |
| 15 | instagram_author_username | text | YES | — |

### places
| # | 컬럼 | 타입 | NULL | 기본값 |
|---|---|---|---|---|
| 1 | id | uuid | NO | gen_random_uuid() |
| 2 | kakao_place_id | text | YES | — |
| 3 | name | text | NO | — |
| 4 | category | text | YES | — |
| 5 | road_address | text | YES | — |
| 6 | address | text | YES | — |
| 7 | latitude | float8 | YES | — |
| 8 | longitude | float8 | YES | — |
| 9 | kakao_place_url | text | YES | — |
| 11 | telephone | text | YES | — |
| 12 | created_at | timestamptz | NO | now() |
| 13 | google_place_id | text | YES | — |
| 14 | thumbnail_url | text | YES | — |
| 15 | thumbnail_source | text | YES | — |
| 16 | photo_attribution | text | YES | — |
| 17 | source_address | text | YES | — |

주의: ordinal 10이 비어 있음(드롭된 컬럼 흔적).

### reel_places
| 컬럼 | 타입 | NULL | 기본값 |
|---|---|---|---|
| reel_id | uuid | NO | — |
| place_id | uuid | NO | — |
| position | int4 | NO | — |
| created_at | timestamptz | NO | now() |

### saved_places
| 컬럼 | 타입 | NULL | 기본값 |
|---|---|---|---|
| id | uuid | NO | gen_random_uuid() |
| user_id | uuid | NO | — |
| place_id | uuid | NO | — |
| thumbnail_url | text | YES | — |
| created_at | timestamptz | NO | now() |

### reel_place_match_failures
| 컬럼 | 타입 | NULL | 기본값 |
|---|---|---|---|
| reel_id | uuid | NO | — |
| guess_index | int4 | NO | — |
| place_name | text | NO | — |
| source_address | text | YES | — |
| source_region | text | YES | — |
| failure_stage | text | NO | — |
| failure_reason | text | NO | — |
| search_origin | text | NO | — |
| classifier_reason | text | YES | — |
| candidate_count | int4 | NO | 0 |
| candidate_ids | text[] | NO | '{}'::text[] |
| created_at | timestamptz | NO | now() |

### profiles
| 컬럼 | 타입 | NULL | 기본값 |
|---|---|---|---|
| id | uuid | NO | — (auth.users FK) |
| nickname | text | YES | — |
| description | text | YES | — |
| avatar_url | text | YES | — |
| created_at | timestamptz | NO | now() |
| updated_at | timestamptz | NO | now() |

### provider_usage_monthly
| 컬럼 | 타입 | NULL | 기본값 |
|---|---|---|---|
| provider | text | NO | — |
| month_start | date | NO | — |
| request_count | int4 | NO | 0 |
| updated_at | timestamptz | NO | now() |

## 2. 제약·인덱스 (pg_constraint + pg_indexes)

### PK
- places_pkey: PRIMARY KEY (id)
- reels_pkey: PRIMARY KEY (id)
- reel_places_pkey: PRIMARY KEY (reel_id, place_id)
- saved_places_pkey: PRIMARY KEY (id)
- reel_place_match_failures_pkey: PRIMARY KEY (reel_id, guess_index)
- profiles_pkey: PRIMARY KEY (id)
- provider_usage_monthly_pkey: PRIMARY KEY (provider, month_start)

### FK (참조 방향·on delete)
- reels.user_id → auth.users(id) ON DELETE CASCADE
- reels.place_id → places(id) ON DELETE **SET NULL**
- reel_places.reel_id → reels(id) ON DELETE CASCADE
- reel_places.place_id → places(id) ON DELETE CASCADE
- saved_places.user_id → auth.users(id) ON DELETE CASCADE
- saved_places.place_id → places(id) ON DELETE CASCADE
- reel_place_match_failures.reel_id → reels(id) ON DELETE CASCADE
- profiles.id → auth.users(id) ON DELETE CASCADE

### UNIQUE 제약·유니크 인덱스
- **places 정체성 키: `places_kakao_place_id_key` UNIQUE (kakao_place_id)** — 이것이 places의 유일한 자연키. google_place_id에는 유니크 없음(idx_places_google_place_id는 일반 btree).
- **reels shortcode 유니크: `reels_user_instagram_shortcode_key` — CREATE UNIQUE INDEX ... ON reels (user_id, instagram_shortcode) WHERE (instagram_shortcode IS NOT NULL)`** — 전역 유니크가 아니라 **유저별(partial) 유니크**. 같은 shortcode를 다른 유저는 각자 가질 수 있음.
- reel_places_reel_id_position_key: UNIQUE (reel_id, position)
- saved_places_user_id_place_id_key: UNIQUE (user_id, place_id)

### CHECK 제약 (원문 그대로)
- reels_processing_status_check: `processing_status IN ('PENDING','PROCESSING','COMPLETED','FAILED')`
- reels_failure_reason_check: `failure_reason IN ('IG_FETCH_FAILED','IG_CAPTION_NOT_FOUND','PROVIDER_CONFIG_MISSING','GEMINI_PLACE_NOT_FOUND','KAKAO_PLACE_NOT_FOUND','PLACE_NOT_FOUND','UNKNOWN')`
- reels_source_check: `source IN ('instagram_share','url_input')`
- reels_instagram_author_username_check: `NULL OR ~ '^[a-z0-9._]{1,30}$'`
- reels_processing_version_check: `processing_version > 0`
- places_thumbnail_source_check: `thumbnail_source IN ('google_places','instagram','kakao','manual')`
- reel_places_position_check: `position >= 0`
- reel_place_match_failures_failure_stage_check: `IN ('KAKAO_SEARCH','AI_REVIEW','FINAL_GUARD')`
- reel_place_match_failures_failure_reason_check: `IN ('NO_KAKAO_CANDIDATE','NO_KAKAO_CANDIDATE_AFTER_EXPANSION','AI_JUDGMENT_UNAVAILABLE','AMBIGUOUS_SAME_NAME','NAME_MISMATCH','ADDRESS_CONFLICT','INSUFFICIENT_CONTEXT','AI_SELECTED_UNKNOWN_CANDIDATE','REGION_CONFLICT','ROAD_CONFLICT','BUILDING_NUMBER_CONFLICT','UNRESOLVED_MULTI_REGION','INSUFFICIENT_ADDRESS_EVIDENCE')` — 13종 (메모리의 "7종"보다 늘어남)
- reel_place_match_failures_search_origin_check: `IN ('INITIAL','EXPANDED_NAME_ONLY')`
- reel_place_match_failures_classifier_reason_check: `NULL OR IN ('NO_VERIFIED_CANDIDATE','MULTIPLE_VERIFIED_CANDIDATES')`
- reel_place_match_failures_guess_index_nonnegative_check: `guess_index >= 0`
- reel_place_match_failures_candidate_count_check: `candidate_count >= 0`
- provider_usage_monthly_request_count_check: `request_count >= 0`

### 일반 인덱스
- idx_reels_user_created (user_id, created_at DESC)
- idx_reels_user_place (user_id, place_id)
- idx_reels_instagram_shortcode_completed (instagram_shortcode, created_at) WHERE processing_status='COMPLETED' AND instagram_shortcode IS NOT NULL — 완료된 릴스 재사용(캐시) 조회용으로 보임
- idx_reel_places_place (place_id)
- idx_saved_places_user_created (user_id, created_at DESC)
- idx_places_google_place_id (google_place_id)
- idx_reel_place_match_failures_reason (failure_reason, created_at DESC)

## 3. enum 타입

`SELECT t.typname, e.enumlabel FROM pg_type t JOIN pg_enum e ... WHERE n.nspname='public'` → **결과 0행. public 스키마에 사용자 정의 enum이 하나도 없다.** 모든 상태값은 text + CHECK 제약으로 구현됨(위 2번 참조).

## 4. 트리거·함수

information_schema.triggers는 public에서 0행이었으나(권한 소유 이슈로 추정) pg_trigger 직접 조회로 확인:

| 테이블 | 트리거 | 정의 |
|---|---|---|
| auth.users | on_auth_user_created | AFTER INSERT FOR EACH ROW EXECUTE handle_new_user() |
| public.profiles | set_profiles_updated_at | BEFORE UPDATE FOR EACH ROW EXECUTE set_updated_at() |
| public.reels | set_reels_updated_at | BEFORE UPDATE FOR EACH ROW EXECUTE set_updated_at() |

(storage.buckets/objects에는 Supabase 기본 protect_delete 등만 있음. **places, reel_places, saved_places, reel_place_match_failures에는 트리거 없음.**)

public 함수 4개 (pg_get_functiondef 전문 확인):

1. **handle_new_user()** — SECURITY DEFINER, search_path=public. auth.users INSERT 시 `profiles(id, nickname, avatar_url)`에 `raw_user_meta_data->>'nickname'` coalesce `->>'name'`, `->>'avatar_url'` 삽입.
2. **reserve_google_places_thumbnail() returns boolean** — SECURITY DEFINER. provider='google_places_thumbnail', month_start=`date_trunc('month', now() at time zone 'UTC')::date`로 upsert하며 `request_count < 900`일 때만 +1, returning이 null이면 false(=월 900회 상한 예약 실패). 월 기준이 **UTC**임에 주의.
3. **reset_test_data() returns text** — SECURITY DEFINER, search_path=''. `delete from auth.users; delete from public.places;` 실행 후 '초기화 완료: 계정, 프로필, 릴스, 저장장소, 장소 전부 삭제됨' 반환. (auth.users CASCADE로 profiles·reels·saved_places가, places CASCADE로 reel_places가 지워지는 구조. **reels 삭제 없이도 match_failures는 reels CASCADE로 소멸.**)
4. **set_updated_at()** — `new.updated_at = now()` BEFORE UPDATE 트리거 함수.

## 5. RLS 정책 전부 (pg_policies)

모두 PERMISSIVE. **INSERT/UPDATE 정책이 대부분 없음 → 쓰기는 service_role(파이프라인)만 가능한 구조.**

| 테이블 | 정책명 | 롤 | 명령 | USING | WITH CHECK |
|---|---|---|---|---|---|
| places | places_select_all | authenticated | SELECT | true | — |
| profiles | profiles_select_own | authenticated | SELECT | auth.uid() = id | — |
| profiles | profiles_update_own | authenticated | UPDATE | auth.uid() = id | auth.uid() = id |
| reels | reels_select_own | authenticated | SELECT | auth.uid() = user_id | — |
| reels | reels_delete_own | authenticated | DELETE | auth.uid() = user_id | — |
| reel_places | reel_places_select_own | authenticated | SELECT | EXISTS(reels WHERE reels.id=reel_id AND reels.user_id=auth.uid()) | — |
| reel_place_match_failures | reel_place_match_failures_select_own | authenticated | SELECT | EXISTS(reels 동일 패턴) | — |
| saved_places | saved_places_select_own | authenticated | SELECT | auth.uid() = user_id | — |
| saved_places | saved_places_delete_own | authenticated | DELETE | auth.uid() = user_id | — |
| storage.objects | place_thumbnails_public_read | public | SELECT | bucket_id = 'place-thumbnails' | — |

클라이언트 INSERT 정책이 0개: reels/saved_places 생성은 전부 서버(edge function, service_role) 경유. anon 롤 정책도 0개(places조차 authenticated만 SELECT).

## 6. 실데이터 샘플

### reels — 사진 게시물 (`instagram_url LIKE '%/p/%'`) 3행
1. id=7262fb29-7909-46f1-8c84-9400d24086fa, user_id=3f9b635e-…, place_id=3b5d33c0-…, url=`https://www.instagram.com/p/DZpgLgWiV9-/`, title=빈문자열, description="1,633 likes, 80 comments - jeonga_ming - June 16, 2026: "(🏷️저장) 해방촌 맛집 전부 가보고 정한 베스트 7…", thumbnail=`https://hbbrgudsbvnwuylxqlta.supabase.co/storage/v1/object/public/place-thumbnails/reels/7262fb29-…-v2.jpg`, source=instagram_share, COMPLETED, shortcode=DZpgLgWiV9-, **processing_version=2147483647**, author=jeonga_ming
2. id=341cfb81-…, url=`/p/DcDv-T-Eseu/`, COMPLETED, source=instagram_share, thumbnail=같은 스토리지 패턴 `reels/341cfb81-…-v2.jpg`, processing_version=2147483647, author=cafe.ing
3. id=ef56f9ad-…, url=`/p/Db3BEFsCQE7/`, **place_id=null, FAILED, failure_reason=KAKAO_PLACE_NOT_FOUND**, source=url_input, processing_version=9, thumbnail은 그래도 존재(`reels/ef56f9ad-…-v2.jpg`)

### reels — 영상 릴스 (`%/reel%`) 3행
1. id=1caef38e-…, url=`https://www.instagram.com/reel/DcVaTEdRMyP/`, FAILED/KAKAO_PLACE_NOT_FOUND, processing_version=9, thumbnail=`…/place-thumbnails/reels/1caef38e-….jpg` (v2 접미사 없음)
2. id=da19c82b-…, url=`/reel/Db7uKcchPB7/`, COMPLETED, place_id=09ebcce1-…, processing_version=9, thumbnail=`reels/da19c82b-….jpg`
3. id=ee1857e9-…, url=`/reel/DcF4Wj7zQQW/`, COMPLETED, source=url_input, processing_version=2147483647, thumbnail=`reels/ee1857e9-….jpg`

**썸네일 URL 형태: 인스타 CDN이 아니라 전부 자체 스토리지 공개 URL.** 도메인 `hbbrgudsbvnwuylxqlta.supabase.co`, 경로 `/storage/v1/object/public/place-thumbnails/reels/{reel_id}.jpg` 또는 `…{reel_id}-v2.jpg`. 도메인 분포 GROUP BY: supabase.co 241행, NULL 14행(전부 FAILED 상태). 인스타 CDN(cdninstagram/fbcdn) 0행.

`processing_version` 값은 9와 2147483647(INT_MAX, "재처리 금지" 마커로 추정) 두 계열이 관찰됨.

### places 5행 (전 컬럼, 최신순)
1. 09ebcce1-…: kakao_place_id=466661274, name=마토리, category="음식점 > 간식 > 닭강정", road_address="전남광주통합특별시 서구 염화로 136-1", address="전남광주통합특별시 서구 화정동 831-2", lat=35.1430349050769, lng=126.87942154899, kakao_place_url=`https://map.kakao.com/link/map/466661274`, tel=010-3708-0285, google_place_id=ChIJbbEhbaCLcTURMkBbtMp4Ees, thumbnail_url=`…/place-thumbnails/da19c82b-…-0-google.jpg`, thumbnail_source=google_places, photo_attribution=김미희, source_address="광주 서구 화정동 831-2"
2. 27697147-…: 효죽공영주차장(주차장 카테고리도 저장됨), kakao 20589200, tel=null, thumbnail=`ee1857e9-…-0-google.jpg`, source_address=null
3. 8a2e92a9-…: 래인 구월직영점, 인천 남동구, thumbnail=`db3f4bb4-…-0-google.jpg`
4. e4dc4b08-…: 베르베르, 서울 용산구, thumbnail=`8bd6e694-…-4-google.jpg` (photo_attribution="빌라커피" — 구글 포토 기여자명이 엉뚱할 수 있음)
5. bb91f526-…: 춈, 서울 용산구, thumbnail=`8bd6e694-…-3-google.jpg`

places.thumbnail_url 도메인 분포: 전부 supabase.co (google_places 264행 + instagram 115행 = 379행, NULL 0). **places 썸네일 객체 경로는 `{reel_id}-{guess_index}-google.jpg` 패턴** — 그 장소를 처음 발견한 릴스 id 기준.

### reel_places 5행 (최신순)
```
(da19c82b, 09ebcce1, position 0)
(ee1857e9, 27697147, position 0)
(db3f4bb4, 8a2e92a9, position 0)
(8bd6e694, e4dc4b08, position 4)
(8bd6e694, bb91f526, position 3)
```
한 릴스(8bd6e694)가 position 3, 4 등 다중 장소 보유 — 멀티플레이스 릴스 실존.

### saved_places 3행 (최신순)
```
(82b9555c, user 51e1426b, place 09ebcce1, thumbnail=…/place-thumbnails/da19c82b-…-0-google.jpg)
(8c6866d5, user 9e0a9ad0, place 27697147, thumbnail=…/ee1857e9-…-0-google.jpg)
(c02f4f9e, user 9e0a9ad0, place 8a2e92a9, thumbnail=…/db3f4bb4-…-0-google.jpg)
```
saved_places.thumbnail_url이 places.thumbnail_url과 동일 값으로 비정규화 복사돼 있음.

### status 분포 (GROUP BY)
```
COMPLETED 176 / FAILED 79 (총 255, PENDING·PROCESSING 0)
```
FAILED의 failure_reason 분포: KAKAO_PLACE_NOT_FOUND 47, GEMINI_PLACE_NOT_FOUND 23, IG_CAPTION_NOT_FOUND 6, IG_FETCH_FAILED 3.

## 7. 스토리지

- **버킷 1개뿐**: id=name=`place-thumbnails`, **public=true**, file_size_limit=null, allowed_mime_types=null, created 2026-08-10.
- objects 총 819개, 전부 이 버킷. 경로 패턴 3종:
  - `reels/{reel_id}.jpg` 또는 `reels/{reel_id}-v2.jpg` — 릴스 대표 썸네일, 325개
  - `{reel_id}-{guess_index}-google.jpg` — 구글 플레이스 장소 사진, 257개
  - `{reel_id}-{guess_index}-instagram-v2.jpg` (구형은 -instagram.jpg 계열) — 인스타 발 장소 썸네일, 237개
- content-type 샘플: 전부 `image/jpeg` (크기 32~94KB대).

## 8. 군자·광진 기존 데이터 (사전 적재 중복 회피용)

`address/road_address/name LIKE '%군자%' OR '%광진%'` → **30행 존재.** 전부 서울 광진구. kakao_place_id가 유니크 키이므로 사전 적재 시 이 목록의 kakao_place_id와 충돌하면 upsert해야 한다. 전체 목록 (name / kakao_place_id / 법정동):

- 윤숲 후르츠산도점 / 1775568752 / 중곡동
- 냉삼 마당 본점 / 1313431778 / 능동
- 툭툭탁 / 1474074427 / 군자동 49-1
- 후룩누들바 군자 / 1258594082 / 중곡동
- 매매코사메 / 243685934 / 중곡동
- 사이사이 / 1319395321 / 군자동 53-10
- 야키토리 루왁 / 1755477653 / 군자동 49-1
- 쟈쟈마오차이 / 1737190149 / 자양동
- 오늘동 군자점 / 1937492326 / 중곡동
- 보난자커피 군자점 / 1928816021 / 군자동 270
- 하푸브런치바 / 178257331 / 자양동
- 홍별감네 / 1905929527 / 중곡동
- 수 숯불직화꼬치바베큐 / 16732329 / 중곡동
- 향미숯불양꼬치 중곡본점 / 776504102 / 중곡동
- 유니드라멘 / 988572179 / 중곡동
- 띠용마켓 / 588610776 / 군자동 53-20 (생활용품점 카테고리)
- 짐스 하이드어웨이 / 269346124 / 군자동 45-19
- 에스티비커피바 / 1727701132 / 중곡동
- 포남딘 / 64583318 / 중곡동
- 윤키 / 98016856 / 중곡동
- 이이요 / 861945610 / 능동
- 연필 / 1107844606 / 군자동 49-17
- 윤숲과자점 / 1786457619 / 중곡동
- 소공주 / 1719725648 / 군자동 474-10
- 포르타로싸 / 111429207 / 중곡동
- 히자시 / 1614765627 / 중곡동
- 로컬타코야끼 군자 / 1372748435 / 군자동 45-41
- 멕시칼리 / 1130537615 / 능동
- 뉴웨이브서울 / 1602523591 / 화양동
- 오다 브네 / 807472188 / 군자동 362-1

## 9. 정합성 실측

전체 카운트: **reels 255 / places 379 / reel_places 437 / saved_places 428 / reel_place_match_failures 136 / profiles 27 / auth.users 27 / provider_usage_monthly 2행.**

- **reels에 user 소유 개념 있음**: `reels.user_id uuid NOT NULL → auth.users ON DELETE CASCADE`. 릴스는 유저 소유물이며 공유 캐시가 아님(단, shortcode 유니크가 user별이라 유저 간 동일 릴스 중복 저장 가능 — 완료본 재사용은 idx_reels_instagram_shortcode_completed로 조회하는 구조).
- 255 reels 중 COMPLETED 176 = place_id NOT NULL 176 = reel_places에 등장하는 distinct reel 176. **COMPLETED인데 reel_places 없는 릴스 0.** FAILED 79는 place_id=null.
- **reels.place_id는 항상 position=0 장소와 일치(176/176)** — "대표 장소" 비정규화 컬럼.
- reel_places 437행 / distinct place 371 → 릴스당 평균 2.48곳(멀티플레이스). places 379 중 reel_places에 안 잡히는 8곳 존재(대표 place_id로만 연결됐거나 잔여).
- saved_places 428 vs reel_places 437: (user,place) 유니크 dedup 결과. **saved_places인데 같은 유저의 reel_places 근거가 없는 행 17개**(릴스 삭제 후 저장만 남은 케이스), **reel_places인데 saved 안 된 조합 12개**(중복 장소 dedup 또는 유저가 저장 해제).
- 유저 분포: 릴스 보유 유저 15명, 저장장소 보유 유저 13명 (전체 계정 27).
- reel_place_match_failures 136행 분포(stage/reason): AI_REVIEW·INSUFFICIENT_CONTEXT 37, FINAL_GUARD·NAME_MISMATCH 27, KAKAO_SEARCH·NO_KAKAO_CANDIDATE 18, AI_REVIEW·NAME_MISMATCH 13, AI_REVIEW·AMBIGUOUS_SAME_NAME 12, FINAL_GUARD·INSUFFICIENT_CONTEXT 10, AI_REVIEW·ADDRESS_CONFLICT 10, KAKAO_SEARCH·NO_KAKAO_CANDIDATE_AFTER_EXPANSION 3, FINAL_GUARD·ADDRESS_CONFLICT 3, AI_REVIEW·AI_JUDGMENT_UNAVAILABLE 1, FINAL_GUARD·REGION_CONFLICT 1, FINAL_GUARD·BUILDING_NUMBER_CONFLICT 1.
- provider_usage_monthly: google_places_thumbnail 2026-08 = 406, 2026-09 = 17 (상한 900/월).

## 드리프트·주의 포인트 (다음 에이전트용)

1. enum 타입 없음 — 전부 text+CHECK. 마이그레이션 파일에 enum이 있다면 그건 롤백된 과거다.
2. reels shortcode 유니크는 (user_id, instagram_shortcode) partial — 전역 아님.
3. places 유일 자연키는 kakao_place_id. google_place_id 중복 가능.
4. 클라이언트 롤에는 INSERT 정책이 전혀 없고 UPDATE는 profiles만 — 쓰기 전부 service_role 경유.
5. 썸네일은 인스타 CDN 핫링크가 아니라 place-thumbnails 공개 버킷에 재호스팅(v2 접미사 세대 혼재).
6. reset_test_data()는 auth.users와 places만 지우고 나머지는 CASCADE 의존. provider_usage_monthly는 안 지움.
7. processing_version에 2147483647(INT_MAX) 값 다수 실존.
8. 군자·광진권 places 30행이 이미 있으므로 사전 적재는 kakao_place_id 기준 on conflict 처리 필수.