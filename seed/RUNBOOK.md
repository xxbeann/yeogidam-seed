# 회차 실행 순서

한 회차 = zone 하나의 계정 묶음(백필) 또는 적재완료 계정의 증분 갱신. 아래는 광주 `04-tierC` 를 예로 든다. 모든 스크립트는 `seed/` 에서 실행하고, 6번 적재의 도구만 `data-migration/` 에서 실행한다.

DM 글, 체인 지점과 본점, 지점 목록 글, 해외 장소, 행사, 영업시간처럼 사용자가 정한 판단 기준은 `.claude/skills/data-cleansing/references/decisions.md` 하나를 원본으로 쓴다. RUNBOOK 과 지시문이 다르게 적혀 있으면 `decisions.md` 를 따르고, 새로 정한 기준도 `decisions.md` 에 날짜와 함께 적는다.

## 0. 준비

카카오 REST 키와 네이버 검색 키는 `seed/.env.local` 에, Google Places 키는 `data-migration/local.env` 에 있다(git 제외). 셸에서 `set -a; source .env.local; set +a` 로 불러 쓴다.

회차를 시작할 때 크롬에서 구글 결제 보고서를 열어 이번 달 구글 API 사용량을 읽고 `python3 scripts/google_usage.py --report search=<수> details=<수>` 로 적은 뒤 남은 수를 사용자에게 알린다. 순서는 data-cleansing 스킬 `rules.md` 「외부 서비스」에 있다.

```bash
cd /Users/bean/Desktop/Repository/woowa-prototype/seed
Z=gwangju; R=04-tierC
mkdir -p zones/$Z/rounds/$R
cat > zones/$Z/rounds/$R/round.json <<'J'
{"round_id":"04-tierC","label":"광주 4차: tier C 8개 계정 + 증분 갱신 2","suffix":"_04-tierC","collected_at":"","loaded_at":"","accounts":[],"kind":"backfill+refresh"}
J
```

`loaded_at` 은 회차를 커밋하는 날 그 날짜를 넣는다(6번). 같은 게시물이 여러 회차에 있으면 표지를 만드는 `prepare_thumbnails.py` 가 `loaded_at` 이 늦은 회차의 표지를 쓰므로, 비워 두면 새 회차가 옛 회차에 밀린다.

인스타 페이지는 요청 사이를 1.5초 넘게, 카카오맵 상세는 2초 쉰다. 인스타나 카카오에서 403 이나 429 가 이어지면 멈추고 받은 것을 남긴다. 같은 곳을 읽는 다른 세션이 있으면 시간을 나눈 뒤 남은 것만 이어 받으며, 간격을 줄이거나 다른 길로 돌아가지 않는다(스킬 `rules.md` 「외부 서비스」).

## 1. 채집 (크롬 확장, 로그인된 인스타 세션)

인스타 페이지에 XHR 인터셉터를 심고 `history.pushState('/<계정>/')`와 popstate 로 SPA 안에서 프로필로 이동하면 `PolarisProfilePostsQuery` 요청 본문이 잡힌다(doc_id 는 바뀐다. 2026-10-07 에는 28542612348729311). 본문 variables 에서 `username`, `data.count`(33), `after` 만 바꿔 같은 헤더로 재전송하고, 응답 앞머리의 고정 게시물(최대 3개)은 날짜 판정에서 뺀다. 숨은 탭에서는 페이지 안 백그라운드 루프가 크게 느려지므로 javascript_tool 한 번에 15~20페이지씩 await 로 돌린다(45초 제한). 결과는 계정 단위로 모아 기한 컷과 중복 제거를 한 뒤 Blob 으로 내려받는다(요령은 메모리 instagram-feed-harvest). 백필 계정은 12개월, 갱신 계정은 accounts.csv 의 collected_at 이후. 공유 이력 계정 후보는 운영 RDS 에서 뽑는다. 회차에 필요하면 data-migration 에 운영 조회를 부탁하고, 운영 조회는 정콩 승인을 받은 뒤 읽기 전용으로만 한다(`scripts/shared_authors.py` 는 2026-11-09 에 지운 Supabase 를 읽어서 돌지 않는다).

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

해외 글은 카카오로 찾으면 국내의 같은 이름 지점에 잘못 붙으므로, 파싱에서 `overseas: true` 로 표시해 카카오 확정에는 넣지 않는다.

- zone 회차(광주, 부산, 서울)의 해외 글은 지금 도구로 붙일 수 없어 빼 두고 목록만 남긴다. `build_registry.py` 가 `overseas: true` 인 글과 칸을 카카오 확정 목록에서 빼서 `data/overseas_<suffix>.json` 에 적는다. `build_seed.py` 는 Google 장소를 쓰지 못하므로 회차의 시드 파일에는 들어가지 않는다(2026-12-26).
- 전국 회차(`zones/_reco` 방식)의 해외 글은 빼지 않고 Google 장소로 붙인다(2026-12-25 사용자 결정으로 고침).

전국 회차에서 Google 장소로 붙이는 순서는 후보 찾기(2026-12-31 까지는 크롬의 구글 지도 화면, 1월부터는 한 달 2,500건 안에서 `scripts/reco_google.py`) → Opus 감사(`zones/_reco/GOOGLE.md`) → 다른 모델의 두 번째 감사이고, 게시물에는 `google_place_ids`, 파일 맨 위에는 `google_places` 로 적는다. 국내와 해외가 섞인 글은 `place_order` 에 `KAKAO:<id>`, `GOOGLE:<id>` 를 칸 순서대로 적는다. 해외의 도시, 섬, 온천 마을처럼 넓은 곳도 글이 소개했으면 붙인다(`decisions.md` 「해외 장소」). 국내 시, 도, 군, 구, 동 이름은 앱처럼 장소로 붙이지 않는다.

