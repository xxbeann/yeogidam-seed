# 1단계: 운영 읽기

운영 RDS 를 읽기 전용 트랜잭션으로만 읽어 이번 회차의 네 목록을 뽑는다. 운영 DB 는 운영 앱 서버에서만 붙을 수 있어서, 읽기 SQL 과 스크립트를 base64 로 감싼 명령 하나를 서버에서 돌린다. ssh 값이 있으면 Claude 가 ssh 로 돌리고(아래 「ssh 로 읽기」), 없으면 작업자가 Session Manager 에 붙여 넣은 뒤 화면에 찍힌 조각을 복사해 돌려준다(「순서」).

## 기준값

| 기준 | 원본 | 뜻 |
|---|---|---|
| 실패 기준 시각(checked_until, UTC) | `seed/zones/_review/failed_posts_checked.json` | 마지막 공유가 이 시각 뒤인 실패 게시물이 새 실패 게시물이다 |
| 연결 감사 id | `seed/zones/_linkaudit/checkpoint.json` 의 `maxMediaPlacesId` | 이 id 뒤에 앱이 붙인 연결이 있는 성공 게시물이 검사 대상이다 |
| 장소 id | `data-migration/batch/round_state.json` 의 `nextPlaceFrom` | 이 id 뒤 앱 KAKAO 장소 가운데 영업시간이나 메뉴가 빈 곳이 채우기 대상이다 |
| 제보 id | `round_state.json` 의 `nextReportFrom` | 이 번호 뒤 제보가 새 제보다 |

읽기 SQL 과 도구는 저장소에 있어서, 읽기 전에 `git pull --rebase` 로 받아야 지금 판으로 읽는다(2026-12-26 에 읽기 SQL 이 바뀜). 지난 회차가 넣은 뒤 기록까지 마쳤다면 네 값이 이미 다음 회차 값이다. 넣기를 하지 못하고 끝난 회차가 있으면 `make_read.py` 에 `--checked-until` 같은 옵션으로 바로잡는다.

## ssh 로 읽기

2026-12-19 서버 이전 뒤에는 22번 포트가 어디서나 열려 있다. `data-migration/local.env` 에 `YEOGIDAM_SSH_TARGET` 과 `YEOGIDAM_SSH_KEY` 가 있으면 붙여 넣기 없이 읽는다. 연결이 안 되면 아래 「순서」로 한다.

```
cd data-migration
python3 batch/make_read.py --round 2026-12-19
{ echo 'cd ~/yeogidam-migration && umask 077'; cat work/read/ex1219/paste.txt; } | python3 batch/remote.py --out work/read/ex1219/run_out.txt 'bash -s'
grep -a -o '== part-00 .*' work/read/ex1219/run_out.txt        # 조각 수와 16자를 본다
python3 batch/decode_read.py --round 2026-12-19 --part 0 --sha16 <16자> --file work/read/ex1219/run_out.txt
```

조각이 더 있으면 `python3 batch/remote.py --out work/read/ex1219/part1.txt 'bash ~/yeogidam-migration/ex1219/show.sh 1'` 로 하나씩 받아 같은 방법으로 푼다. 그다음은 「순서」 4번(`--unpack`, `build_exports.py`)부터 같다.

## 순서

1. 읽기 묶음 만들기

   ```
   cd data-migration
   python3 batch/make_read.py --round 2026-11-23 --copy
   ```

   `work/read/ex1123/paste.txt`(붙여 넣을 명령)와 `params.json`(기준값)이 생기고, 명령이 클립보드에 들어간다. 명령은 ASCII 만 쓰고 느낌표와 탭이 없다(Session Manager 붙여 넣기에서 깨지지 않게).

2. 작업자에게 붙여 넣기를 부탁한다(RUNBOOK 2장). Session Manager 창이 ec2-user 이고 `~/yeogidam-migration` 에 있어야 한다. 서버의 `run.sh` 가 할 일은 이렇다.
   - `counts.sql`(숫자 요약, 표 출력)과 `export.sql`(JSON 줄)을 읽기 전용으로 돌려 `counts.txt`, `export.jsonl` 을 만든다.
   - 네 파일을 xz(없으면 gzip)로 묶고 base64 로 바꿔 50,000자 조각(`part-00`, `part-01`, ...)으로 나눈다.
   - 화면을 지운 뒤 첫 조각을 「== part-00 (1/N) <sha256 앞 16자>」 줄 다음 한 줄로 찍는다.

