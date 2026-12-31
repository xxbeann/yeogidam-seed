# 2b: 성공 게시물 검사(연결 감사)

지난 감사 뒤 앱이 장소를 붙인 성공 게시물과 새 제보가 온 성공 게시물마다, 붙은 장소가 게시물이 소개한 가게와 같은지 보고 틀린 연결과 빠진 칸을 정한다. 결과는 3단계 `make_relink.py` 가 읽어 연결을 바꾸거나 빼고, 빠진 칸을 칸 순서대로 붙인다. 2026-11-09 1차부터 2026-11-22 14차까지 같은 방법으로 했다(seed `zones/_linkaudit/README.md`).

## 순서

회차 폴더는 `W=data-migration/work/seedwork/<회차>/linkaudit` 이다. 스크립트는 모두 그 폴더에서 돌린다.

1. **받기**: `rdsfailed/fetch.sh` 가 `codes.txt` 의 검사 게시물도 `seed/zones/_linkaudit/data/posts/usershare.json` 과 `media/` 에 받는다(사진과 프레임). 로그아웃으로 열리지 않는 게시물은 캡션 주소로 정할 수 있으면 그대로 두고, 사진이 꼭 필요하면 2a 3번처럼 로그인 크롬으로 읽는다.
2. **코드 넘김**: `python3 prefilter.py 2`. 장소 이름(지점명을 뗀 이름 포함)과 장소 주소의 구, 동, 길 이름이 캡션에 함께 있는 연결은 맞음으로 넘기고(`auto_same.json`), 나머지는 Sonnet 묶음(`chunks/chunk_NN.json`)으로 나눈다. 여러 도시에 있는 지역 낱말(중구, 서구, 신사 등)만 맞은 연결과 두 글자 이하 이름은 넘기지 않는다. 새 제보 게시물의 연결과 `round.json` 의 `linkaudit.force` 에 적은 연결도 넘기지 않는다.
   - 묶음을 맡기기 전에 캡션을 훑어 코드가 넘기면 안 되는 연결(지역 낱말이 가게 이름 안에만 있음, 캡션 칸 이름과 장소 이름이 조금 다름, 서울 글에 다른 도시 장소)을 `force` 에 적고 다시 돌린다.
   - Sonnet 이 같다고 봐도 사진과 카카오까지 다시 볼 연결은 `round.json` 의 `linkaudit.seed_check` 에 `"<link_id>": "무엇을 볼지 한 문장"` 으로 적는다. `new_round.py` 가 Google 연결(국내 보조 검색은 kakao_alt 찾기까지)을 미리 채우고, 본 세션은 캡션을 읽고 의심 가는 카카오 연결을 더한다(2026-11-22 「행복해회」 칸의 행복해 37458). 새 제보 게시물의 연결은 적지 않아도 `report` 로 모두 들어간다. `force` 에 넣은 연결이 사진까지 가려면 Sonnet 이 다르다고 보거나 여기에 적혀 있어야 한다.