모든 장소 종류를 넣는 회차(`zones/_reco`, `zones/_reco2`)는 지금 앱이 뽑는 기준을 따른다(2026-12-25 사용자 결정). 기준은 앱 저장소 `be-release` 브랜치의 `GeminiPlaceSearchHintExtractor`(숙소, 쇼핑몰, 편의점, 행사장까지 종류 제한 없음)이고, 카카오에 없는 국내 장소는 앱의 `GoogleDomesticPlaceSearcher` 처럼 Google 에서 한 번 더 찾는다. 장소가 없다고 뺀 글은 `zones/_reco/APPCHECK.md` 로 앱 기준에 맞춰 한 번 더 읽는다. 장소 이름 자체를 DM 으로만 알려 주는 글과 끝난 행사만 다룬 글은 그대로 뺀다. 지도나 예약 링크만 DM 으로 주고 캡션이나 사진 카드가 이름을 보여 주면 보여 준 이름을 붙인다(`decisions.md` 「공통」).

권역 밖 장소를 수십 곳 늘어놓은 전국 모음(고속도로 휴게소, 벚꽃 명소)은 zone 하나의 권역으로 찾는 회차에서 엉뚱한 식당에 붙으므로 카카오 확정 전에 `relevant: false`(장소 비움, skip_reason 기록)로 뺀다. 장소가 20곳 넘는 게시물을 골라 눈으로 확인한다. 지역을 가리지 않는 회차(`zones/_reco`)는 빼지 않고 칸마다 감사한다.

실사용자 실패 게시물(`zones/_rdsfailed`)의 해외 장소도 빼지 않고 Google 장소로 붙인다. 순서는 data-cleansing 스킬의 `phase2a-failed-posts.md` 7번에, 기준은 `decisions.md` 「해외 장소」에 있다.

## 4. 장소 확정 → 감사 (Opus 5, 3명) → 반영

```bash
python3 scripts/build_registry.py --zone $Z --round $R
KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/kakao_resolve.py --zone $Z --round $R     # 이미 확정된 키("이름 | 지역", 지역이 없으면 이름만)는 건너뜀
python3 scripts/build_registry.py --zone $Z --round $R && KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/kakao_resolve.py --zone $Z --round $R   # 판독으로 늘어난 이름
python3 scripts/audit_matches.py --zone $Z --round $R         # data/audit_targets_<suffix>_a/b/c.json
# 에이전트에게: 각 파일을 keep/replace/drop 으로 판정해 data/audit_decisions_<suffix>_a/b/c.json. 한 명은 address_exact 30건 표본 검증도.
KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/apply_audit.py --zone $Z --round $R
```

확정 규칙(`kakao_resolve.py`, 2026-10-10 고침). 당시 앱의 카카오 검색과 지점 정정에서 배운 것이다. 지금 앱(`KakaoDomesticPlaceSearcher`)은 음식점 분류로 거르지 않고 캡션 주소 3km 안의 첫 결과를 쓰므로, 시드 규칙이 앱보다 엄격하다.
- zone 회차는 음식점 분류 후보만 본다(`zone.json` 의 `food_only`). 같은 이름의 공방, 꽃집, 아파트가 먼저 잡혀 게시물이 장소 없이 남는 일을 막는다.
- 유일 후보와 주소 반경 후보도 이름(지점명을 뗀 이름)이 겹쳐야 고른다. 반경 검색은 정확도순으로 받는다(거리순은 같은 건물의 다른 가게가 앞에 온다).
- 같은 이름 지점이 여럿인데 주소나 지역 단서로 하나를 못 고르면 가장 가까운 곳을 고르지 않고 미확정(`multi:`)으로 둔다. 김금자숯불갈비 동림점과 양산점처럼 같은 구 안의 다른 지점이 붙는 오류가 여기서 생겼다.
- 검색 API 로 못 찾은 이름과 `multi:` 미확정은 카카오맵 화면으로 다시 찾는다(검색 API 에 없는 새 가게가 많다). 스크립트 검색(`kakaomap_web.py search`)은 2026-12-25 부터 막혀서 사용자 크롬의 「검색」 탭에서 사람이 쓰듯 찾고(`zones/_reco/SCREEN.md`), 화면에서 읽은 번호로 상세(`kakaomap_web.py detail`)를 읽는다. 그래도 남은 미확정은 감사에서 본다.
- `kakao_resolve.py` 는 막힌 웹 검색을 부르지 않는다(2026-12-26 에 `reco_resolve.py` 처럼 끔). 검색 API 로 못 정한 이름은 찾은 후보를 남긴 채 미확정이 된다. 그 전에 만든 결과에 method 가 `error:` 인 이름이 있으면 `--retry-unresolved` 로 다시 조회한다.
- 캡션에 주소가 있으면 이름으로 고르는 단계(권역 유일, 도시 반경, 웹 지역 유일)는 그 주소에서 500m(zone.json `address_guard_m`) 안의 후보만 받고, 멀면 미확정(`far:`)으로 둔다. 광주 북구 하서로 372 의 명품한우 게시물에 해남의 대동명품한우가 붙은 일이 여기서 생겼다.
- 같은 이름 키에 서로 500m 넘게 떨어진 주소가 섞여 있으면 주소마다 따로 정해 `by_address` 에 두고, build_seed 가 게시물 주소에 맞는 것을 쓴다. 송정역 게시물 주소로 고른 모토이시 송정점이 수완지구 게시물 4개에도 붙은 일이 여기서 생겼다.
- 확정 규칙을 고치면 `python3 scripts/resolve_regression.py` 로 예전에 틀렸던 사례(미술공방, 공장, 산마루, 김금자숯불갈비, 여백, 명품한우, 모토이시 등)가 맞게 나오는지 확인한다. 웹 검색으로만 찾던 가게는 미확정으로 나올 수 있으니, 틀린 곳을 고르지 않았는지를 본다.
- 이미 적재한 게시물의 못 찾은 이름을 훑던 `scripts/unresolved_web_candidates.py` 는 이제 화면에서 찾을 이름과 검색어만 `data/region_audit/unres_screen.json` 에 적는다. 화면 검색으로 찾고, 이름에 붙은 지역 낱말("허브원 정읍", "첨단 쿠우쿠우")은 떼고 비교한다.

