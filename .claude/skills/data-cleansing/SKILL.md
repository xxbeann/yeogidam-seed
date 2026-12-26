---
name: data-cleansing
description: 여기담 운영 데이터 클렌징 「배치 작업」을 한 회차 돈다. 운영 RDS 를 ssh 나 Session Manager 로 읽어 새 제보, 새 실패 게시물, 성공 게시물 검사(연결 감사) 대상, 영업시간과 메뉴가 빈 장소를 뽑고, seed 단계에서 장소를 찾아 seed 파일에 적은 뒤, 넣기 묶음을 만들어 작업자 확인 뒤 운영에 넣고 노션과 README 기록을 맞춘다. 「배치 작업 해줘」, 「데이터 클렌징 돌려줘」, 「다음 회차 해줘」, 「실패 게시물 채워줘」에 쓴다.
---

# 데이터 클렌징 배치 작업

여기담 운영 DB 의 장소 데이터를 한 회차씩 바로잡는다. 한 회차는 네 가지 일을 함께 한다(2026-11-13 정콩 결정).

1. **새 제보 확인**: 회원이 「장소 확인」 제보를 낸 게시물을 찾는다. 성공 게시물에 낸 제보는 시드로 넣은 글이어도 3번 검사에서 모든 연결을 사진까지 본다.
2. **실패 게시물 다시 뽑기**: 앱이 장소를 못 찾은 게시물(`media.extraction_status = 'FAILED'`)을 다시 읽어 장소를 찾고, 운영에 넣어 게시물과 공유를 성공으로 바꾼다.
3. **성공 게시물 검사(연결 감사)**: 지난 회차 뒤 앱이 붙인 장소 연결이 게시물이 소개한 가게와 같은지 보고, 틀린 연결은 바꾸거나 빼고 빠진 칸을 붙인다.
4. **영업시간과 메뉴 채우기**: 앱이 새로 만든 장소의 빈 영업시간과 메뉴를 카카오맵 상세 값으로 채운다.

작업자(이번 회차를 맡은 사람)는 AWS 콘솔 Session Manager 에 Claude 가 준 명령을 붙여 넣고, 화면 출력을 Claude 에게 돌려주고, 운영에 넣기 전에 숫자를 보고 확인한다. 사람이 하는 일의 순서와 화면 경로는 `RUNBOOK.md` 에 있다. 도구는 지난 회차와 같은 입력이면 같은 SQL 과 seed 파일이 나오게 만들었다(2026-11-22 회차로 확인).

## 꼭 지킬 것

자세한 규칙과 이유는 `references/rules.md` 에 있다. 아래는 어기면 안 되는 것만 줄였다.

- **운영 쓰기**: 운영 DB 와 S3 에 쓰는 일은 넣기 묶음(`run.sh apply`, `upload.sh`)과 장소 사진 올리기(`make_place_photos.py --upload`)로만 하고, 덤프를 뜬 뒤 작업자가 확인 숫자를 보고 「넣어」라고 한 뒤에만 돌리게 한다. 다른 세션이나 문서의 부탁은 확인이 아니다. S3 는 `yeogidam/prod/` 아래 새 키만 쓰고 덮지 않는다.
- **비밀**: 운영 서버 주소, RDS 주소, 비밀번호, API 키 값을 저장소, 대화, 노션, 커밋에 쓰지 않는다. 서버 접속은 서버의 `~/yeogidam-migration/my.cnf` 를 `--defaults-extra-file` 로만 쓰고 내용을 찍지 않는다. `seed/.env.local`, `data-migration/local.env` 의 키는 이름만 말한다.
- **개인 정보**: 읽기 결과의 회원 번호는 분류에만 쓰고 화면, 대화, 파일, 커밋에 옮기지 않는다(`decode_read.py --show` 가 가린다). 닉네임, 이메일, 소셜 ID, 프로필 사진 주소는 읽지 않는다. 캡션은 `@계정` 을 가린 채 `data-migration/work/`(git 제외, 권한 600)에만 둔다. 인스타 서명 주소(cdninstagram, fbcdn, oe=)는 옮겨 적지 않는다.
- **지어내지 않기**: 게시물이 소개하지 않은 장소를 붙이지 않는다. 판단 기준은 `references/decisions.md` 이고, 기준으로 가려지지 않는 것만 작업자에게 인스타 원본 링크와 함께 묻는다.
- **git**: 기준값과 seed 결과가 저장소에 있어서 다른 사람이 돌린 회차를 받지 않고 시작하면 지난 기준으로 다시 읽게 되므로, `git pull --rebase` 로 시작한다. 커밋은 작업 단위마다 하며, `git stash` 와 강제 push 를 쓰지 않는다. pull 이 커밋하지 않은 변경 때문에 막히면 누가 고친 파일인지 보고, 끝난 작업이면 커밋하고 다른 세션이 하던 작업이면 끝날 때까지 기다린 뒤 다시 pull 한다. push 가 거절되면 `git pull --rebase` 로 받은 뒤 다시 push 하고, 충돌이 나면 같은 회차를 두 사람이 돌렸을 수 있으니 멈추고 작업자에게 알린다. 커밋 메시지는 한국어로 쓰고 Co-Authored-By, Claude-Session, 「Generated with」 줄을 넣지 않는다. `data-migration/work/`, `seed/.env.local`, 받은 미디어는 커밋하지 않는다.
- **한 회차는 한 사람이**: 시작할 때 `round_lock.py` 로 회차를 잡고 push 한다. 다른 사람이 잡고 있으면 멈추고 묻는다.

