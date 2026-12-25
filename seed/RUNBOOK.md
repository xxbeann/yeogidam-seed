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

`loaded_at` 은 출시 뒤(2026-10-19 부터) 회차를 커밋하는 날 그 날짜를 넣는다(6번). 같은 게시물이나 장소가 여러 회차에 있으면 data-migration 은 `loaded_at` 이 늦은 회차의 값을 쓰므로, 비워 두면 새 회차가 옛 회차에 밀린다.

## 1. 채집 (크롬 확장, 로그인된 인스타 세션)

인스타 페이지에 XHR 인터셉터를 심고 `history.pushState('/<계정>/')`와 popstate 로 SPA 안에서 프로필로 이동하면 `PolarisProfilePostsQuery` 요청 본문이 잡힌다(doc_id 는 바뀐다. 2026-10-07 에는 28542612348729311). 본문 variables 에서 `username`, `data.count`(33), `after` 만 바꿔 같은 헤더로 재전송하고, 응답 앞머리의 고정 게시물(최대 3개)은 날짜 판정에서 뺀다. 숨은 탭에서는 페이지 안 백그라운드 루프가 크게 느려지므로 javascript_tool 한 번에 15~20페이지씩 await 로 돌린다(45초 제한). 결과는 계정 단위로 모아 기한 컷과 중복 제거를 한 뒤 Blob 으로 내려받는다(요령은 메모리 instagram-feed-harvest). 백필 계정은 12개월, 갱신 계정은 accounts.csv 의 collected_at 이후. 공유 이력 계정 후보는 `scripts/shared_authors.py`로 뽑았는데, 출시 전 Supabase 를 읽는 스크립트라서 2026-11-09 에 Supabase 운영 프로젝트와 개발 프로젝트가 삭제된 뒤로는 돌지 않는다(api-migration 이 전함). 같은 공유 이력은 운영 RDS 에 있으므로, 회차에 필요하면 data-migration 에 운영 조회를 부탁하고, 운영 조회는 정콩 승인을 받은 뒤 읽기 전용으로만 한다.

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

목록 이미지(가게 여러 곳을 칸으로 나눈 이미지)는 맥 OCR(`scripts/ocr_media.py`)로 읽지 않고 Opus 이미지 판독으로 읽는다(PARSE_GUIDE 8). 맥 OCR 은 글자를 줄 순서로 읽어 옆 칸 주소가 붙고 꾸민 글씨를 깨뜨려서, 부산 목록 게시물 135개를 다시 보니 빠진 음식점이 388곳 나왔다(2026-10-10). 이미지 판독이 막혀 OCR 을 써야 하면, 그 회차 안에서 목록 게시물을 이미지로 다시 점검한다(listaudit 방식, `zones/busan/data/region_audit/listaudit_*`).

해외 글은 빼지 않는다(2026-12-25 사용자 결정으로 고침). 카카오로 찾으면 국내의 같은 이름 지점에 잘못 붙으므로, 파싱에서 `overseas: true` 로 표시해 카카오 확정에는 넣지 않고 따로 Google 장소로 붙인다. 순서는 `scripts/reco_google.py`(Places API 텍스트 검색으로 후보 뽑기) → Opus 감사(`zones/_reco/GOOGLE.md`) → 다른 모델의 두 번째 감사이고, 게시물에는 `google_place_ids`, 파일 맨 위에는 `google_places` 로 적는다. 국내와 해외가 섞인 글은 `place_order` 에 `KAKAO:<id>`, `GOOGLE:<id>` 를 칸 순서대로 적는다. 도시, 섬, 온천 마을처럼 넓은 곳도 글이 소개했으면 붙인다.