### 전국, 모든 장소 회차의 감사 (`zones/_reco`, `zones/_reco2`)

지역이 전국이고 장소 종류를 가리지 않는 회차는 zone 의 권역 규칙으로 틀린 연결을 걸러낼 수 없어서, 자동 확정한 칸까지 전부 두 번 감사한다. 지시문은 `zones/_reco2/AUDIT.md`, `AUDIT2.md`, `FINAL.md` 이고 스크립트는 `scripts/reco_*.py` 다. 장소는 카카오 검색 API, 카카오맵 화면(`SCREEN.md`), Google(`GOOGLE.md`) 순서로 찾고, 네이버는 주소 확인에만 쓴다.

명령과 파일은 이 절 뒤의 「새 전국 회차 순서」 표에 있고, 여기에는 단계마다 지킬 것을 적는다.

1. 1차 감사: 글 단위로 모든 칸을 본다(Opus, effort high). 묶음마다 일부러 틀린 장소를 섞어 감사가 잡아내는 비율을 잰다. 정답표(`key.json`)는 저장소 밖(`~/.cache/yeogidam-reco<zone>/`, `scripts/reco_env.py` 의 KEYD)에 두고, 감사에게 `resolved.json` 도 열지 못하게 한다. `scripts/reco_score.py all` 로 묶음마다 센 뒤, 섞은 칸을 놓친 묶음은 다시 감사한다. 정답표는 묶음을 만든 노트북에만 있다.
2. 2차 감사: 1차에서 바뀐 칸, 확신이 낮은 칸, 섞은 칸과 무작위 칸을 다른 모델(Fable, effort high)이 1차 판정을 모르는 채 다시 본다. 엇갈린 칸은 본 세션이 정해 `data/final_overrides.json` 에 적는다.
3. 놓친 칸 다시 찾기: `scripts/reco_leftovers.py` 의 empty, short, tenant, same 을 차례로 돌린다. 이름이 조금 다른 가게(그로브 파스타바와 그로브)는 이름 검색에 나오지 않아 감사도 「후보에 없음」으로 비우는데, 주소로 거꾸로 찾으면 나온다. 이 단계로 빈칸 531개 가운데 90여 개를 채웠다.
4. 여러 칸을 한 번에 같은 장소로 통일할 때는 이름이 통째로 같은 칸만 바꾼다. 송해공원 등록 두 개를 하나로 맞추면서 「오늘한쌈 송해공원점」 같은 식당 다섯 칸까지 공원으로 덮은 일이 있었고, same 의 「1차 high 를 덮음」 줄이 이런 칸을 찾는다.
5. 상세 확인: 붙인 장소를 모두 카카오맵 상세로 읽어 없어진 번호를 거르고 영업시간과 메뉴를 채운다(`scripts/reco_details.py`). 감사가 옛 시드 파일의 번호를 적어 줄 때가 있어서 꼭 거친다(시화커피하우스 564804933). 카카오맵에 없는 칸은 글의 캡션으로 채운다(2026-12-26 사용자 결정, `decisions.md` 「영업시간과 메뉴」). 시드 파일을 한 번 조립한 뒤 `scripts/reco_caption_info.py` 로 묶음을 만들어 Sonnet 이 읽고(`zones/_reco/CAPTION.md`) Opus 가 대조한 뒤(`CAPTION_AUDIT.md`) 다시 조립한다. 캡션과 자릿수가 다르거나 100원보다 싼 가격, 숙소의 입실과 퇴실 시각으로 보이는 영업시간은 `reco_prechecks.py` 가 잡지 못하므로 손으로 골라 넣기 전에 사용자에게 알린다.
   - 잘못된 메뉴 가격은 zone 의 `data/price_fixes.json` 에 적으면 `reco_build.py` 가 메뉴 이름과 틀린 가격이 모두 같을 때 바꾼다(확인할 수 없으면 `price` 를 null 로 적어 가격만 비운다). 넣기 전에 가게 안에서 다른 메뉴보다 유난히 싸거나 비싼 가격과, 10원이나 111,111원 같은 채움 값을 살펴본다.
6. 적재 전 점검은 `scripts/reco_prechecks.py`, 원본 대조 묶음은 `scripts/reco_final_check.py` 로 만든다.
7. 간접 단서로만 한 곳으로 좁혀지는 칸과 폐업한 것으로 보이는 가게는 비워 둔 채 `zones/_review/ask_user.tsv` 에 올린다. 적재 숫자를 보일 때 답이 빈 줄을 표로 모아 근거와 권하는 답을 적어 사용자에게 묻고, 붙일지는 사용자가 정한다. 데이터 클렌징과 같은 목록을 쓴다(`decisions.md` 「공통」).

다음 회차를 돌릴 때(2026-12-26, `zones/_reco2` 에서 고친 것)

