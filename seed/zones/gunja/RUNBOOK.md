# 군자역 사전 적재 실행 문서

## 무엇을 하는가

인스타 군자역 맛집 게시물 **110건**(장소 164곳, 연결 392건)을 여기담 공식 계정(2507752c…) 명의의 완료 처리(`COMPLETED`, `processing_version=9`) 릴스로 미리 넣는다. 이후 **아무 사용자나 이 게시물을 공유하면 파이프라인이 AI·인스타·카카오 호출 없이 시드 완료본을 복사**해 즉시 응답한다(`copyCompletedReel` 경로, index.ts:423-464).

## 실행 전 체크리스트

1. **배포본 PIPELINE_VERSION이 9인지 확인** (버전이 오르면 시드가 전부 조회되지 않게 됨 — 이 문서의 시드는 9 기준):
   대시보드 → Edge Functions → save-instagram-reel 소스에서 `const PIPELINE_VERSION` 확인.
2. **REVIEW_places.md 검수** — 시드는 "가장 오래된 완료본"으로서 정본이 되므로, 틀린 장소 매칭은 이후 모든 공유자에게 전파된다. 특히 `method`가 `gunja1200_nearest`인 건(같은 이름 지점 중 최근접 선택)을 훑어볼 것.
3. 여기담 공식 계정(2507752c-cfe6-4c3c-bf04-3cc4c473aa8d)이 **삭제되면 시드 전체가 연쇄 삭제**된다(ON DELETE CASCADE). 이 계정으로 delete-account를 실행하지 말 것. `reset_test_data()`도 마찬가지로 시드를 지운다.

## 실행

```bash
cd /Users/bean/Desktop/Repository/woowa-prototype/gunja-seed
npm install jimp@0.22.12 @supabase/supabase-js@2

# 1) 드라이런 (DB 안 건드림)
SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co \
SUPABASE_SERVICE_ROLE_KEY=<service_role 키> \
node seed_loader.mjs --dry-run

# 2) 소량 파일럿 (릴스 3건만)
... node seed_loader.mjs --limit 3

# 3) 앱에서 확인: 여기담 계정으로 로그인 → 보관함에 장소 뜨는지,
#    다른 계정으로 파일럿 릴스 하나 공유 → 즉시(2초 내) 저장되는지

# 4) 전량
... node seed_loader.mjs
```

service_role 키는 대시보드 → Settings → API. **채팅·Git에 남기지 말 것.**

## 로더가 하는 일 (순서대로)

1. 시드 계정 실존 확인 (profiles)
2. **places upsert** — `kakao_place_id` 자연키. 기존 379곳과 겹치면(툭툭탁 등 확인됨) 기존 행·기존 썸네일 보존, 빈 썸네일만 채움. 새 장소 썸네일은 `place-thumbnails/seed/{kakao_id}-manual.jpg`(640px·q78·캐시 1년)
3. **reels insert** — 사진 게시물 썸네일은 embed display_url 원본 비율(썸네일 잘림 이슈 재발 방지), 영상은 og:image 커버. 경로 `reels/{uuid}.jpg`. username은 파이프라인과 동일하게 소문자 정규화
4. **reel_places** — 캡션/슬라이드 노출 순서대로 position 0..n
5. **saved_places** — 시드 계정 몫도 넣어 앱에서 검수 가능하게
6. 멱등: 재실행 시 이미 들어간 릴스는 스킵

## 검증 SQL (적재 후)

```sql
-- 시드 릴스 수 (110 기대)
select count(*) from reels where user_id = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d'
  and source = 'url_input' and processing_status = 'COMPLETED' and processing_version = 9;

-- 연결 수 (392 기대)
select count(*) from reel_places rp join reels r on r.id = rp.reel_id
  where r.user_id = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d' and r.source = 'url_input';

-- 썸네일이 전부 스토리지 URL인지 (0 기대)
select count(*) from reels where user_id = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d'
  and instagram_thumbnail_url not like 'https://hbbrgudsbvnwuylxqlta.supabase.co/storage/%';
```

