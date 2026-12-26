# 3단계: SQL 만들기

seed 단계 결과로 운영에 넣을 고치기를 만든다. 고치기마다 `data-migration/work/batch/<이름>/` 에 `batch.sql`(넣기), `preflight.sql`(넣기 전 확인, 운영은 읽기만)이 생긴다. 모두 `data-migration/` 에서 돌린다. 같은 seed 파일이면 같은 SQL 이 나온다(2026-11-22 회차로 확인, batch 메모의 날짜만 돌린 날을 따른다).

`make_batch.py`, `make_relink.py`, `make_place_info.py` 는 서버에 바로 붙여 넣을 명령(base64 한 줄과 mysql)도 찍지만, 이 흐름에서는 쓰지 않는다. 고치기는 4단계 넣기 묶음 하나로 함께 넣는다.

| 고치기 | 언제 | 명령 | 이름 |
|---|---|---|---|
| 회차 batch | 실패 게시물에 장소를 찾았을 때 | `python3 batch/make_batch.py --round <회차>` | `work/batch/<회차>/` |
| 장소 사진 | 회차 batch 나 연결 고치기에 카카오 장소가 있을 때(맨 먼저) | `python3 batch/make_place_photos.py --round <회차>` | `work/thumbs/yeogidam/prod/place-thumbnails/` |
| Google 장소 값 | 회차 batch 나 연결 고치기에 Google 장소가 있을 때(먼저) | `python3 batch/fetch_google_places.py --file <seed 사본> --out work/failed_<꼬리표>/google_places.json` | `work/failed_<꼬리표>/google_places.json` |
| 표지 고치기 | 운영에 표지가 없던 게시물을 성공시킬 때 | `python3 batch/make_cover_fix.py --round <회차>` | `work/batch/cover_<날짜>/` |
| 캡션 되돌리기 | 운영 캡션이 인스타 로그인 안내 문구로 저장된 게시물이 있을 때(표지 고치기 뒤) | `python3 batch/make_meta_fix.py --round <회차>` | `work/batch/meta_<날짜>/` |
| 연결 고치기 | 검사에서 바꿀 연결이나 빠진 칸이 있을 때 | `python3 batch/make_relink.py --file ../seed/zones/_linkaudit/wrong_links_<날짜>.json --fix relink_linkaudit_<날짜>` | `work/batch/relink_linkaudit_<날짜>/` |
| 영업시간과 메뉴 | 값이 있는 장소가 있을 때 | `python3 batch/make_place_info.py --file ../seed/zones/_placeinfo/place_info_<날짜>.json --name place-info-<날짜>` | `work/batch/place-info-<날짜>/` |

날짜 이름은 같은 날 두 번째 회차면 `relink_linkaudit_<날짜>_2`, `place-info-<날짜>-2`, `cover_<날짜>_2`, seed 파일은 `wrong_links_<날짜>-2.json`, `place_info_<날짜>_2.json` 이다(`roundlib.py` 의 이름 규칙).

## 회차 batch

- `make_batch.py --round` 는 `seed/zones/_rdsfailed/seed_data.json` 에서 그 회차 reel 을 골라 `sql/26_fill_batch.sql` 로 batch 하나를 만든다. 찍히는 게시물과 장소 이름이 seed 단계 결과와 같은지 본다.
- 새 장소는 운영에 없을 때만 넣고(사진은 아래 「장소 사진」 순서), 운영에 있던 장소는 영업시간과 메뉴가 비어 있을 때만 채운다. 게시물과 공유를 성공으로 바꾸고 공유한 회원의 보관과 연결을 넣는다. 운영의 캡션과 작성자가 비어 있으면 seed 값으로 채우며, 캡션은 앱이 저장하는 꼴(`계정 on Instagram: "본문"`)로 감싼다. 예전에 지운 장소를 다시 쓰면 옛 기록을 빼고 새로 적는다. 원래 값은 작업용 DB(`yeogidam_migration`)의 mg_conv_* 표에 남아 `--rollback N` 으로 되돌릴 수 있다.
- 확인 부분(preflight.sql)은 `make_round_bundle.py` 가 batch.sql 앞부분(`CREATE TABLE IF NOT EXISTS mg_conv_media` 줄 앞까지)으로 만든다.