- 앞 회차가 읽은 글은 `reco_prepare.py` 가 `zones/_reco*/targets.tsv` 를 보고 자동으로 뺀다. 지시문을 베낄 때 끝난 행사를 가르는 날짜(2026-12-26)를 넣을 날로 바꾸고, `STATE.md` 의 기준 절은 베끼지 않는다(기준은 `decisions.md`).
- 캡션 파싱 지시(`zones/_reco2/PARSE.md`)에 앱 기준(숙소, 매장, 새로 여는 곳)을 처음부터 넣어 뺀 글을 앱 기준으로 다시 읽는 일을 줄였다. 뺀 글은 사진 훑기(`APPIMG.md`), 되살릴지 정하기(`APPDEC.md`), 캡션 다시 읽기(`RECHECK.md`)로 한 번 더 본다.
- 계정은 55계정 밖에서 회원 2명 이상이 공유했거나 3번 이상 공유된 곳, 글은 최근 14일이 효율이 좋다. 11월 말과 12월 초로 거꾸로 계산하면 30일 치에서 맞는 글의 74~92%가 14일 치 안에 있었다.
- Google Places 텍스트 검색(`reco_google.py`, `reco_google_domestic.py`)은 2026-12-31 까지 부르지 않는다(2026-12-26 정콩 결정). 한 달 5,000건까지 무료인 몫을 운영 앱과 함께 쓰는데, 12월에 앱(2,000~2,200건)과 시드(3,700건쯤)를 더해 6,134건을 불러 요금이 나왔다. 크롬으로 구글 지도를 열어 하나씩 찾고(`decisions.md` 「해외 장소」), 화면을 자동으로 긁는 스크립트나 다른 계정의 키는 쓰지 않는다.
- 2027년 1월부터는 시드와 배치 작업을 합쳐 한 달 2,500건까지 쓴다(2026-12-26 정콩 결정, 앱은 한 달 2,000~2,200건을 쓴다). 결제 보고서를 읽어 적지 않았거나 한도에 닿으면 스크립트가 멈춘다. 달은 미국 태평양 시간으로 끊겨 1월 몫은 한국 시간 1월 1일 17시부터다. 13번 앞에서 `python3 scripts/google_usage.py --search <새 검색어 수>` 로 모자라지 않는지 본다. 받아 둔 `data/google_cache.json` 은 지우지 않는다.
- 분당 한도도 운영 앱과 나눠 쓴다. `scripts/reco_google.py` 가 모든 프로세스를 합쳐 분당 45번으로 묶으니 풀지 않는다.
- 뒤늦게 찾은 칸(`data/extra_places.json`, 해외의 `missing`)은 지금 글의 맨 뒤에 붙는다. 연결 감사는 빠진 칸을 글의 순서 자리에 넣으므로(2026-11-11 결정), 다음 회차 전에 `reco_adjudicate.py` 와 `reco_build.py` 가 칸 번호를 받게 고친다.
- 5시간 한도를 볼 때 이미 도는 감사 에이전트가 더 쓸 양까지 더해서 본다. 73% 에서 감사 셋을 띄웠다가 100% 에 닿아 세 시간 넘게 멈췄다. 60% 를 넘으면 감사 에이전트를 한 번에 둘까지만 띄운다.

### 새 전국 회차 순서(`zones/_reco` 방식)

2026-12-26 에 `_reco2` 를 돌린 순서를 명령으로 적었다. 모두 `seed/` 에서 한 셸로 돌리고, 읽고 쓰는 파일은 따로 적지 않으면 `zones/$RECO_ZONE/data/` 아래에 있다. 결과를 검사하는 명령은 오류가 0 이 될 때까지 고친 뒤 다음 단계로 간다.

```bash
export RECO_ZONE=_reco3 RECO_ROUND=reco3-20270110; set -a; source .env.local; set +a   # zone 과 회차 이름은 scripts/reco_env.py 가 읽는다
mkdir -p zones/$RECO_ZONE/data
```

