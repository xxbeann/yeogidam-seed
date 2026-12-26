# 4단계: 넣기

고치기를 넣기 묶음 하나로 만들어 서버에서 돌린다. ssh 값이 있으면 Claude 가 ssh 로 돌리고, 없으면 작업자가 Session Manager 에 붙여 넣는다. 어느 길이든 덤프, 사진 올리기, 넣기는 작업자가 「넣어」라고 한 뒤에만 한다. 묶음 안의 `run.sh` 가 확인(check), 덤프(dump), 넣기(apply)를 나눠 돌리고, 넣기는 덤프가 끝났고 SQL 에 적힌 사진이 S3 에 모두 있을 때만 돈다.

## 묶음 만들기

연결 감사로 장소가 하나도 남지 않는 게시물이 있으면 묶음보다 먼저 `rds_failed.tsv` 에 더했는지 본다(`phase2b-link-audit.md` 8번). `failedAfter` 는 묶음을 만들 때의 `rds_failed.tsv` 줄 수다.

```
cd data-migration
python3 batch/make_round_bundle.py --round 2026-11-23
open work/ssm/batch_20261123/steps.html
```

- 고치기는 `work/batch/` 에 있는 것만 회차 batch, 표지, 연결 고치기, 영업시간과 메뉴 순서로 넣는다. 순서를 바꾸거나 고르려면 `--fixes` 를 준다(표지는 회차 batch 뒤, 영업시간은 연결 고치기 뒤여야 한다).
- 묶음에는 고치기마다 batch.sql 과 확인 부분, `run.sh`, 넣기 전 영향 조회(`impact.sh`, 붙일 장소가 운영에 있는지와 회원 보관 수 변화), 넣은 뒤 확인(`after.sh`), 표지가 있으면 WebP 와 `upload.sh` 가 들어간다.
- `expect.json` 에 고치기마다 확인 assert 수(`checkAsserts`), 넣은 뒤 운영 실패 게시물 기대값(`failedAfter`, seed `rds_failed.tsv` 의 수), 새 기준 시각이 있다.
- `steps.html` 은 단계마다 복사 버튼이 있는 쪽이다. 덩어리(base64)는 12,000자씩 나뉘어 있다.

## 작업자가 붙여 넣는 순서(steps.html 과 같음)

1. `cd ~/yeogidam-migration && umask 077`
2. 덩어리 1/N … N/N 붙여 넣기
3. 풀고 확인하기: sha256 이 맞아야 `run.sh unpack` 까지 간다.
4. `bash run.sh check && bash impact.sh` → 출력을 Claude 에게 보낸다.
5. Claude 가 맞다고 하고 작업자가 넣기로 정하면: 새 카카오 장소가 있는 회차는 Claude 가 먼저 장소 사진을 올리고(아래 「장소 사진 올리기」), 이어서 표지가 있으면 `bash upload.sh && bash run.sh dump`, 없으면 `bash run.sh dump`.
6. `bash run.sh apply && bash after.sh` → 출력을 Claude 에게 보낸다.

ssh 값이 있으면 2~4번은 붙여 넣기 대신 Claude 가 ssh 로 한다(2026-12-19). 묶음 tgz 를 그대로 보내므로 덩어리를 나누지 않는다. 아래 마지막 두 줄(덤프와 넣기)은 작업자가 확인 숫자를 보고 「넣어」라고 하고 장소 사진을 올린 뒤에만 돌린다. 표지가 있으면 덤프 줄의 `bash run.sh dump` 앞에 `bash upload.sh && ` 를 붙인다.

```
cd data-migration; W=work/ssm/batch_20261219; SHA=$(shasum -a 256 $W/batch_20261219.tgz | cut -c1-64)
python3 batch/remote.py --out $W/unpack.out "set -e; cd ~/yeogidam-migration; umask 077; cat > batch_20261219.tgz; echo '$SHA  batch_20261219.tgz' | sha256sum -c; tar xzf batch_20261219.tgz; cd batch_20261219; bash run.sh unpack" < $W/batch_20261219.tgz
python3 batch/remote.py --out $W/check.out "cd ~/yeogidam-migration/batch_20261219 && bash run.sh check && bash impact.sh" < /dev/null
python3 batch/remote.py --out $W/dump.out "cd ~/yeogidam-migration/batch_20261219 && bash run.sh dump" < /dev/null      # 「넣어」 뒤에만
python3 batch/remote.py --out $W/apply.out "cd ~/yeogidam-migration/batch_20261219 && bash run.sh apply && bash after.sh" < /dev/null
```

