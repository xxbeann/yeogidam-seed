# 회차 실행 순서

한 회차 = zone 하나의 계정 묶음(백필) 또는 적재완료 계정의 증분 갱신. 아래는 광주 `04-tierC` 를 예로 든다. 모든 스크립트는 `seed/` 에서 실행한다.

## 0. 준비

카카오 REST 키와 service_role 키는 `seed/.env.local` 에 있다(git 제외). 셸에서 `set -a; source .env.local; set +a` 로 불러 쓴다.

```bash
cd /Users/bean/Desktop/Repository/woowa-prototype/seed
Z=gwangju; R=04-tierC
mkdir -p zones/$Z/rounds/$R
cat > zones/$Z/rounds/$R/round.json <<'J'
{"round_id":"04-tierC","label":"광주 4차: tier C 8개 계정 + 증분 갱신 2","suffix":"_04-tierC","collected_at":"","loaded_at":"","accounts":[],"kind":"backfill+refresh"}
J
```

## 1. 채집 (크롬 확장, 로그인된 인스타 세션)

인스타 페이지에 XHR 인터셉터를 심고 `history.pushState('/<계정>/')`와 popstate 로 SPA 안에서 프로필로 이동하면 `PolarisProfilePostsQuery` 요청 본문이 잡힌다(doc_id 는 바뀐다. 2026-10-07 에는 28542612348729311). 본문 variables 에서 `username`, `data.count`(33), `after` 만 바꿔 같은 헤더로 재전송하고, 응답 앞머리의 고정 게시물(최대 3개)은 날짜 판정에서 뺀다. 숨은 탭에서는 페이지 안 백그라운드 루프가 크게 느려지므로 javascript_tool 한 번에 15~20페이지씩 await 로 돌린다(45초 제한). 결과는 계정 단위로 모아 기한 컷과 중복 제거를 한 뒤 Blob 으로 내려받는다(요령은 메모리 instagram-feed-harvest). 백필 계정은 12개월, 갱신 계정은 accounts.csv 의 collected_at 이후. 공유 이력 계정 후보는 `scripts/shared_authors.py`로 운영 DB 에서 뽑는다.

## 2. 청크 만들기 → 캡션 파싱 (Sonnet 5 서브에이전트, 청크 10~13개씩)

```bash
python3 scripts/make_chunks.py --zone $Z --round $R --bundle ~/Downloads/gwangju-feed-xxx.json --since 2025-09-28 --refresh-since 2026-09-21
python3 scripts/fetch_thumbs.py --zone $Z --round $R &      # 서명 URL 만료 전에 대표 이미지부터 받아 둔다
# 에이전트에게: PARSE_GUIDE.md 읽고 data/chunks_<suffix>/chunk_NN.json → data/parsed_chunks_<suffix>/chunk_NN.json. 서브에이전트 금지, 담당 범위 밖 파일 금지.
```

## 3. 표본 대조 (Opus 5, 청크당 4건) → 후처리 → 이미지 판독 (Opus 5)

```bash
python3 scripts/postprocess_chunks.py --zone $Z --round $R    # 힌트·행사명·괄호 정리, needs_media 목록
python3 scripts/fetch_media.py --zone $Z --round $R           # needs_media 게시물의 슬라이드·프레임
# 에이전트에게: data/needs_media_<suffix>.json 의 게시물을 media/<code>/ 이미지로 읽어 data/parsed_media_<suffix>/<code>.json
```

카카오 확정 전에 두 종류를 `relevant: false`(장소 비움, skip_reason 기록)로 뺀다. 해외 여행 게시물(대만, 오사카 등)은 국내 동명 지점에 잘못 붙고, 권역 밖 장소를 수십 곳 늘어놓은 전국 모음(고속도로 휴게소, 벚꽃 명소)은 엉뚱한 식당에 붙는다. 장소가 20곳 넘는 게시물과 캡션 앞부분의 해외 지명으로 골라 눈으로 확인한다.

## 4. 장소 확정 → 감사 (Opus 5, 3명) → 반영

```bash
python3 scripts/build_registry.py --zone $Z --round $R
KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/kakao_resolve.py --zone $Z --round $R     # 이미 확정된 키("이름 | 지역", 지역이 없으면 이름만)는 건너뜀
python3 scripts/build_registry.py --zone $Z --round $R && KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/kakao_resolve.py --zone $Z --round $R   # 판독으로 늘어난 이름
python3 scripts/audit_matches.py --zone $Z --round $R         # data/audit_targets_<suffix>_a/b/c.json
# 에이전트에게: 각 파일을 keep/replace/drop 으로 판정해 data/audit_decisions_<suffix>_a/b/c.json. 한 명은 address_exact 30건 표본 검증도.
KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/apply_audit.py --zone $Z --round $R
```

## 5. 조립 → 사용자 검토

```bash
python3 scripts/find_dups.py --zone $Z --round $R
python3 scripts/build_seed.py --zone $Z --round $R            # rounds/$R/seed_data.json + REVIEW_recommended.md
# 검토 후: 틀린 장소는 kakao_resolved.json 에서 picked 를 비우거나 바꾸고 build_seed 를 다시 돌린다.
python3 scripts/mark_reviewed.py --zone $Z --round $R         # 검토 완료 ID 기록, md 삭제
```

## 6. 적재 (배포본 PIPELINE_VERSION 확인 후)

```bash
set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone $Z --round $R --dry-run
node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone $Z --round $R --limit 3   # 다른 계정으로 공유해 즉시 저장되는지 확인
node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone $Z --round $R
```

메모리가 부족해 세션 감시가 끊기면 로더를 분리해 돌린다: `(nohup node --max-old-space-size=512 scripts/seed_loader_v10.mjs ... > zones/$Z/rounds/$R/load_full.log 2>&1 < /dev/null &)`. 재실행하면 들어간 것은 건너뛴다.

## 7. 검증 SQL (기대값은 build_seed 출력)

```sql
with r as (select e.id, x.id reel_id from reel_extractions e join reels x on x.id = e.worker_reel_id
  where x.user_id = '<시드 계정>' and e.pipeline_version = 10 and e.processing_status = 'COMPLETED' and e.cacheable and x.created_at >= '<적재 시작 시각>')
select 'cache' k, count(*) from r
union all select 'links', count(*) from reel_extraction_places ep where ep.extraction_id in (select id from r)
union all select 'cache_without_places', count(*) from r t where not exists (select 1 from reel_extraction_places ep where ep.extraction_id = t.id)
union all select 'thumb_not_storage', count(*) from reels where user_id = '<시드 계정>' and instagram_thumbnail_url not like 'https://hbbrgudsbvnwuylxqlta.supabase.co/storage/%';
```

## 8. 기록

accounts.csv 의 collect_status/collected_at/reels_seeded/places_seeded/batch 갱신, round.json 의 collected_at/loaded_at 기입, collection-log.md 에 회차 항목 추가, `python3 scripts/status.py`.

## 버전이 오를 때

재사용 판정은 reel_extractions.pipeline_version 기준이다. 새 버전 배포 후 시드 계정의 reel_extractions 와 reels 의 버전을 함께 UPDATE 한다(zones/gunja/RUNBOOK.md 맨 아래 SQL).