3. **캡션 대조**(Sonnet, 묶음마다 하나): `SONNET.md` 의 「이번 회차에서 더 볼 것」을 채운 뒤 맡긴다. 연결마다 same, different, branch_unclear, not_in_caption 을 정하고, 게시물마다 해외 여부, DM 글 여부, 캡션에서 빠진 장소(missing), 사진 목록 글 여부를 적는다. 결과는 `out/chunk_NN.json`.
4. **모으기**: `python3 collect.py 2`. 빠짐, 겹침, 캡션 인용이 실제 캡션에 있는지 검사하고(문제가 있으면 멈춤), 사진까지 볼 게시물을 Opus 묶음(`op_in/op_NN.json`)으로 나눈다. 사진까지 볼 것은 같음이 아닌 연결, Sonnet 이 알린 연결, `seed_check`(Google 연결과 본 세션이 고른 연결), 새 제보 게시물의 모든 연결, 빠진 장소가 있거나 목록이 사진에 있는 게시물이다. `frames missing` 에 찍힌 글은 영상을 끝까지 보지 못한 글이니 `phase2a-failed-posts.md` 2번대로 다시 받고 `collect.py 2` 를 다시 돌린다. `images` 가 묶음마다 200장을 넘으면 묶음 수를 늘린다(`collect.py 3`). 긴 영상 하나가 150장까지 나온다.
5. **사진 판독**(Opus, 묶음마다 하나): `OPUS.md` 의 「이번 감사에서 더 볼 것」을 채운다. 게시물마다 짚을 것(목록 글의 칸 수, 의심 가는 연결과 이유, 빠진 칸 후보, 제보 내용)을 적는다. Opus 는 사진과 프레임을 모두 보고, 틀린 연결의 옳은 가게와 빠진 칸을 카카오 검색 API 에서 찾아(네이버 공식 검색은 주소 확인용) 카카오맵 영업시간과 메뉴까지 적는다. 검색 API 에 없는 곳은 `needs_screen` 에 이름과 주소를 적어 넘긴다. 결과는 `op_out/op_NN.json`.
6. **판단 정리**: Opus 결과를 본 세션이 다시 본다.
   - `needs_screen` 이 있는 줄은 브라우저 서브에이전트 하나가 카카오맵 화면에서 찾는다(`seed/zones/_reco/SCREEN.md`). 화면에도 없는 국내 장소는 크롬으로 구글 지도를 열어 한 번 더 찾는다(`decisions.md` 「공통」, 텍스트 검색 API 는 2026-12-31 까지 쓰지 않는다). 찾은 답은 `decisions.json` 에 적는다. 바꿀 연결은 `correct` 나 `correct_google`, 빠진 칸은 `place` 나 `google` 이고, 못 찾았으면 null 과 이유를 적는다. 빠진 칸에는 `"needs_screen": null` 도 함께 적어야 `final.py` 가 멈추지 않는다. 크롬이 없는 클라우드 회차는 화면에서 찾지 않고, null 과 이유를 적은 뒤 디스코드로 묻는다(`phase2a-failed-posts.md` 「애매한 칸을 디스코드에 물을 때」).
   - `needs_user` 가 있으면 사진, 촘촘한 프레임(`ffmpeg`), 검색으로 한 번 더 보고, 그래도 확인되지 않으면 작업자에게 원본 링크와 함께 묻는다(`phase2-seed.md` 「작업자에게 물을 때」). 폐업한 것으로 보이기만 하는 가게는 본 세션도 스스로 빼지 않는다. `final.py` 는 답하지 않은 것이 남으면 멈춘다.
   - 작업자가 자리에 없는 회차(클라우드)는 `ask_user.tsv` 에 올릴 것을 `data-migration/batch/ask_discord.py` 로 디스코드에 묻는다(`add`, `send`, 질문 꼴은 파일 머리). 분명한 것은 이번 회차에 넣고 애매한 것만 묻는다. 답은 다음 회차에 이 순서로 함께 넣는다.
     1. 1단계 읽기 전에 `ask_discord.py read`, `ask_discord.py take --round <회차>`. 그 뒤 `make_read.py` 가 답한 게시물의 지금 연결도 함께 읽는다. 새 실패나 검사 대상이 없어도 답이 있으면 회차를 돈다.
     2. seed 단계(`final.py`, `rds_round.py build`, `failed`) 뒤 `python3 batch/apply_answers.py --round <회차>`. 답을 `wrong_links_<날짜>.json` 과 `seed_data.json` 에 합친다. 물은 뒤 운영이 바뀌었으면 쓰지 않고 멈추니 `ask_discord.py drop` 으로 빼고 다시 묻는다.
     3. 3, 4단계는 평소와 같다. 넣은 뒤 확인까지 맞으면 `ask_discord.py done`, 넣지 못했으면 `release` 를 돌린다. `done` 은 넣기 파일에 없는 답이 있으면 멈춘다(`final.py` 를 `apply_answers.py` 뒤에 다시 돌리면 합친 답이 사라진다). 이번 회차의 새 질문은 그 뒤에 `send` 한 번으로 모아 올린다.
     - **글로 온 답**: 사람은 꼴을 맞추지 않고 편하게 답한다(2026-12-28 사용자 요청). `read` 가 「읽고 정할 것」으로 보여 준 글은 회차를 도는 Claude 가 읽고, `take` 전에 질문마다 아래처럼 적는다. 예를 들어 「11. 주소, 12. 2」의 11 은 Q0011 이고 「1 (폐점인듯)」은 1번이다.
       - 뜻이 하나로 분명하면 `ask_discord.py answer --id Q0010 --text 1`(고른 번호나 그 글에 있는 카카오맵 주소).
       - 그 글이 다룬 질문이 아니면 `--text 아직`.
       - 뜻이 갈리거나 주소 없이 새 가게 이름만 있으면 적지 않는다. 그 이름으로 후보를 찾아 `reask` 로 다시 묻는다.
   - Opus 가 `not_shown`(게시물 어디에도 없음)으로 적은 연결은 `final.py` 가 빼지 않고 ambiguous 로만 넘기므로, 뺄 연결이면 `decisions.json` 에서 `verdict: "wrong"`, `correct: null` 로 바꾼다(`decisions.md` 「게시물 어디에도 없는 장소는 뺀다」, 2026-11-30-2 소롱코지제주).
   - 본 세션이 바꾼 판단과 작업자 결정은 `decisions.json` 에 적는다. 꼴은 `{"rows": {"<link_id>": 덮어쓸 판단}, "adds": {"<shortcode>|<order>": 덮어쓸 칸 또는 null(지움)}, "place_override": {"<카카오 ID>": {"opening_hours", "menus", "evidence"}}, "lists": {"<shortcode>": 칸 목록}, "list_totals": {...}, "prev_audit_items": [...]}` 이다. 판단 하나는 `{"verdict": "same"|"wrong", "correct": 장소 또는 null, "correct_google": ..., "already_linked": ..., "reason": "...", "stage": "seed-data 확인"}` 꼴이다.
   - 해외 장소가 틀렸으면 구글 지도에서 옳은 가게를 찾아 `correct_google` 로 적는다(`decisions.md` 「해외 장소」).
   - 붙은 장소 자체가 문을 닫아 뺐으면 카카오 번호를 `seed/zones/_linkaudit/data/closed_place_ids.json`(`{"<카카오 번호>": "까닭"}`, 없으면 새로 만듦)에 더한다. 시드 조립 `reco_build.py` 가 모든 zone 의 폐업 목록을 읽어 다시 붙이지 않는다.
   - 운영에 이미 있는 장소를 옳은 가게로 붙일 때는 운영 이름(`media.json` 이나 영향 조회)이 지금 카카오맵 이름과 같은지 본다. 카카오에서 이름이 바뀐 같은 가게면 넣은 뒤 이름 고치기가 필요하다고 작업자에게 알린다(2026-11-22 덕수궁 「사랑」 사례, `exceptions.md`).
