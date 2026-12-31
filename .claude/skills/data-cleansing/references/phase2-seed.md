# 2단계: seed 단계 개요

1단계가 뽑은 세 목록을 보고 장소를 찾거나 판정해 seed 파일에 적는다. 운영 DB 와 S3 에는 쓰지 않는다. 결과는 3단계 SQL 도구가 읽는다.

| 일 | 입력 | 결과(seed, 커밋함) | 자세한 순서 |
|---|---|---|---|
| 성공 게시물 검사(연결 감사) | `work/link_audit_<꼬리표>/media.json` | `zones/_linkaudit/wrong_links_<날짜>.json`, `link_review_<날짜>.json`, `checkpoint.json`, `targets.tsv` | `phase2b-link-audit.md` |
| 실패 게시물 다시 뽑기 | `work/failed_<꼬리표>/failed.json` | `zones/_rdsfailed/seed_data.json`, `excluded.json`, `targets.tsv`, `data/parsed/chunk_NN.json`, `data/review_decisions*_<회차>.json`, `data/place_info_<회차>.json`(회차는 `20270103` 처럼 해를 넣는다), `zones/_review/rds_failed.tsv`, `failed_posts_checked.json`, `FAILED_POSTS.md` | `phase2a-failed-posts.md` |
| 영업시간과 메뉴 채우기 | `work/place_details_<꼬리표>/places.json`, `media.json` | `zones/_placeinfo/place_info_<날짜>.json` | `phase2c-place-details.md` |

## 순서

1. **작업 폴더**: `python3 .claude/skills/data-cleansing/scripts/new_round.py --round <회차> --operator <작업자>`. `data-migration/work/seedwork/<회차>/` 에 `round.json`, `linkaudit/`, `placeinfo/`, `rdsfailed/` 가 생기고 seed `targets.tsv` 두 개에 회차 줄이 더해진다.
2. **허락 받기**: AskUserQuestion 하나로 묻는다. 로그인한 크롬으로 인스타 게시물 읽기(공개 페이지에서 열리지 않는 게시물만), 사진과 영상 프레임 받기, 끝나면 seed 파일 커밋과 push. 새 실패 게시물마다 원본 링크를 함께 보인다.
3. **뒤에서 돌릴 것**(허락 뒤 바로): `bash data-migration/work/seedwork/<회차>/rdsfailed/fetch.sh`(두 zone 게시물 받기와 프레임), `bash .../placeinfo/kakao.sh`(대상 장소 카카오맵 상세, 2초 간격). Bash 도구의 `run_in_background` 로 돌린다.
4. **로그인 문구 캡션**(1단계 읽기 폴더에 `login_caption.tsv` 가 있을 때): 받기가 끝난 뒤 `python3 data-migration/work/seedwork/<회차>/login_captions.py` 를 돌린다. 2026-11-29 15:01 KST 부터 운영 서버에서 인스타 게시물 페이지가 로그인 페이지로 돌려져 앱이 「Instagram을 다시 방문해주셔서 감사합니다」를 캡션으로 저장한 게시물이 생겼다. 스크립트가 쓴 `caption_override.json` 을 연결 감사와 영업시간 채우기 스크립트가 운영 캡션 대신 읽고(로그인 문구 캡션인데 원본이 없으면 멈춘다), `meta_restore.json` 은 data-migration 이 운영 캡션, 작성자, 빈 표지를 되돌리는 데 쓴다. 원본 캡션은 운영에 되돌릴 값이라 seed 커밋 파일에는 넣지 않는다. 공개 페이지로 받지 못한 게시물은 로그인 크롬으로 먼저 받는다(2a 3번).
5. **연결 감사 먼저**(2b): Sonnet 캡션 대조 → Opus 사진 판독 → 판단 정리 → `linkaudit/final.py`. 이 결과의 잘못 붙은 연결을 영업시간 채우기에서 뺀다.
6. **실패 게시물**(2a): 로그인 크롬으로 열리지 않던 게시물 읽기 → 청크 → 판독(Opus) → 확정 → 감사 → 영업시간과 메뉴 → build → 실패 목록.
7. **영업시간과 메뉴**(2c): 카카오맵 값 + 캡션 값(Sonnet) → 합치기 → 감사 → `placeinfo/final.py`.
8. **커밋**: 지난 회차 줄이 바뀌지 않았는지 보고(`git diff --stat seed/`, 세 결과 파일의 지난 줄) seed 경로만 한 커밋으로 올린다.

연결 감사와 실패 게시물은 서로 기다리지 않으니 서브에이전트로 함께 돌려도 된다. 다만 브라우저(로그인 크롬, 카카오맵 화면 검색, 구글 지도)는 한 번에 서브에이전트 하나에만 맡긴다.

## 서브에이전트 나누기