## 장소 사진

장소 사진은 앱(PlaceThumbnailService)과 같은 순서로 정한다(2026-12-26 정콩 결정).

1. 운영에 저장된 사진: 운영에 이미 있는 장소는 사진을 바꾸지 않는다.
2. 카카오 대표 사진: 새 카카오 장소는 대표 사진을 쓴다(`thumbnail_source` 는 KAKAO).
3. 게시물 표지: 대표 사진이 없거나, 받지 못했거나, 긴 변이 400px 보다 짧으면 게시물 표지를 쓴다(INSTAGRAM). 새 Google 장소는 늘 게시물 표지를 쓴다.

- `make_batch.py` 와 `make_relink.py` 보다 먼저 `python3 batch/make_place_photos.py --round <회차>` 를 돌린다. 회차의 새 카카오 장소 사진을 받아 WebP 로 줄이고, 사진을 쓸 곳 수와 표지로 남을 곳을 찍는다. 순서를 바꾸면 새 장소가 모두 게시물 표지로 들어간다.
- 받은 사진 가운데 WebP 가 없는 것이 있으면 이번에 새로 받은 것이 없어도 다시 줄인다. 「WebP로 바꾸지 못한 곳」이 나오면 원인(cwebp 가 없음, 깨진 파일)을 고치고 같은 명령을 다시 돌린 뒤 SQL 을 만든다.
- 사진 주소는 받아 둔 카카오맵 상세(seed 의 `data/panel3/`, 회차 작업 폴더의 `kakao_raw/`)에서 읽고, 없으면 상세를 2초 간격으로 읽는다. 받지 못한 곳(fail)은 한 번 더 돌린다.
- 3단계에서는 S3 에 올리지 않는다. 4단계에서 작업자가 넣으라고 한 뒤 `--upload` 로 올린다.
- 표지 고치기(`make_cover_fix.py`)는 사진이 빈 새 장소에만 표지를 쓰므로, 카카오 대표 사진이 들어간 장소는 건드리지 않는다.
- 노트북에서 ssh 를 쓸 수 없는 회차는 사진을 S3 에 올릴 수 없다. `make_batch.py` 와 `make_relink.py` 두 명령 모두 `PLACE_PHOTOS=off python3 batch/make_batch.py …` 처럼 앞에 붙여 게시물 표지로 넣고, 정콩에게 알린다. 사진 키가 든 SQL 을 이미 만들었으면 두 고치기를 다시 만들고 넣기 묶음(`make_round_bundle.py`)도 다시 만든다.

## Google 장소

- 실패 게시물에 Google 장소가 있으면 `seed_data.json` 맨 위 `google_places` 가운데 이번 회차 것만 골라 `work/failed_<꼬리표>/seed_google_round.json` 으로 둔다. 파일은 `{"google_places": [...]}` 꼴이고, 목록에는 `seed_data.json` 의 항목을 그대로 옮긴다. `python3 batch/fetch_google_places.py --file work/failed_<꼬리표>/seed_google_round.json --out work/failed_<꼬리표>/google_places.json` 으로 Places API 값을 받고, `make_batch.py --round <회차> --google work/failed_<꼬리표>/google_places.json` 으로 넘긴다.
- 운영 앱과 분당 한도를 나눠 쓰므로 스크립트가 1.4초에 한 번만 부르고, 429 가 나오면 65초 쉬었다 다시 부른다(`rules.md` 「외부 서비스」).
- 카카오 장소와 Google 장소가 섞인 게시물은 seed 의 `place_order` 순서대로 들어간다.
- 연결 고치기에 `correct_google` 이 있으면 `python3 batch/fetch_google_places.py --file ../seed/zones/_linkaudit/wrong_links_<날짜>.json --out work/link_audit_<꼬리표>/google_places.json` 으로 값을 받아 `make_relink.py --google` 로 넘긴다.
- 키 `GOOGLE_PLACES_API_KEY` 는 `data-migration/local.env` 에서 스크립트가 읽고, 값은 찍지 않는다.