3. 조각 받기. 작업자가 조각 한 줄을 복사했다고 하면 클립보드에서 받는다.

   ```
   python3 batch/decode_read.py --round 2026-11-23 --part 0 --sha16 <화면의 16자>
   ```

   sha 가 다르면 복사가 잘린 것이니 다시 복사해 달라고 한다. 조각이 여럿이면 작업자가 `bash ~/yeogidam-migration/ex1123/show.sh 1` 로 다음 조각을 찍고 같은 방법으로 받는다. 마지막 조각은 몇 글자뿐일 수 있는데(2026-11-23 둘째 조각 12자), `--sha16` 을 주면 짧은 줄도 화면 sha 와 같을 때 받는다. 작업자가 채팅에 조각을 붙여 넣었으면 그 글자를 파일로 옮기지 말고 클립보드 방법을 다시 부탁한다(5만 자를 다시 쓰면 틀리기 쉽고, 긴 조각이 대화에 들어가면 세션이 기억할 수 있는 양이 크게 줄어든다).

   조각이 넷 이상이면 남은 조각을 세 개씩 이어 찍는다. 작업자가 `bash ~/yeogidam-migration/ex1129/show.sh 1 3` 으로 조각 1~3 을 한 줄로 찍고 끝 줄(`== end <16자>`)의 16자를 알려 주면 `python3 batch/decode_read.py --round <회차> --part 1 --through 3 --sha16 <16자>` 로 받는다. 받는 쪽이 50,000자씩 다시 나눠 저장한다. 한 번에 세 조각(15만 자)까지만 잇는 것은 긴 줄이 터미널 기록에서 앞부분부터 밀려나지 않게 하려는 것이다(2026-11-29 조각 9개를 92줄 207칸 창에서 2, 3, 3개씩 받음).

   작업자가 허락하면 Claude 가 로그인한 크롬(Claude in Chrome)으로 Session Manager 창을 직접 열어 받아도 된다. 연결 화면 주소(`.../systems-manager/session-manager/<인스턴스 id>?region=ap-northeast-2`)를 새 탭으로 열고 `sudo su - ec2-user` 와 `cd ~/yeogidam-migration/<읽기 폴더>` 뒤 `show.sh` 를 치고, 긴 줄 가운데를 세 번 눌러 `cmd+c` 로 복사한 뒤 `decode_read.py` 로 받는다. 화면의 16자는 `.xterm-rows` 의 줄 글자를 자바스크립트로 읽어 `==` 로 시작하는 줄만 본다(긴 줄은 읽지 않는다). 이 방법으로는 읽기 명령만 치고, 넣기 묶음(`run.sh apply`, `upload.sh`)은 작업자가 직접 돌린다. 끝나면 `exit` 두 번으로 세션을 닫고 탭을 닫는다.

4. 풀기와 내보내기

   ```
   python3 batch/decode_read.py --round 2026-11-23 --unpack
   python3 batch/build_exports.py --round 2026-11-23
   ```

   `--unpack` 은 `info.txt`(서버 폴더 목록, 결과 줄 수)와 회원 번호를 가린 `counts.txt` 를 찍는다. `export.err` 가 비어 있지 않으면 SQL 오류이니 멈춘다. `build_exports.py` 는 세 목록과 `summary.json` 을 쓰고 요약을 찍는다.

## 결과 읽기

