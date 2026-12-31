# 2a: 실패 게시물 다시 뽑기

새로 실패한 게시물을 모든 종류를 넣는 시드 회차와 같은 방법(지금 앱처럼 장소 유형을 가리지 않음)으로 다시 읽어 장소를 찾는다. 찾으면 3단계 `make_batch.py --round` 가 운영에 넣어 게시물과 공유를 성공으로 바꾸고, 공유한 회원 보관함에 장소를 넣는다. 못 찾으면 이유와 함께 실패 목록(`rds_failed.tsv`)에 더한다.

seed 의 `usershare_*.py` 는 zone 전체를 다시 만드는 스크립트라, 회차를 돌린 사람의 노트북에만 있는 파일(`data/posts/usershare.json`, `data/kakao_api_cache.json`, `media/`)이 없으면 지난 회차 결과가 바뀌거나 멈춘다. 그래서 받기만 seed 스크립트로 하고, 청크, 확정, build 는 이번 회차 게시물만 다루는 `scripts/rds_round.py` 로 한다(seed 스크립트를 그대로 불러 같은 규칙을 쓰고, 지난 회차 줄은 바꾸지 않는다. 2026-11-22 회차로 seed 결과와 글자 하나까지 같은지 확인함).

## 순서

회차 폴더는 `W=data-migration/work/seedwork/<회차>`, seed 쪽은 `Z=seed/zones/_rdsfailed` 다.

1. **targets.tsv**: `new_round.py` 가 `$Z/targets.tsv` 에 회차 줄(shortcode, FAILED, 실패 사유, media_id, media 생성 시각, 공유 수, 회원 수, 제보 수, 묶음, 회차)을 더했는지 본다. 받기 스크립트는 회차 줄이 있는 게시물만 받는다.
2. **받기**: `bash $W/rdsfailed/fetch.sh`(뒤에서). 로그아웃 공개 페이지로 캡션, 위치 태그, 계정 태그, 사진과 영상 주소를 `$Z/data/posts/usershare.json` 에 받고, `$Z/media/<code>/` 에 사진(0.jpg, 캐러셀 slide_NN.jpg, 영상 cover.jpg)과 영상 프레임(2초 간격 fNN.jpg, 캐러셀 영상은 3초 간격 slide_NN_fNN.jpg, 100장이 넘으면 fNNN.jpg)을 영상 끝까지 받는다. 2026-12-31 까지는 앞 90초(캐러셀 30초)만 받아 긴 영상의 뒤쪽 가게를 놓쳤다. 서명 주소는 하루쯤 지나면 만료되니 받기와 프레임은 이어서 돌린다. 인스타 요청은 1.5초씩 쉬고, 403 이나 429 가 세 번 이어지면 받은 것을 저장한 뒤 멈춘다(종료 코드 2). 바로 다시 돌리지 않고, 다른 세션이 인스타를 함께 읽고 있으면 시간을 나눈 뒤 `fetch.log` 끝의 `--only` 줄로 남은 게시물만 이어 받고 프레임을 뽑는다.
   - `fetch.log` 끝에 90초가 넘는 영상과 길이가 찍힌다. 5분쯤부터는 고르게 150장만 남기고 「간격 N초」를 붙인다. 이런 글에서 자막이 빨리 지나가면 `video_url` 로 더 촘촘히 뽑는다.
   - `FAIL <zone> <shortcode> <칸> <까닭>` 은 영상을 끝까지 뽑지 못한 글이고, 까닭은 `media/<code>/frames.json` 에도 남는다. `cd seed` 뒤 `USERSHARE_ZONE=<zone> USERSHARE_ALL_TYPES=1 python3 scripts/usershare_fetch.py --only <shortcode>` 로 주소를 새로 받고 `USERSHARE_ZONE=<zone> python3 scripts/usershare_frames.py --only <shortcode>` 를 한 번 더 돌린다(인스타가 막혀 있으면 받기는 시간을 두고 한다). 새로 받은 기록이 옛 기록을 통째로 바꾸므로 위치 태그(`location`)가 사라지지 않았는지 본다. `collect.py`(2b 4번)를 이미 돌렸으면 다시 돌린다. 청크(4번)는 판독 전이면 앞서 만든 `chunk_NN.json` 을 지우고 다시 돌려 같은 번호를 쓰고, 판독 뒤면 새 번호로 `round.json` 과 `PARSE.md` 를 고친다.
   - 그래도 남으면 청크와 `op_in` 의 `frames_missing` 에 까닭이 들어간다. 이런 글은 캡션과 받은 장면으로 확실한 칸만 정하고, 장면이 없다는 까닭으로 연결을 빼거나 「게시물에 없음」으로 적지 않는다. 남은 shortcode 를 결과에 적는다.
