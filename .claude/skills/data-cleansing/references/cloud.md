# 클라우드 회차

노트북 없이 클라우드 세션에서 도는 회차의 순서다. 판단 기준(`decisions.md`)과 seed 단계는 노트북 회차와 같고, 아래에 적은 것만 다르다.

회차에는 두 가지가 있다. 맡은 글에 「넣기」라고 적혀 있지 않으면 비교 회차다.

- **비교 회차**: 읽기와 확인(`cloud_run.py read`, `check`)까지만 한다. 회차를 잡지 않고, 커밋, push, 디스코드 올리기, `apply` 를 하지 않는다.
- **넣기 회차**: 끝까지 한다. 맡긴 사람이 애매하지 않은 것은 묻지 않고 넣기로 정한 회차다.

## 준비

1. `git fetch origin main && git checkout -B cloud-round origin/main` 으로 최신 main 에서 시작한다.
2. `python3 data-migration/batch/round_lock.py show` 로 본다. 진행 중인 회차가 있으면 회차를 시작하지 않는다. 넣기 회차면 `cd data-migration && DISCORD_BOT_TOKEN=proxy python3 batch/ask_discord.py stuck` 으로 사람에게 알린 뒤 끝낸다. 잠금은 풀지 않는다.
3. 도구를 본다: `pip install -q boto3 pillow`, `cwebp`, `ffmpeg`(없으면 `apt-get update && apt-get install -y webp ffmpeg`). 대표 사진은 `sips` 대신 Pillow 로 크기를 읽고 `cwebp` 로 줄인다.
4. 카카오 키와 디스코드 토큰은 네트워크가 요청에 붙여 준다. 스크립트가 값이 있는지만 보므로 이 두 값을 쓰는 명령 앞에 `KAKAO_REST_API_KEY=proxy DISCORD_BOT_TOKEN=proxy` 를 붙인다(셸이 명령마다 새로 열리면 `export` 한 값은 사라진다). 운영과 디스코드에 쓰는 나머지 값은 클라우드 환경 설정에 넣어 두었다. 없으면 스크립트가 이름을 말하고 멈춘다. 값은 찍지 않는다.
5. 넣기 회차면 `round_lock.py start --round <회차> --by 클라우드` 뒤 `round_state.json` 만 커밋해 `git push origin HEAD:main` 한다. push 가 거절되면 다른 회차가 먼저 시작했을 수 있으니, 다시 받아 2번부터 한다. 강제 push 는 쓰지 않는다.

## 순서