| 순서 | 명령 | 읽는 파일 | 쓰는 파일 | 맡는 쪽 |
|---|---|---|---|---|
| 1 준비 | 없음. `zones/_reco2/` 의 지시문(PARSE, SAMPLE, MEDIA, RECHECK, APPIMG, APPDEC, SCREEN, AUDIT, AUDIT2, GOOGLE, FINAL)을 베껴 zone, 회차 이름과 날짜를 바꾼다 | `_reco2/*.md`, `_reco2/round_meta.json` | zone 폴더의 지시문, `round_meta.json`(회차 설명), `zones.csv` 한 줄 | 본 세션 |
| 2 채집 | 없음(1번 「채집」과 같은 방법) | 로그인한 인스타 화면 | `feed-bundle-<날짜>.json`(`{계정: [게시물]}`) | 본 세션(크롬) |
| 3 입력 만들기 | `python3 scripts/reco_prepare.py --bundle zones/$RECO_ZONE/data/feed-bundle-<날짜>.json --round $RECO_ROUND --shares <회원 공유 목록 tsv>` | 채집한 원본, 회원이 공유한 게시물 목록(`shortcode` 칸, data-migration 에 새로 부탁한다. `--shares` 를 빼면 2026-12-24 목록을 쓴다) | `targets.tsv`(zone 폴더), `posts/usershare.json`, `chunks/`, `skipped.json`, `accounts.tsv` | 본 세션 |
| 4 표지 받기 | `python3 scripts/reco_media.py --covers` | `posts/usershare.json` | `zones/$RECO_ZONE/media/<code>/cover.jpg` | 본 세션 |
| 5 캡션 파싱 | `python3 scripts/reco_check.py all` | `chunks/chunk_NN.json` | `parsed/chunk_NN.json` | Sonnet(`PARSE.md`) |
| 6 표본 대조 | `python3 scripts/reco_apply_sample.py` | `sample_N.json`(본 세션이 묶음마다 무작위 4건을 뽑아 만든다) | `sample_out_N.json`, 고친 `parsed/` | Opus(`SAMPLE.md`) |
| 7 사진 판독 | `python3 scripts/reco_media.py --only-file zones/$RECO_ZONE/data/need_media.txt`, `reco_sheets.py`, 판독, `reco_check_media.py all` | `need_media.txt`(본 세션이 `need_media: true` 인 글의 코드를 적는다) | `media/<code>/sheet_NN.jpg`, `media_in/batch_NN.json`, `parsed_media/<code>.json` | Opus(`MEDIA.md`) |
| 8 뺀 글 다시 보기 | `python3 scripts/reco_app_img.py`, 사진 훑기, `reco_app_dec.py`, 정하기, 캡션 다시 읽기 | `appcheck/in_NN.md`, `out_NN.json`, `recheck_N.md`(본 세션이 뺀 글의 코드, 까닭, 캡션을 적는다) | `appimg/in_NN.md`, `out_NN.json`, `decin_NN.md`, `dec_NN.json`, 되살린 글의 `parsed_media/<code>.json` | 정하기는 Opus(`APPDEC.md`), 훑기(`APPIMG.md`)와 다시 읽기(`RECHECK.md`)는 모델 기록이 없다 |
| 9 카카오 확정 | `python3 scripts/reco_postprocess.py`, `python3 scripts/reco_resolve.py --workers 10` | `parsed/`, `parsed_media/`, `posts/usershare.json` | 빈 힌트를 채운 파싱 결과, `resolved.json`, `overseas.json`, `resolve_cache.jsonl` | 본 세션 |
| 10 화면 검색 | `python3 scripts/reco_kakao_screen.py list`, 화면 검색, `reco_kakao_screen.py check NN`, `reco_kakao_screen.py retry`, 화면 검색, `reco_merge_screen.py` | `resolve_cache.jsonl`, `screen/todo_NN.tsv` | `screen/found_NN.jsonl`, 고친 `resolved.json` | 크롬을 쓰는 에이전트 하나(`SCREEN.md`) |
| 11 1차 감사 | `python3 scripts/reco_audit_batches.py --all`, 감사, `reco_check_audit.py all`, `reco_score.py all` | `resolved.json`, `chunks/` | `audit/in_NNN.md`, `out_NNN.json`, `missing_NNN.json`, 저장소 밖 `key.json` | Opus, effort high(`AUDIT.md`) |
| 12 2차 감사 | `python3 scripts/reco_audit2.py`, 감사, `reco_adjudicate.py`, 엇갈린 칸 정하기, `reco_adjudicate.py` 한 번 더 | `audit/out_NNN.json`, `resolved.json`, 정답표 | `audit2/in_NNN.md`, `out_NNN.json`, `adjudicate.json`, `final.json`, 본 세션이 적는 `final_overrides.json` 과 `extra_places.json`(빠진 곳) | Fable, effort high(`AUDIT2.md`), 엇갈린 칸은 본 세션 |
| 13 해외 칸 | `python3 scripts/reco_google.py 5`, 감사 두 번, `reco_google_merge.py`, 엇갈린 칸 정하기, `reco_google_merge.py` 한 번 더, `reco_google_fill.py` | `overseas.json`, `google_cache.json` | `google/in_N.md`, `out_N.json`, `out2_N.json`, `conflict.json`, `overrides.json`, `google_final.json`, `google_details.json` | 1차 Opus, 2차 Fable(`GOOGLE.md`) |
| 14 카카오에 없는 국내 칸 | `python3 scripts/reco_google_domestic.py 1`, 감사 두 번, 13번의 합치기부터 다시 | `final.json`, `resolved.json`, `drop_posts.json`(없으면 `{}` 로 만든다) | `google/dom_in_N.md`, `dom_out_N.json`, `dom_out2_N.json` | 1차 Opus, 2차 Fable(`GOOGLE.md`) |
| 15 상세와 행사 기간 | `python3 scripts/reco_detail_ids.py final`, `python3 scripts/reco_details.py zones/$RECO_ZONE/data/detail_ids_final.txt`, `python3 scripts/reco_event_periods.py` | `final.json`, `google_final.json` | `details.jsonl`, `panel3/`, `event_periods.json`, 본 세션이 캡션에서 적는 `event_ends.json`(`{"코드": "끝나는 날"}`) | 본 세션 |
| 16 조립 | `python3 scripts/reco_build.py <적재일>` | 12~15번의 결과, `drop_posts.json`, `price_fixes.json`, `caption_info.json` | `rounds/$RECO_ROUND/` 의 `seed_data.json` 과 csv 셋 | 본 세션 |
| 17 놓친 칸 | `python3 scripts/reco_leftovers.py empty`(이어서 `short`, `tenant`, `same`), 12번의 `reco_adjudicate.py`, 15번, 16번 | 조립한 `seed_data.json`, `final.json` | `leftover_*.json`, 고친 `final_overrides.json` | 본 세션 |
| 18 영업시간과 메뉴 | `python3 scripts/reco_caption_info.py prep --work <폴더> --rounds $RECO_ZONE:$RECO_ROUND --n 10`, 읽기, `check`, `audit-prep`, 대조, `audit-check`, `merge`, 16번 | 조립한 `seed_data.json`, `details.jsonl` | 작업 폴더의 묶음, `caption_info.json` | 읽기 Sonnet(`_reco/CAPTION.md`), 대조 Opus(`_reco/CAPTION_AUDIT.md`) |
| 19 점검 | `python3 scripts/reco_ledger.py`, `python3 scripts/reco_prechecks.py`, `python3 scripts/reco_final_check.py <채운 칸 목록 tsv>` | 조립한 `seed_data.json`, 채운 칸 목록(줄마다 칸과 장소 번호) | `ledger.json`(빈틈 0), `prechecks.json`, `final_check/in_*.md`, `out_*.json` | 앞선 판정을 보지 않은 에이전트(`FINAL.md`) |
| 20 기록 | `python3 scripts/reco_count.py`, `python3 scripts/reco_round_files.py <커밋하는 날>`, `python3 scripts/status.py` | `seed_data.json`, `feed-bundle-<날짜>.json` | `accounts.csv`, `rounds/$RECO_ROUND/round.json`, `STATUS.md`, `REVIEW_recommended.md`, `collection-log.md` | 본 세션, 최종 수는 사용자에게 보인다 |