## 표지 고치기

- `make_cover_fix.py` 는 `work/failed_<꼬리표>/failed.json` 에서 운영 표지가 없던 게시물(`hasThumbnail` false) 가운데 이번 회차에 성공하는 게시물을 고른다. seed 가 받은 첫 화면(`seed/zones/_rdsfailed/media/<code>/cover.jpg` 나 `slide_00.jpg`)을 `prepare_thumbnails.py --only instagram` 으로 긴 변 640px WebP 로 만들고(시드에도 있는 게시물은 시드 원본을 먼저 쓰고, 원본을 지웠으면 이번에 받은 첫 화면으로 만든다), 넣기 묶음에 들어갈 `upload.sh` 와 SQL 을 쓴다.
- SQL 은 회차 batch 뒤에 돌아 게시물 `thumbnail_key` 를 넣고, 같은 게시물에 붙은 장소 가운데 이번 batch 가 새로 넣었고 사진이 없는 장소에도 그 표지(INSTAGRAM)를 쓴다. 두 게시물에 함께 붙은 새 장소는 media_id 가 작은 게시물의 표지를 쓴다(2026-11-29-2 에 기본 키 중복으로 멈춘 뒤 고침). 운영에 있던 장소의 사진은 그대로 둔다. 원래 값은 mg_fix_backup 에 남는다.
- 표지를 미리 S3 에 올리지 않는다. 넣기 단계에서 작업자가 덤프 직전에 `bash upload.sh` 로 올린다.

## 캡션 되돌리기(2026-11-29-2)

- 운영 서버가 인스타 일반 게시물 페이지에서 로그인 페이지로 돌려지면 앱이 로그인 안내 문구(「Instagram을 다시 방문…」)를 캡션으로 저장하고 작성자를 비우며 릴스 표지를 못 받는다. 1단계 `build_exports.py` 가 그런 게시물이 있을 때만 `work/read/<읽기 폴더>/login_caption.tsv`(media_id, shortcode, thumb N/T)를 쓰고, seed 단계에 원본 캡션과 작성자와 첫 화면을 `work/seedwork/<회차>/meta_restore.json` 으로 받는다(원문 캡션은 seed 커밋에 넣지 않는다).
- `make_meta_fix.py` 는 캡션이 아직 로그인 문구인 행만 앱이 저장하는 꼴로 감싼 원본 캡션으로 바꾸고, 표지 고치기(`cover_<날짜>/files.json`)가 맡지 않은 표지 없는 게시물에 표지를 넣으며(`upload-meta.sh`), 원래 값은 mg_fix_backup 에 남긴다. `make_cover_fix.py` 를 먼저 돌린다.

## 연결 고치기와 영업시간

- `make_relink.py` 는 잘못 붙은 연결을 옳은 장소로 바꾸거나 빼고(공유한 회원의 보관과 연결도 함께 옮기거나 합침), 빠진 칸을 칸 순서대로 다시 넣는다. 장소가 하나도 남지 않는 게시물은 실패로 바뀐다(확인 부분이 미리 보여 준다).
- `make_place_info.py` 는 비어 있는 컬럼에만 넣고, 넣은 값을 batch 기록(mg_conv_place_info)에 남긴다.
- 두 도구 모두 찍는 수(짝, 칸, 장소, 영업시간, 메뉴)가 seed 단계 결과와 같은지 본다.

## 손으로 쓴 SQL 을 시험할 때

도구가 만든 SQL 은 지난 회차들로 검증되어 있다. 예외 고치기처럼 손으로 SQL 을 쓰면 로컬 임시 MySQL 에 Flyway V 파일(`2026-Yeogidam/Backend/src/main/resources/db/migration/V*.sql`)과 작업용 표, 시험 행을 넣고 돌려 assert 와 결과를 본다. Docker 가 멈춰 있으면 Homebrew `mysql@8.0` 의 mysqld 를 작업 폴더에 `--initialize-insecure` 로 만들고 `--socket=mysql.sock --port=3399` 로 띄운 뒤, 끝나면 pid 로 끄고 데이터 폴더를 지운다. 운영 데이터는 넣지 않는다.
