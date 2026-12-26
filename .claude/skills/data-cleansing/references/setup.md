# 처음 쓰는 노트북 준비

작업자가 처음 회차를 돌릴 때 한 번 확인한다. 키 값은 Claude 가 묻거나 찍지 않고, 파일이 있는지와 스크립트가 도는지만 본다.

## 저장소

- 비공개 저장소 `xxbeann/yeogidam-seed` 를 clone 해서 `main` 에서 일한다(협업자는 바로 push 한다). fork 로 일하면 회차를 마칠 때마다 원래 저장소에 PR 로 합쳐야 다음 회차의 기준값(`round_state.json`, seed 의 기준 시각과 감사 기준)이 이어진다.
- Claude Code 는 저장소 뿌리에서 연다. 그래야 이 스킬(`.claude/skills/data-cleansing/`)과 뿌리 `CLAUDE.md` 가 읽힌다.

## 프로그램

| 프로그램 | 확인 명령 | 쓰는 곳 |
|---|---|---|
| python3(3.10 이상) | `python3 --version` | 모든 도구 |
| cwebp | `cwebp -version` | 표지와 장소 사진 WebP(`prepare_thumbnails.py`), 없으면 `brew install webp` |
| ffmpeg | `ffmpeg -version` | 영상 프레임(`usershare_frames.py`), 없으면 `brew install ffmpeg` |
| Pillow(선택) | `python3 -c "import PIL"` | 사진 자르기, 없으면 `/usr/bin/python3` 를 쓴다 |
| Chrome 과 Claude in Chrome 확장 | 브라우저 도구가 탭 목록을 읽는지 | 로그인으로만 열리는 인스타 게시물, 카카오맵 화면 검색, 구글 지도 장소 ID |
| mysql 클라이언트(선택) | `/opt/homebrew/opt/mysql@8.0/bin/mysql --version` | 손으로 쓴 SQL 을 로컬 임시 DB 로 시험할 때 |

## 계정과 권한

- AWS 콘솔에 팀 계정(계정 이름 `yeogidam`)으로 로그인해 운영 앱 서버 EC2(`yeogidam-prod`)에 Session Manager 로 연결할 수 있어야 한다(EC2 → 인스턴스 → 운영 앱 서버 → 연결 → Session Manager). 연결한 뒤 `sudo su - ec2-user` 로 바꾸면 `~/yeogidam-migration/my.cnf` 가 있다. 파일이 없으면 작업자가 `bash ~/yeogidam-migration/mkcnf.sh <RDS 주소>`(원본은 `data-migration/batch/mkcnf.sh`)를 돌려 관리자 계정과 비밀번호를 직접 넣는다. 앱 계정은 작업용 DB `yeogidam_migration` 을 볼 수 없어서 쓰지 못한다.
- `data-migration/local.env` 에 ssh 값(`YEOGIDAM_SSH_TARGET`, `YEOGIDAM_SSH_KEY`)이 있으면 붙여 넣기 없이 Claude 가 ssh 로 읽고 확인하고, 작업자가 「넣어」라고 한 뒤에는 덤프와 넣기까지 ssh 로 돌린다(2026-12-19 서버 이전 뒤에는 어디서나 된다, `rules.md` 「운영 쓰기」). 새 카카오 장소의 대표 사진은 노트북에서 ssh 로만 S3 에 올릴 수 있다.
- 노션 「Data Cleansing」과 「SQL 런북」 페이지를 고칠 권한(팀 워크스페이스 편집)이 있어야 한다.
- 로그인으로만 열리는 인스타 게시물을 읽으려면 Chrome 에 인스타가 로그인되어 있어야 한다(작업자 계정, 읽기만).

## 클라우드에서 돌릴 때(아직 쓰지 않음)

노트북 없이 돌리는 길은 `data-migration/server/`(서버 문지기)와 `data-migration/batch/cloud_run.py` 다. 정콩과 합의해 운영에 깔기 전에는 쓰지 않는다. 깐 뒤에는 붙여 넣기 대신 `cloud_run.py read`, `check`, `apply` 를 쓰고 나머지 단계(`build_exports.py`, seed 단계, `make_records.py`)는 같다. 클라우드 회차의 순서는 `cloud.md`, 장치와 남는 위험, 까는 순서는 `data-migration/server/README.md` 에 있다. `sql/26`, `27`, `72` 나 `make_batch.py`, `make_relink.py`, `make_place_info.py`, `make_round_bundle.py` 를 고치면 서버에서 `install.sh` 를 다시 돌려야 한다.

## 키 파일(커밋하지 않음)

| 파일 | 이름 | 쓰는 곳 | 받는 곳 |
|---|---|---|---|
| `seed/.env.local` | `KAKAO_REST_API_KEY` | 카카오 검색 API(장소 확정, 연결 감사의 옳은 가게 찾기) | 정콩께 따로 받는다 |
| `seed/.env.local` | `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`(옛 키면 `NAVER_API_LEGACY=1`) | 네이버 지역과 블로그 검색 | 정콩께 따로 받는다 |
| `data-migration/local.env` | `YEOGIDAM_SSH_TARGET`, `YEOGIDAM_SSH_KEY`(선택) | 운영 앱 서버 ssh(`batch/remote.py`), 없으면 Session Manager 를 쓴다 | 정콩께 따로 받는다 |
| `data-migration/local.env` | `GOOGLE_PLACES_API_KEY` | 해외 장소와 국내 보조 검색 Google 장소 값(`fetch_google_places.py`), Google 텍스트 검색(`seed/scripts/reco_google.py`, 2026-12-31 까지 쓰지 않음) | 정콩께 따로 받는다 |
| `data-migration/local.env` | `DISCORD_BOT_TOKEN`, `DISCORD_CHANNEL_ID`, `DISCORD_ANSWERERS` | 애매한 장소를 디스코드로 묻고 답 읽기(`batch/ask_discord.py`). 봇에는 그 채널의 채널 보기, 메시지 보내기, 메시지 기록 보기 권한만 주고, 개발자 화면에서 Message Content Intent 를 켠다 | 봇을 만든 사람에게 따로 받는다 |

키는 채팅, 저장소, 노션에 붙여 넣지 않고 파일에 직접 적는다. 확인은 `grep -c '^KAKAO_REST_API_KEY=' seed/.env.local` 처럼 이름만 센다.

## 첫 확인

```
cd data-migration && python3 batch/round_lock.py show
python3 batch/make_read.py --help
cd .. && python3 .claude/skills/data-cleansing/scripts/new_round.py --help
```

셋 다 오류 없이 돌면 준비가 된 것이다.