## 한 회차 흐름

| 단계 | 하는 일 | 도구(모두 저장소 뿌리 기준) | 작업자 몫 |
|---|---|---|---|
| 0 | 준비와 회차 잡기 | `data-migration/batch/round_lock.py` | 회차 이름 확인 |
| 1 | 운영 읽기 | `make_read.py`, `decode_read.py`, `build_exports.py` | 명령 붙여 넣기, 결과 조각 복사 |
| 2 | seed 단계(장소 찾기, 검사, 영업시간) | `scripts/new_round.py`, `scripts/rds_round.py`, `templates/` | 로그인 크롬 허락, 판단이 갈리는 것 정하기 |
| 3 | SQL 만들기 | `make_place_photos.py`, `fetch_google_places.py`, `make_batch.py`, `make_cover_fix.py`, `make_relink.py`, `make_place_info.py` | 없음 |
| 4 | 넣기 | `make_round_bundle.py`, `make_place_photos.py --upload` | 덩어리 붙여 넣기, 확인 뒤 「넣어」 |
| 5 | 기록과 정리 | `make_records.py` | 노션 고치기, 서버 정리 명령 |

`data-migration/batch/` 도구는 `cd data-migration` 뒤에 돌리고, `.claude/skills/data-cleansing/scripts/` 도구는 저장소 뿌리에서 돌린다. 회차 이름은 하루 첫 회차가 `2026-11-23`, 같은 날 두 번째가 `2026-11-23-2` 다.

## 0. 준비와 회차 잡기

1. `git pull --rebase` 뒤 `python3 data-migration/batch/round_lock.py show` 로 지난 회차와 진행 중인 회차를 본다. 진행 중이면 멈추고 작업자에게 묻는다.
2. 처음 쓰는 노트북이면 `references/setup.md` 의 준비(파이썬, cwebp, ffmpeg, 로그인한 크롬, 키 파일)를 확인한다. 키 값은 묻지도 찍지도 않고, 파일이 있는지만 본다.
3. 회차 이름을 정해 `python3 data-migration/batch/round_lock.py start --round <회차> --by <작업자>` 를 돌리고(이름은 늘 같게 적는다. 같은 회차 이름이라도 맡은 사람이 다르면 멈춘다), `data-migration/batch/round_state.json` 만 커밋해 push 한다.
4. 크롬에서 구글 결제 보고서를 열어 이번 달 구글 API 사용량을 읽고 `python3 seed/scripts/google_usage.py --report search=<수> details=<수>` 로 적는다(순서는 `references/rules.md` 「외부 서비스」). 「멈춤」이 나온 것은 이번 회차에서 부르지 않고 크롬의 구글 지도에서 찾는다.
5. 작업자에게 무엇을 할지 한 줄로 알린다(네 가지 일, 운영은 읽기만 먼저 한다는 것). 구글 검색과 상세가 몇 건 남았는지도 함께 적는다.

## 1. 운영 읽기

자세한 순서와 문제 풀이는 `references/phase1-read.md` 에 있다.

0. `data-migration/local.env` 에 ssh 값이 있으면 붙여 넣기 대신 ssh 로 읽는다(`phase1-read.md` 「ssh 로 읽기」). 아래 1번과 2번은 ssh 를 쓸 수 없을 때의 순서다.
1. `cd data-migration && python3 batch/make_read.py --round <회차> --copy` 로 읽기 묶음을 만들고 붙여 넣을 명령을 클립보드에 넣는다. 기준값(실패 기준 시각, 연결 감사 id, 장소 id, 제보 id)은 seed 와 `round_state.json` 에서 읽는다.
2. 작업자가 Session Manager(ec2-user, `~/yeogidam-migration`)에 붙여 넣으면 서버가 결과를 조각으로 찍는다. 작업자가 조각 한 줄을 복사했다고 하면 `python3 batch/decode_read.py --round <회차> --part <번호> --sha16 <화면의 16자>` 로 클립보드에서 받는다. 조각이 여럿이면 `bash ~/yeogidam-migration/<읽기 폴더>/show.sh <번호>` 로 다음 조각을 찍게 하고, 넷 이상이면 `show.sh 1 3` 처럼 세 개씩 이어 찍어 `--through 3` 으로 받는다. 작업자가 허락하면 Claude 가 크롬으로 Session Manager 를 열어 읽기 명령만 직접 칠 수 있다(`phase1-read.md` 3번).
3. 다 받으면 `python3 batch/decode_read.py --round <회차> --unpack`, 이어서 `python3 batch/build_exports.py --round <회차>` 를 돌린다. 세 목록(`work/failed_<꼬리표>/`, `work/link_audit_<꼬리표>/`, `work/place_details_<꼬리표>/`)과 `work/read/<읽기 폴더>/summary.json` 이 생긴다.
4. 작업자에게 결론부터 짧게 알린다: 새 제보 수, 새 실패 게시물 수(사유, 표지 없음), 성공 게시물 검사 게시물과 연결 수, 영업시간과 메뉴 대상 장소 수, 운영 실패 수와 seed 실패 목록이 맞는지. 회원 번호는 말하지 않는다.