ssh 를 쓸 수 없고 작업자가 허락하면 Claude 가 크롬(Claude in Chrome)으로 Session Manager 를 열어 2~4번(덩어리 붙여 넣기, 풀기, check 와 impact)을 칠 수 있고, 5번과 6번(upload, dump, apply)은 작업자가 직접 돌린다. 덩어리는 세 개씩(36,000자 이하) 클립보드로 붙여 넣고, 붙여 넣는 글 끝에 `wc -c < batch_<날짜>.b64` 를 찍는 줄을 함께 넣어 누적 크기와 맞춘다. 여섯 개(72,000자)를 한 번에 넣으면 다 들어가기 전에 다음 명령이 섞이거나 터미널이 멈춘다(2026-11-29, 11-29-2). 작업자와 클립보드를 같이 쓰므로, 덩어리는 `cat > pin.txt <<'ZZEND'` 로 먼저 받고 `echo '<sha256>  pin.txt' | sha256sum -c && bash pin.txt; rm -f pin.txt` 로 sha 가 맞을 때만 돌린다(2026-11-29-2 에 클립보드가 바뀌어 다른 글이 명령으로 한 번 실행됨). 표지가 많으면 묶음이 커지므로(WebP 22장에 덩어리 96개) 넣기 전에 작업자에게 시간을 알린다. 확인에서 멈춰 고치기 하나만 다시 만들었으면 묶음 전체 대신 바뀐 파일(그 `batch-*.sql`, `PREFLIGHT`, `SHA256SUMS`)만 tar.xz 로 올려 묶음 폴더에 풀고 `bash run.sh unpack` 뒤 check 를 다시 돌린다.

## 확인 출력 맞추기(4번)

- 모든 `assert_*: ok` 인지, 수가 `expect.json` 의 `checkAssertsTotal` 과 같은지 센다. `stop` 이나 `ERROR 1242 (Subquery returns more than 1 row)` 는 assert 가 멈춘 것이다.
- 회차 batch: 게시물마다 `checking` 줄과 `deleted_shares`, 장소 확인. 연결 고치기: 짝마다 action(replace, drop), 옳은 장소가 운영에 있는지(correct_place_id)와 새 장소인지(correct_new), 회원 보관 규칙(drop, merge, update) 수, 실패로 바뀌는 게시물 수(`media_to_failed`, 묶음 전에 `rds_failed.tsv` 에 더한 게시물과 같아야 한다. 다르면 더하고 묶음을 다시 만든다). 영업시간과 메뉴: 넣을 칸 수와 이미 값이 있어 두는 칸(`hours_kept`, `menus_kept`, 0 이어야 함).
- 영향 조회: 붙일 장소 가운데 운영에 이미 있는 장소 목록(이름이 seed 의 이름과 같은지 본다. 다르면 카카오에서 이름이 바뀐 같은 가게인지 확인하고 작업자에게 알린다), 실패 게시물의 공유와 회원 수, 회원별 보관 수 변화(최대값), 마지막 batch 번호.
- 읽기 뒤 바뀐 것: 실패 게시물이 그 사이 다시 공유되어 공유 수가 늘었으면 batch 가 그 공유도 함께 성공으로 바꾼다(2026-11-22 17706). 게시물이 그 사이 성공했으면 assert_media 가 멈춘다(그 게시물을 회차에서 빼고 다시 만든다).

맞으면 작업자에게 결론과 숫자(넣을 게시물, 새 장소, 바뀌는 연결, 회원 보관 변화, 넣은 뒤 실패 수)를 보이고 「넣을까요」라고 묻는다. 작업자가 넣으라고 한 뒤에만 5번을 안내한다.

## 장소 사진 올리기(5번 덤프 전)

`expect.json` 의 `placePhotos` 가 0 보다 크면, 작업자가 넣으라고 한 뒤 덤프 전에 노트북에서 올린다.

```
cd data-migration && python3 batch/make_place_photos.py --round <회차> --upload
```

이미 S3 에 있는 키는 덮지 않는다. 끝에 「사진이 모두 있습니다」가 나와야 apply 를 돌린다. `run.sh apply` 도 SQL 에 적힌 장소 사진과 표지를 S3 목록과 맞춰 보고, 하나라도 없으면 없는 키를 찍고 넣지 않는다. 사진만 먼저 볼 때는 묶음 폴더에서 `bash run.sh photos` 를 돌린다.

## 넣기 출력 맞추기(6번)