- 9번의 `reco_resolve.py` 를 다시 돌리면 `resolved.json` 이 새로 만들어져 화면에서 찾은 값이 빠지므로, 뒤에 `reco_merge_screen.py` 를 꼭 다시 돌린다.
- 13번 `reco_google.py`, 14번 `reco_google_domestic.py`, 아래 `reco_app_resolve.py` 는 새 검색어를 Google 텍스트 검색으로 묻는다. 2026-12-31 까지는 첫 검색어에서 멈추고 묶음도 만들지 않는다. 1월부터는 한 달 한도(2,500건)에 닿으면 멈춘다. 한도가 모자란 칸은 크롬의 구글 지도에서 하나씩 찾고, 고른 장소의 값은 `reco_google_fill.py` 가 장소 ID 로 받는다.
- Google 검색은 세 가지로 아낀다(2026-12-26). 첫째, 국내 칸은 찾는 이름(`search_name`)이 맞는 결과가 나오면 다음 검색어를 묻지 않는다. 「고대점」처럼 지점 이름만 적은 칸이 있어서 쓴 이름이 맞는 것으로는 멈추지 않는다. 둘째, `reco_app_resolve.py` 는 이름이 맞는 카카오 후보가 있는 칸을 Google 에 묻지 않는다. 두 감사를 합친 뒤에도 비어 있는 칸은 `reco_app_resolve.py blank` 로 Google 에서 찾아 `reco_app_audit.py` 로 한 번 더 감사하고, 빠뜨리면 `reco_ledger.py` 가 빈틈으로 잡는다. 셋째, 감사가 `reco_google.py -q` 로 다시 찾은 결과도 `google_cache.json` 에 남아 다음 감사가 다시 부르지 않는다.
- 위 규칙은 두 회차에서 받아 둔 기록으로 되짚었다. 감사가 고른 Google 장소는 하나도 빠지지 않았다. 검색은 14번이 626건에서 537건으로, 되살린 칸 찾기가 529건에서 165건으로 줄었다. 두 회차를 한 달에 함께 돌리면 그래도 2,500건을 넘으므로 달을 나눈다.
- `reco_ledger.py` 는 Google 을 봤는지를 `google_cache.json` 의 검색어로만 세므로, 크롬으로만 찾은 칸은 빈틈으로 나온다. 까닭을 하나씩 확인하고 넘긴다.
- 15번 전에 상세를 미리 읽어 두려면 9번 뒤에 `reco_detail_ids.py auto` 로 자동 확정한 장소 목록을 만들어 뒤에서 돌린다.
- 나머지 스크립트: `reco_add.py` 는 덜 받은 계정의 글을 뒤늦게 덧붙이고, `reco_stats.py` 는 받은 글과 뺀 글을 까닭별로 센다. `reco_review.py` 는 `review_cells.json` 에 적은 칸으로 검토 권장 목록을 만드는데, 머리글에 1회차 문장이 들어 있어 고쳐 써야 한다.
- 1회차(`_reco`)에서만 쓴 길: 뺀 글을 앱 기준으로 다시 읽어(`_reco/APPCHECK.md`) 나온 칸을 `reco_app_resolve.py` 로 찾고 `reco_app_audit.py` 로 감사 묶음을 만들었다(`_reco/APPAUDIT.md`). `reco_merge_recheck.py` 는 다시 읽은 결과(`recheck_out_N.json`)를 파싱에 합쳤다. `_reco2` 는 앱 기준을 처음부터 지시문에 넣고 되살린 글을 `parsed_media/` 에 바로 적어 세 스크립트를 쓰지 않았다.

## 5. 조립 → 사용자 검토

```bash
python3 scripts/find_dups.py --zone $Z --round $R
python3 scripts/build_seed.py --zone $Z --round $R            # rounds/$R/seed_data.json + REVIEW_recommended.md
# 검토 후: 틀린 장소는 kakao_resolved.json 에서 picked 를 비우거나 바꾸고 build_seed 를 다시 돌린다(아직 넣지 않은 회차만. 넣은 회차는 8번).
python3 scripts/mark_reviewed.py --zone $Z --round $R         # 검토 완료 ID 기록, md 삭제
```