3. **로그인으로만 열리는 게시물**(대개 `CONTENT_UNAVAILABLE`, 나이 제한 계정): 작업자가 허락했으면 브라우저 서브에이전트 하나가 로그인한 크롬에서 읽는다.
   - 같은 출처의 가벼운 페이지(`https://www.instagram.com/robots.txt`)를 열고, shortcode 를 미디어 ID 로 바꿔(base64 알파벳 `A-Za-z0-9-_` 로 64진수를 푼 값) `fetch('/api/v1/media/<ID>/info/', {headers: {'X-IG-App-ID': '936619743392459'}, credentials: 'include'})` 로 읽는다.
   - 원본 JSON 을 통째로 옮기지 말고 브라우저 안에서 `usershare_fetch.py` 의 기록 꼴(code, handle, caption, taken_at, media_type, location, usertags, coauthors, image_url, carousel, video_url)로 줄인 뒤 base64 로 감싸 `<pre>` 에 넣고 `get_page_text` 로 옮긴다. 옮긴 값은 SHA-256 으로 브라우저 쪽 값과 대조한다(javascript_tool 반환은 1KB 쯤에서 잘린다).
   - 줄인 기록에 `"fetched_from": ["chrome_api"]`(로그인한 크롬의 웹 API, 2026-11-20 뒤 회차들이 쓴 값이고 그 전 기록에는 `chrome_login` 도 있다)을 더해 `$Z/data/posts/usershare.json` 에 더하고, 표지와 프레임은 더한 기록으로 `cd seed && USERSHARE_ZONE=_rdsfailed USERSHARE_ALL_TYPES=1 python3 scripts/usershare_frames.py --only <code>` 를 돌리거나 이미지 주소를 urllib 로 직접 받아 `$Z/media/<code>/cover.jpg`(캐러셀은 slide_00.jpg)로 둔다. 큰 캐러셀은 첫 장 주소만 옮긴다.
   - 로그인해도 「Media not found」면 지워진 게시물이다(실패로 두고 이유는 「지워진 게시물」).