1. 넣기 회차면 `cd data-migration && python3 batch/ask_discord.py read` 로 답을 읽는다. 「읽고 정할 것」으로 나온 글은 직접 읽고 `answer` 로 적은 뒤(`phase2b-link-audit.md` 「글로 온 답」) `take --round <회차>` 로 꺼낸다.
2. `python3 batch/make_read.py --round <회차>`, `python3 batch/cloud_run.py read --round <회차>`, `python3 batch/build_exports.py --round <회차>`. 추출 중인 공유나 놓친 실패 게시물이 있다고 나오면 `phase1-read.md` 「추출 중인 공유」대로 다시 읽는다. 새로 볼 것도 답도 없으면 `rds_round.py failed` 로 기준 시각만 옮기고 「회차를 닫는 법」의 「넣을 것이 없으면」으로 간다.
3. seed 단계(`phase2-seed.md`). 다른 점은 아래 표와 같다.
4. 답을 꺼냈으면 `python3 batch/apply_answers.py --round <회차>`.
5. 넣기 회차면 `python3 batch/round_lock.py save --round <회차>` 로 이어서 기록할 값을 잠금에 담고, `data-migration/batch/round_state.json` 과 seed 결과를 한 커밋으로 main 에 push 한다(`phase2-seed.md` 「커밋」). 넣은 뒤 세션이 끊겨도 다른 세션이 기록을 이어 갈 수 있게 하려는 것이다. 넣을 것이 하나도 없으면 6~10번 대신 「회차를 닫는 법」의 「넣을 것이 없으면」으로 간다.
6. `python3 batch/make_place_photos.py --round <회차>`, 해외 장소가 있으면 `fetch_google_places.py`, 그 뒤 `python3 batch/cloud_run.py check --round <회차>`(해외 장소가 있으면 `--google`). `make_batch.py`, `make_relink.py`, `make_place_info.py`, `make_round_bundle.py` 는 돌리지 않는다. 서버가 같은 일을 한다.
7. `check.txt` 의 영향 조회를 `phase4-apply.md` 처럼 seed 결과와 맞춘다. 어긋난 것이 있거나, 회원 보관에서 빠지는 수(`savedPlacesRemoved`)나 실패로 바뀌는 게시물(`postsToFailed`)이 seed 결과로 설명되지 않으면 넣지 않는다.
8. 넣기 회차면 `python3 batch/cloud_run.py apply --round <회차>`. 멈추면 아래 「넣다가 멈췄을 때」를 따른다. 같은 원인으로 두 번 멈추면 더 돌리지 않는다.
9. 답을 꺼낸 회차면 먼저 `python3 batch/ask_discord.py done --round <회차>` 를 돌린다. 이어서 `phase5-records.md` 대로 `make_records.py --write-state`(잠금도 풀린다), seed 와 README 기록, 커밋(`BATCHES.md`, 루트 `README.md`, `round_state.json`, `discord_questions.json`, `ask_user.tsv` 포함), push. 서버 정리 명령은 필요 없다. 노션은 고치지 않는다.
10. 결과를 디스코드에 알리고, 새 질문이 있으면 이어서 묻는다. 순서를 지킨다(결과 글은 뒤에 질문이 있으면 알림 없이 올라간다).
    - `python3 batch/report_discord.py --round <회차> --draft` 로 초안을 만든다. 글 이름(`titles`)을 채우고, 이유(`reasons`)와 넣지 못한 것(`left`)을 쉬운 한국어 존댓말로 짧게 고친다. 이유는 「무엇이 잘못 붙어 있었고, 무엇을 보고 고쳤는지」를 적는다. 새로 실패한 글과 노트북 회차로 넘긴 것도 `left` 에 적는다. 디스코드로 물을 것은 「아래에서 여쭤볼게요」처럼 적는다.
    - `--dry-run` 으로 읽어 본 뒤, 옵션 없이 돌려 올린다. 고친 것도 답도 없으면 올리지 않는다.
    - 새 질문이 있으면 `python3 batch/ask_discord.py send` 를 한 번 돌린다.
    - 바뀐 `discord_questions.json` 과 `ask_user.tsv` 를 커밋해 push 한다. push 하지 않으면 다음 회차가 질문을 잃는다.

## 넣다가 멈췄을 때

고치기는 실패 게시물, 연결, 영업시간 순서로 하나씩 들어가고, 하나마다 전부 들어가거나 하나도 들어가지 않는다.

- 고치기 하나에서 멈췄으면 원인을 고친 뒤 같은 회차 이름으로 `check`, `apply` 를 다시 한다. 이미 들어간 고치기는 서버가 건너뛴다. 그 회차가 끝나기 전에는 다른 회차를 넣을 수 없다.
- 응답만 놓쳤으면 `python3 batch/cloud_run.py result --round <회차>` 로 결과를 다시 받는다.
- 서버가 도중에 꺼져 어디까지 들어갔는지 모르면 더 돌리지 않고 사람에게 넘긴다.

## 끊긴 회차를 새 세션에서 이어 갈 때

사람이 「○○ 회차를 이어서 마쳐 줘」라고 했을 때만 한다. 최신 main 을 받고 `round_lock.py show` 로 그 회차의 잠금이 남아 있는지 본다. 운영에 닿는 값은 클라우드 환경에만 있으니 노트북이 아니라 클라우드 세션에서 한다.

