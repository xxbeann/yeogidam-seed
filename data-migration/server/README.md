# 클라우드 배치 작업의 운영 문지기

노트북을 끄고 클라우드에서 배치 작업을 돌릴 때, 클라우드가 운영 서버에서 할 수 있는 일을 네 가지로 묶어 두는 장치다. **아직 운영에 깔지 않았다.** AWS 권한, DB 계정, 서버 설치는 정콩과 합의한 뒤 관리 권한이 있는 사람이 한다. 회차 순서는 `.claude/skills/data-cleansing/references/cloud.md` 에 있다.

## 어떻게 도나

```
클라우드(batch/cloud_run.py) → AWS Systems Manager(정한 문서 4개) → 서버의 gate.py → 운영 DB
```

| 명령 | 하는 일 | DB 계정 |
|---|---|---|
| `read` | 새 실패 게시물, 새 연결, 빈 영업시간을 읽는다 | 읽기 전용 |
| `check` | 넣을 내용을 받아 형식과 확인 SQL 을 본다. 앱 표는 고치지 않는다 | 쓰기 제한 |
| `apply` | 방금 확인을 통과한 그 내용만, 백업한 뒤 넣는다 | 백업은 읽기 전용, 넣기는 쓰기 제한 |
| `result` | 위 명령의 결과를 조각으로 읽는다 | 없음 |

## 위험을 줄이는 장치

1. **정해 둔 명령만**: `iam-policy.json` 의 키로는 `ssm/` 의 문서 네 개만, 운영 앱 서버 한 대에만 실행할 수 있다. 서버 접속(StartSession)과 아무 명령 실행(AWS-RunShellScript)은 막는다. 매개변수는 AWS 와 서버가 두 번 검사한다.
2. **내용만 받기**: 클라우드는 「이 게시물에 이 장소」라는 값만 보낸다. SQL 은 서버에 깔린 틀(`sql/26`, `27`, `72`)로 서버가 만든다. 장소 사진도 「사진 있음」 표시만 받고 S3 키는 서버가 장소 번호로 만든다. `content.py` 에 없는 칸, 다른 자료형, 줄바꿈이 하나라도 있으면 통째로 거절한다.
3. **DB 계정 나누기**(`grants.sql`): 읽기 전용 계정과 앱 표 여섯 개의 행만 고치는 계정을 쓴다. 표를 지우거나 비우거나 구조를 바꿀 수 없고, 회원 표를 볼 수 없으며, 되돌릴 때 쓰는 기록도 지울 수 없다(`map_place` 만 예외다. 예전에 지운 장소를 다시 쓸 때 옛 줄을 뺀다).
4. **스스로 멈추기**(`limits.json`): 아래 가운데 하나라도 걸리면 넣지 않는다.
   - 하루(UTC) 세 번을 넘음
   - 확인이 하나라도 ok 가 아님, 확인한 지 60분이 지남, 확인한 내용과 다름
   - 백업이 끝까지 남지 않음, 디스크가 모자람
   - 넣을 카카오 대표 사진이 S3 에 없음
   - 이미 넣은 회차, 다른 회차가 넣다가 멈춰 있음
   - `applyEnabled` 가 false(처음 깔면 꺼져 있다)

한 회차에 바꾸는 수에는 한도를 두지 않는다(2026-12-26 사용자 결정). 바뀌는 게시물, 장소, 공유, 보관 수는 `check` 출력에 나오고 넣은 기록(`applied.json`)에 남는다.

## 장소 사진

새 카카오 장소의 대표 사진은 노트북 회차처럼 `make_place_photos.py --round` 로 받아 줄인다(`check` 앞). `cloud_run.py apply` 가 넣기 직전에 S3 의 `place-thumbnails/` 에 올린다. 이 키로는 **없는 파일을 새로 올리는 것만** 되고, 있는 사진을 덮거나 지우거나 다른 폴더에 올릴 수 없다(`s3:if-none-match` 조건). 다 올라갔는지는 서버가 넣기 전에 다시 본다.

## 넣다가 멈췄을 때

고치기는 실패 게시물 → 연결 → 영업시간 순서로 하나씩 들어가고, 하나마다 전부 들어가거나 하나도 들어가지 않는다.

- 고치기 하나에서 멈췄으면(`applied.json` 의 status 가 `stopped`) 원인을 고친 뒤 같은 회차 이름으로 `check`, `apply` 를 다시 한다. 이미 들어간 고치기는 서버가 건너뛴다. 그 회차가 끝나기 전에는 다른 회차를 넣을 수 없다.
- 서버가 도중에 꺼졌으면(`running`) 어디까지 들어갔는지 모르므로 사람이 `mg_batch` 와 `mg_fix_backup` 에서 확인하고, `applied.json` 의 `fixes` 에 들어간 것을 적고 status 를 `stopped` 로 바꾼 뒤 이어 간다.
- `apply` 의 응답만 놓쳤으면 `cloud_run.py result` 로 결과를 다시 받는다.

## 남는 위험

