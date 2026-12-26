# 회차 안에서 생기는 예외

## 넣을 것이 없을 때

- 새 실패 게시물이 모두 실패로 남고 검사도 모두 맞으면 넣기 묶음을 만들지 않는다. seed 단계에서 `rds_round.py failed` 로 실패 목록과 기준 시각을 옮기고 커밋한 뒤, `data-migration/README.md` 에 넣은 것이 없는 회차라고 적는다. `make_records.py` 는 after_json 이 없으므로 쓰지 않고, `round_state.json` 을 손으로 고친 뒤 `round_lock.py clear` 로 잠금을 풀고 `python3 batch/batches.py` 로 루트 `README.md` 를 다시 쓴다. 고칠 값은 여덟 가지다. `lastRound` 는 이번 회차 이름, `lastReadUtc` 는 `summary.json` 의 `snapshotUtc`, `nextPlaceFrom` 과 `nextReportFrom` 과 `failedMedia` 와 `failedShares` 는 `summary.json` 의 같은 이름 값, `lastAuditNo` 와 `lastPlaceInfoNo` 는 이번 회차 `round.json` 의 `audit_no` 와 `info_no` 다(결과 파일을 쓴 일만 올린다). 빠뜨리면 다음 회차의 차수가 겹치고 다음 기록의 실패 수가 틀린다. `lastBatchId` 는 넣은 batch 가 없으니 그대로 둔다.
- 영업시간과 메뉴 대상에 값이 있는 장소가 0 이면 영업시간과 메뉴 고치기만 빼고 넣는다(2026-11-21).

## 읽기와 넣기 사이에 운영이 바뀌었을 때

- 실패 게시물이 다시 공유되어 공유가 늘었으면 batch 가 늘어난 공유도 함께 성공으로 바꾼다. 영향 조회의 공유 수로 알 수 있다.
- 실패 게시물이 읽기와 넣기 사이에 성공했으면(앱이 다시 뽑음) batch 확인이 `assert_media` 에서 멈춘다. 그 게시물을 seed 회차에서 빼거나(seed_data 에서 그 reel 의 round 를 지움) `make_batch.py` 에 나머지 shortcode 만 주어 다시 만들고, 실패 목록에서도 뺀다.
- 넣은 뒤 확인에서 새 기준 시각 뒤 실패가 0 이 아니면 그 게시물은 다음 회차 대상이다. 작업자가 원하면 같은 날 두 번째 회차(`<날짜>-2`)로 이어 한다. `make_records.py` 는 읽을 때 실패가 아니었고 새 기준 시각 뒤 공유가 있는 게시물을 다음 회차 대상으로 따로 적고, 회차 기록과 round_state 의 실패 수는 seed 목록 수로 쓴다(2026-11-29 18645).
- 연결 감사 대상 연결이 그 사이 바뀌었으면 relink 확인(`assert_pairs`)이 멈춘다. 그 짝을 seed 파일에서 빼고 다시 만든다.

## 해외 장소

- 실패 게시물의 해외 장소는 구글 지도에서 찾아 `seed/zones/_rdsfailed/data/google_decisions_<회차>.json` 에 적고(회차는 `20270103` 처럼 해를 넣는다, 기준은 `decisions.md`), build 가 reel 의 `google_place_ids` 와 맨 위 `google_places` 로 옮긴다. 3단계에서 `fetch_google_places.py` 로 값을 받아 `make_batch.py --google` 로 넘긴다.
- 연결 감사의 해외 오연결은 `correct_google` 로 적고 `make_relink.py --google` 로 넘긴다.

## 이름이 바뀐 기존 장소(2026-11-22 덕수궁 「사랑」)

연결 고치기가 붙이는 옳은 장소가 운영에 이미 있는데, 운영 이름이 지금 카카오맵 이름과 다르면(카카오에서 이름이 바뀐 같은 가게) 그대로 넣으면 앱에 옛 이름이 보인다. 영향 조회의 「운영에 이미 있는 장소」 이름을 seed 이름과 맞춰 보면 알 수 있다.

1. 같은 가게인지(주소, 좌표, 업종) 확인하고 작업자에게 알린다. 그 장소가 붙은 다른 게시물에도 새 이름이 보인다는 것을 함께 말한다.
2. 작업자가 고치기로 하면, 넣은 뒤에 `python3 batch/make_place_refresh.py --fix placefix_<날짜> --place-id <운영 id> --kakao-id <카카오 ID> --old-name "<운영 이름>" --after-media <연결 고치기가 붙인 게시물 id> --source ../seed/zones/_linkaudit/wrong_links_<날짜>.json` 로 이름과 영업시간, 메뉴를 seed 의 지금 카카오맵 값으로 바꾸는 고치기를 만든다. 원래 값은 mg_fix_backup 에 남고, 이름이 아직 옛 이름이고 그 게시물에 연결이 이미 들어갔을 때만 바꾼다(2026-11-22 `placefix_20261122`). `python3 batch/make_ssm_bundle.py --name placefix_<날짜> placefix_<날짜>` 로 덩어리 하나짜리 묶음을 만들어 확인, 덤프, 넣기 순서로 넣는다.