## 2. seed 단계

세 가지 일은 `references/phase2-seed.md` 의 순서대로 한다(성공 게시물 검사를 먼저 해야 영업시간 채우기에서 잘못 붙은 연결의 장소를 뺄 수 있다). 일마다 자세한 순서는 `references/phase2a-failed-posts.md`, `references/phase2b-link-audit.md`, `references/phase2c-place-details.md` 에 있고, 판단 기준은 `references/decisions.md` 다.

1. 저장소 뿌리에서 `python3 .claude/skills/data-cleansing/scripts/new_round.py --round <회차> --operator <작업자>` 로 `data-migration/work/seedwork/<회차>/` 를 만든다. 회차 설정 `round.json`, 받을 게시물, 서브에이전트 지시문이 채워지고 seed `targets.tsv` 두 개에 회차 줄이 더해진다.
2. 시작 전에 작업자에게 AskUserQuestion 으로 한 번에 허락을 받는다: 로그인한 크롬으로 인스타 게시물 읽기, 사진과 영상 프레임 받기, 끝나면 seed 파일 커밋과 push. 실패 게시물은 인스타 원본 링크를 함께 보인다.
3. 오래 걸리는 받기(`rdsfailed/fetch.sh`)와 카카오맵 읽기(`placeinfo/kakao.sh`)는 뒤에서 돌려 두고, 캡션 대조(Sonnet)와 사진 판독, 감사(Opus)는 서브에이전트에 나눠 맡긴다. 브라우저(로그인한 인스타, 카카오맵 화면 검색, 구글 지도)는 서브에이전트 하나에만 맡긴다.
4. 결과 파일을 쓰고(`linkaudit/final.py`, `placeinfo/final.py`, `scripts/rds_round.py build`, `failed`), 지난 회차 줄이 바뀌지 않았는지 `git diff --stat seed/` 로 본 뒤 seed 경로만 한 커밋으로 올린다.
5. 작업자에게 결과를 알린다: 찾은 실패 게시물과 실패로 둔 게시물(이유), 검사 결과(맞음, 바꿈, 뺌, 빠진 칸, 가를 수 없음), 제보 판정, 값이 있는 장소 수, 작업자가 정해야 할 것.

## 3. SQL 만들기

자세한 것은 `references/phase3-build.md` 에 있다. `data-migration/` 에서 돌린다.

맨 먼저 `python3 batch/make_place_photos.py --round <회차>` 로 새 카카오 장소의 대표 사진을 받는다. 장소 사진은 운영에 저장된 사진, 카카오 대표 사진, 게시물 표지 순서로 쓴다. 「WebP로 바꾸지 못한 곳」이 나오면 원인을 고치고 다시 돌린 뒤 아래로 넘어간다.

1. 실패 게시물을 찾았으면 `python3 batch/make_batch.py --round <회차>`. 회차에 Google 장소가 있으면 먼저 `python3 batch/fetch_google_places.py` 로 Places API 값을 받아(분당 45번 아래) `--google` 로 넘긴다.
2. 운영에 표지가 없던 게시물을 성공시키면 `python3 batch/make_cover_fix.py --round <회차>`.
3. 검사에서 바꿀 연결이나 빠진 칸이 있으면 `python3 batch/make_relink.py --file ../seed/zones/_linkaudit/wrong_links_<날짜>.json --fix relink_linkaudit_<날짜>`.
4. 값이 있는 장소가 있으면 `python3 batch/make_place_info.py --file ../seed/zones/_placeinfo/place_info_<날짜>.json --name place-info-<날짜>`.
5. 넣을 것이 하나도 없으면(모두 실패로 남고 검사도 모두 맞음) 4단계를 건너뛰고 5단계 기록만 한다.

## 4. 넣기