적재 전 점검(2026-10-10 추가). 아래에서 걸린 것은 감사처럼 판정해 `kakao_resolved.json` 이나 회차 파일에 반영한 뒤 build_seed 를 다시 돌린다.
- 위치 태그 거리: `python3 scripts/location_tag_check.py --zone $Z` 가 가게 이름이 담긴 인스타 위치 태그와 300m 넘게 떨어진 연결을 뽑는다(같은 구 안의 다른 지점, 캡션에 주소가 없는 게시물을 잡는다).
- 캡션 주소 거리: `KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/addr_distance_check.py --zone $Z` 가 캡션 주소(도로명과 번지, 없으면 동과 지번)를 좌표로 바꿔 붙은 장소와 300m 넘게 떨어졌거나 주소 좌표를 못 구한 연결을 뽑는다(addrcheck_batch_NN). 카카오맵 웹 검색이 막혀 후보는 붙이지 않으므로, 판정할 때 묶음에 적힌 `queries` 로 화면 검색에서 찾는다. 판정(addrcheck_review_NN, keep, replace, drop, naver)은 `python3 scripts/review_to_fixes.py --zone $Z --name addrcheck` 로 정정 목록을 만든 뒤 `KAKAO_REST_API_KEY=$KAKAO_REST_API_KEY python3 scripts/apply_manual_fixes.py --zone $Z --spec addrcheck_fixes.json --write` 로 시드 파일에 넣는다. `--write` 가 없으면 바뀔 수만 찍고 파일을 고치지 않으므로, 먼저 `--write` 없이 돌려 수를 본다. keep 으로 둔 연결은 다음 점검에서 다시 뽑지 않는다. 2026-10-10 첫 점검에서 광주 132, 부산 82, 서울 20 묶음이 걸렸다.
- 목록 게시물 칸 수: 캡션의 "N곳"이나 번호 수, 이미지 칸 수보다 붙은 장소가 크게 적은 게시물은 이미지로 다시 읽는다.
- 표본 원본 대조: 회차마다 무작위 20개를 캡션, 이미지, 위치 태그와 대조해 틀리게 붙은 장소와 빠진 장소를 세고 collection-log 에 비율을 남긴다(골든셋 검증 방식, 2026-10-10 광주 40건에서 12건이 틀렸다).

## 6. 적재

새 회차를 운영 RDS 와 S3 에 넣는다. 순서와 명령의 원본은 `data-migration/README.md` 의 「새 시드 회차 넣기」이고, 아래에는 누가 무엇을 하고 어떤 숫자를 보는지만 적는다. 2026-12-26 에 `_reco`(batch 106)와 `_reco2`(batch 107)를 넣은 길이다. seed-data 는 운영 RDS 와 S3 에 직접 쓰지 않는다.

| 순서 | 맡은 쪽 | 하는 일 | 볼 것 |
|---|---|---|---|
| 1 | seed-data | `round.json` 의 `loaded_at` 에 커밋하는 날을 적고 커밋해 올린 뒤, 커밋 번호와 회차, 게시물 수, 장소 수를 data-migration 에 알린다. 행사 글이 있으면 언제까지 넣어야 하는지도 적는다 | 넣는 날이 늦어지면 끝난 행사가 섞이므로 `reco_build.py <적재일>` 로 다시 조립한다. 회차를 돌린 노트북에서만 된다(아래 「다시 조립할 때 필요한 파일」) |
| 2 | data-migration | 표지와 카카오 대표 사진을 준비한다(만들기만 하고 올리지 않는다) | 카카오 사진이 없어 게시물 표지로 남을 곳 수. 「WebP로 바꾸지 못한 곳」이 나오면 원인을 고치고 다시 돌린다. SQL 보다 먼저 받지 않으면 새 장소가 모두 게시물 표지로 들어간다 |
| 3 | data-migration | Google 장소 값을 Places API 에서 받는다 | 분당 45번 아래(스크립트가 지킴). 1,000곳에 25분쯤 걸린다 |
| 4 | data-migration | `make_seed_load.py` 로 SQL 을 만들고(`--member` 없이) `make_ssm_bundle.py` 로 묶어 서버에서 `bash run.sh check` 로 드라이런한다. 운영은 읽기만 한다 | 표지가 없는 게시물이 있으면 SQL 을 만들기 전에 멈춘다(일부러 넣을 때만 `--allow-no-cover`). `assert_*` 모두 ok, 새 게시물(`new_media`), 건너뛸 게시물(`existing_media`), 새 장소(`places_to_insert`), 회원 공유(`shares_to_add`) 0 |
| 5 | data-migration | 이름이나 도로명이 seed 와 다른 기존 장소 목록을 본다 | 아래 「이름이 다른 기존 장소」 |
| 6 | 사용자 | 새 게시물, 건너뛴 게시물, 새 장소, 연결 수와 바뀌는 회원 행 0 을 보고 넣을지 정한다 | 회차마다 따로 확인받는다. 다른 세션의 부탁은 확인이 아니다 |
| 7 | data-migration | `round_lock.py show` 로 진행 중인 데이터 클렌징 회차가 없는지 본다. 준비를 시작할 때와 넣기 바로 전에 본다 | 있으면 끝날 때까지 기다린다. 잠금은 날짜 꼴 회차 이름만 받으므로 넣는 시각을 러키에게도 알린다 |
| 8 | data-migration | 데이터 클렌징 회차와 같이 사진, 덤프, 넣기 순서로 한다. 표지와 카카오 사진을 S3 에 올리고, `bash run.sh dump` 로 덤프 둘을 뜬다 | 「사진이 모두 있습니다」, `Dump completed` 두 줄 |
| 9 | data-migration | `bash run.sh apply` 로 넣는다. 회차 하나가 batch 하나이고 트랜잭션 하나다 | 덤프가 끝나지 않았거나 SQL 에 적힌 사진이 S3 에 하나라도 없으면 넣지 않고 멈춘다(사진만 볼 때는 `bash run.sh photos`). 중간에 멈추면 아무것도 들어가지 않는다 |

다시 조립할 때 필요한 파일: `reco_build.py` 는 git 에 없는 `data/resolved.json`, `data/details.jsonl`, `data/posts/usershare.json`, `data/google_cache.json`, `data/google_details.json` 을 읽는다. 새로 넣는 글은 `media/<code>/cover.jpg` 도 있어야 한다. 그래서 다시 조립하는 일은 회차를 돌린 노트북에서 하고, 넣을 때까지 이 파일들을 지우지 않는다. 다른 노트북에서 해야 하면 먼저 파일을 옮긴다. `reco_event_periods.py` 는 `data/panel3/` 도 읽으며, 상세가 하나도 없으면 멈춘다.