모든 장소 종류를 넣는 회차는 지금 앱이 뽑는 기준을 따른다(2026-12-25 사용자 결정). 기준은 앱 저장소 `be-release` 브랜치의 `GeminiPlaceSearchHintExtractor`(숙소, 쇼핑몰, 편의점, 행사장까지 종류 제한 없음)이고, 카카오에 없는 국내 장소는 앱의 `GoogleDomesticPlaceSearcher` 처럼 Google 에서 한 번 더 찾는다. 장소가 없다고 뺀 글은 `zones/_reco/APPCHECK.md` 로 앱 기준에 맞춰 한 번 더 읽는다. 장소 이름을 DM 으로만 알려 주는 글과 끝난 행사만 다룬 글은 그대로 뺀다.

권역 밖 장소를 수십 곳 늘어놓은 전국 모음(고속도로 휴게소, 벚꽃 명소)은 zone 하나의 권역으로 찾는 회차에서 엉뚱한 식당에 붙으므로 카카오 확정 전에 `relevant: false`(장소 비움, skip_reason 기록)로 뺀다. 장소가 20곳 넘는 게시물을 골라 눈으로 확인한다. 지역을 가리지 않는 회차(`zones/_reco`)는 빼지 않고 칸마다 감사한다.

실사용자 실패 게시물(`zones/_rdsfailed`)의 해외 장소는 빼지 않고 Google 장소로 붙인다(2026-11-19 정콩 지시). 칸마다 가게를 웹까지 써서 특정하고, 로그인한 크롬의 구글 지도 장소 화면 주소의 기능 ID 를 Places API 장소 ID 로 바꿔 `data/google_decisions_<회차>.json` 에 적으면 `usershare_build.py` 가 reel 의 `google_place_ids` 와 `seed_data.json` 맨 위 `google_places` 로 옮긴다. 구글 지도에 가게가 없으면 가게 주소의 주소 장소 ID 에 가게 이름을 붙이고, 체인은 지점 근거가 있을 때만 붙인다(`zones/_rdsfailed/README.md` 의 2026-11-19-2 회차).

## 4. 장소 확정 → 감사 (Opus 5, 3명) → 반영

```bash
python3 scripts/build_registry.py --zone $Z --round $R
KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/kakao_resolve.py --zone $Z --round $R     # 이미 확정된 키("이름 | 지역", 지역이 없으면 이름만)는 건너뜀
python3 scripts/build_registry.py --zone $Z --round $R && KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/kakao_resolve.py --zone $Z --round $R   # 판독으로 늘어난 이름
python3 scripts/audit_matches.py --zone $Z --round $R         # data/audit_targets_<suffix>_a/b/c.json
# 에이전트에게: 각 파일을 keep/replace/drop 으로 판정해 data/audit_decisions_<suffix>_a/b/c.json. 한 명은 address_exact 30건 표본 검증도.
KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/apply_audit.py --zone $Z --round $R
```