## 데이터 계보

- `shortcodes.txt` 116건 (인스타 검색 4키워드) → 삭제 2건 제외
- 캡션 파싱 90건 + 캐러셀 슬라이드 판독 24건(207장) → 장소 표기 439건
- 카카오 확정 4단계(주소 정합 123 / 광진 유일 44 / 반경·변형 재검색 14 / 수기 3) + 오타 병합 → **고유 164곳**
- 드롭 36건: 2019~22 게시물의 폐업 추정(안주가 군자점·그리네·이당 등 26) + 카카오 미등재(주돈·무지성 등 10) — `kakao_resolved.json`의 `dropped:*` 참고
- 시드 제외 게시물 6건: 삭제 2 + 전 장소 폐업 4

## 알려진 한계

- `instagram_description`은 og:description 형식("N likes, … : 캡션") — 라이브 데이터와 동일 형식, 앱 `getCaptionPreview()`가 따옴표 래퍼를 벗겨 첫 줄을 제목으로 씀(확인 완료)
- Da8IfJxk2pY 1건은 작성자 파싱 실패로 username null (허용값)
- 시드 썸네일 교체 시엔 같은 경로 덮어쓰기 금지(캐시 1년) — `-v2` 새 경로로 올리고 DB URL 교체
- **(2026-09-14 추가) v10부터 재사용 판정은 reels가 아니라 reel_extractions 기준이다.** 9/8 v10 배포로 시드 110건이 조회에서 빠졌다가 9/14에 아래 두 UPDATE로 복구했다(각 110행). 다음 버전 업 때도 같은 SQL에서 번호만 바꿔 실행한다. reels만 올리면 재사용이 안 된다.

  ```sql
  begin;
  -- 0) 사전 점검: 시드 shortcode에 새 버전 활성 캐시가 이미 있으면 안 된다 (0 기대)
  select count(*) from reel_extractions e
  where e.pipeline_version = <새_버전>
    and (e.processing_status in ('PENDING','PROCESSING') or (e.processing_status = 'COMPLETED' and e.cacheable))
    and e.instagram_shortcode in (select instagram_shortcode from reels
      where user_id = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d' and processing_status = 'COMPLETED' and processing_version = <이전_버전>);
  -- 1) 공용 추출 캐시 승격
  update reel_extractions e set pipeline_version = <새_버전>
  from reels r where r.id = e.worker_reel_id and r.user_id = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d'
    and e.pipeline_version = <이전_버전> and e.processing_status = 'COMPLETED' and e.cacheable;
  -- 2) 시드 계정 릴스 행도 같은 번호로
  update reels set processing_version = <새_버전>
  where user_id = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d' and processing_status = 'COMPLETED' and processing_version = <이전_버전>;
  commit;
  ```

- **PIPELINE_VERSION을 올려 배포할 때** — 새 버전 로직이 저장된 데이터 모양(썸네일 규격·컬럼 의미)과 충돌하지 않는지 먼저 확인한 뒤, 아래를 실제 번호로 바꿔 실행:

  ```sql
  -- <이전_버전>, <새_버전>을 실제 번호로 치환 (예: 9, 10)
  update reels
  set processing_version = <새_버전>
  where user_id = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d'  -- 여기담 공식 계정
    and processing_status = 'COMPLETED'
    and processing_version = <이전_버전>;
  ```

  - `processing_version = <이전_버전>` 조건은 이미 올린 행을 두 번 건드리지 않게 하는 안전장치다.
  - `source` 조건은 일부러 뺐다: 사전 적재 110건 중 1건(DTr-J51EwRc)은 파이프라인이 만든 행을 승격한 것이라 `source='instagram_share'`다. source로 거르면 이 행이 빠진다.
  - 2026-09-02 기준 예상 영향 행 수는 **110** — 실행 결과가 크게 다르면 멈추고 원인을 확인할 것.