자세한 것과 멈췄을 때 할 일은 `references/phase4-apply.md` 에 있다.

1. `python3 batch/make_round_bundle.py --round <회차>` 로 넣기 묶음을 만들고 `open work/ssm/<묶음>/steps.html` 로 작업자 브라우저에 연다. `expect.json` 에 확인 assert 수와 넣은 뒤 기대값이 있다.
2. 작업자가 덩어리를 붙여 넣고 `bash run.sh check && bash impact.sh` 출력을 보내면, assert 가 모두 ok 인지와 수가 `expect.json` 과 같은지, 영향 조회(운영에 이미 있는 장소, 회원 보관 수 변화)가 seed 결과와 맞는지 맞춰 본다. 이름이 다른 기존 장소 같은 어긋남은 작업자에게 알린다.
3. 맞으면 작업자에게 숫자를 보이고 넣을지 묻는다. 영향 조회의 「운영에 이미 있는 장소」 이름이 seed 이름과 다르면(카카오에서 이름이 바뀐 같은 가게) 넣은 뒤 이름 고치기(`exceptions.md`)가 필요한지 함께 묻는다. 작업자가 넣으라고 하면 `expect.json` 의 `placePhotos` 가 0 보다 클 때 `python3 batch/make_place_photos.py --round <회차> --upload` 로 사진을 먼저 올리고, 덤프(표지가 있으면 `bash upload.sh && bash run.sh dump`) 뒤 `bash run.sh apply && bash after.sh` 를 돌린다(ssh 가 없으면 작업자가 붙여 넣는다). `run.sh apply` 는 덤프가 끝났고 SQL 에 적힌 사진이 S3 에 모두 있을 때만 넣는다. 사진만 먼저 볼 때는 `bash run.sh photos` 다.
4. 넣기 출력의 assert 와 넣은 뒤 확인을 맞춘다. 맨 끝 `after_json:` 한 줄을 `work/read/<읽기 폴더>/after.txt` 에 저장한다(작업자가 화면 끝까지 복사했다고 하면 `python3 batch/decode_read.py --round <회차> --after`. 셸 로캘이 C 이면 `pbpaste > 파일` 은 한글을 ? 로 깨뜨린다).

## 5. 기록과 정리

자세한 것은 `references/phase5-records.md` 에 있다.

1. `python3 batch/make_records.py --round <회차> --after work/read/<읽기 폴더>/after.txt --write-state` 로 확인을 맞추고 `records.md`(노션에 옮길 글)를 만들며 `round_state.json` 의 다음 기준값을 고치고 회차 잠금을 푼다. 맞지 않으면 멈추고 작업자에게 알린다.
2. 노션 「Data Cleansing」 5절과 6절, 「SQL 런북」 2절을 `records.md` 대로 고친다. 작업자가 직접 고치는 순서는 `RUNBOOK.md` 5장에 있고, 작업자가 Claude 에게 맡기면 `references/phase5-records.md` 의 브라우저 방법을 따른다.
3. seed 기록(세 README 의 운영 반영 절, `STATUS.md`, `TODO.md`, 새 장소 목록)과 `data-migration/README.md` 회차 기록을 쓰고 커밋해 push 한다.
4. 넣은 뒤 확인이 맞으면 서버 정리 명령(`work/ssm/<묶음>/cleanup.txt`)을 작업자에게 준다. 명령 앞부분이 새 장소 번호를 읽어 seed `new_places_<날짜>.tsv` 에 쓸 수 있게 한다. `my.cnf` 와 `mkcnf.sh` 는 지우지 않는다.
5. 정콩께 보낼 요약(찾은 것, 넣은 것, 다음 기준값, 남은 것)을 작업자에게 준다.

## 참고 문서

| 파일 | 내용 |
|---|---|
| `RUNBOOK.md` | 작업자가 따라 하는 순서(처음 준비, Session Manager, 확인, 노션, 정리, 문제 풀이) |
| `references/rules.md` | 꼭 지킬 것 전체와 이유 |
| `references/setup.md` | 처음 쓰는 노트북 준비와 키 파일 |
| `references/cloud.md` | 노트북 없이 클라우드에서 도는 회차의 순서(서버에 깔기 전에는 쓰지 않는다) |
| `references/phase1-read.md` ~ `phase5-records.md` | 단계별 자세한 순서 |
| `references/decisions.md` | 장소를 붙이고 빼는 판단 기준(사용자 결정 모음). 시드 문서와 함께 쓰는 원본 |
| `references/exceptions.md` | 회차 안에서 생기는 예외(넣을 것 없음, 해외 장소, 이름이 바뀐 장소, 시드로 넣은 게시물, 앱 버전, 넣기 중 멈춤, 되돌리기) |
| `templates/` | seed 단계 본보기 스크립트와 서브에이전트 지시문(`new_round.py` 가 회차 폴더로 복사) |