확정 규칙(`kakao_resolve.py`, 2026-10-10 고침). 앱 파이프라인(2026-Yeogidam `KakaoPlaceSearcher`)과 지점 정정에서 배운 것이다.
- 음식점 분류 후보만 본다. 같은 이름의 공방, 꽃집, 아파트가 먼저 잡혀 게시물이 장소 없이 남는 일을 막는다.
- 유일 후보와 주소 반경 후보도 이름(지점명을 뗀 이름)이 겹쳐야 고른다. 반경 검색은 정확도순으로 받는다(거리순은 같은 건물의 다른 가게가 앞에 온다).
- 같은 이름 지점이 여럿인데 주소나 지역 단서로 하나를 못 고르면 가장 가까운 곳을 고르지 않고 미확정(`multi:`)으로 둔다. 김금자숯불갈비 동림점과 양산점처럼 같은 구 안의 다른 지점이 붙는 오류가 여기서 생겼다.
- 검색 API 로 못 찾은 이름과 `multi:` 미확정은 카카오맵 웹으로 다시 찾는다(검색 API 에 없는 새 가게가 많다). `kakao_resolve.py` 가 이 단계까지 하고(method 가 `web:address` 나 `web:region_unique`), 그래도 남은 미확정은 감사에서 본다.
- 캡션에 주소가 있으면 이름으로 고르는 단계(권역 유일, 도시 반경, 웹 지역 유일)는 그 주소에서 500m(zone.json `address_guard_m`) 안의 후보만 받고, 멀면 미확정(`far:`)으로 둔다. 광주 북구 하서로 372 의 명품한우 게시물에 해남의 대동명품한우가 붙은 일이 여기서 생겼다.
- 같은 이름 키에 서로 500m 넘게 떨어진 주소가 섞여 있으면 주소마다 따로 정해 `by_address` 에 두고, build_seed 가 게시물 주소에 맞는 것을 쓴다. 송정역 게시물 주소로 고른 모토이시 송정점이 수완지구 게시물 4개에도 붙은 일이 여기서 생겼다.
- 확정 규칙을 고치면 `python3 scripts/resolve_regression.py` 로 예전에 틀렸던 사례(미술공방, 공장, 산마루, 김금자숯불갈비, 여백, 명품한우, 모토이시 등)가 맞게 나오는지 확인한다.
- 이미 적재한 게시물의 못 찾은 이름은 `python3 scripts/unresolved_web_candidates.py --zone $Z` 로 훑는다(바로 정할 것은 unres_auto, 판정할 것은 unres_batch_NN). 이름에 붙은 지역 낱말("허브원 정읍", "첨단 쿠우쿠우")은 떼고 비교한다.

### 전국, 모든 장소 회차의 감사 (2026-12-25, `zones/_reco`)

지역이 전국이고 장소 종류를 가리지 않는 회차는 zone 의 권역 규칙으로 틀린 연결을 걸러낼 수 없어서, 자동 확정한 칸까지 전부 두 번 감사한다. 지시문은 `zones/_reco/AUDIT.md`, `AUDIT2.md`, `FINAL.md` 이고 스크립트는 `scripts/reco_*.py` 다.

1. 1차 감사: 글 단위로 모든 칸을 본다(Opus, effort high). 묶음마다 일부러 틀린 장소를 섞어 감사가 잡아내는 비율을 잰다. 정답표와 채점기는 저장소 밖(`~/.cache/yeogidam-reco/`)에 두고, 감사에게 `resolved.json` 도 열지 못하게 한다. 섞은 칸을 놓친 묶음은 다시 감사한다.
2. 2차 감사: 1차에서 바뀐 칸, 확신이 낮은 칸, 섞은 칸과 무작위 칸을 다른 모델(Fable, effort high)이 1차 판정을 모르는 채 다시 본다. 엇갈린 칸은 본 세션이 정해 `data/final_overrides.json` 에 적는다.
3. 놓친 칸 다시 찾기: `scripts/reco_leftovers.py` 의 empty, short, tenant, same 을 차례로 돌린다. 이름이 조금 다른 가게(그로브 파스타바와 그로브)는 이름 검색에 나오지 않아 감사도 「후보에 없음」으로 비우는데, 주소로 거꾸로 찾으면 나온다. 이 단계로 빈칸 531개 가운데 90여 개를 채웠다.
4. 여러 칸을 한 번에 같은 장소로 통일할 때는 이름이 통째로 같은 칸만 바꾼다. 송해공원 등록 두 개를 하나로 맞추면서 「오늘한쌈 송해공원점」 같은 식당 다섯 칸까지 공원으로 덮은 일이 있었고, same 의 「1차 high 를 덮음」 줄이 이런 칸을 찾는다.
5. 상세 확인: 붙인 장소를 모두 카카오맵 상세로 읽어 없어진 번호를 거른다. 감사가 옛 시드 파일의 번호를 적어 줄 때가 있어서 꼭 거친다(시화커피하우스 564804933).
6. 적재 전 점검은 `scripts/reco_prechecks.py`, 원본 대조 묶음은 `scripts/reco_final_check.py` 로 만든다.

다음 회차를 돌릴 때(2026-12-26, `zones/_reco2` 에서 고친 것)