## 시드로 넣은 게시물을 고칠 때

시드로 넣은 게시물과 회차가 성공시킨 게시물은 운영에서 `source_type` 이 SEEDED 다. 새 제보가 온 글만 연결 감사 목록에 들어가고, 나머지는 정기 감사가 보지 않는다. 제보나 확인으로 틀린 연결을 찾으면 이렇게 고친다.

1. 게시물이 든 seed 파일(`seed/zones/<zone>/rounds/<회차>/seed_data.json`, 실사용자 결과는 zone 의 `seed_data.json`)을 먼저 고쳐 커밋한다. 옛 zone 회차는 다시 조립하지 않고 파일에서 고친다(`seed/RUNBOOK.md` 8번).
2. 같은 내용을 연결 고치기 파일(`wrong_links_<날짜>.json`)에 적어 `make_relink.py` 로 넣는다. 확인, 「넣어」, 덤프, 넣기 순서는 회차와 같다.
3. 연결을 바꾸거나 빼고 빠진 칸을 붙이는 것은 된다. 장소를 모두 빼는 것은 SEEDED 게시물이 성공 상태여야 해서 멈춘다. 글이 소개한 다른 장소가 없으면 작업자에게 묻는다.

## 앱의 추출 버전이 올랐을 때

시드 게시물(SEEDED)은 앱 버전이 올라도 다시 뽑히지 않는다. 실패 게시물은 저장된 버전이 지금 앱 버전(`application.yml` 의 `pipeline-version`, 2026-12-26 에 3)보다 낮으면 회원이 다시 공유할 때 앱이 새로 뽑는다. 버전이 오른 뒤 첫 회차에서는 실패 목록(`rds_failed.tsv`)과 운영을 맞추고, 일부러 실패로 둔 글(DM 글, 폐업, 지점 불명)에 앱이 틀린 장소를 다시 붙였는지 연결 감사에서 본다.

## 넣기 중 멈춤과 되돌리기

- 고치기는 하나씩 트랜잭션이라, 멈춘 고치기는 들어가지 않고 앞의 고치기는 들어간 채 남는다. 남은 고치기만 `make_round_bundle.py --fixes` 로 다시 묶는다.
- 회차 batch 를 되돌릴 때는 `python3 batch/make_batch.py --rollback <batch 번호>` 로 만든 SQL 을 묶음으로 넣는다. 표지 고치기를 함께 넣었으면 그 표지(mg_fix_backup 의 원래 값 NULL)부터 비운다. batch 뒤에 바뀐 행은 되돌리지 않고 남기므로 결과를 확인한다. 되돌리기는 늦은 batch 부터 하나씩 한다. 더 늦은 batch 가 남아 있으면 SQL 이 멈춘다(`sql/40_rollback.sql`). 시드 batch 106, 107 을 되돌리려면 뒤에 넣은 109, 108 부터 되돌린다.
- 연결 고치기와 영업시간 고치기의 원래 값은 mg_fix_backup, mg_conv_place_info 에 있다. 되돌리기 SQL 은 그 값으로 손으로 쓰고 로컬에서 시험한다.
- 크게 틀렸으면 덤프로 돌리는 것도 방법이지만, 덤프 뒤 들어온 회원 공유까지 사라지므로 작업자를 거쳐 정콩께 먼저 묻는다.

## 같은 회차를 두 사람이 잡았을 때

`round_lock.py start` 는 다른 회차를 보거나, 이름이 같아도 맡은 사람(`--by`)이 다르면 멈춘다. `--by` 는 회차마다 같은 이름(정콩, 러키)으로 적는다. 다르게 적으면 자기 회차도 다시 잡지 못한다. 잡은 사람에게 확인하기 전에는 `clear` 하지 않는다. 같은 날 두 사람이 이어서 하려면 앞 회차의 5단계(기록과 push)가 끝난 뒤 `git pull --rebase` 하고 새 회차(`<날짜>-2`)로 시작한다.

## 키가 없거나 막혔을 때

- 카카오 키가 없으면 `rds_round.py resolve` 와 build 가 멈춘다(키 없이 돌리면 카카오맵 웹 장소 좌표가 조금 달라진다). 작업자에게 `seed/.env.local` 을 부탁한다.
- 카카오맵 상세가 막히면(종료 코드 2) 그 자리에서 멈추고, 이미 읽은 장소만으로 결과를 쓰지 않는다. 시간을 두고 다시 읽거나 작업자에게 알린다.
- Google Places 키가 없으면 해외 장소가 있는 회차의 3단계가 멈춘다. 작업자에게 `data-migration/local.env` 를 부탁한다.