4. **청크**: `python3 .claude/skills/data-cleansing/scripts/rds_round.py chunk --round <회차> --no-unavailable`. 다음 번호의 `$Z/data/chunks/chunk_NN.json`(이번 회차 게시물만)을 만든다. 공개로도 로그인으로도 못 읽은 게시물이 있으면 `--no-unavailable` 없이 돌려 `data/unavailable.json` 에 더한다. 전에 열리지 않아 목록에 있던 게시물을 이번에 읽었으면 도구가 목록에서 뺀다. `round.json` 의 `rdsfailed.parsed_chunks` 에 `"chunk_NN"` 을 적는다.
5. **판독**(Opus 하나, `$W/rdsfailed/PARSE.md`): 지시문의 청크 이름 자리(`new_round.py` 가 「chunk_NN(rds_round.py chunk 가 알려 준 번호로 바꾼다)」로 적어 둠)를 4번이 알려 준 이름으로 바꾸고, 「게시물마다 이미 정한 것」을 본 세션이 캡션을 읽고 채운다. 게시물마다 판단 방향(장소 없는 글인지, DM 글인지, 목록 글이면 몇 칸인지, 표지 없는 게시물인지)을 적는다. 결과 `$W/rdsfailed/parsed_chunk_NN.json` 을 PARSE.md 「끝나면」의 검사(올바른 JSON, 항목 수와 순서가 청크와 같음, order 가 0부터 겹치지 않음, opening_hours 가 #610 형식)로 다시 본 뒤 `$Z/data/parsed/chunk_NN.json` 으로 옮긴다.
   - 꼴은 `seed/PARSE_GUIDE.md` 1~4, 6~14번이고 5번(먹고 마시는 가게만)은 쓰지 않는다. 장소마다 `name_as_written`, `search_name`, `address_raw`, `hint`, `order`(0부터), `from`, `confidence`, 있으면 `phone`, 그리고 `opening_hours`, `menus`(13번)를 적는다.
   - `skip_reason` 낱말이 FAILED_POSTS 분류를 정한다: 「상품」, 「굿즈」, 「공구」, 「패션」, 「제품」은 상품 소개, 「해외」는 해외, 「레시피」, 「집에서」는 레시피와 집밥, 「기간 한정」은 기간 한정 행사, 「DM」이나 「이름을 적지 않음」은 장소 이름을 적지 않음, 나머지는 장소가 없는 글이다. 꼴은 「<무엇> 소개이고 <이유>라서 뽑지 않음(<캡션 인용과 본 화면>)」이다.
6. **확정**: `python3 .claude/skills/data-cleansing/scripts/rds_round.py resolve --round <회차>`. 이번 회차 장소만 카카오 검색 API 로 확정해 `$Z/data/resolved.json` 에 더하고(막힌 카카오맵 웹 검색은 부르지 않는다), 감사 입력을 `$W/rdsfailed/review_batch.json`(바로 정하지 못한 것)과 `audit_auto.json`(바로 확정한 것)에 쓴다. `seed/.env.local` 의 카카오 키가 있어야 한다. seed 의 `data/audit_auto.json`, `data/review_batch_NN.json` 은 seed 전체 확정(`usershare_resolve.py`)이 쓰는 감사 입력이라 이 흐름에서는 고치지 않는다(build 는 두 파일을 읽지 않는다).
7. **감사**: 바로 확정한 것도 모두 다시 본다(대상이 적어 전수).
   - 판정 파일 이름의 회차 꼬리에는 해를 넣는다. 2027-01-03 회차는 `20270103`, 같은 날 두 번째 회차는 `20270103-2` 다(`resolve` 가 끝에 찍어 준다). 2026-12-26 까지의 파일은 월일만 있고 이름을 바꾸지 않는다. build 는 날짜 순서로 읽어 뒤 회차 판정을 쓰고, 다시 공유된 게시물에는 지난 회차 판정을 쓰지 않는다(`seed/scripts/decision_files.py`).
   - `audit_auto.json` 은 본 세션이 캡션 칸과 하나씩 맞춰 보고 `$Z/data/review_decisions_auto_<회차 꼬리>.json` 에 칸마다 `{"code", "order", "decision": "keep"|"replace"|"none", "kakao_place_id", "name", "reason"}` 을 적는다.
   - `review_batch.json` 은 Opus 에 맡긴다(`AUDIT.example.md` 를 본떠 자료, 칸 표, 할 일, 출력을 적음). 결과는 `$Z/data/review_decisions_<회차 꼬리>.json`. 칸이 몇 개 안 되면 본 세션이 직접 본다. none 칸에는 `none_reason`(`not_on_kakao`, `closed`, `ambiguous_branch`, `moved_unknown`)을 함께 적어야 `failed_posts.py` 가 FAILED_POSTS 를 「카카오에 없음」, 「폐업」, 「지점을 정할 수 없음」으로 나눈다(빠지면 「장소가 없는 글」로 잘못 나뉨, 2026-11-30-2).
   - 확정 규칙: 이름이 겹치는 후보만 고르고, 캡션 주소와 위치 태그, 동네, 역, 지점명 단서와 맞아야 한다. 같은 이름 지점이 여럿인데 단서가 없으면 가장 가까운 곳을 고르지 않고 none 이다. 검색 API 에 없으면 카카오맵 화면에서 찾고(크롬에서 「검색」 탭에 이름과 도로명을 넣고 「상세보기」 링크 끝의 장소 번호를 읽는다. 방법은 `seed/zones/_reco/SCREEN.md`. `kakaomap_web.py search` 는 2026-12-25 부터 막혔고 `detail` 은 되지만, 403 이나 429 가 나오면 멈추고 시간을 나눈다), 네이버 공식 검색(`naver_search.py local`, `blog`)은 지점 주소와 이전, 폐업을 확인하는 데 쓴다. 폐업한 가게는 고르지 않는다. 크롬이 없는 클라우드 회차에서는 검색 API 로 찾은 데까지만 하고, 남은 칸은 디스코드로 묻는다(아래 「애매한 칸을 디스코드에 물을 때」).
   - 해외 장소는 구글 지도에서 찾아 `$Z/data/google_decisions_<회차 꼬리>.json` 에 적는다(`decisions.md` 「해외 장소」).
   - 카카오 검색 API 와 카카오맵 화면에 모두 없는 국내 장소는 앱처럼 Google 에서 한 번 더 찾는다. 크롬으로 구글 지도를 열어 「가게 이름 주소나 동네」로 찾고(텍스트 검색 API 는 2026-12-31 까지 쓰지 않는다, `rules.md`), `decisions.md` 「공통」의 조건(주소가 같거나, 주소가 없으면 이름과 동네와 업종이 모두 맞음)에 맞을 때만 같은 파일에 `country_code` KR 로 적는다. 못 찾으면 비워 둔다.
   - 판정 파일의 게시물마다 `{"code", "media_id", "round", "decision": "attach"|"none", "reason", "places": [{"order", "google_place_id", "name", "local_name", "country_code", "address", "latitude", "longitude", "category", "source", "note"}], "dropped": [{"order", "name_in_post", "reason"}]}` 를 적는다. `order` 는 파싱과 같은 칸 번호(0부터)다. Google 로 붙인 칸은 카카오 판정 파일에 none(`not_on_kakao`)으로 둔다. 카카오로 확정한 칸과 섞인 글은 build 가 두 목록과 `place_order` 를 칸 순서대로 적고, 한 칸에 둘이 함께 붙어 있으면 멈춘다.
8. **영업시간과 메뉴**: 붙인 카카오 장소 ID 를 띄어 써서 `$W/rdsfailed/kakao_ids.txt` 에 적고 `bash $W/rdsfailed/kakao.sh` 로 카카오맵 상세를 읽은 뒤(`kakao.jsonl`), 칸마다 덧붙일 설명이 있으면 `$W/rdsfailed/place_info_notes.json`(`{"<shortcode>|<order>": "한 문장"}`, 예: 임시 휴업 안내, 가격 고치기 이유)에 적고, `cd $W/rdsfailed && python3 place_info.py` 로 `$Z/data/place_info_<회차 꼬리>.json` 을 쓴다. 열마다 카카오맵 값을 먼저 쓰고 카카오맵에 없는 칸만 캡션 값이다. 카카오맵 가격이 캡션과 자릿수만 다르면(캡션 가격과 카카오맵 가격을 짝지어 10배 차이인 것을 찾는다) 넣기 전에 작업자에게 묻고, 고치기로 하면 `round.json` 의 `rdsfailed.price_fix`(`[{"code", "order", "name", "from", "to"}]`)와 `place_info_notes.json` 에 적고 다시 돌린다.
9. **build**: `python3 .claude/skills/data-cleansing/scripts/rds_round.py build --round <회차>`. 이번 회차 결과를 `$Z/seed_data.json`, `excluded.json` 에 이어 붙인다. 찍힌 성공, 제외 수가 판단과 같은지 보고, `git diff $Z/seed_data.json` 이 이번 회차 줄만 더한 것인지 본다. 「새 카카오 장소」는 zone seed_data 에 처음 들어간 장소 수이고, 운영에 새로 들어갈 장소 수는 4단계 영향 조회(운영에 이미 있는 장소)를 보고서야 안다.
10. **실패 목록과 기준 시각**: `python3 .claude/skills/data-cleansing/scripts/rds_round.py failed --round <회차> --operator <작업자>`. 새 실패 게시물이 없는 회차에도 돌린다(기준 시각만 옮긴다). `seedIdsNotFailed` 에 있는 게시물(앱에서 다시 성공함)은 `rds_failed.tsv` 에서 그 줄을 지우고 `cd seed && python3 scripts/failed_posts.py` 를 돌린다. 추출 중인 공유나 놓친 실패 게시물이 있으면 멈추니 `phase1-read.md` 「추출 중인 공유」를 따른다. 실패로 남긴 게시물을 `seed/zones/_review/rds_failed.tsv` 맨 위에 media_id 내림차순으로 더하고, 전에 실패로 두었다가 이번에 찾은 게시물의 줄은 지우고, `failed_posts_checked.json` 의 `checked_until` 을 1단계 후보 값(읽기 때 운영의 마지막 공유 시각)으로 옮기고, `FAILED_POSTS.md` 를 다시 만든다. 찍힌 실패 수가 「운영 실패 수 − 찾은 게시물 수」와 같아야 하고, 「아직 보지 않음」은 0 이어야 한다. 연결 감사로 장소가 하나도 남지 않는 게시물이 있으면 이어서 `phase2b-link-audit.md` 8번대로 더한다.
11. **표지**: 운영에 표지가 없던 게시물을 찾았으면 `$Z/media/<code>/` 의 첫 화면(cover.jpg, 캐러셀 slide_00.jpg)이 있는지 본다. 3단계 `make_cover_fix.py` 가 이 파일을 쓴다(git 에 넣지 않는 파일이라 같은 노트북에서 3단계를 한다). 넣은 뒤 확인이 맞기 전에는 `media/` 를 지우지 않는다.

## 인스타가 막거나 로그인해야 보이는 게시물

- 받기 스크립트는 403 이나 429 가 이어지면 멈춘다. 노트북 회차는 시간을 두고 찍힌 `--only` 줄로 이어 받는다. 사람이 이어 받을 수 없는 클라우드 회차는 `USERSHARE_RETRY_WAIT=240 bash $W/rdsfailed/fetch.sh` 로 돌려, 4분 쉬고 안 된 것만 두 번까지 다시 받는다. 끝까지 안 된 것은 `$Z/data/posts/fetch_problems.json` 에 남는다(`hidden`, `blocked`, `partial`, `no_video`).
- 로그인한 크롬이 없는 회차(클라우드)는 `cd data-migration && python3 batch/ask_discord.py unread --round <회차>` 로 `hidden` 과 `blocked` 게시물의 가게 이름을 묻는 질문을 만든다. 게시물은 실패로 둔다.
- 답으로 가게 이름이 오면(`ask_discord.py list` 의 「읽고 정할 것」) 그 이름과 지역으로 6, 7번처럼 후보를 찾고, 가게마다 `failed` 질문 하나씩(`order` 는 적힌 순서)을 만들어 `ask_discord.py reask --id Q0001 --file 질문.json` 으로 번호를 다시 묻는다. 이름만 보고 바로 넣지 않는다.

## 애매한 칸을 디스코드에 물을 때

- 무엇을 묻는지는 `decisions.md` 「공통」의 `ask_user.tsv` 기준과 같다. 질문의 `recommend` 에 권하는 선택지 번호를 적으면 글에 함께 보인다. `add` 가 `ask_user.tsv` 에 줄을 더하고, 넣은 뒤 `done` 이 답을 적으므로 두 목록을 따로 맞추지 않는다. 작업자에게 바로 물을 수 있는 회차는 디스코드를 쓰지 않는다.
- 질문은 회차 끝에 `ask_discord.py send` 한 번으로 모아 올린다. 새 질문이 없으면 질문 글은 올리지 않고, 답을 재촉하지 않는다(2026-12-24 사용자 요청). 답을 어떻게 반영했는지는 클라우드 회차 끝의 결과 글(`report_discord.py`)이 알린다(2026-12-28 사용자 요청).

- 분명한 칸이 하나라도 있으면 그 칸은 이번 회차에 붙이고, 애매한 칸(`none_reason: ambiguous_branch`)은 `slot` 질문으로 묻는다. `slots` 에는 이번에 붙이는 칸의 번호와 `KAKAO:<카카오 ID>` 를 적는다. 답이 오면 `make_relink.py` 가 칸 순서대로 붙인다.
- 붙일 칸이 하나도 없으면 `failed` 질문으로 묻고 게시물은 실패로 둔다. 답이 오면 다음 회차 `make_batch.py` 가 채운다.
- 카카오 검색 API 에 없는 가게: 노트북 회차는 7번처럼 크롬의 카카오맵 화면과 구글 지도에서 찾고, 묻지 않는다. 크롬이 없는 클라우드 회차는 브라우저 자동 조작으로 대신하지 않는다. 지점명을 뗀 이름, 한글로 읽은 이름, 전화번호, 캡션 주소 주변까지 검색 API 로 찾고(네이버는 쓰지 않는다), 그래도 없고 게시물이 소개한 가게가 분명하면 질문에 `"search": "가게 이름 지역"` 을 넣어 묻는다(후보가 없으면 `options` 는 `skip` 하나). 답으로 카카오맵 가게 주소가 오면 상세가 자동으로 채워진다.
- 주소로 받은 가게는 `take` 뒤 캡션의 이름, 주소와 맞는지 본다. 지역이 다르면 넣지 말고 `drop` 으로 빼고 다시 묻는다.
- 답을 넣는 순서는 `phase2b-link-audit.md` 6번과 같다.

## 지난 회차 줄을 지키는 법

- `rds_round.py` 는 이번 회차 targets 줄의 게시물만 다룬다. seed 의 `usershare_chunks.py`, `usershare_resolve.py`, `usershare_build.py` 를 직접 돌리지 않는다.
- build 뒤 `git status --short seed/zones/_rdsfailed`(새로 생긴 판정 파일은 git diff 에 나오지 않는다)와 `git diff --stat` 가 seed_data.json, excluded.json, targets.tsv, resolved.json, unavailable.json(더했을 때), 이번 회차 parsed 청크와 판정 파일(review_decisions*, place_info, google_decisions)만 보여야 한다. 지난 회차 reel 이나 장소가 바뀌었으면 커밋하지 않고 원인을 찾는다.

## 작업자에게 알릴 것

- 찾은 게시물: shortcode, media_id, 붙인 장소 수와 대표 이름, 표지가 없던 게시물인지.
- 실패로 둔 게시물: 이유 한 줄씩(FAILED_POSTS 분류와 같은 말).
- 넣기 전에 물을 것: 자릿수가 다른 가격, 판단이 갈린 칸(인스타 원본 링크와 함께).