- 새 회차는 zone 폴더를 따로 만들고 `export RECO_ZONE=_reco2 RECO_ROUND=reco2-1225` 처럼 환경 변수로 zone 과 회차를 바꿔 같은 스크립트를 돌린다(`scripts/reco_env.py`). 회차 설명은 `round_meta.json` 에 적는다. 앞 회차가 읽은 글은 `targets.tsv` 를 보고 자동으로 뺀다.
- 캡션 파싱 지시(`zones/_reco2/PARSE.md`)에 앱 기준(숙소, 매장, 새로 여는 곳)을 처음부터 넣어 뺀 글을 앱 기준으로 다시 읽는 일을 줄였다. 뺀 글은 사진 훑기(`APPIMG.md`), 되살릴지 정하기(`APPDEC.md`), 캡션 다시 읽기(`RECHECK.md`)로 한 번 더 본다.
- 계정은 55계정 밖에서 회원 2명 이상이 공유했거나 3번 이상 공유된 곳, 글은 최근 14일이 효율이 좋다. 11월 말과 12월 초로 거꾸로 계산하면 30일 치에서 맞는 글의 74~92%가 14일 치 안에 있었다.
- Google Places 텍스트 검색은 운영 앱과 분당 한도를 나눠 쓴다. `scripts/reco_google.py` 가 모든 프로세스를 합쳐 분당 45번으로 묶으니 풀지 않는다.
- 5시간 한도를 볼 때 이미 도는 감사 에이전트가 더 쓸 양까지 더해서 본다. 73% 에서 감사 셋을 띄웠다가 100% 에 닿아 세 시간 넘게 멈췄다. 60% 를 넘으면 감사 에이전트를 한 번에 둘까지만 띄운다.

## 5. 조립 → 사용자 검토

```bash
python3 scripts/find_dups.py --zone $Z --round $R
python3 scripts/build_seed.py --zone $Z --round $R            # rounds/$R/seed_data.json + REVIEW_recommended.md
# 검토 후: 틀린 장소는 kakao_resolved.json 에서 picked 를 비우거나 바꾸고 build_seed 를 다시 돌린다.
python3 scripts/mark_reviewed.py --zone $Z --round $R         # 검토 완료 ID 기록, md 삭제
```

적재 전 점검(2026-10-10 추가). 아래에서 걸린 것은 감사처럼 판정해 `kakao_resolved.json` 이나 회차 파일에 반영한 뒤 build_seed 를 다시 돌린다.
- 위치 태그 거리: `python3 scripts/location_tag_check.py --zone $Z` 가 가게 이름이 담긴 인스타 위치 태그와 300m 넘게 떨어진 연결을 뽑는다(같은 구 안의 다른 지점, 캡션에 주소가 없는 게시물을 잡는다).
- 캡션 주소 거리: `KAKAO_REST_API_KEY=... python3 scripts/addr_distance_check.py --zone $Z` 가 캡션 주소(도로명과 번지, 없으면 동과 지번)를 좌표로 바꿔 붙은 장소와 300m 넘게 떨어졌거나 주소 좌표를 못 구한 연결을 뽑고, 캡션 주소 근처의 카카오맵 웹 후보를 붙인다(addrcheck_batch_NN). 판정(addrcheck_review_NN, keep, replace, drop, naver)은 `python3 scripts/review_to_fixes.py --zone $Z --name addrcheck` 로 정정 목록을 만들고 `apply_manual_fixes.py --spec addrcheck_fixes.json` 으로 넣는다. keep 으로 둔 연결은 다음 점검에서 다시 뽑지 않는다. 2026-10-10 첫 점검에서 광주 132, 부산 82, 서울 20 묶음이 걸렸다.
- 목록 게시물 칸 수: 캡션의 "N곳"이나 번호 수, 이미지 칸 수보다 붙은 장소가 크게 적은 게시물은 이미지로 다시 읽는다.
- 표본 원본 대조: 회차마다 무작위 20개를 캡션, 이미지, 위치 태그와 대조해 틀리게 붙은 장소와 빠진 장소를 세고 collection-log 에 비율을 남긴다(골든셋 검증 방식, 2026-10-10 광주 40건에서 12건이 틀렸다).