1. `cd data-migration && python3 batch/cloud_run.py result --round <회차>` 로 서버에 남은 결과를 받는다.
2. 「끝까지 들어갔습니다」가 나오고 잠금에 이어서 기록할 값이 있으면, 순서 9번부터 이어서 한다. `--after` 에는 방금 받은 `after.txt` 를 준다. `make_records.py` 는 `summary.json` 이 없으면 잠금에 담아 둔 값을 쓴다.
3. 「끝까지 들어갔습니다」가 나오지 않으면 넣거나 잠금을 풀지 않는다. 받은 결과와 seed 커밋이 있는지를 사람에게 알리고 정하게 한다.
   - 사람이 이어서 넣으라고 하면 순서 6번부터 한다. 대표 사진과 Google 장소 값은 새 세션에 없으니 `check` 앞에 다시 받는다. 받지 않으면 새 장소에 카카오 대표 사진 대신 게시물 표지가 들어간다.
   - seed 결과까지 push 했는데 넣을 것이 없는 회차였으면 「회차를 닫는 법」의 「넣을 것이 없으면」대로 닫는다. `--nothing-applied` 도 잠금에 담아 둔 값을 쓴다.

## 노트북 회차와 다른 점

| 일 | 클라우드 |
|---|---|
| 작업자에게 허락 묻기(`phase2-seed.md` 2번) | 묻지 않는다. 회차를 맡긴 것이 공개 게시물 읽기와 seed 커밋의 허락이다 |
| 로그인해야 보이는 게시물 | 읽지 않는다. `ask_discord.py unread` 로 묻고 실패로 둔다 |
| 영상을 끝까지 못 뽑음(`fetch.sh` 의 `FAIL`, `collect.py` 의 `frames missing`) | `phase2a-failed-posts.md` 2번대로 한 번 더 받고, 그래도 남으면 확실한 칸만 정한 뒤 결과의 「못 한 것」에 shortcode 를 적는다 |
| 인스타가 막음 | `USERSHARE_RETRY_WAIT=240` 으로 돌린다. 그래도 막히면 못 읽은 것만 남긴다 |
| 카카오 검색 API 에 없는 가게, 애매한 칸 | 디스코드로 묻는다(`phase2a-failed-posts.md`). 카카오맵과 구글 지도 화면은 열지 않는다 |
| 구글 결제 보고서, 텍스트 검색 | 보고서를 볼 수 없으므로 텍스트 검색 API 를 부르지 않는다. `fetch_google_places.py` 는 사용량을 모르면 스스로 멈춘다. 멈추면 해외 장소는 이번에 넣지 않고 결과에 적는다 |
| 네이버 | 쓰지 않는다 |
| 게시물 표지(`make_cover_fix.py`, `make_meta_fix.py`) | 하지 않는다. 표지가 없는 게시물은 결과에 shortcode 를 적어 노트북 회차에 넘긴다 |

## 회차를 닫는 법

- 넣을 것이 없으면 `exceptions.md` 의 「넣을 것이 없을 때」대로 기록하고 잠금을 푼 뒤, 커밋해 main 에 push 한다. **push 까지 해야 끝난다.** 깃허브에 잠금이 남으면 다음 날 회차가 시작하지 않는다. 그 뒤 순서 10번도 한다(「그대로 둠」으로 답한 것이 있으면 결과로 알린다).
- `apply` 를 부르기 전에 멈췄으면 `ask_discord.py release`(답을 꺼냈을 때), `round_lock.py clear --round <회차>` 뒤 push 한다. seed 결과를 이미 push 했으면 잠금을 풀지 말고 사람에게 넘긴다. seed 와 운영이 어긋난 채 다음 회차가 시작되기 때문이다.
- `apply` 를 부른 뒤 멈췄으면 잠금을 풀지 않는다. 어디까지 들어갔는지 결과에 적고 사람을 기다린다.
- 잠금을 남긴 채 끝낼 때는 `ask_discord.py stuck` 으로 사람에게 알린다. 갑자기 끊겨 알리지 못했으면 다음 날 회차가 준비 2번에서 알린다.
- 마지막에 짧게 남긴다: 넣은 수, 디스코드에 물은 수, 못 한 것, 사람이 할 일.