- 키가 새면 공개 폴더 `place-thumbnails/` 에 엉뚱한 파일을 새 이름으로 올릴 수 있다.
- 형식이 맞는 **틀린 장소**는 막지 못한다. 한 회차의 수에 한도가 없으므로, 키가 새거나 판단이 크게 틀리면 한 번에 많은 게시물이 잘못 바뀔 수 있다. 백업과 `mg_fix_backup`, `sql/40_rollback.sql` 로 되돌린다.
- `ssm:GetCommandInvocation` 은 AWS 가 대상을 좁혀 주지 않는다. 명령 번호를 알면 다른 Run Command 의 출력도 읽을 수 있으므로, 그 기능으로 비밀을 찍지 않는다.
- 읽기 결과(캡션, 공유 수)와 보낸 내용은 AWS 의 명령 기록에 얼마 동안 남는다. 회원 번호는 서버가 빼고 준다.
- 노트북 예약 작업과 같은 때에 돌면 안 된다. 문지기는 자기 명령끼리만 막으므로, 클라우드로 옮기면 노트북 예약을 끈다.
- 게시물 표지 고치기(`make_cover_fix.py`, `make_meta_fix.py`)는 아직 여기 없다. 사람이 노트북에서 한다.
- `sql/40_rollback.sql` 로 되돌리는 일도 명령에 넣지 않았다. 사람이 관리자 계정으로 한다.

## 까는 순서(관리 권한자)

1. **노트북**: 최신 main 의 `data-migration` 을 서버로 보낸다(접속 값은 `local.env` 에서 읽는다).

   ```
   cd data-migration && git pull --rebase && git archive origin/main | python3 batch/remote.py --out work/server_copy.txt 'mkdir -p ~/yeogidam-install/data-migration && tar x -C ~/yeogidam-install/data-migration'
   ```

2. **서버**(Session Manager 나 ssh): 도구를 보고 문지기를 깐다. S3 목록이 권한 오류면 서버 역할에 `yeogidam/prod/place-thumbnails/` 목록 읽기가 필요하다.

   ```
   python3 --version; mysql --version; mysqldump --version; aws --version; aws s3api list-objects-v2 --region ap-northeast-2 --bucket yeogidam-thumbnails --prefix yeogidam/prod/place-thumbnails/ --max-items 1 --query 'length(Contents)'
   sudo bash ~/yeogidam-install/data-migration/server/install.sh
   ```

3. **서버**: DB 계정 두 개를 만든다. DB 관리자 계정 이름과 비밀번호를 물어보고, 새 비밀번호는 만들어 접속 파일에만 쓴다. 이름이 다른 표가 있어 멈추면 표를 만들거나 넓은 권한을 주지 말고 이유를 먼저 본다.

   ```
   sudo bash ~/yeogidam-install/data-migration/server/setup_accounts.sh ~/yeogidam-migration/my.cnf
   ```

4. **AWS 콘솔 CloudShell(서울 리전)**: `server/` 폴더를 올려 문서 네 개를 등록하고 배치 전용 사용자를 만든다. 노트북에서 `git archive --format=tar.gz -o ~/Desktop/yeogidam-server.tar.gz origin/main server` 로 파일을 만들어 CloudShell 의 Actions > Upload file 로 올린다.

   ```
   tar xzf yeogidam-server.tar.gz && bash server/setup_aws.sh <운영 앱 서버 인스턴스 ID>
   ```

5. **AWS 콘솔**: IAM > 사용자 > `yeogidam-batch` > 보안 자격 증명에서 액세스 키를 만든다. 키는 채팅이나 저장소에 적지 않는다.
6. **클라우드 환경 `yeogidam-batch` 설정**: 환경 변수에 `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `YEOGIDAM_INSTANCE_ID`, `DISCORD_ANSWERERS`(답할 사람의 디스코드 사용자 번호, 쉼표로 나눔)를 넣는다. 주소 허용과 `DISCORD_CHANNEL_ID` 는 2026-12-26 에 넣었다.
7. 비교 회차(`.claude/skills/data-cleansing/references/cloud.md`)를 며칠 돌려 노트북 결과와 맞춘다.
8. 노트북 예약을 끄고, 서버의 `/etc/yeogidam-batch/limits.json` 에서 `applyEnabled` 를 true 로 바꾼 뒤 넣기 회차를 예약한다. 급히 멈출 때도 이 값을 false 로 바꾼다.

함께 권하는 것: 키를 90일마다 바꾸고, `apply` 가 불릴 때 알림이 오게 한다. 처음 몇 회차는 사람이 `check` 출력을 본 뒤 넣는다.

## 확인한 것과 아직인 것

- 연습용 DB(MySQL 8.0)에서 노트북 방식과 넣은 결과가 226줄 모두 같았고(2026-12-26 main 기준, 대표 사진과 빈 캡션 채우기 포함), 막아야 할 경우와 정상 경우 50가지가 정한 대로 됐다. 빼기와 백업 복구도 확인했다.
- 운영에서만 볼 수 있는 것: 실제 AWS 호출과 권한, 서버의 MariaDB 접속 프로그램, 내용 조각 20,000자가 AWS 매개변수 한도에 드는지(AWS 문서에서 한도를 찾지 못했다). 걸리면 `gate.py` 와 `cloud_run.py` 의 `PART_CHARS` 를 줄인다.
- `setup_accounts.sh` 는 연습용 DB 에서, `setup_aws.sh` 는 가짜 AWS(moto)에서 돌려 봤다.
- 형식 시험: `python3 server/test_content.py`