## 6. 적재 (출시 뒤, 2026-10-19 부터)

2026-10-19 에 1.1.x 앱을 막고 Supabase 저장 함수를 내렸고, data-migration 의 마지막 Supabase 내보내기(07:02 UTC)도 끝났다. 그래서 시드를 고치거나 새 회차를 넣을 때 Supabase 는 읽지도 쓰지도 않고, 시드 파일을 운영 RDS 와 S3 에만 맞춘다(사용자 지시, data-migration 이 전함). 2026-10-25 에 사용자가 Supabase Storage 의 place-thumbnails 버킷을 지웠고, 2026-11-09 에는 Supabase 운영 프로젝트와 개발 프로젝트까지 삭제되어 Supabase 를 읽거나 쓰는 스크립트가 모두 돌지 않는다(api-migration 이 전함, 같은 날 seed-data 가 운영 프로젝트 주소의 DNS 가 없는 것을 확인).

1. seed-data 가 시드를 고치거나 새 회차를 만들어 커밋하고 올린 뒤, 커밋 번호와 바뀐 게시물과 장소를 data-migration 에 알린다. 새 회차는 커밋하는 날 `round.json` 의 `loaded_at` 에 그 날짜를 넣는다.
2. data-migration 이 새 장소의 카카오 사진과 필요한 게시물 표지를 받아 S3(`yeogidam/prod/place-thumbnails/{카카오ID}.webp`, `yeogidam/prod/instagram-thumbnails/{shortcode}.webp`)에 올린다.
3. data-migration 이 마지막 내보내기(`--supabase-from work/export/20261019T070246Z`)를 기준으로 시드만 새로 읽는 보충 실행(final=1)으로 운영 RDS 에 넣고, 검증(2026-10-26 batch 9 부터 38개, 전에는 33개)을 본 뒤 결과를 알린다. 보충 실행은 Supabase 를 읽지 않아서 Supabase 프로젝트가 없어진 뒤에도 돌아간다.
4. 실사용자 결과(`zones/_usershare`, `zones/_userpartial`, `zones/_rdsfailed`)처럼 회원 보관함이 바뀌는 변경은 사용자가 확인한 뒤 넣는다. 운영에 실패로 이미 있는 게시물을 시드 결과로 바꾸는 일은 data-migration 의 `sql/25_convert_failed.sql` 이 맡는다(2026-10-26).
5. 운영에 들어간 장소를 빼야 하면 seed 파일에서 먼저 빼고(`_userpartial` 은 `data/remove_decisions.json` 과 `removed_place_ids`), data-migration 이 운영 RDS 에서 지운다. 운영 RDS 만 손으로 고치면 다음 보충 실행이 seed 파일과 마지막 내보내기에서 지운 행을 다시 넣을 수 있다.

이제 하지 않는 일은 Supabase 시드 캐시 적재(`seed_loader_v10.mjs`), Supabase 장소 사진 주소 넣기(`set_place_thumbs_s3.mjs`, `fill_place_thumbs.mjs`), Supabase 시드 행 맞추기(`db_seed_diff.mjs` 부터 `add_place_links.mjs` 까지), 배포본 버전에 맞춘 시드 캐시 올리기(`bump_seed_pipeline.mjs`), data-migration 의 내보내기 시작과 끝 알림이다.

### 출시 전 Supabase 적재 (2026-10-19 까지, 기록)

