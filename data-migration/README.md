# data-migration

운영 Supabase의 실사용자 데이터와 woowa-prototype 시드 데이터를 운영 RDS MySQL(2026-Yeogidam be-dev의 Spring 스키마)로 옮기는 data migration 작업이다. 지금은 썸네일 이미지 단계가 들어 있고, 데이터 내보내기와 변환 SQL은 앞으로 더한다. 작업 규칙은 `CLAUDE.md`에, 계획과 결정은 https://claude.ai/artifact/QkWTTAW98PHdfEsYvegrRy 에 있다.

## 운영 앱 서버 접속

운영 앱 서버 주소와 키 파일은 저장소에 적지 않는다. `run_sql.py`(그리고 그것을 쓰는 `upload_thumbnails.py`, `user-mail/`, `user-report/run.sh`)는 data-migration/의 `local.env`(커밋하지 않음)나 같은 이름의 환경 변수에서 접속 값을 읽는다. 값은 노션 Infra 「AWS 인스턴스 접속」에 있다.

```bash
cd woowa-prototype/data-migration
umask 077
cat > local.env <<'EOF'
YEOGIDAM_SSH_TARGET=ec2-user@<운영 앱 서버 주소>
YEOGIDAM_SSH_KEY=~/.ssh/<키 파일>
EOF
```

22번 포트는 캠퍼스와 VPN에서만 열린다. 밖에서는 AWS 콘솔 Session Manager로 같은 서버에 들어가 `batch/make_batch.py`가 찍는 명령을 붙여 넣고, 고치기 여러 개를 한 번에 넣을 때는 `batch/make_ssm_bundle.py`가 만든 묶음(`work/ssm/<이름>/steps.html`)을 쓴다.

## 썸네일 이미지 단계

필요한 것은 macOS(`sips`), `cwebp`(`brew install webp`), Python 3(표준 라이브러리만), supabase CLI 로그인(목록 만들기), 운영 앱 서버 접속 설정(아래 「운영 앱 서버 접속」)과 캠퍼스나 VPN 회선(올리기)이다. 썸네일은 WebP로 만들어 올린다(2026-10-15 결정). 두 스크립트 모두 `--format jpeg`를 주면 10월 10일의 JPEG 규칙으로 돌아간다.

```bash
cd woowa-prototype/data-migration
python3 make_image_lists.py                                    # work/lists/: 인스타그램 shortcode, 카카오 장소 id
python3 fetch_images.py instagram work/lists/instagram_shortcodes.txt
python3 fetch_images.py kakao work/lists/kakao_place_ids.txt   # 약 9,800곳이면 한 프로세스로 6시간쯤
python3 prepare_thumbnails.py                                  # work/thumbs/의 .webp, work/thumbnails-webp.tsv
python3 upload_thumbnails.py                                   # 올릴 것만 센다
python3 upload_thumbnails.py --only place --max-files 20 --apply       # 20장으로 시험
python3 upload_thumbnails.py --apply                           # 나머지 전부
python3 upload_thumbnails.py --verify                          # S3와 로컬을 대조하고 공개 주소를 열어 본다
```

- 모든 단계는 다시 돌려도 된다. 받은 이미지, 만든 썸네일, 올린 키를 기록해 두고 새 항목만 처리한다.
- 카카오 받기가 오래 걸리면 목록을 둘로 나눠 프로세스 둘로 돌린다. 2026-10-10에는 0.7초 간격 두 프로세스로 약 3시간이 걸렸고 403이나 429는 없었다.
- 결과 파일은 셋이다.
  - `work/images/<kind>.jsonl`: id별 받은 결과(ok, none, fail과 이유). id마다 마지막 줄이 유효하다.
  - `work/thumbnails-webp.tsv`: S3 키별 처리 결과(ok, rejected_small, missing_source, error, pending). 10월 10일 JPEG의 결과는 `work/thumbnails.tsv`에 남아 있다.
  - `work/upload/uploaded_keys.txt`: 올린 키.

## 컷오버 날

시드 파일과 실사용자 공유는 컷오버 전까지 바뀌므로, 위 순서를 처음부터 다시 돌려 새로 생긴 게시물과 장소의 이미지만 보충한다. 데이터 단계(내보내기, 변환 SQL, 검증 SQL)는 아직 없다.

## 새 시드 장소만 보충하기

seed 세션이 새 장소 목록(예: `../seed/zones/_review/places_added_after_photo_fetch.json`)을 보내면 목록의 장소만 받아 올린다. 목록 파일은 JSON의 `kakao_place_id`를 한 줄에 하나씩 적어 `work/lists/`에 만든다. 2026-10-10에는 21시에 165곳, 22시 40분에 60곳을 이렇게 보충했다.

```bash
python3 fetch_images.py kakao work/lists/kakao_place_ids_added_1010.txt
python3 prepare_thumbnails.py --only kakao
python3 upload_thumbnails.py --only place            # 올릴 것만 센다
python3 upload_thumbnails.py --only place --apply
python3 upload_thumbnails.py --only place --verify
```

## 데이터 옮기기 (2026-10-17 리허설 통과)

내보내기는 운영 Supabase를 읽기만 하고, SQL은 세 단계로 나뉜다. 원본 표(`raw_*`)에는 Supabase 행과 시드 파일을 그대로 담고, `sql/10_build.sql`이 결정 1~10의 규칙으로 운영 모양의 중간 표(`t_*`)를 만들며, `sql/20_apply.sql`이 자연키로 붙이거나 새로 넣고 대응 표(`map_*`)에 기록한다. 작업용 DB는 `yeogidam_migration`이고 앱 계정(`yeogidam_app`)은 볼 수 없다.

```bash
# 로컬 리허설(실행 날 운영을 비운 뒤와 같은 상태에서 시작)
./rehearsal/up.sh                                   # MySQL 8.4, schema.sql, data-onboarding.sql
python3 export_data.py                              # work/export/<시각>/staging.sql (개인정보, 커밋하지 않음)
python3 run_sql.py --env rehearsal work/export/<시각>/staging.sql sql/00_init.sql
python3 run_sql.py --env rehearsal --set final=0 sql/10_build.sql
python3 run_sql.py --env rehearsal --set kind=main --set final=0 --set note=메모 sql/20_apply.sql
python3 run_sql.py --env rehearsal sql/30_verify.sql            # 마지막 줄 failed가 0
python3 run_sql.py --env rehearsal --set batch=<번호> sql/40_rollback.sql   # 늦은 실행부터 하나씩
# 보충 실행 시험: rehearsal/simulate_review.sql(운영 DB), rehearsal/simulate_supabase_changes.sql(작업용 DB) 뒤에
# 10_build.sql과 20_apply.sql(kind=delta)을 돌리고 rehearsal/check_delta.sql로 기대값을 본다.
```

운영 실행 날에는 같은 파일을 `--env prod --cnf /home/ec2-user/yeogidam-migration/my.cnf`로 보낸다. 서버의 클라이언트는 MariaDB 10.5라 `run_sql.py`가 `--ssl`을 붙이고, 접속 파일과 덤프는 서버 홈의 700 폴더(`~/yeogidam-migration`, /tmp는 메모리 위의 tmpfs라 쓰지 않는다)에 둔다. 운영 쓰기와 S3 지우기는 정콩님 지시 뒤에만 한다. 전체 순서는 `rehearsal/dress.sh`가 로컬에서 그대로 돌린다.