| 일 | 모델 | 지시문(회차 폴더) | 묶음 크기 |
|---|---|---|---|
| 연결 감사 캡션 대조 | Sonnet | `linkaudit/SONNET.md` | 게시물 15~20개(`prefilter.py 2` 면 두 묶음) |
| 연결 감사 사진 판독, 옳은 가게 찾기 | Opus | `linkaudit/OPUS.md` | 사진 130장 안팎(`collect.py 2`, 200장을 넘으면 묶음을 늘림) |
| 실패 게시물 판독(캡션, 사진, 영상) | Opus | `rdsfailed/PARSE.md` | 게시물 10개 안팎이면 하나 |
| 실패 게시물 어려운 칸 감사 | Opus | `rdsfailed/AUDIT.example.md` 를 본떠 회차마다 씀 | 칸 몇 개 |
| 캡션의 영업시간과 메뉴 | Sonnet | `placeinfo/SONNET.md` | 게시물 20개 안팎 |

- 지시문의 「이번 회차에서 더 볼 것」을 본 세션이 캡션을 읽고 채운 뒤 맡긴다(`new_round.py` 는 사실만 적는다). 지난 회차 본보기는 seed zone README 의 마지막 회차 절과 `templates/` 의 지시문 자체다.
- 서브에이전트에게는 작업 파일을 `data-migration/work/seedwork/<회차>/<일>/w_NN/` 아래에만 쓰라고 한다. 저장소에는 결과 파일만 본 세션이 쓴다.
- 서브에이전트가 인용한 캡션 조각이 실제 캡션에 있는지 코드로 확인한다(`linkaudit/collect.py` 가 한다).
- 서브에이전트 결과에 `needs_user` 가 있으면 본 세션이 사진과 검색으로 한 번 더 보고, 그래도 가려지지 않는 것만 작업자에게 묻는다.

## 작업자에게 물을 때

- `decisions.md` 에 기준이 있으면 묻지 않고 기준대로 정한 뒤 결과 보고에 한 줄로 적는다.
- 기준이 없거나 기준끼리 부딪히면 AskUserQuestion 으로 묻는다. 질문에 shortcode, 인스타 원본 링크, 지금 붙은 장소와 바꿀 장소(이름과 주소), 고를 값 두세 개를 적는다.
- 확실하지 않은 연결(간접 단서로만 좁혀지는 칸, 폐업한 것으로 보이는 가게)은 Claude 가 정하지 않는다. 그때그때 묻지 않고 `seed/zones/_review/ask_user.tsv` 에 한 줄씩 적는다(회차, shortcode, 글의 이름, 후보나 지금 연결된 장소, 근거, 권하는 답 「붙임」이나 「뺌」).
- 결과 파일을 쓰기 전에 답이 빈 줄을 모두 표로 모아 인스타 원본 링크, 근거, 권하는 답과 함께 묻는다. 문장은 「○○인 것으로 보아 폐업한 것 같습니다. 연결을 지울까요?」처럼 근거를 먼저 쓰고 물음으로 끝낸다. 답은 `answer` 칸과 `decisions.json` 에 적는다. 답이 없으면 지금 연결은 그대로 두고(`decisions.json` 의 verdict 를 `branch_unclear`) 새 칸은 비워 두며, 다음 회차에 다시 묻는다. 작업자가 자리에 없는 회차(클라우드)는 `ask_discord.py` 로 같은 목록을 디스코드에 묻는다(`phase2a-failed-posts.md` 「애매한 칸을 디스코드에 물을 때」). 디스코드로 물은 줄은 답이 올 때까지 다시 묻지 않는다.
- 작업자 답은 `round.json` 이나 `decisions.json` 에 남기고, 기준이 될 만한 답이면 회차 커밋에서 seed zone README 「판단이 갈릴 수 있는 것」 절에 날짜와 함께 적는다. 다음 회차가 같은 결론을 내려면 이 기록이 필요하다.

## 커밋

- seed 경로만 add 한다: `git add seed/zones/_linkaudit seed/zones/_rdsfailed seed/zones/_placeinfo seed/zones/_review seed/STATUS.md seed/TODO.md seed/README.md`. 받은 미디어와 posts, chunks 는 .gitignore 가 막는다.
- 커밋 전에 키 값과 서명 주소가 없는지 본다: `git diff --cached | grep -E 'cdninstagram|fbcdn|oe=' | head`(아무것도 나오지 않아야 한다).
- 세 zone README 의 이번 회차 절(순서에서 달라진 것, 결과, 판단이 갈릴 수 있는 것)과 `STATUS.md`, `TODO.md` 의 「- [ ]」 줄을 같은 커밋에 넣는다. 지난 회차 절을 본떠 쓴다.
- 커밋 메시지 본보기: `feat: 11-23 배치 작업으로 <찾은 게시물 요약>을 붙이고 연결 감사 15차와 장소 N곳의 영업시간과 메뉴를 적는다`.
- 커밋 뒤 3단계로 넘어간다. 작업자에게 결과를 알리는 글은 SKILL.md 2단계 5번을 따른다.