7. **결과 쓰기**: `round.json` 의 `linkaudit.rules_extra`(이번 회차에서 적어 둘 판단, 한 줄씩)와 필요하면 `scope`, `audited_by`(checkpoint.json 의 auditedBy, 없으면 「<작업자> <회차>(배치 작업)」)를 채운 뒤 `python3 final.py`. `final.py` 는 Opus 결과가 `op_in` 의 대상과 하나도 빠짐없이 맞아야 돈다(「Opus 빠짐」으로 멈추면 빠진 묶음을 다시 맡긴다). seed `zones/_linkaudit/` 에 `wrong_links_<날짜>.json`(바꾸거나 뺄 연결 items, 빠진 칸 adds, 칸 순서 lists, 해외만 overseas_only), `link_review_<날짜>.json`(모든 연결의 판단과 근거), 필요하면 `ambiguous_links_<날짜>.json` 을 쓰고, `checkpoint.json` 을 이번 읽기 값으로 옮기며(지난 값은 history), `targets.tsv` 의 회차 줄에 Sonnet 이 가르지 못한 수를 적는다.
8. 찍힌 counts(맞음, 바꿈, 뺌, 빠진 칸)를 확인하고, 장소가 하나도 남지 않는 게시물(실패로 바뀜. 시드 게시물이면 3단계가 멈추므로 먼저 `exceptions.md` 「시드로 넣은 게시물을 고칠 때」를 본다)이 있으면 넣은 뒤 운영에서 실패가 되므로, 4단계 묶음을 만들기 전에 실패 목록에 더한다. 2a 10번 뒤에 `seed/zones/_review/rds_failed.tsv` 에 `media_id`, `shortcode`, `PLACE_NOT_MATCHED` 를 탭으로 나눠 한 줄씩 적고(media_id 내림차순 자리), `cd seed && python3 scripts/failed_posts.py` 를 다시 돌려 같은 seed 커밋에 넣는다. 기준 시각은 그대로 둔다. 늦게 더하면 묶음의 `failedAfter` 가 운영과 달라지고 `make_records.py` 가 「운영에만」 이라고 멈춘다.

## 결과 파일 꼴(3단계 make_relink.py 가 읽음)

- `items[]`: `link_id`, `wrong_place_id`, `shortcode`, `media_id`, `wrong_place_name`, `map_provider`, `correct`(옳은 카카오 장소: kakao_place_id, name, address, road_address, latitude, longitude, category, telephone, opening_hours, menus, evidence 또는 null), `correct_google`, `already_linked`(같은 게시물에 이미 붙은 옳은 장소의 place_id 와 이름), `reason`.
- `adds[]`: `shortcode`, `media_id`, `order`(목록 칸 번호, 1부터), `name_in_post`, `place`(카카오 장소 또는 null), `seen`, `reason`. 해외 칸은 `google` 과 `found_shop`.
- `lists[]`: adds 가 있는 게시물의 칸 순서(칸마다 지금 연결 link_id 나 새로 붙일 add_kakao_id).

## 작업자에게 알릴 것

- 맞음, 잘못 붙음(바꿈, 뺌), 빠진 칸(붙임, 붙이지 않음), 가를 수 없음 수.
- 제보 게시물 판정(연결마다 맞음, 바꿈, 뺌과 이유).
- 바꾸는 연결과 빼는 연결 이름 몇 개, 실패로 바뀌는 게시물, 작업자가 정해야 할 것.