- **새 제보**: `summary.json` 의 `reports`. 판정 `CHECK_PLACES` 는 성공 공유 뒤 「장소 확인」 제보라 연결 감사에서 그 게시물의 모든 연결을 사진까지 본다(`new_round.py` 가 `report_media` 에 넣는다). `STILL_FAILED` 는 실패 게시물이라 2a 에서 함께 본다. 새 제보가 온 성공 게시물은 시드로 넣은 글(`media.json` 의 `sourceType` 이 SEEDED)이나 지난 감사에서 본 글이어도 검사 목록에 들어간다(2026-12-26 부터). 제보 행은 지우지 않는다.
- **새 실패 게시물**: `work/failed_<꼬리표>/failed.json`. `hasThumbnail` 이 false 면 운영에 표지가 없어서(대개 `CONTENT_UNAVAILABLE`) 찾으면 표지 고치기를 함께 만든다. `failedIdsNotInSeed` 가 새 실패 게시물 목록과 같은지, `seedIdsNotFailed` 가 비었는지 본다(다르면 지난 회차 이후 다시 공유되어 성공한 게시물이 있다는 뜻이라 2a 에서 seed 목록에서 뺀다).
- **성공 게시물 검사**: `work/link_audit_<꼬리표>/media.json`. 연결마다 `newAppLink` 가 true 인 것이 이번 대상이고, 새 제보 게시물은 `newAppLink` 와 상관없이 모든 연결이 대상이다.
- **영업시간과 메뉴**: `work/place_details_<꼬리표>/places.json`. data-migration 이 넣은 장소와 Google 장소는 빠진다.
- **로그인 문구 캡션**: 앱이 인스타 로그인 안내 문구를 캡션으로 저장한 게시물이 있을 때만 `build_exports.py` 가 읽기 폴더에 `login_caption.tsv` 를 쓰고 한 줄로 알린다. 파일이 있으면 2단계에서 `login_captions.py` 를 먼저 돌리고(`phase2-seed.md` 4번), 없으면 두 도구(`login_captions.py`, `make_meta_fix.py`)를 돌리지 않는다.
- **추출 중인 공유**: `extractingShares` 가 0 이 아닌데 기준 시각을 옮기면, 그 공유가 나중에 실패해도 다음 회차의 새 실패 목록에 나오지 않는다.
  - 5분 뒤 `make_read.py --round <회차> --force` 부터 다시 읽는다. 두 번 다시 읽어도 남아 있으면 앱에서 멈춘 추출이다. 회차는 이어 가고, `rds_round.py failed` 에 `--allow-extracting` 을 붙이고, 결과에 몇 건인지 적는다.
  - `missedFailed` 가 비어 있지 않으면 지난 회차가 그렇게 놓친 실패 게시물이다. `make_read.py --round <회차> --force --checked-until '<이전 기준 시각>'` 으로 다시 읽는다. 이전 기준 시각은 `seed/zones/_review/failed_posts_checked.json` 의 note 끝 「이전 값은 …」에 있고, 그래도 나오지 않으면 `git log -p` 로 그 파일의 더 앞 값을 쓴다. 이미 실패 목록에 있던 게시물도 함께 나온다. `seed/zones/_rdsfailed/excluded.json` 에 있는 글은 `new_round.py` 뒤에 `seed/zones/_rdsfailed/targets.tsv` 에서 이번 회차 줄만 지워 전처럼 실패로 두고(남겨 두면 `build` 가 지난 실패 이유를 바꾼다), 없는 글은 새 실패 게시물처럼 받아서 판독하고 `build` 까지 한다.

## 작업자에게 알릴 글(본보기)

> 운영 읽기를 마쳤습니다. 새 제보 1건(29번), 새 실패 게시물 7개(표지 없는 게시물 2개), 성공 게시물 검사 게시물 34개와 연결 139건, 영업시간과 메뉴 대상 장소 92곳입니다. 운영 실패 게시물은 88개이고 seed 실패 목록 81개에 새 실패 7개를 더한 것과 같습니다.

## 문제 풀이

| 증상 | 할 일 |
|---|---|
| 붙여 넣은 뒤 `sha256sum: WARNING ... FAILED` | 붙여 넣기가 잘렸다. 작업자에게 `rm -rf ~/yeogidam-migration/ex1123*` 뒤 다시 붙여 넣게 한다 |
| `ERROR 2026`, `Access denied` | `my.cnf` 가 없거나 ec2-user 가 아니다. `sudo su - ec2-user` 와 `cd ~/yeogidam-migration` 을 다시 하게 한다. `my.cnf` 가 없으면 `setup.md` 의 `mkcnf.sh` 로 작업자가 만든다 |
| `SELECT command denied` 가 `yeogidam_migration` 표에서 남 | `my.cnf` 가 앱 계정이다. 작업자가 `mkcnf.sh` 로 관리자 계정을 다시 넣는다(2026-12-19) |
| `pack=gzip` 로 찍힘 | 서버에 xz 가 없다. `decode_read.py` 가 gzip 도 푼다 |
| 조각 sha 가 계속 다름 | 브라우저 터미널이 긴 줄을 접어 복사했다. 줄을 세 번 눌러 한 줄 전체를 고르게 하거나, 터미널 창을 넓힌다 |
| `export.err` 에 오류 | 운영 스키마가 바뀌었을 수 있다. 멈추고 오류 첫 줄을 작업자에게 보인다 |