- `--pipeline-version` 은 배포된 `save-instagram-reel` 의 PIPELINE_VERSION 과 같아야 앱이 시드 캐시를 다시 쓴다(2026-10-10 부터 11). 버전이 다르면 시드 캐시는 한 번도 쓰이지 않는다.
- 배포본 버전이 올라가면, 배포한 사람에게 캐시 행 모양(`reel_extractions`, `reel_extraction_places` 의 열과 값 형식)이 같다는 확인을 받은 뒤 `node scripts/bump_seed_pipeline.mjs --from <옛> --to <새> --turn-on --dry-run` 을 보고 같은 명령을 `--dry-run` 없이 돌려 이미 넣은 시드 캐시를 올린다(2026-10-12 에 10 에서 11 로 올림).
- 시드 파일을 고친 뒤 운영 DB 를 맞출 때는 `node scripts/db_seed_diff.mjs`(읽기 전용 대조) → `python3 scripts/db_sync_changes.py`(zone 마다 sync_changes.json, sync_add_changes.json, sync_new_places.json) → `fix_place_links.mjs --changes sync_changes.json --places sync_new_places.json --log sync_fix_log.json` → `add_place_links.mjs --changes sync_add_changes.json --places sync_new_places.json --log sync_add_fix_log.json`(각 단계는 --dry-run 먼저) → 새 장소 썸네일 `fill_place_thumbs.mjs --ids` → `db_seed_diff.mjs` 로 다시 대조한다. data-migration 이 Supabase 를 읽는 동안("내보내기 시작"과 "내보내기 끝" 알림 사이)에는 쓰지 않는다.

```bash
set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone $Z --round $R --dry-run
node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone $Z --round $R --limit 3   # 다른 계정으로 공유해 즉시 저장되는지 확인
node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone $Z --round $R
```

메모리가 부족해 세션 감시가 끊기면 로더를 분리해 돌린다: `(nohup node --max-old-space-size=512 scripts/seed_loader_v10.mjs ... > zones/$Z/rounds/$R/load_full.log 2>&1 < /dev/null &)`. 재실행하면 들어간 것은 건너뛴다.

## 7. 검증 SQL (출시 전 Supabase 적재 기준, 기대값은 build_seed 출력)

출시 뒤에는 data-migration 의 보충 실행 검증(2026-10-26 부터 38개)으로 확인한다(6번).

```sql
with r as (select e.id, x.id reel_id from reel_extractions e join reels x on x.id = e.worker_reel_id
  where x.user_id = '<시드 계정>' and e.pipeline_version = 10 and e.processing_status = 'COMPLETED' and e.cacheable and x.created_at >= '<적재 시작 시각>')
select 'cache' k, count(*) from r
union all select 'links', count(*) from reel_extraction_places ep where ep.extraction_id in (select id from r)
union all select 'cache_without_places', count(*) from r t where not exists (select 1 from reel_extraction_places ep where ep.extraction_id = t.id)
union all select 'thumb_not_storage', count(*) from reels where user_id = '<시드 계정>' and instagram_thumbnail_url not like 'https://hbbrgudsbvnwuylxqlta.supabase.co/storage/%';
```

## 8. 기록

accounts.csv 의 collect_status/collected_at/reels_seeded/places_seeded/batch 갱신, round.json 의 collected_at/loaded_at 기입(출시 뒤에는 loaded_at 을 커밋하는 날 넣는다), collection-log.md 에 회차 항목 추가(운영 RDS 에 들어간 batch 번호와 시각은 data-migration 알림을 보고 적는다), `python3 scripts/status.py`.

출시 전에 운영 Supabase 에서 시드 릴스의 분석 결과를 끄거나(장소가 다 빠짐) 다시 켰으면 `python3 scripts/disabled_reels.py` 로 `zones/_review/DISABLED_REELS.md` 를 다시 뽑는다.

## 버전이 오를 때 (출시 전 Supabase 기준, 기록)

재사용 판정은 reel_extractions.pipeline_version 기준이다. 새 버전 배포 후 시드 계정의 reel_extractions 와 reels 의 버전을 함께 UPDATE 한다(zones/gunja/RUNBOOK.md 맨 아래 SQL).