1. 점검(읽기만): `sql/01_precheck.sql`. 열, 제약, CHECK, 인덱스 해시를 리허설 DB와 맞춘다(2026-10-17 모두 같음).
2. 비우기 직전 덤프: `mysqldump --defaults-extra-file=<접속 파일> --ssl --single-transaction --no-tablespaces --hex-blob --default-character-set=utf8mb4 yeogidam`(`--databases`를 빼서 CREATE DATABASE와 USE가 들어가지 않는다). 같은 덤프를 RDS의 `yeogidam_prewipe`에 되살려 둔다(팀원 기록 다시 넣기와 결정 3 보완에 쓰고, 끝나면 지운다).
3. `00_init.sql`, `07_snapshot_prewipe.sql`(비우기 전 운영의 로그인 수단), `05_before_wipe.sql`(회원 번호 최댓값).
4. 비우기: Backend `schema.sql`(`--use-target`), `06_after_wipe.sql`, `.webp` 키 판 `data-onboarding.sql`(#418, `--use-target`).
5. seed-data에 내보내기 시작을 알리고 `export_data.py`, 끝을 알린다. 그날 새로 생긴 사진을 보충하고 `staging.sql`, `10_build.sql`, `20_apply.sql`(kind=main), `30_verify.sql`을 돌린다.
6. 팀원 기록: `50_restore_prewipe.sql`, `convert_restored_thumbnails.py --apply`(Spring JPEG를 WebP로 바꿔 올리고 키를 고친다), `30_verify.sql`. 이 단계만 되돌릴 때는 `55_undo_restore.sql`.
7. 검증 직후 덤프를 하나 더 남기고, `cleanup_s3.py --cnf <접속 파일> --apply`로 행이 가리키지 않는 객체를 지운다(data migration WebP는 남긴다). 온보딩 JPEG 6장은 2026-10-17에 개발 DB를 고친 뒤 지웠다.
8. `yeogidam_prewipe`를 지우고 접속 파일을 지운다. 덤프는 출시 뒤 안정될 때까지 둔다.
9. 보충 실행은 3번의 `00_init.sql`부터 비우기와 6번을 빼고 `kind=delta`로 돌리며, 마지막 보충만 `final=1`이다.

### 보정 보충 실행(2026-10-17 결정 11~15)

본 실행 뒤 운영 값을 검토해 정한 규칙(시드 게시물의 실패 공유, 온보딩 정리, 만든 시각, 음식점이 아닌 가게)은 `10_build.sql`과 `20_apply.sql`에 들어 있어서 보충 실행 한 번으로 운영에 들어간다. 온보딩 게시물 행은 붙인 행이라 data migration이 고치지 않으므로, 고친 `data-onboarding.sql`(Backend #420)을 다시 넣고 `60_after_onboarding_seed.sql`로 Spring이 만든 온보딩 공유와 해시를 맞춘다.

```bash
python3 export_data.py                                              # 온보딩 장소는 --onboarding-ref(기본 origin/be-dev)에서 읽는다
python3 run_sql.py --env prod --cnf <접속 파일> work/export/<시각>/staging.sql
python3 run_sql.py --env prod --cnf <접속 파일> --set final=0 sql/10_build.sql
python3 run_sql.py --env prod --cnf <접속 파일> --set kind=delta --set final=0 --set note=fix-review sql/20_apply.sql
git -C ../../2026-Yeogidam show 'origin/chore/#419:Backend/src/main/resources/data-onboarding.sql' > <임시 파일>
python3 run_sql.py --env prod --cnf <접속 파일> --use-target <임시 파일>
python3 run_sql.py --env prod --cnf <접속 파일> sql/60_after_onboarding_seed.sql
python3 run_sql.py --env prod --cnf <접속 파일> sql/30_verify.sql           # 33개, failed 0
python3 run_sql.py --env prod --cnf <접속 파일> --set kind=delta --set final=0 --set note=fix-rerun sql/20_apply.sql   # 새 행 0
```

- 로컬에서는 `./rehearsal/replay_fix.sh work/export/<새 시각>`이 옛 규칙(c0ad0f4)으로 본 실행과 팀원 기록 다시 넣기를 돌리고 `simulate_review.sql`로 심사 기간을 흉내 낸 뒤 위 순서를 돈다. 2026-10-17에 검증 33개 통과와 두 번째 실행 0행을 확인했다.
- `30_verify.sql`은 2.0.0 사용자가 지우거나 바꾼 행(대응 표의 gone, 해시가 다른 행)을 기대값에서 빼고 따로 센다.
- `20_apply.sql`은 보충 실행으로 장소가 더해진 게시물 가운데 data migration이 넣은 행만 있는 게시물의 장소 행을 다시 넣어 시드 순서를 맞추고, 장소 별칭으로 쓰지 않게 된 장소를 가리키는 행이 없으면 지운다.

### 시드 게시물만 먼저 넣기(2026-10-19)

출시 날 보충 실행을 기다리지 않고 새 시드 회차만 운영에 넣을 때 쓴다. Supabase를 다시 읽으면 그동안 쌓인 실사용자 공유도 함께 들어가므로, 마지막으로 운영에 넣은 내보내기의 Supabase 행을 그대로 쓰고 시드 파일과 S3 키 목록만 새로 읽는다(`--supabase-from`). 시드 계정이 그 내보내기 때와 같아야 한다.

```bash
python3 fetch_images.py kakao work/lists/<S3에 사진이 없는 장소>.txt
python3 prepare_thumbnails.py --only kakao && python3 prepare_thumbnails.py --only seed
python3 upload_thumbnails.py                        # 올릴 것이 새로 만든 사진 수와 같은지 본다
python3 upload_thumbnails.py --apply
python3 export_data.py --supabase-from work/export/<마지막으로 넣은 시각>
python3 run_sql.py --env prod --cnf <접속 파일> work/export/<새 시각>/staging.sql
python3 run_sql.py --env prod --cnf <접속 파일> --set final=0 sql/10_build.sql
python3 run_sql.py --env prod --cnf <접속 파일> sql/15_check_new.sql      # existing_media_id가 비어 있어야 한다
python3 run_sql.py --env prod --cnf <접속 파일> --set kind=delta --set final=0 --set note=<메모> sql/20_apply.sql
python3 run_sql.py --env prod --cnf <접속 파일> sql/30_verify.sql
```

- 운영에 같은 shortcode가 이미 있으면(2.0.0에서 누가 먼저 공유했으면) `20_apply.sql`은 그 행을 붙이기만 하고 시드 값과 장소를 넣지 않는다. `15_check_new.sql`의 `existing_media_id`가 비어 있지 않으면 넣기 전에 정한다.
- 아직 Supabase에 적재하지 않은 회차는 `round.json`에 `loaded_at`이 없을 수 있어서, 내보내기와 썸네일 만들기는 없는 값을 빈 값으로 본다.
- 2026-10-19 리허설: batch 4 내보내기(20261017T133605Z) 위에 공식 계정 게시물 DeqXY22kqZ8(seed b616f6c)을 더하니 장소 8, 게시물 1, 게시물의 장소 10만 들어갔다. 검증 33개를 통과했고, 다시 돌리면 0행이었으며, `40_rollback.sql`로 되돌린 뒤 다시 넣어도 같았다.
- 2026-10-19 04:53 UTC 운영 batch 5로 같은 게시물을 넣었다. 리허설과 같은 행 수였고 검증 33개를 통과했다.
- 출시 뒤(Supabase를 더 읽지 않음)에는 마지막 내보내기(20261019T070246Z)를 `--supabase-from`으로 주고 `final=1`로 넣는다. 2026-10-19 batch 7로 실패 게시물 3개를 seed-data 결과로 바꿀 때 이렇게 했다.

### 출시 뒤 시드 반영(2026-10-19 정콩 지시)

2.0.0 출시 날 1.1.x를 막고 마지막 내보내기(20261019T070246Z)를 끝냈으므로 이제 Supabase는 읽지도 쓰지도 않는다. 시드가 바뀌면 seed-data와 data-migration 두 세션만 주고받아 RDS와 S3를 맞춘다.

1. seed-data가 시드를 고쳐 커밋하고 커밋 번호와 바뀐 게시물과 장소를 알린다. 새 회차는 `round.json`의 `loaded_at`에 커밋한 날을 적는다. 비워 두면 같은 게시물이나 장소가 있는 옛 회차에 밀린다.
2. 새 장소의 카카오 사진과 필요한 게시물 표지를 받아 S3에 올린다(위 「시드 게시물만 먼저 넣기」의 사진 단계).
3. `--supabase-from work/export/20261019T070246Z`로 내보내고, 로컬 리허설에서 바뀌는 양을 본 뒤 운영에 `final=1`로 넣고 검증 38개(2026-10-26 batch 9부터, 그전에는 33개)를 본다.
4. 실사용자 결과(`_usershare`, `_userpartial`)처럼 회원 보관함이 바뀌는 변경은 리허설 숫자를 정콩님께 보이고 확인을 받은 뒤 넣는다.

Supabase 시드 캐시 적재, Supabase 장소 사진 주소 넣기, 내보내기 시작과 끝 알림은 하지 않는다. 운영 Supabase를 RDS와 같게 맞추던 결정 15도 끝났다.

### 운영 실패 게시물 바꾸기와 잘못 붙은 장소 빼기(2026-10-26 정콩 결정)

seed-data가 운영 RDS에서 실패로 남은 게시물 41개를 앱 2.0.0 기준으로 다시 뽑았고(seed 04b64fa, `../seed/zones/_rdsfailed`, 성공 22개와 장소 59곳), 1.1.x 앱이 잘못 붙인 장소 5곳을 `_userpartial`의 장소 목록에서 빼 `removed_place_ids`에 적었다(seed fad9374). 정콩님 결정은 batch 8처럼 성공한 게시물을 공유한 회원의 공유를 성공으로 바꾸고 보관과 연결을 넣는 것, 잘못 붙은 장소는 그 게시물의 장소와 그 게시물 공유의 연결, 다른 공유와 이어져 있지 않은 보관에서 빼는 것이다.

- `_rdsfailed` 게시물은 운영에 모두 실패로 있다. `20_apply.sql`은 data migration이 넣은 게시물(C 묶음 15개)과 그 Supabase 공유만 바꾸고, Spring이 만든 실패 게시물(B 묶음 7개), Spring이 만든 공유, 그 공유를 한 회원의 보관과 연결은 `25_convert_failed.sql`이 바꾼다. 바꾸기 전 값과 넣은 행은 `mg_conv_*`에 남는다.
- `10_build.sql`은 `_rdsfailed`를 `_usershare`와 같은 규칙으로 읽고, 잘못 붙은 장소를 게시물의 장소, 그 게시물 공유의 연결, 공유한 회원의 보관에서 뺀다(다른 공유와 이어진 보관은 둔다). 장소가 모두 빠진 DedubjHk7Le는 실패(PLACE_NOT_EXTRACTED)다. 그래서 다음 보충 실행도 지운 행을 되살리지 않는다.
- 운영의 잘못 붙은 장소는 `70_wrong_places_check.sql`(읽기만)로 지울 행을 보고 `71_wrong_places_fix.sql`(한 트랜잭션, 지운 행과 바꾼 값은 작업용 DB의 `mg_fix_backup`에 JSON)로 뺀다. 2.0.0 공유로 생긴 연결과 보관도 같은 규칙으로 뺀다.
- 표지 13장은 로그아웃 페이지가 열리지 않아(나이 제한으로 보임) seed-data가 로그인한 크롬으로 받은 파일(`seed_data.json`의 `thumbnail_file`)을 `work/images/instagram/`에 복사하고 `instagram.jsonl`에 `source: seed_rdsfailed`로 적었다. 다시 받지 않는다.

```bash
python3 fetch_images.py kakao work/lists/rdsfailed_kakao_ids.txt      # S3에 사진이 없는 46곳(2026-10-26 모두 ok)
python3 prepare_thumbnails.py --only kakao && python3 prepare_thumbnails.py --only instagram
python3 upload_thumbnails.py                                         # 올릴 것이 59(장소 46, 표지 13)인지 본다
python3 upload_thumbnails.py --only place --max-files 20 --apply && python3 upload_thumbnails.py --apply
python3 upload_thumbnails.py --verify
# 서버 ~/yeogidam-migration에 덤프 둘(앱 DB, 작업용 DB)을 남긴 뒤
python3 run_sql.py --env prod --cnf <접속 파일> sql/70_wrong_places_check.sql     # 숫자를 정콩님께 보인다
python3 run_sql.py --env prod --cnf <접속 파일> sql/71_wrong_places_fix.sql
python3 export_data.py --supabase-from work/export/20261019T070246Z
python3 run_sql.py --env prod --cnf <접속 파일> work/export/<새 시각>/staging.sql
python3 run_sql.py --env prod --cnf <접속 파일> --set final=1 sql/10_build.sql
python3 run_sql.py --env prod --cnf <접속 파일> sql/16_check_convert.sql          # 숫자를 정콩님께 보인다
python3 run_sql.py --env prod --cnf <접속 파일> --set kind=delta --set final=1 --set note=rdsfailed sql/20_apply.sql
python3 run_sql.py --env prod --cnf <접속 파일> sql/25_convert_failed.sql
python3 run_sql.py --env prod --cnf <접속 파일> sql/30_verify.sql                 # 38개, failed 0
```

- 로컬 리허설은 `rehearsal/replay_rdsfailed.sh work/rehearsal/export-1026`이다. 출시 뒤 운영에만 생긴 Spring 행(B 묶음 3개, 2.0.0 공유)은 `rehearsal/simulate_rdsfailed.sql`이 흉내 낸다. 2026-10-26 리허설에서 잘못 붙은 장소는 게시물의 장소 5, 연결 3, 보관 3, 실패로 바뀐 게시물과 공유 1씩이었고, 실패 게시물 22개는 장소 46곳, 게시물의 장소 59(C 41, B 18), 공유 34건, 보관 64(회원 9명), 연결 93이 바뀌거나 들어갔다. 검증 38개를 통과했고 다시 돌리면 0행이었다.
- 2026-10-26 운영 실행(정콩 지시, 캠퍼스 회선): 사진 59장(장소 46, 표지 13)을 올려 data migration WebP는 24,296장이 됐다. 07:18 UTC 덤프 둘(`before-rdsfailed-20261026T071830Z.sql`, `stage-before-rdsfailed-20261026T071830Z.sql`) 뒤 `71_wrong_places_fix.sql`로 게시물의 장소 5, 연결 2, 보관 2를 지우고 DedubjHk7Le 게시물과 공유 1건을 실패로 바꿨다. 내보내기 20261026T072118Z(seed fad9374)로 batch 9(장소 46, 게시물의 장소 41, 보관 42, 연결 64)와 `25_convert_failed.sql`(게시물 7, 게시물의 장소 18, 공유 11, 보관 22, 연결 28)을 넣었고 검증 38개를 통과했다. 22개 게시물이 SEEDED 성공이고 공유 33건이 성공, 회원 9명에게 보관 64곳이 더해졌다. 운영: 게시물 13,882, 장소 10,676, 게시물의 장소 27,173, 공유 816, 보관 1,640, 연결 1,932, 회원 93, 제보 12. 서버 접속 파일은 shred로 지웠고, 10-25 디스크 정리로 옛 덤프 열두 개가 없어 서버에는 이번 덤프 둘만 있다.
- 같은 날 정콩 결정으로 게시물은 성공인데 그 회원의 공유가 모두 실패인 공유(성공한 실사용자 게시물의 실패 공유 56건 가운데 같은 회원의 성공 공유가 없는 3건, shared_media 222, 440, 442)도 성공으로 바꾸고 게시물의 장소를 보관과 연결로 넣었다. 운영에서 바로 바꾸면 다음 `20_apply.sql`이 `t_shares`의 실패 값으로 되돌리므로 `10_build.sql`에 규칙(`t_lone_failed`, `t_saved`와 `t_links`의 origin lonefail)을 더했고, 확인 SQL은 `17_check_lone_failed.sql`이다. `20_apply.sql` 5절은 이제 보충으로 바꾸는 공유의 바꾸기 전 값을 `mg_conv_share`에 남기고 `40_rollback.sql`이 그 값으로 되돌린다. 09:26 UTC 덤프 둘(`before-lonefail-20261026T092610Z.sql`, `stage-before-lonefail-20261026T092610Z.sql`) 뒤 batch 10(보관 15, 연결 17, 공유 3건 성공)을 넣었고 검증 38개를 통과했다. 운영: 공유 816, 보관 1,655, 연결 1,949, 회원 94. 같은 회원의 성공 공유가 있는 실패 공유 53건은 이력으로 둔다.
- 2026-10-29 10-29 회차(정콩 지시, 캠퍼스 회선): FAILED_POSTS 기준 시각(10-26 04:23:47 UTC) 뒤 실패 게시물 8개를 seed-data가 다시 뽑아 4개가 성공했다(seed 12b4581, B_spring, 장소 4곳 가운데 새 장소 3곳). 새 장소 사진 3장은 정콩이 `!`로 올렸다(자동 모드가 사진 받기와 올리기를 막음). 게시물 표지는 Spring이 만든 .jpg를 그대로 쓴다(`25_convert_failed.sql`이 기존 키를 남긴다). 내보내기 20261029T035842Z로 운영 덤프에서 시작하는 리허설(`rehearsal/replay_on_prod_copy.sh`)을 먼저 돌려 같은 숫자와 다시 돌림 0행을 봤다. 04:08 UTC 덤프 둘(`before-rdsfailed1029-20261029T040815Z.sql`, `stage-before-rdsfailed1029-20261029T040815Z.sql`) 뒤 batch 11(장소 3, 게시물 4개 붙이기)과 `25_convert_failed.sql`(게시물 4, 게시물의 장소 4, 공유 4, 보관 4, 회원 2, 연결 4)을 넣었고 검증 38개를 통과했다. 뒤 조회에서 기준 시각 뒤 실패 게시물은 seed-data가 뺀 4개뿐이고, 같은 회원의 성공 공유가 없는 실패 공유는 0건이었다. 운영: 게시물 13,976, 장소 10,903, 공유 919, 보관 1,960, 연결 2,279, 회원 97.
- 2026-10-31 SSM 수동 채우기(정콩 지시, 캠퍼스 밖): 실패 게시물 DfEwP0iAQF8(media 16702, PROCESSING_FAILED)에 온오쿠리(979382691)를 넣었다. 실패 원인은 캡션 단계 Gemini Interactions가 돌려준 400 `too_many_tool_calls`이고, 이 가게는 카카오 검색 API에 없어 Gemini가 성공했어도 PLACE_NOT_MATCHED였을 것이다. ssh와 내보내기를 쓸 수 없어 게시물 하나와 장소 하나를 채우는 `sql/26_fill_one_failed.sql`을 새로 만들었다. 20_apply.sql과 25_convert_failed.sql이 하는 일을 그 게시물에만 하고, 같은 기록(mg_batch, map_place, map_media, mg_place_found_at, mg_conv_*)을 남겨 `40_rollback.sql`로 되돌릴 수 있다. 장소 값은 seed-data가 카카오맵 웹에서 읽어 주었고, 장소 사진은 Spring이 카카오 사진을 못 찾을 때처럼 게시물 표지(INSTAGRAM)를 쓴다. 리허설에서 새 장소, 이미 있는 장소, 다시 돌리기, 되돌리기를 확인했다. 이때 `--show-warnings`가 SHOW WARNINGS를 끼워 ROW_COUNT()가 -1이 되는 문제를 찾아 넣기 전 존재 확인으로 바꿨다. `run_sql.py --render-only`로 만든 파일을 gzip과 base64 한 줄로 바꿔 정콩이 SSM 셸에 붙였고 sha256으로 확인했다. 첫 실행은 확인 단계에서 ERROR 1267로 멈췄는데(쓰기 없음), 서버 mysql 클라이언트가 `utf8mb4_general_ci`로 붙어 앞에 붙인 문자열 @변수와 운영 열(`utf8mb4_0900_ai_ci`)이 어긋났기 때문이다. 앞에 `SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci;`를 붙여 다시 돌렸고, `run_sql.py`는 이제 @변수 앞에 이 줄을 늘 넣는다. 14:55 UTC 덤프 둘(`before-batch12-20261031T145544Z.sql`, `stage-before-batch12-20261031T145544Z.sql`) 뒤 batch 12(새 장소 17300, 게시물 1, 게시물의 장소 1, 공유 1, 보관 1, 연결 1)를 넣었다. 실행 뒤 운영 실패 게시물은 48개, 실패 공유는 113건이다. seed-data는 같은 게시물을 `zones/_rdsfailed` 2026-10-31 회차로 seed에 적었다(seed f25f172, 운영 mg_batch 12의 seed_commit은 비어 있다). 다음 내보내기에서 이 게시물은 `25_convert_failed.sql`의 done이고 장소는 map_place(inserted 1, batch 12)와 mg_place_found_at이 있어 `20_apply.sql`이 바꿀 행이 없다고 코드로 확인했으며, 다음 보충 리허설에서 0행인지 본다.
- 2026-11-01 SSM 수동 채우기 두 번째(정콩 지시, 캠퍼스 밖): 10-29 회차 기준 시각 뒤 실패 게시물을 운영 로그(ERROR 「미디어 장소 추출에 실패했습니다」)로 찾고 정콩의 읽기 조회로 확인했다. 후보 7개 가운데 16703 DcYa4dOymYR은 다시 추출되어 성공했고, 남은 6개를 seed-data가 2026-11-01 회차로 다시 뽑아 1개가 성공했다(DSHfMZFiQCY, media 16686, 홍대와 연남동 실내 데이트 장소 14곳, seed fcb47d3에 정콩 결정으로 도토리캐리커쳐 연남본점을 더한 4cf9c81). 나머지 5개(16679, 16692는 폐업, 16664, 16693, 16694는 밈과 광고)는 excluded.json에 들어가 운영에서 실패로 남는다. `sql/26_fill_one_failed.sql`을 장소 여러 곳을 seed 순서대로 넣도록 넓히고, seed 파일에서 SSM용 SQL과 base64 한 줄을 만드는 `fill_one/make_fill.py`를 더했다(맨 앞에 연결 콜레이션 줄을 넣는다). 리허설에서 이미 있는 장소와 이미 보관한 장소가 섞인 경우까지 확인했다. 덤프 둘(`before-batch13-*`, `stage-before-batch13-*`) 뒤 batch 13(새 장소 11, 운영에 있던 장소 3, 게시물 1, 게시물의 장소 14, 공유 1, 보관 11, 연결 14)을 넣었다. 실행 뒤 운영 실패 게시물은 47개(10-29 회차 뒤 42개에 이번 제외 5개), 실패 공유는 112건이다. FAILED_POSTS 기준 시각은 10-31 회차 공유 시각 2026-10-31 06:08:07.980038 UTC로 옮기길 seed-data에 권했다.
- 2026-11-01 정콩 결정으로 단건과 정식 batch를 나누지 않고, 데이터 클렌징으로 운영에 넣는 일은 게시물 수와 상관없이 한 번에 batch 하나로 넣어 batch 번호로 관리한다. `fill_one/make_fill.py`와 `sql/26_fill_one_failed.sql`을 `batch/make_batch.py`와 `sql/26_fill_batch.sql`로 바꿨다. `python3 batch/make_batch.py --round <회차>`는 seed 회차에서 장소를 찾은 게시물을 모두, `python3 batch/make_batch.py <shortcode> ...`는 고른 게시물만 batch 하나로 만들고, `python3 batch/make_batch.py --rollback <batch 번호>`는 `40_rollback.sql`을 같은 꼴(SSM에 붙일 base64 한 줄)로 만든다. SQL은 head, check(게시물마다), begin, apply(게시물마다), tail 다섯 절이고 확인이 모두 끝난 뒤 트랜잭션 하나로 쓴다. 리허설에서 게시물 둘(회원 둘이 공유한 것, 공유가 없는 것), 겹치는 장소, 이미 있고 이미 보관한 장소를 넣고 다시 돌리기와 되돌리기까지 확인했다. 절차 문서는 노션 「Data Cleansing」이다.
- 2026-11-03 운영 batch 14(정콩 지시, 캠퍼스 회선 ssh): 기준 시각(10-31 06:08:07 UTC) 뒤 실패 게시물 10개를 seed-data가 2026-11-03 회차로 다시 뽑아 3개(아롱이네, 부안수산, 더휴엠, 모두 운영에 없던 새 장소)를 찾았다(seed 0d52084). `python3 batch/make_batch.py --round 2026-11-03`으로 만든 SQL에서 확인 부분(head와 check, 임시 표만 쓴다)을 운영에 먼저 돌려 17개가 모두 ok인 것을 본 뒤, 서버에 덤프 둘(`before-batch-20261103T054449Z.sql`, `stage-before-batch-20261103T054449Z.sql`, 권한 600)을 뜨고 05:45:13 UTC에 넣었다. 새 장소 3, 게시물 3, 게시물의 장소 3, 공유 3, 보관 3, 연결 3이고, 넣은 뒤 운영 실패 게시물은 54, 실패 공유는 119다. 제외한 7개는 숙소 이름이 나오지 않는 영상 3, 오사카 숙소 2, 장소가 아닌 게시물 2다.
- 2026-11-03 운영 batch 15(정콩 지시, 캠퍼스 ssh): batch 14 뒤 새로 실패한 De6l8a2GDl-(media 16763, PLACE_NOT_MATCHED, 외부 회원 공유)를 seed-data가 2026-11-03-2 회차로 다시 뽑아 수원 행궁동 카페 「키」(카카오 1472897233, 새 장소 17381)를 찾았다(seed b27a9b9). 서버 이름에서 붙여 쓴 「카페키」로 찾아 PLACE_NOT_MATCHED가 된 것으로 seed-data가 추정했다. 같은 순서(확인 부분 먼저 7개 ok, 덤프 둘 `before-batch-20261103T081252Z.sql`, `stage-before-batch-20261103T081252Z.sql`)로 08:13:14 UTC에 넣었다. 새 장소 1, 게시물 1, 공유 1, 보관 1, 연결 1이고, 넣은 뒤 운영 실패 게시물은 54, 실패 공유는 119다.
- 2026-11-04 운영 batch 16(정콩 지시, 캠퍼스 ssh): batch 15 뒤 새로 실패한 DfTY0IhhRwm(media 16786, PLACE_NOT_MATCHED, 고정 테스터 공유)을 seed-data가 2026-11-04 회차로 다시 뽑아 성수동 「팀홀튼 밴프타운성수점」(카카오 720425122, 새 장소 17407)을 찾았다(seed 4a6e747). 카카오맵 웹의 장소 정보가 공유 1시간 11분 뒤에 갱신되어서, seed-data는 운영 서버가 찾을 때 카카오에 팀홀튼 밴프타운성수점이 아직 없었던 것으로 추정했다. 같은 순서(확인 부분 먼저 7개 ok, 덤프 둘 `before-batch-20261104T123039Z.sql`, `stage-before-batch-20261104T123039Z.sql`)로 12:31:07 UTC에 넣었다. 새 장소 1, 게시물 1, 공유 1, 보관 1, 연결 1이고, 넣은 뒤 운영 실패 게시물은 54, 실패 공유는 119다.
- 2026-11-05 운영 batch 17(정콩 지시, 캠퍼스 ssh): batch 16 뒤 새로 실패한 게시물 5개를 seed-data가 2026-11-05 회차로 다시 뽑아, DfSQPRRPZvM(media 16819, PLACE_NOT_MATCHED, 외부 회원 공유)에서 「남해 프라이빗 풀빌라 담해」(카카오 905363169, 새 장소 17414)를 찾았다(seed f1c08e6). 담해는 카카오 검색 API에 어떤 이름으로도 나오지 않고 카카오맵 웹에만 있어서, seed-data는 운영 서버가 맞추지 못한 것으로 봤다. 나머지 4개 가운데 16820, 16822, 16823은 대만 타이베이 가게라서, 16802는 장소 이름이 없는 영상이라서 excluded.json에 들어갔고 운영에서 실패로 남는다. 같은 순서(확인 부분 먼저 7개 ok, 덤프 둘 `before-batch-20261105T080025Z.sql`, `stage-before-batch-20261105T080025Z.sql`)로 08:01:10 UTC에 넣었다. 새 장소 1, 게시물 1, 공유 1, 보관 1, 연결 1이고, 넣은 뒤 운영 실패 게시물은 58, 실패 공유는 125다.
- 2026-11-06 운영 batch 18(정콩 지시, 캠퍼스 ssh): batch 17 뒤 새로 실패한 게시물 5개(공유한 회원이 탈퇴해 공유가 없는 16841 포함)를 seed-data가 2026-11-06 회차로 다시 뽑아, DfTZu41K2ta(media 16859, PLACE_NOT_MATCHED, 외부 회원 공유)에서 대전 관저동 「투웨이」(카카오 1800605798, 새 장소 17480)를 찾았다(seed 8746253). 투웨이는 카카오 검색 API에 어떤 이름과 분류로도 나오지 않고 카카오맵 웹에만 있어서, seed-data는 운영 서버가 맞추지 못한 것으로 봤다. 나머지 4개 가운데 16847(대만 신베이시)과 16851(일본 후쿠오카)은 해외 가게라서, 16825는 돈 버는 앱 소개 영상이라서, 16841은 장소 이름이 없는 밈 영상이라서 excluded.json에 들어갔고 운영에서 실패로 남는다. 같은 순서(확인 부분 먼저 7개 ok, 덤프 둘 `before-batch-20261106T015820Z.sql`, `stage-before-batch-20261106T015820Z.sql`)로 04:04:02 UTC에 넣었고, 정콩 확인을 기다리느라 덤프는 넣기 2시간 전에 떴다. 새 장소 1, 게시물 1, 공유 1, 보관 1, 연결 1이고, 넣은 뒤 운영 실패 게시물은 62, 실패 공유는 128이다.
- 2026-11-06 운영 batch 19(정콩 지시, 캠퍼스 ssh): batch 18 뒤 새로 실패한 게시물 1개를 seed-data가 2026-11-06-2 회차로 다시 뽑아, DfYmf32RI45(media 16864, PLACE_NOT_MATCHED, 11-04 회원 구분표 뒤에 가입한 회원의 공유)에서 부산 전포동 「누들스트릿」(카카오 1217489016, 새 장소 17484)을 찾았다(seed e08b57b). 누들스트릿은 카카오 검색 API에 이름, 띄어 쓴 이름, 영문 이름, 주소 어느 것으로도 나오지 않고 카카오맵 웹에만 있어서, seed-data는 운영 서버가 맞추지 못한 것으로 봤다. 같은 1층 104호에 카카오 「시로」(828759347, 이자카야)가 영업 중으로 남아 있지만, seed-data가 활동 기록과 영상 외관을 보고 누들스트릿이 들어온 것으로 판정했다. 같은 순서(확인 부분 먼저 7개 ok, 덤프 둘 `before-batch-20261106T082044Z.sql`, `stage-before-batch-20261106T082044Z.sql`)로 08:21:18 UTC에 넣었다. 새 장소 1, 게시물 1, 공유 1, 보관 1, 연결 1이 들어갔고, 넣은 뒤 운영에는 실패 게시물 62와 실패 공유 128이 남았다.
- 2026-11-06 운영 batch 20(정콩 지시, 캠퍼스 ssh): batch 19 뒤 새로 실패한 게시물 1개를 seed-data가 2026-11-06-3 회차로 다시 뽑아, Dd5yFpiTcwk(media 16874, PLACE_NOT_MATCHED, batch 19 게시물을 공유한 회원의 공유)에서 서울 용산 「태용불고기용산」(카카오 1599557691, 새 장소 17493)을 찾았다(seed 4f27d88). 태용불고기용산은 카카오 검색 API에 어느 띄어쓰기나 주소로도 나오지 않고 카카오맵 웹에만 있어서, seed-data 스크립트가 캡션에 적힌 주소에서 3m 떨어진 카카오맵 장소로 확정했고 감사 단계가 영상 자막과 음식, 네이버 지역 검색과 블로그로 확인했다. 2026-03에 문을 연 가게라 새 가게 반영 지연으로는 설명되지 않으며, 운영 로그로 원인을 확인하지는 않았다. 같은 순서(확인 부분 먼저 7개 ok, 덤프 둘 `before-batch-20261106T105318Z.sql`, `stage-before-batch-20261106T105318Z.sql`)로 10:53:47 UTC에 넣었다. 새 장소 1, 게시물 1, 공유 1, 보관 1, 연결 1이 들어갔고, 넣은 뒤 운영에는 실패 게시물 62와 실패 공유 128이 남았다.
- 2026-11-06 운영 batch 21(정콩 지시, 캠퍼스 ssh): batch 20 뒤 새로 실패한 게시물 1개를 seed-data가 2026-11-06-4 회차로 다시 뽑았다(seed 5f733e5). DdgiMNLJLHv(media 16878, PLACE_NOT_EXTRACTED, 11-04 회원 구분표 뒤에 가입한 회원의 공유)는 프랜차이즈 유미카츠의 새 메뉴 홍보 글로 캡션 끝에 구매할 수 있는 매장 12곳을 적었고, 앱은 메뉴 후기를 매장 소개로 보지 않아 장소 없음으로 끝냈다. 정콩이 seed-data 세션에서 적힌 지점을 모두 넣기로 정해서, 카카오에서 찾은 11곳(운영에 있던 개포점 3472와 새 장소 17497~17506)을 넣고 카카오와 네이버에 같은 이름이 없는 오산동점은 뺐다. 같은 순서(확인 부분 먼저 7개 ok, 덤프 둘 `before-batch-20261106T131425Z.sql`, `stage-before-batch-20261106T131425Z.sql`)로 13:16:03 UTC에 넣어 새 장소 10, 있던 장소 1, 게시물 1, 공유 1, 보관 11, 연결 11이 들어갔다. 넣은 뒤 운영에는 실패 게시물 63과 실패 공유 129가 남았는데, 회차를 정한 뒤인 12:48:57 UTC에 16881(DfZXbXmHSDq)이 새로 실패해서 기준 시각까지의 실패 게시물은 62개로 batch 20 뒤와 같다.
- 2026-11-09 V5(`shared_media.deleted_at`)와 V6(`places.opening_hours`, `menus`)이 운영에 들어가서(2026-11-08 10:50:02 UTC) batch SQL을 고쳤다. 회원이 보관함에서 지운 공유는 상태만 성공으로 바꾸고 보관과 연결은 넣지 않으며, `make_batch.py`는 seed 장소의 영업시간과 메뉴를 새 장소에 넣고 운영에 있던 장소는 컬럼이 비어 있을 때만 채운다(`--rollback`이 채운 값을 되돌린다). 두 값을 빼려면 `--skip-place-info`를 준다.
- 2026-11-09 운영 batch 22(정콩 지시, 캠퍼스 ssh): 기준 시각(11-06 12:48:57 UTC) 뒤 새로 실패한 게시물 4개를 seed-data가 2026-11-09 회차로 다시 뽑아 2개를 찾았다(seed 423dcd9). DfHGVs8ygu6(media 16932, PLACE_NOT_MATCHED, 고정 테스터 공유)에는 운영에 있던 서담헌(8067)을 넣었고, 캡션에 적힌 「서담헌 홍대본점」은 카카오 검색 API에 없고 「서담헌」으로만 찾혔다. DfdvkWZvQNv(media 17001, PROCESSING_FAILED, 외부 회원 공유)에는 망원 나들이 영상에 나온 일곱 곳을 넣었고, 캡션의 서울한강버스는 영상에 선착장 이름이 없었지만 정콩 결정으로 한강버스 망원선착장을 더했다. 중국 칭다오 맛집 모음(16976)과 가게 이름을 숨긴 인천 방어회 영상(16979)은 뺐다. 정콩 지시로 영업시간과 메뉴는 넣지 않았다(`--skip-place-info`). 같은 순서(확인 부분 먼저 13개 ok, 덤프 둘 `before-batch-20261109T022046Z.sql`, `stage-before-batch-20261109T022046Z.sql`)로 02:21:30 UTC에 넣어 새 장소 5(17754~17758), 있던 장소 3, 게시물 2, 공유 2, 보관 8, 연결 8이 들어갔고, 넣은 뒤 운영에는 실패 게시물 65와 실패 공유 133이 남았다.
- 2026-11-09 운영 batch 23(정콩 지시, 캠퍼스 ssh): 기준 시각(11-08 16:03:07 UTC) 뒤 새로 실패한 게시물 2개를 seed-data가 2026-11-09-2 회차로 다시 뽑아 1개를 찾았다(seed f9788c2). DfgUMn7JVqQ(media 17025, PLACE_NOT_MATCHED, 회원 구분표를 만든 뒤 가입한 회원의 공유)에는 대전 유성구 「킹랩73」(카카오 792204847, 새 장소 17771)을 넣었고, 킹랩73은 카카오 검색 API에 없고 카카오맵 웹에만 있다. 팀 계정이 공유한 약사 인터뷰(DfWxsvgj71J, media 17011)는 장소 이름이 없어 뺐다. 정콩 지시로 영업시간과 메뉴까지 넣은 첫 batch이고(`--skip-place-info` 없음), seed-data가 정콩 결정대로 카카오맵 상세를 먼저 읽어 일곱 요일 17:00~22:00을 적었으며 메뉴는 카카오맵과 캡션에 없어 비웠다. 같은 순서(확인 부분 먼저 8개 ok, 덤프 둘 `before-batch-20261109T105147Z.sql`, `stage-before-batch-20261109T105147Z.sql`)로 10:52:36 UTC에 넣어 새 장소 1(영업시간 있음), 게시물 1, 공유 1, 보관 1, 연결 1이 들어갔고, 넣은 뒤 운영에는 실패 게시물 66과 실패 공유 134가 남았다.
- 2026-11-09 영업시간과 메뉴만 채우는 도구(정콩 지시): 정콩과 페어가 운영 장소의 빈 영업시간과 메뉴를 반반 나눠 SQL로 먼저 채우기로 했다. `batch/make_place_info.py`가 seed-data 결과 파일(`../seed/zones/_placeinfo/place_info_20261109.json`)의 값을 make_batch와 같은 #610 검사로 다시 보고 `sql/27_fill_place_info.sql`로 batch 하나를 만든다. 확인 부분은 파일의 장소가 운영에 모두 있고 카카오 ID가 같은지 보고 채울 컬럼 수를 찍으며, 넣을 때는 비어 있는 컬럼만 채워 채운 값을 `mg_conv_place_info`에 남긴다. 되돌리기는 batch와 같은 `make_batch.py --rollback <번호>`다. 리허설 DB에서 가짜 장소 5곳으로 넣기, 다시 넣기(0곳), 이미 있던 메뉴 두기, 넣은 뒤 바뀐 영업시간은 두고 나머지만 비우는 되돌리기를 확인했다.
- 2026-11-09 운영 batch 24(정콩 지시, 캠퍼스 ssh): 정콩과 페어가 나눈 우리 몫(place_id 10291~17769, 지우지 않은 추출 성공 공유가 붙은 장소 1,282곳)의 영업시간과 메뉴를 seed-data 결과(seed 144b7bd, 카카오맵 상세 먼저, 빈 칸은 캡션)로 채웠다. `batch/make_place_info.py`가 만든 SQL의 확인 부분 4개가 ok인 것을 본 뒤 덤프 둘(`before-batch-20261109T110519Z.sql`, `stage-before-batch-20261109T110519Z.sql`)을 뜨고 11:09:27 UTC에 넣어, 1,177곳에 영업시간 1,155와 메뉴 940이 들어갔다. 넣기 전에는 1,177곳 모두 두 칸이 비어 있었고, 넣은 뒤 다시 읽은 값은 모두 파일과 같았으며, 운영에서 영업시간이 있는 장소는 2,389곳, 메뉴가 있는 장소는 2,088곳으로 늘었다(페어 몫 포함). seed-data 감사가 게시물에 다른 가게가 붙은 것으로 본 연결 11개는 `70_wrong_places_check.sql` 사본으로 영향(게시물의 장소 11, 연결 11, 회원 6명의 보관 10, 장소가 없어져 실패가 될 게시물 4)을 읽기만 했고, 뺄지는 정콩이 정한다.
- 2026-11-09 잘못 붙은 장소를 옳은 장소로 바꾸는 도구(정콩 결정): seed-data 감사가 게시물에 다른 가게가 붙은 것으로 본 연결을, 정콩이 빼지 말고 옳은 가게로 바꾸라고 정했다. `batch/make_relink.py`가 seed-data가 찾은 옳은 장소 파일로 `sql/72_relink_places.sql` SQL을 만든다. 게시물의 장소는 place_id만 바꿔 순서를 지키고, 옳은 장소가 운영에 없으면 batch처럼 넣는다. 회원 보관은 다른 공유와 이어져 있지 않으면 보관 행의 장소를 바꾸고(update), 이어져 있으면 옳은 장소를 새로 보관해 연결만 옮기며(new), 옳은 장소를 이미 보관했으면 있던 보관으로 옮긴다(merge). 옳은 장소를 못 찾았거나 이미 붙어 있으면 71과 같은 규칙으로 빼고(drop), 장소가 남지 않는 게시물은 공유와 함께 실패(PLACE_NOT_MATCHED)로 바꾼다. 원래 값은 mg_fix_backup에 남는다. 리허설 DB에서 가짜 게시물 다섯 개로 다섯 경우를 모두 돌려 보관, 연결, 상태가 규칙대로 바뀌는 것을 봤고, 같은 파일로 다시 돌리면 짝 확인에서 멈추는 것도 확인했다.
- 2026-11-09 운영 연결 바꾸기 relink_20261109(정콩 지시, 캠퍼스 ssh): seed-data가 연결 11개의 옳은 가게를 카카오에서 찾았고(seed bb8ef97, `../seed/zones/_placeinfo/wrong_links_20261109.json`), 9개는 찾고 2개는 문을 닫은 것으로 봤다. 확인 부분 6개가 ok인 것을 본 뒤 덤프 둘(`before-relink-20261109T113443Z.sql`, `stage-before-relink-20261109T113443Z.sql`)을 뜨고 11:35:48 UTC에 넣었다. 9개는 옳은 장소로 바꿔 새 장소 8곳(17772~17779, 사진은 게시물 표지, 영업시간 8곳과 메뉴 7곳)을 넣었고, 서울반점 칸은 운영에 있던 몽탄(6201)으로 바꿨다. 회원 5명의 보관 8개는 보관 행의 장소를 바꿨고(update), 누데이크(16930)와 우미노식탁(17105) 연결은 빼서 보관 2개와 연결 3개를 지웠다(drop). 장소가 하나뿐이던 CyIGincSOL8은 공유 1건과 함께 실패(PLACE_NOT_MATCHED)로 바뀌어 운영 실패 게시물이 67이 되었다. 원래 값은 mg_fix_backup(fix relink_20261109)에 34행으로 남았고, 넣은 뒤 잘못 붙은 장소와 이어진 연결은 0이었다. 같은 게시물의 용산삼계탕과 용산막창 칸 2개는 정콩 결정으로 다음에 따로 바꾼다.
- 2026-11-09 운영 연결 바꾸기 relink_20261109_2(정콩 지시, 캠퍼스 ssh): 신용산 맛집 목록 게시물 Da-cXW8BegI에 더 잘못 붙은 연결 2개를 seed-data가 찾은 옳은 가게(seed c7635e2, `../seed/zones/_placeinfo/wrong_links_20261109-2.json`)로 바꿨다. 확인 부분 6개가 ok인 것을 본 뒤 덤프 둘(`before-relink-20261109T114028Z.sql`, `stage-before-relink-20261109T114028Z.sql`)을 뜨고 11:41:15 UTC에 넣었다. 「용산삼계탕」 칸의 육수당 신용산역점(17703)은 새 장소 용산삼계탕(17787)으로, 「용산막창」 칸의 용머리식육 신용산2호점(17706)은 운영에 있던 용산막창(3927)으로 바꿨고, 회원 1명의 보관 2개를 옳은 장소로 바꿨다(update). 원래 값은 mg_fix_backup(fix relink_20261109_2)에 5행으로 남았고, 넣은 뒤 잘못 붙은 장소와 이어진 연결은 0이었다.
- 2026-11-09 장소 연결 감사 시작(정콩 지시): 회원 공유에서 앱이 뽑은 성공 게시물 723개의 장소 연결 2,244건을 운영에서 읽기만 해서 `work/link_audit_1109/media.json`(권한 600)으로 seed-data에 넘겼다. 기준은 11:52:47 UTC 조회이고, 그때 마지막 공유는 11:48:24 UTC, media_places.id 최댓값은 34822다(`work/link_audit_1109/checkpoint.json`). 다음 감사는 id가 34822보다 큰 연결만 보면 되고, 잘못 붙은 연결은 seed-data가 옳은 가게를 찾아 오면 `batch/make_relink.py`로 바꾼다.
- 2026-11-09 운영 연결 바꾸기 relink_linkaudit_20261109(정콩 지시, 캠퍼스 ssh): seed-data가 회원 공유 게시물 723개의 연결 2,244건을 감사해(seed e4f4863, `../seed/zones/_linkaudit/`) 맞음 1,516, 잘못 붙음 65, 가를 수 없음 29, 캡션으로 확인 못 함 627, #683 몫 7로 나눴다. 정콩 결정으로 「판단이 갈릴 수 있는 것」 다섯 갈래 16건(`work/link_audit_1109/wrong_links_held.json`)은 빼고 49건을 넣었다. 감사 파일에서 같은 새 장소로 가는 게시물 셋과 그 가운데 둘을 공유한 회원이 나와서 `72_relink_places.sql`을 고친 뒤(38b8af3, 새 장소는 한 번만 넣고 같은 보관은 한 번만 바꾸며 남은 연결이 없는 잘못 붙은 장소 보관만 지움) 리허설로 다시 확인했다. 확인 부분 6개가 ok인 것을 본 뒤 덤프 둘(`before-relink-20261109T124512Z.sql`, `stage-before-relink-20261109T124512Z.sql`)을 뜨고 12:48:05 UTC에 넣었다. 28건은 옳은 장소로 바꿔 새 장소 21곳을 넣고 운영에 있던 장소 5곳의 빈 영업시간과 메뉴를 채웠고, 21건은 연결을 뺐다. 회원 16명의 보관 26개를 옳은 장소로 바꾸고 보관 19개를 지웠으며, 장소가 남지 않은 DfG47Osn0TS와 DfbKlIaAttt는 공유와 함께 실패(PLACE_NOT_MATCHED)가 되어 운영 실패 게시물이 69가 되었다. 원래 값은 mg_fix_backup에 145행으로 남았고, 바뀐 목록은 `work/link_audit_1109/review_20261109.md`에 있다.
- 2026-11-09 캠퍼스 밖에서 넣는 도구(seed-data가 전한 정콩 요청): ssh가 막힐 때 정콩이 AWS 콘솔 Session Manager에 붙여 넣어 돌리도록, `batch/make_ssm_bundle.py`가 고치기 폴더(`work/batch/<fix>/`)의 batch.sql과 preflight.sql을 `batch/ssm_run.sh`(서버에서는 run.sh)와 함께 tar.gz와 base64 덩어리로 묶고 `work/ssm/<이름>/steps.html`(단계마다 복사 버튼)과 steps.txt를 만든다. 서버에서는 덩어리를 붙여 넣고 sha256을 맞춘 뒤 `bash run.sh check`(확인 부분만), `dump`(덤프 둘, `before-fix-<시각>.sql`과 `stage-before-fix-<시각>.sql`), `apply`(덤프가 끝났을 때만) 순서로 돌리고, 출력 전체는 묶음 폴더의 `check-*.txt`와 `apply-*.txt`에 남는다. batch 24 메뉴에 섞인 카카오맵 사진 메뉴판 항목(이름이 「메뉴판」이나 「메뉴」) 5곳은 `batch/make_menu_fix.py`와 `sql/28_fix_place_menus.sql`로 고친다. 지금 메뉴와 batch 기록이 batch가 넣은 값 그대로일 때만 바꾸고, batch 기록(mg_conv_place_info)도 같이 바꿔 batch를 되돌리면 바로잡은 메뉴까지 비우며, 원래 값은 mg_fix_backup에 남고 되돌리기는 `--undo`다. `72_relink_places.sql`의 확인과 결과에는 할 일마다 더한 표를 더했다. 리허설 DB에서 묶음 붙여 넣기부터 넣기까지와 메뉴 되돌리기, batch 되돌리기를 확인했다.
- 2026-11-10 연결 바꾸기에 새로 붙이기를 더했다(정콩 결정, seed 75a10e7): 잘못 붙은 연결을 빼면 장소가 남지 않는 서촌과 성수 게시물에 게시물이 소개한 가게를 붙이도록, `batch/make_relink.py`가 파일의 `adds`(줄마다 shortcode, order, place)를 읽고 `sql/72_relink_places.sql`이 같은 트랜잭션에서 빼기와 붙이기를 함께 한다. 기존 연결을 이번에 모두 빼는 게시물에만 붙이고(assert_add_order), 칸 순서대로 넣어 앱이 보여 주는 id 순서가 칸 순서가 되며, 운영에 없는 장소는 게시물 표지를 사진으로 넣는다. 지우지 않은 성공 공유의 회원마다 보관(없을 때만, 시각은 회원의 마지막 공유)과 공유 연결을 batch(26)처럼 만들고, 붙이는 게시물은 실패로 바꾸지 않는다. 리허설 DB에서 이미 보관한 장소, 두 게시물에 붙는 새 장소, 지운 공유와 실패 공유, 장소가 없는 칸, 다른 연결이 남는 게시물(확인에서 멈춤)을 확인했고, 붙이기가 없는 기존 리허설도 같은 결과였다.
- 2026-11-10 운영 고치기 묶음 fix_20261110(정콩이 캠퍼스 밖에서 Session Manager로 직접 돌림): ssh가 막혀 `batch/make_ssm_bundle.py` 묶음(덩어리 5개)을 붙여 넣고, 세 고치기의 확인 부분 assert가 모두 ok인 것을 본 뒤 덤프 둘(`before-fix-20261109T151437Z.sql`, `stage-before-fix-20261109T151437Z.sql`)을 뜨고 2026-11-09 15:14 UTC 덤프 직후에 넣었다. menufix_20261109는 batch 24 메뉴 5곳(seed b2bd204)을 바로잡고 batch 24 기록도 같이 고쳤으며, 운영 전체에서 「메뉴판」이나 「메뉴」 항목이 있는 장소는 6곳에서 1곳으로 줄었다(남은 1곳은 batch 24 밖의 장소다). relink_photo_20261109는 사진 다시 보기 결과 76건(seed b2bd204)으로 56건을 옳은 장소로 바꾸고(운영에 있던 장소 11, 새 장소 43곳) 20건을 뺐다. 회원 보관 49개를 update하고 21개를 지웠으며, 연결 20개를 지우고 1개를 옮겼고, 장소가 남지 않은 게시물 2개와 게시물의 성공 공유 2건이 PLACE_NOT_MATCHED 실패가 되었다(wrong_links_left 0). relink_add_20261110은 서촌 DdgSjZrkpSP와 성수 DcxtWQ_gRit(seed 75a10e7)의 잘못 붙은 연결 2건을 빼고 소개한 가게를 6칸과 32칸 붙였으며(새 장소 33곳), 지우지 않은 성공 공유 3건으로 보관 69개와 연결 70개를 만들었다(adds_out_of_order 0, add_links_missing 0, 두 게시물은 성공 그대로). 원래 값은 mg_fix_backup의 세 fix 이름에 남고, 출력 전체를 담은 서버 묶음 폴더는 같은 날 정콩이 덤프, 지난 batch SQL 사본과 함께 지웠고, 서버 `~/yeogidam-migration`에는 `my.cnf`만 남았다.
- 2026-11-10 운영 다시 읽기(정콩 지시, 캠퍼스 ssh, 읽기만): fix_20261110의 새 장소 76곳은 relink_photo_20261109가 17841~17883, relink_add_20261110이 17904~17936이고(가운데 20개는 한 번에 여러 행을 넣을 때 MySQL이 미리 잡고 쓰지 않은 번호), 목록을 `work/link_audit_1109/new_places_20261110.tsv`로 seed-data에 넘겼다. 남은 「메뉴판」 장소는 페어 몫 7776 나폴리회관이고, 넓혀 찾은 페어 몫 5267의 「메뉴판 참고」와 안내 문장 같은 메뉴 항목(우리 몫 10곳은 seed-data가 seed e311bc9에 적었고 운영 값과 같음을 확인했으며, 페어 몫은 6136, 7845)을 바로잡을지는 정콩이 정한다. 우리 몫 가운데 relink_add_20261110으로 넣은 17906은 batch 기록이 없어 `make_menu_fix.py`에 지금 메뉴만 견주는 갈래를 더해야 한다. 운영 실패 게시물은 72, 실패 공유는 140이고, seed `rds_failed.tsv` 71개에 없는 하나는 기준 시각 뒤에 새로 실패한 17032(Dfey6zdMnWf)다. 노션 Data Cleansing 5절과 SQL 런북의 실패 게시물 수는 71로 맞췄다.
- 2026-11-10 운영 메뉴 바로잡기 menufix_20261110(정콩 결정, 캠퍼스 ssh): 우리 몫 메뉴 가운데 값 없는 안내 문장(가격 변동, 휴무, 사진 참고 안내, 장소 이름 등)이 들어간 10곳을 seed-data가 바로잡은 값(seed f1dcb7e `../seed/zones/_placeinfo/menu_fixes_20261110.json`)으로 바꿨다. 9곳은 batch 24로 넣은 장소이고, 17906 도틀은 relink_add_20261110으로 넣은 새 장소라 batch 기록이 없어서 `make_menu_fix.py`와 `28_fix_place_menus.sql`에 batch 기록이 없는 장소는 지금 메뉴만 견주는 갈래를 더했다(39a0bfb, 되돌리기는 장소 백업에 남긴 바로잡은 값과 견준다). 리허설에서 기록 여부가 파일과 다를 때 멈추기, 넣기, 다시 넣을 때 멈추기, 되돌리기, 되돌린 뒤 다시 넣기, batch 되돌리기를 확인했다. 확인 부분 5개가 ok인 것을 본 뒤 덤프 둘(`before-fix-20261110T012756Z.sql`, `stage-before-fix-20261110T012756Z.sql`)을 뜨고 01:28:16 UTC에 넣어 장소 10곳과 batch 24 기록 9행을 바꿨다. 6곳은 안내 문장 한 줄이 빠졌고 16421, 17139, 17291, 17333은 메뉴가 비었으며, 다시 읽은 값은 모두 바로잡은 값과 같았다. 원래 값은 mg_fix_backup(fix menufix_20261110)에 19행으로 남았고, 넣은 뒤 운영에서 메뉴가 있는 장소는 2,163곳이다. 덤프 둘은 같은 날 정콩이 지웠다.
- 2026-11-10 운영 batch 25(정콩 지시, 캠퍼스 ssh): 기준 시각(11-09 10:24:44 UTC) 뒤 새로 실패한 게시물 1개를 seed-data가 2026-11-10 회차로 다시 뽑아 찾았다(seed 3add8e1). Dfey6zdMnWf(media 17032, PLACE_NOT_MATCHED, 회원 구분표에 없는 회원의 공유)에는 서울 관악구 샤로수길 「몬키삐루」(카카오 717654020)를 붙였고, 캡션에는 가게 이름이 없어 영상 자막과 간판으로 읽었으며 카카오 검색 API에 없고 카카오맵 웹에만 있다. 몬키삐루는 운영에 이미 있던 장소 8738(10-17 data migration 때 들어온 행)이고 영업시간과 메뉴도 seed 값과 같아서, 장소 값은 바뀌지 않았다. 확인 부분 8개가 ok인 것을 본 뒤 덤프 둘(`before-batch-20261110T020016Z.sql`, `stage-before-batch-20261110T020016Z.sql`)을 뜨고 02:00:40 UTC에 넣어 게시물 1, 게시물의 장소 1, 공유 1, 보관 1, 연결 1이 들어갔다. SQL은 서버에 올리지 않고 ssh 표준 입력으로 넣었다. 넣은 뒤 운영에는 실패 게시물 71과 실패 공유 139가 남았고 실패 목록은 seed `rds_failed.tsv`와 같으며, 새 기준 시각(11-09 16:19:14 UTC) 뒤 새 실패와 batch 10 경우는 0이다. 노션 Data Cleansing 5절과 6절을 맞췄고, 덤프 둘은 같은 날 정콩이 지웠다.
- 2026-11-10 장소 키 V7 대응(overseas-places가 전한 정콩 승인 부탁, 브랜치 `data-migration/places-v7`): Backend가 Flyway V7로 `places`에 `map_provider`, `external_place_id`, `country_code`와 유일 키 `(map_provider, external_place_id)`를 더하고, `kakao_place_id`는 NULL을 허용하다가 다음 contract 버전에서 지운다. 앞으로도 쓰는 템플릿 넷(`26_fill_batch.sql`, `27_fill_place_info.sql`, `28_fix_place_menus.sql`, `72_relink_places.sql`)은 운영 장소를 `map_provider = 'KAKAO' AND external_place_id = <카카오 ID>`로 찾고, 새 장소에는 `'KAKAO'`, 카카오 ID, `'KR'`과 `kakao_place_id`를 함께 넣는다. V7 컬럼이 없는 DB에서는 확인 부분의 `assert_v7_columns`가 쓰기 전에 멈춘다. `user-mail/sql/converted_shares.sql`은 카카오 ID 대신 장소 번호(`place_id`)를 읽는다. 작업 표(`map_place`, `rl_*`, `mg_place_found_at`)와 seed 파일은 그대로 카카오 ID로 잇고, 10-17 본 실행과 10-26 실패 게시물 바꾸기에 쓴 SQL(00~25, 30, 50~71)과 `export_data.py`, `make_image_lists.py`, `rehearsal/`은 다시 돌리지 않아서 옛 스키마 그대로 둔다. 로컬 임시 MySQL 8.4(합성 데이터)에서 V7 전에는 넷 모두 `assert_v7_columns`에서 멈췄고, V7 뒤에는 main 판과 브랜치 판이 batch, 영업시간 채우기, 메뉴 바로잡기, 연결 바꾸기에서 같은 결과(장소, 게시물, 보관, 연결, 작업 표)를 냈다. main 판 27과 28은 구글 장소(`kakao_place_id` NULL)를 가리키는 행을 확인에서 막지 못했고(27은 구글 장소에 메뉴를 넣음), 브랜치 판은 `assert_places`에서 멈췄다. V7은 2026-11-11 12:05:19 UTC 운영에 들어갔고(#720 배포, 운영 `flyway_schema_history` 읽기 전용 확인), 같은 날 브랜치를 main에 합쳤다(bb79e49, fast-forward). contract 버전이 `kakao_place_id`를 지울 때 넣는 컬럼에서도 뺀다.
- 2026-11-11 운영 batch 26(정콩 지시, 캠퍼스 ssh): 기준 시각(11-09 16:19:14 UTC) 뒤 새로 실패한 게시물 7개를 seed-data가 2026-11-11 회차로 다시 뽑아 4개를 찾았다(seed 91d2130). DddxkSnBp6x(media 17051, CONTENT_UNAVAILABLE)에는 운영에 있던 서울 압구정 「그래픽 한강」(카카오 635670528, 장소 18026)을, DfULAgiT60q(17055, PLACE_NOT_MATCHED)에는 강릉 「느린커리」(2026252732, 새 장소 18176)를, DVxrvkSAby5(17062, CONTENT_UNAVAILABLE)에는 명동 「평화」(394814566, 새 장소 18177)를, DfbMHw2mPgM(17140, PLACE_NOT_MATCHED)에는 대전 둔산동 「올리세(OLISE)」(509168638, 새 장소 18178)를 붙였다. 느린커리와 올리세는 카카오 검색 API에 없고 카카오맵 웹에만 있으며, CONTENT_UNAVAILABLE 둘은 로그아웃 상태에서 열리지 않아 seed-data가 로그인한 크롬으로 읽었다. 숙소 이름을 DM으로만 알려 주는 글(17037), 장소 없는 클래식 추천 영상(17069), 2025-10-29에 문을 닫은 CGV 명동역 씨네라이브러리(17056)는 실패로 두었다. V7 판 템플릿으로 넣은 첫 batch이고, 확인 부분 24개가 ok인 것을 본 뒤 덤프 둘(`before-batch-20261111T130637Z.sql`, `stage-before-batch-20261111T130637Z.sql`)을 뜨고 13:06:55 UTC에 넣어 새 장소 3, 게시물 4, 게시물의 장소 4, 공유 5, 보관 3, 연결 5가 들어갔으며, 네 곳 모두 영업시간이, 세 곳에 메뉴가 들어갔다(그래픽 한강은 비어 있던 두 값을 채움). SQL은 ssh 표준 입력으로 넣었다. 넣은 뒤 운영에는 실패 게시물 74와 실패 공유 142가 남았고, 새 기준 시각(11-11 11:58:31 UTC) 뒤 새 실패와 batch 10 경우는 0이다. 17051과 17062는 운영에 표지와 캡션이 없고 새 장소 평화도 사진이 없다. 덤프 둘은 같은 날 정콩이 지웠다.
- 2026-11-11 운영 표지 채우기 cover_20261111(정콩 지시, 캠퍼스 ssh): batch 26으로 성공이 된 DddxkSnBp6x(17051)와 DVxrvkSAby5(17062)는 운영에 표지가 없고 새 장소 18177 평화도 사진이 없어서, seed-data가 로그인한 크롬으로 받은 표지(`../seed/zones/_rdsfailed/media/<shortcode>/cover.jpg`)를 `work/images/instagram/`에 두고 `instagram.jsonl`에 적은 뒤 `prepare_thumbnails.py --only instagram`(360x640 WebP 두 장)과 `upload_thumbnails.py --only instagram --apply`로 올렸다(공개 주소 200, 크기 일치). 확인 6개가 ok인 것을 본 뒤 덤프 둘(`before-fix-20261111T131859Z.sql`, `stage-before-fix-20261111T131859Z.sql`)을 뜨고 13:19:03 UTC에 두 게시물의 `thumbnail_key`와 평화의 `thumbnail_key`, `thumbnail_source`(INSTAGRAM, 17062 표지)를 넣었다(`work/batch/cover_20261111/batch.sql`, 원래 값 NULL은 mg_fix_backup 3행). 두 게시물의 캡션과 작성자는 비어 있는 그대로다. 덤프 둘은 같은 날 정콩이 지웠다.
- 2026-11-11 연결 바꾸기에 칸 순서대로 다시 넣기를 더했다(정콩 결정 「게시물 순서대로」, 연결 감사 2차 seed 77c50d9): 기존 연결을 두고 그 사이에 소개한 가게를 붙여야 하는 목록 게시물을 위해, `batch/make_relink.py`가 파일의 `lists`(게시물마다 칸 position과 칸의 지금 연결 link_id나 붙일 장소 add_kakao_id)에서 붙일 칸이 있는 게시물만 읽어 `rl_order`로 넘긴다. `sql/72_relink_places.sql`은 바꾸기와 빼기를 한 뒤 그 게시물의 연결을 모두 지우고 칸 순서대로 다시 넣어 id 순서가 칸 순서가 되게 하고(앱은 게시물의 장소를 media_places.id 순서로 보여 주며 이 id를 가리키는 표는 없다), 지운 행과 새 행은 mg_fix_backup에 delete와 insert로 남긴다. 장소, 회원 보관, 공유 연결은 그대로이고 붙인 칸의 보관과 연결은 예전처럼 만든다. 확인 부분의 `assert_add_order`는 기존 연결이 남는데 칸 순서가 없는 붙이기를, `assert_list`는 칸의 연결이 그 게시물 것이 아니거나 빼지 않는 연결이나 붙일 장소가 칸에 없거나 같은 장소가 두 칸에 남는 경우를 막고, 쓰기 끝의 `assert_list_order`는 커밋 전에 연결과 순서가 칸과 같은지 본다. 임시 MySQL 8.4(be-release V1~V7, 합성 데이터)에서 사이에 붙이기와 바꾸기, 빼기가 섞인 게시물, 끝에 붙이는 게시물, 연결을 모두 빼고 붙이는 예전 길, 바꾸기만 하는 게시물이 모두 맞게 들어갔고, 칸에서 연결이 빠진 경우, 칸 순서 없이 기존 연결을 남기는 붙이기, 같은 장소가 두 칸에 남는 경우는 쓰기 전에 멈췄다.
- 2026-11-11 운영 연결 바꾸기 relink_linkaudit_20261111(정콩 지시 「지금까지 성공한 사람들 제대로 추출되었는지 seed-data와 일해봐」, 캠퍼스 ssh): 1차 감사 기준(media_places.id 34822) 뒤 앱이 붙인 연결이 있는 EXTRACTED 성공 게시물 96개, 연결 305건을 `work/link_audit_1111/media.json`으로 내보내 seed-data가 감사했다(seed 77c50d9 `../seed/zones/_linkaudit/wrong_links_20261111.json`, 맞음 288, 잘못 붙음 17, 빠진 칸 37 가운데 카카오에서 찾은 27, 가를 수 없음 0). 확인 부분 10개가 ok인 것을 본 뒤 덤프 둘(`before-relink-20261111T133225Z.sql`, `stage-before-relink-20261111T133225Z.sql`)을 뜨고 13:32:29 UTC에 넣었다. 13건은 옳은 가게로 바꿨고(새 장소 18179~18191), 4건은 뺐으며, 빠진 칸 27개를 게시물 12개에 붙였고(새 장소 15곳 18194~18208, 흐흐는 바꾸기와 같은 18188), 이 12개 게시물의 연결은 칸 순서대로 다시 넣었다. 회원 보관은 update 13, delete 4, insert 22이고 공유 연결은 insert 33, delete 7이며, 잘못 붙은 장소가 남은 공유 연결, 칸 순서와 어긋난 칸, 빠진 보관 연결은 모두 0이다. 실패로 바뀐 게시물은 없다(실패 74 그대로). 덤프 둘은 같은 날 정콩이 지웠다. 새 장소 목록은 `work/link_audit_1111/new_places_20261111.tsv`이고, 다음 감사 기준은 2026-11-11 12:11:57 UTC 조회의 media_places.id 35191(같은 폴더 `checkpoint.json`)이며 그 뒤 연결 가운데 mg_fix_backup에 남은 data-migration 연결은 뺀다.
- 2026-11-11 운영 batch 27(정콩 지시 「seed-data와 채우기」, 캠퍼스 ssh): batch 24 뒤 앱이 새로 만든 장소 가운데 지우지 않은 성공 공유가 붙어 있고 영업시간과 메뉴가 모두 비어 있던 185곳(연결 감사 2차에서 바꾸거나 뺄 연결에만 이어진 15곳은 뺌, 목록 `work/place_details_1111/places.json`과 `media.json`)을 seed-data가 카카오맵 상세 먼저, 빈 칸은 캡션으로 뽑았고, batch 24 때 라스트오더 안내를 휴업으로 잘못 읽어 영업시간이 비어 들어간 깅꼬서울(17536)도 정콩 결정으로 한 줄 더했다(seed 781f83d `../seed/zones/_placeinfo/place_info_20261111.json`, 186곳 중 값이 있는 180곳). `batch/make_place_info.py`로 만들어 확인 부분 5개가 ok인 것을 본 뒤 덤프 둘(`before-batch-20261111T134424Z.sql`, `stage-before-batch-20261111T134424Z.sql`)을 뜨고 13:44:27 UTC에 넣었다. 장소 178곳에 영업시간 176과 메뉴 152가 들어갔고 다시 읽은 값은 모두 같았으며, 오늘 연결 고치기에서 이미 채워진 영업시간 2곳과 깅꼬서울 메뉴는 그대로 두었다. 넣은 뒤 운영 전체에 영업시간이 있는 장소는 2,728곳, 메뉴가 있는 장소는 2,364곳이고, batch 24 뒤 새 앱 장소 가운데 둘 다 빈 곳은 카카오맵에도 값이 없는 6곳이다. 되돌리기는 `make_batch.py --rollback 27`이다. 덤프 둘은 같은 날 정콩이 지웠다.
- 2026-11-12 운영 보관 지우기 orphan_saved_20261112(정콩 지시 「게시물과 이어지지 않은 장소는 saved_places에서 지워줘」, ssh): 보관함 장소 탭(`SavedPlaceDao.findAllByMember`)은 saved_places를 모두 보여 주고 게시물 탭(`SharedMediaDao.findLatestSavedMedia`)은 지우지 않은 성공 공유 가운데 장소가 있는 게시물만 보여 줘서, 회원 자신의 보이는 게시물 어디에도 없는 보관 17행이 장소 탭에만 보였다. 정콩 구글 계정의 13행은 2026-08-13 08:04:48 UTC에 옛 Supabase로 공유 없이 한꺼번에 들어간 시험 데이터였고(`work/export/20261017T133605Z/staging.sql`로 확인), 10-17 본 실행이 결정 7대로 Supabase 보관을 그대로 옮기면서 공유 연결 없이 넘어왔다. 나머지 4행은 정콩 카카오 계정의 족발신선생 부산대점(연결 없음), 팀원 계정의 띠용마켓(시드 게시물 DTr-J51EwRc 공유와 이어졌지만 게시물 장소에 없음), 사용성 테스트 계정 둘의 태양옥김빠(DebnmRckoy1 공유와 이어졌지만 게시물에는 서초구 김빠가 붙어 있음)이고, 모두 10-17 전 데이터라 mg_fix_backup 기록이 없었다. 로컬 임시 MySQL 8.4에 합성 데이터를 넣어 지우기와 멈춤 넷을 시험했고, 운영에서 확인 6개가 ok인 것을 본 뒤 덤프 둘(`before-orphan-20261112T050238Z.sql`, `stage-before-orphan-20261112T050238Z.sql`)을 뜨고 05:02:55 UTC에 보관 17행을 지웠다(`work/batch/orphan_saved_20261112/batch.sql`). 폴더 담기는 없었고 공유 연결 3행은 외래 키로 함께 지워졌으며, 원래 행은 mg_fix_backup에 20행(saved_places delete 17, shared_media_saved_places cascade 3)으로 남았다. 지운 뒤 보이는 게시물 어디에도 없는 보관은 0행이다. 공유 연결만 빠지고 보이는 게시물에는 있는 보관 21행(회원 7명)은 대상이 아니라서 그대로 두었다. 덤프 둘은 같은 날 정콩이 지웠다.
- 2026-11-13 운영 배치 작업(정콩 지시 「배치 작업하자」, 캠퍼스 ssh): 정콩이 앞으로 「배치 작업」은 제보 확인, 실패 게시물 다시 채우기, 성공 게시물 장소 연결 감사, 장소 영업시간과 메뉴 채우기 네 가지를 한 번에 하는 일로 정했다. 01:23 UTC 읽기 조회에서 새 제보는 없었고(20건, 번호 26까지, 판정은 11-11과 같음), 기준 시각(2026-11-11 11:58:31.254979 UTC) 뒤 새 실패 게시물 3개, media_places.id 35191 뒤 앱이 붙인 연결이 있는 EXTRACTED 성공 게시물 37개와 연결 86건(Google 장소 3건 포함), 영업시간과 메뉴가 둘 다 빈 KAKAO 장소 74곳(11-11 뒤 앱 장소 57, data-migration이 넣었지만 값을 받지 못한 장소 17)이 나와 `work/link_audit_1113/`과 `work/place_details_1113/`(권한 600)으로 내보냈다. seed-data가 seed 20d39b3으로 실패 3개 가운데 2개를 찾았고(17198 사찰 고양이 영상은 절 이름이 없어 실패로 둠), 연결 86건을 맞음 83, 잘못 붙음 3, 빠진 칸 3으로 가렸으며, 장소 72곳 가운데 42곳의 값을 카카오맵에서 뽑았다. `make_batch.py --round 2026-11-13`, `make_relink.py --fix relink_linkaudit_20261113`, `make_place_info.py`로 만든 세 SQL의 확인 부분이 모두 ok인 것을 본 뒤, 정콩 확인을 받아 덤프 둘(`before-batch-20261113T020928Z.sql`, `stage-before-batch-20261113T020928Z.sql`)을 뜨고 02:09:48 UTC부터 차례로 넣었다(SQL은 ssh 표준 입력).
  - batch 28: DfofRXwpogv(17195)에 광주 비오(276407452, 새 장소 18283)를, DdlSCiQRfjX(17199)에 부산 페넬(394080672, 새 장소 18284)을 붙였다. 두 가게 모두 카카오 검색 API에 없고 카카오맵 웹에만 있으며, 영업시간과 메뉴는 카카오맵 값이다. 공유 2건이 성공이 되었고 보관 2, 연결 2가 생겼다.
  - relink_linkaudit_20261113: 잼앤브레드를 잼앤브레드 브랙퍼스트 바(18285)로, 라라돈까스를 경주 LA돈까스(18286)로 바꾸고, 문을 닫은 카페에 붙은 유원티씨에스를 빼서 DafaxMzEj2T(17171)가 공유 1건과 함께 PLACE_NOT_MATCHED 실패가 되었다. DfPBjxRD0E2(17190)의 3번과 5번 칸, DfjUIk3PXNt(17191)의 2번 칸은 칸 순서대로 다시 넣었다(새 장소 18288~18290). 보관은 update 2, delete 1, insert 3이고 원래 값은 mg_fix_backup 65행이다. Google 장소 연결 3건은 모두 맞았다.
  - batch 29: 장소 42곳에 영업시간 39와 메뉴 34를 채웠다. 둘 다 빈 30곳은 data-migration이 넣은 17곳과 숙소 목록의 펜션 13곳이다.
  - 넣은 뒤 운영 실패 게시물은 76, 실패 공유는 144이고, 새 기준 시각(2026-11-12 15:53:09.749400) 뒤 새 실패와 batch 10 경우는 0이다. 운영 전체에 영업시간이 있는 장소는 2,773곳, 메뉴가 있는 장소는 2,403곳이다. 다음 연결 감사 기준은 media_places.id 35408(`work/link_audit_1113/checkpoint.json`)이고, 새 장소 7곳 목록은 `work/link_audit_1113/new_places_20261113.tsv`다. 덤프 둘은 같은 날 03:44 UTC에 정콩 지시로 지웠다.
- 2026-11-13 운영 두 번째 배치 작업(정콩 지시 「배치 작업 다시 한 번」, 캠퍼스 ssh): 03:45 UTC 읽기 조회에서 새 제보 1건(27번, 팀 계정이 DerP0xXBuxm을 공유하고 1분 뒤 성공한 공유에 남긴 제보, 판정 CHECK_PLACES), 기준 시각(2026-11-12 15:53:09.749400 UTC) 뒤 새 실패 게시물 3개, media_places.id 35408 뒤 앱이 붙인 연결이 있는 EXTRACTED 성공 게시물 23개와 연결 88건(Google 장소 1건 포함), id 18268 뒤 KAKAO 장소 가운데 영업시간이나 메뉴가 빈 65곳(앱 장소 63, 첫 회차 연결 고치기로 넣은 18288과 18289)이 나와 `work/link_audit_1113_2/`와 `work/place_details_1113_2/`(권한 600)로 내보냈다. seed-data가 seed 23771fd로 실패 3개를 모두 장소가 없는 글로 두었고(17229 뉴스 카드, 17230 청년안심주택 모집 안내, 17236 가게 이름 없는 배달 먹방), 연결 88건을 맞음 78, 잘못 붙음 10, 빠진 칸 5(찾음 3)로 가렸으며(제보 27번의 두 연결은 맞음), 장소 57곳 가운데 55곳의 값을 카카오맵에서 뽑았다. `make_relink.py --fix relink_linkaudit_20261113_2`와 `make_place_info.py --name place-info-20261113-2`로 만든 두 SQL의 확인 부분이 모두 ok인 것을 본 뒤, 정콩 확인을 받아 덤프 둘(`before-batch-20261113T044745Z.sql`, `stage-before-batch-20261113T044745Z.sql`)을 뜨고 04:48:00 UTC부터 차례로 넣었다(SQL은 ssh 표준 입력).
  - relink_linkaudit_20261113_2: 선주고을을 성남 낙지고을(18348)로, 보돌미역 파주운정직영점을 보돌미역 화성능동점(18349)으로 바꿨다. 동탄 36곳 목록(Cv1riGgh9Qz)에서 문을 닫은 가게 칸에 다른 지점이나 같은 이름 가게가 붙은 6건과 문을 닫은 Google 장소 뉴욕삼합(연결 35487) 1건, 동탄 백반 목록(DG1sdUMPUZJ)의 제이포레스트 칸에 붙은 서울 IT 업체 1건은 뺐다. seed-data는 Google 연결을 도구가 다루지 못한다고 보고 google_items에만 적었는데, 정콩 결정으로 `work/link_audit_1113_2/wrong_links_20261113-2_with_google.json` 사본에서 items로 옮겨 넣었다(빼기는 장소 제공자와 상관없이 연결 번호로 동작한다). 빠진 칸 장작캠프(18351), 퀸스타운(18352), 동탄곤드레(18313)를 칸 순서대로 다시 넣어 Cv1riGgh9Qz는 27곳, DG1sdUMPUZJ는 11곳이 되었다. 보관은 delete 8, update 2, insert 2이고 원래 값은 mg_fix_backup 111행이며, 실패가 된 게시물은 없다.
  - batch 30: 장소 54곳에 영업시간 53과 메뉴 54를 채웠다. 18313은 바로 앞 연결 고치기가 먼저 채워 그대로 두었고, 18288 레보라호텔 by 아늑과 18289 하녹타케 메뉴는 카카오맵에도 값이 없다.
  - 넣은 뒤 운영 실패 게시물은 80, 실패 공유는 148이다. 새 기준 시각(2026-11-13 03:25:55.981656) 뒤 04:46:05 UTC에 DfovOsHSDL-(17241, PROCESSING_FAILED)이 새로 실패해서 다음 회차 대상이다. 운영 전체에 영업시간이 있는 장소는 2,831곳, 메뉴가 있는 장소는 2,462곳이다. 다음 연결 감사 기준은 media_places.id 35529(`work/link_audit_1113_2/checkpoint.json`)이고, 03:47 내보내기 뒤 앱이 만든 장소 18341~18347은 다음 영업시간과 메뉴 대상이다.
- `40_rollback.sql`은 `25_convert_failed.sql`이 바꾼 행과 이 실행이 넣은 보관과 연결을 되돌린다. `20_apply.sql`이 같은 실행에서 바꾼 C 묶음 게시물과 공유의 상태, 게시물의 장소는 되돌리지 않으므로 실행 전 덤프로 돌린다(batch 7, 8과 같다).

## 2026-10-17 결정 7 사진 보충

- seed-data가 실사용자 공유가 실패한 게시물을 시드 규칙으로 다시 뽑아(`../seed/zones/_usershare/seed_data.json`) 새로 생긴 장소 286곳의 카카오 사진과 표지 2장을 WebP로 더 올렸다. 카카오 대표 사진이 없는 5곳은 게시물 표지를 쓴다.
- 목록은 `work/lists/usershare_kakao_ids.txt`와 `usershare_covers.txt`이고, 받기, 만들기, 올리기는 위 명령을 그대로 썼다. data migration WebP는 모두 23,887장이다.

## 2026-10-15 WebP 결과

- 10월 10일 JPEG와 같은 원본에서 cwebp 품질 75로 23,599장을 만들어 같은 두 폴더에 `.webp` 키로 올렸다. 인스타그램 표지 13,701장(시드 13,342, 실사용자 359), 카카오 장소 사진 9,898장이다.
- 해상도는 JPEG와 모두 같고, 크기는 1,061MB에서 705MB로 34% 줄었다. 표본 240장을 무손실 기준과 비교한 SSIM은 JPEG보다 조금 높았다.
- 변환은 8개 작업자로 6분, 올리기는 5분 남짓 걸렸다. JPEG 23,670개는 지우지 않고 그대로 둔다.

## 2026-10-10 결과

- 2026-10-10 밤 PR #329에 맞춰 객체가 `yeogidam/prod/` 아래로 옮겨졌다. 옮긴 뒤 올린 23,668개를 공개 주소로 모두 확인했다.
- `yeogidam/prod/instagram-thumbnails/`: 13,770장. 시드 표지 13,411장, 인스타그램에서 다시 받은 실사용자 공유 표지 358장, 군자역 온보딩 게시물 표지 1장이다. 지워진 게시물 13개는 받지 못했다. 정정 뒤 시드(seed 커밋 48be49f)의 게시물 13,351개는 모두 표지가 있다.
- `yeogidam/prod/place-thumbnails/`: 9,898장. 밤에 새 시드 장소를 두 번 보충했다(21시 165곳 중 160곳, 22시 40분 60곳 중 58곳, 60곳 중 1곳은 이미 있었음). 대표 사진이 없는 장소 80곳과 panel3가 404인 장소 45곳은 받지 못했고, 404 중 39곳은 seed 정정으로 시드에서 빠졌다. 지금 data migration 대상 9,951곳 중 사진이 없는 85곳은 컷오버 때 처음 연결된 게시물 표지 키로 대신한다.
- 결과 보고서: https://claude.ai/artifact/Cq5SM7ZtjFSdFDBK9DWcmJ