- 새 카카오 장소의 사진은 앱처럼 운영에 저장된 사진, 카카오 대표 사진, 게시물 표지 순서다. Google 장소는 게시물 표지를 쓴다.
- 캡션은 도구가 앱이 저장하는 꼴(`계정 on Instagram: "본문"`)로 감싼다. seed 파일의 `description` 에는 원문을 그대로 둔다.
- 운영에 이미 성공한 게시물은 장소를 건드리지 않고 건너뛴다. 실패로 있거나 추출 중인 게시물이 섞이면 드라이런이 걸린 글을 `blocked_shortcode` 표에 보이고 멈춘다. `make_seed_load.py` 에 `--exclude <shortcode ...>` 를 붙여 빼고 다시 만들며, 뺀 글은 데이터 클렌징의 실패 게시물 회차로 넘긴다.
- 이름이 다른 기존 장소: 시드 적재는 기존 장소의 값을 바꾸지 않는다. 주소, 좌표, 업종으로 같은 가게의 이름이나 주소만 바뀐 것인지 본다. 같은 가게면 data-cleansing `exceptions.md` 의 「이름이 바뀐 기존 장소」 순서로 고칠지 사용자에게 묻고(2026-11-22 결정), 다른 가게로 바뀌었으면 글이 소개한 가게가 맞는지 다시 감사한다.
- 운영에 들어간 게시물은 seed 파일을 고쳐도 시드 적재로 바뀌지 않는다. seed 파일을 먼저 고쳐 커밋하고 같은 내용의 고치기를 data-migration 이 넣는다(`exceptions.md` 의 「시드로 넣은 게시물을 고칠 때」).
- 실사용자 결과(`zones/_usershare`, `zones/_userpartial`, `zones/_rdsfailed`)처럼 회원 보관함이 바뀌는 변경은 시드 적재가 아니라 데이터 클렌징 회차로 넣는다.

## 7. 넣은 뒤 확인과 되돌리기

넣기 전과 뒤에 `data-migration/sql/32_seed_load_counts.sql` 을 한 번씩 돌려 2번과 3번의 수를 본다(명령은 `data-migration/README.md` 「새 시드 회차 넣기」).

1. 넣기 결과의 `media_new`, `media_existing`, `places_new` 가 드라이런과 같고 `shares_new`, `saved_new`, `links_new` 가 0 인지 본다. `new_media_place_count_mismatch` 와 `share_places_unlinked` 도 0 이어야 한다.
2. 넣기 앞뒤로 공유, 보관, 보관 연결의 전체 수가 같은지 본다. 사이에 회원이 공유해 늘었으면 새 행이 회원 공유에서 온 것인지 확인한다.
3. 새 장소의 사진 출처(`thumbnail_source`)별 수를 본다. 카카오 장소의 INSTAGRAM 수는 6번 표의 2번에서 게시물 표지로 남는다고 한 곳 가운데 새로 넣은 수와 같아야 하고, 사진이 없는 새 게시물과 새 장소는 0 이어야 한다.
4. 확인이 모두 맞은 뒤에만 덤프를 지운다. 어긋나면 덤프를 지우지 않고 사용자에게 알린다.
5. 되돌리기는 `make_batch.py --rollback <batch 번호>` 이고, 늦은 batch 부터 하나씩 한다. 더 늦은 batch 가 남아 있으면 SQL 이 멈춘다. 107 을 되돌리려면 뒤에 넣은 109, 108 부터 되돌린다.

출시 전 Supabase 적재와 검증 SQL 은 이제 쓰지 않으며, 옛 내용은 커밋 9737f90 의 `seed/RUNBOOK.md` 에서 볼 수 있다.

## 8. 기록과 정리

- seed: accounts.csv 의 collect_status, collected_at, reels_seeded, places_seeded, batch 와 round.json 의 collected_at, loaded_at 을 적는다. collection-log.md 에 회차 항목을 더하고, 넣은 뒤 batch 번호와 시각, 새 게시물과 새 장소 수, 건너뛴 게시물을 적는다. 끝으로 `python3 scripts/status.py` 를 돌린다.
- data-migration: `README.md` 에 회차 기록을 쓰고, `batch/round_state.json` 의 `lastBatchId` 를 새 batch 번호로 고친다. 고치지 않으면 다음 클렌징 회차의 기록에 시드 batch 가 섞인다. 그 뒤 `python3 batch/batches.py add` 로 batch 마다 `data-migration/BATCHES.md` 에 한 줄을 더한다(루트 `README.md` 도 함께 고쳐진다). 노션은 고치지 않는다(2026-12-27 사용자 결정).
- 사진 폴더(`zones/*/media/`)는 회차가 운영에 들어가고 7번 확인이 맞은 뒤에 지워도 된다. 그 전에는 지우지 않는다. 표지 WebP 와 감사, 마지막 확인이 원본을 읽고, `_rdsfailed/media` 의 첫 화면은 데이터 클렌징의 `make_cover_fix.py` 가 읽는다. 2026-12-26 에 모든 zone 의 사진 폴더를 비웠다.
- 카카오맵 상세(`data/panel3/`)는 지우지 않는다. `make_place_photos.py` 가 장소 사진 주소를 먼저 읽는 곳이다.
- 옛 zone 회차(광주, 부산, 서울)는 조립한 뒤 손으로 고친 값이 많아 `build_seed.py` 로 다시 조립하면 값이 달라진다. 다시 조립하지 않고, 고칠 것은 회차의 `seed_data.json` 에서 고친다.
- 조립 스크립트는 사진 원본이 없어도 앞서 적은 표지 경로를 쓰고, 글이 10% 넘게 줄면 멈춘다(`scripts/seed_guard.py`). 정말 줄이는 것이 맞을 때만 `SEED_ALLOW_SHRINK=1` 로 돌린다.