- 고치기마다 assert 가 모두 ok 이고, 회차 batch 의 요약(places_new, media_converted, shares_converted, saved_new, links_new)과 표지 고치기의 places_get_cover, 연결 고치기의 rows_changed 와 맞춰 보기 표(wrong_still_linked 0, correct_linked, adds_out_of_order 0, wrong_links_left 0), 영업시간의 places_filled 가 seed 결과와 같은지 본다. 영업시간과 메뉴의 hours_kept, menus_kept 는 확인 때 0 이어도, 같은 묶음의 회차 batch 와 연결 고치기가 같은 장소를 먼저 채우면 넣을 때 0 보다 클 수 있다(2026-11-29 29칸, 26칸). not_matching_filled 가 0 이면 된다.
- 새 장소의 사진 출처: 넣은 뒤 확인의 `new_places` 표에서 `thumbnail_source` 별 수를 본다. 카카오 장소의 INSTAGRAM 수는 `make_place_photos.py` 가 「게시물 표지로 남을 곳」으로 찍은 장소 가운데 새로 넣은 수와 같아야 하고, 더 많으면 사진을 받기 전에 SQL 을 만든 것이다. 새 Google 장소는 모두 INSTAGRAM 이다.
- 넣은 뒤 확인: 운영 실패 게시물이 `expect.json` 의 `failedAfter` 와 같고 `failed_media_ids` 가 seed `rds_failed.tsv` 와 같은지, 새 기준 시각 뒤 실패(`failed_after_new_cp`)와 batch 10 경우가 0 인지, 제보 게시물 연결이 검사 결과대로인지, `dup_external` 이 0 인지.
- 맨 끝 `after_json:` 줄을 `work/read/<읽기 폴더>/after.txt` 에 저장한다. 작업자가 화면 끝까지 복사했다고 하면 `python3 batch/decode_read.py --round <회차> --after` 로 저장한다. 이 명령은 클립보드를 UTF-8 로 읽어 `after_json:` 줄만 옮기고, 글자가 깨졌으면 멈춘다. 셸 로캘이 C 이면 `pbpaste > 파일` 이 한글을 ? 로 바꾸고, `make_records.py` 도 그런 파일은 받지 않는다(2026-11-23).

## 멈췄을 때

| 멈춘 곳 | 뜻 | 할 일 |
|---|---|---|
| 풀기의 sha256 FAILED | 덩어리 붙여 넣기가 잘림 | `rm batch_<날짜>.b64` 뒤 덩어리 1부터 다시 |
| check 의 assert stop | 읽기 뒤 운영이 바뀌었거나 seed 와 운영이 다름 | 멈춘 assert 이름으로 원인을 찾는다. 운영에 쓰인 것은 없다 |
| `덤프가 없습니다` | dump 전에 apply 를 돌림 | dump 부터 돌린다 |
| `S3에 없는 사진이 N장` | 장소 사진이나 표지를 올리지 않았거나 일부만 올라감 | 장소 사진은 `make_place_photos.py --round <회차> --upload`, 표지는 `bash upload.sh` 로 올리고 `bash run.sh photos` 로 다시 본다. 운영에 쓰인 것은 없다 |
| `upload.sh` 의 「이미 있는 키」 | 표지가 이미 올라가 있음 | 덮지 않는다. 같은 파일인지(크기) 확인하고 작업자와 정한다 |
| apply 중 한 고치기의 assert stop | 그 고치기는 트랜잭션이 되돌려지고 뒤 고치기는 돌지 않음 | 앞에서 들어간 고치기는 그대로다. 출력으로 어디까지 들어갔는지 정리하고, 남은 고치기만 묶은 새 묶음(`--fixes`)을 만든다. 회차 batch 만 들어갔으면 `make_cover_fix.py --after-batch` 로 표지 고치기 확인을 batch 뒤 기준으로 다시 만들고, 표지를 이미 올렸으면 `make_round_bundle.py --uploaded` 로 WebP 를 빼고 묶는다. 서버의 앞 묶음 폴더는 `<묶음>-part1` 로 옮겨 두고 새 묶음에서 덤프부터 다시 돌린다(2026-11-29-2) |
| 넣은 뒤 확인이 어긋남 | 예상과 다른 결과 | 덤프를 지우지 않고 작업자에게 알린다. 되돌리기는 `exceptions.md` |

## 넣은 뒤

- 넣은 뒤 확인이 맞으면 5단계로 간다. 덤프는 5단계 정리 명령으로 지운다.
- 표지를 올렸으면 노트북에서 공개 주소가 200 인지와 크기가 같은지 본다(`upload_thumbnails.py` 의 `PUBLIC_BASE_URL` 뒤에 키를 붙여 `curl -sI`).
