# 5단계: 기록과 정리

넣은 뒤 확인이 맞으면 기록을 맞추고 서버를 정리한다. 기록이 맞아야 다음 회차(정콩이든 러키든)가 같은 기준값에서 시작한다.

## 1. 확인과 다음 기준값

```
cd data-migration
python3 batch/make_records.py --round 2026-11-23 --after work/read/ex1123/after.txt --write-state
```

- 연결 감사로 실패가 되는 게시물은 묶음을 만들기 전에 이미 `rds_failed.tsv` 에 있어야 한다(`phase2b-link-audit.md` 8번). 「운영에만 [번호]」로 멈추면 빠뜨린 것이니, 더하고 `cd ../seed && python3 scripts/failed_posts.py` 를 돌린 뒤 다시 돌린다.
- 운영 실패 게시물 목록이 seed `rds_failed.tsv` 와 같은지, 새 기준 시각 뒤 실패와 batch 10 경우가 0 인지, 새 batch 가 모두 끝났는지 맞춰 본다. 어긋나면 멈추고(round_state.json 을 고치지 않음) 작업자에게 알린다.
- `work/read/<읽기 폴더>/records.md` 에 README 기록에 쓸 사실, 새 batch 줄, 다음 기준값을 쓴다. 회차 기록은 `data-migration/README.md` 에만 남기고 노션은 고치지 않는다(2026-12-27 정콩).
- `--write-state` 면 `batch/round_state.json` 의 다음 장소 id, 제보 id, 마지막 batch 번호, 실패 수, 감사와 장소 채우기 차수를 고치고 회차 잠금을 푼다. `data-migration/BATCHES.md` 에 새 batch 줄을 더하고 루트 `README.md` 의 「지금 상태」도 다시 쓴다(`batch/batches.py`). 실패 기준 시각과 연결 감사 기준은 2단계에서 seed 파일이 이미 옮겼다.

넣을 것이 없던 회차는 `--after` 대신 `--nothing-applied` 를 준다(`exceptions.md` 「넣을 것이 없을 때」).

## 2. seed 기록

2단계에서 회차 결과를 커밋했으니, 넣은 뒤에는 운영 반영 사실을 더한다.

- 세 zone README(`_rdsfailed`, `_linkaudit`, `_placeinfo`)의 이번 회차 절 끝에 「운영 반영」 한 단락: 넣은 시각(UTC), batch 와 고치기 이름, 새 장소 번호, 넣은 뒤 실패 수, 기록 커밋.
- `seed/STATUS.md`, `seed/TODO.md` 의 이번 회차 「- [ ]」 를 「- [x]」 로 바꾸고 반영 사실을 붙인다.
- 새 장소 목록: 4번 정리 명령(`cleanup.txt`)이 앞에서 읽기 때 최대 장소 id 뒤의 장소를 읽는다. 그 출력 가운데 seed 의 장소 ID 와 맞는 줄(읽기 뒤 앱이 만든 장소는 뺌)을 `zones/_rdsfailed/new_places_<날짜>.tsv`, `zones/_linkaudit/new_places_<날짜>.tsv` 에 `place_id, map_provider, external_place_id, name, shortcode, made_by` 칸으로 적는다.

## 3. data-migration 기록

- `data-migration/README.md` 의 마지막 회차 기록 다음(「`40_rollback.sql`은 …」 줄 앞)에 이번 회차 기록을 지난 회차와 같은 꼴로 더한다: 지시와 접속 방법, 읽기 시각과 네 목록 수, seed 결과와 커밋, 만든 고치기와 묶음, 확인 수와 덤프 이름, 넣은 시각, batch 와 고치기별 결과, 넣은 뒤 숫자와 다음 기준값, 정리. batch 번호와 수는 `records.md` 의 새 batch 줄을 보고 적는다.
- `data-migration/CLAUDE.md` 의 회차 줄 목록에 한 줄을 더한다.
- `BATCHES.md` 의 새 줄에 게시물 설명을 덧붙이고 싶으면 그 줄을 고친 뒤 `python3 batch/batches.py` 를 한 번 돌린다. 루트 `README.md` 의 「지금 상태」는 손으로 고치지 않는다.
- `batch/round_state.json`, `BATCHES.md`, 루트 `README.md` 와 위 두 문서를 한 커밋으로 올린다. 메시지 본보기: `docs: 11-23 배치 작업으로 <요약>을 운영에 넣었다고 적는다`.

## 4. 서버 정리

넣은 뒤 확인이 맞으면 덤프와 읽기 폴더, 묶음 파일을 지우는 명령(`work/ssm/<묶음>/cleanup.txt`)을 작업자에게 준다. 이름이 바뀐 장소 고치기처럼 묶음이 더 있었으면 그 묶음의 덤프(`<묶음>/dump.txt`)와 파일도 명령에 더한다. 명령 끝의 `ls -la` 에 `my.cnf` 와 `mkcnf.sh` 만 남아야 한다. 두 파일은 지우지 않는다.

노트북의 `seed/zones/_rdsfailed/media/` 와 `seed/zones/_linkaudit/media/` 는 넣은 뒤 확인이 맞은 다음에 지워도 된다. 그 전에는 지우지 않는다. `make_cover_fix.py` 가 `_rdsfailed/media` 의 첫 화면을 읽고, 연결 감사가 `_linkaudit/media` 를 읽는다.

## 5. 알리기

작업자에게 줄 글(정콩께 보낼 요약, 본보기):

> 11-23 배치 작업을 넣었습니다. 새 실패 게시물 7개 가운데 2개에 장소 21곳을 붙였고(batch 53), 성공 게시물 검사로 연결 10건을 고치고 빠진 칸 9곳을 붙였으며, 장소 74곳에 영업시간과 메뉴를 채웠습니다(batch 54). 넣은 뒤 운영 실패 게시물은 86개로 seed 목록과 같습니다. README 에 기록했고 서버 덤프는 지웠습니다. 다음 회차는 제보 29번, 장소 id 19717, 연결 id 37513 뒤부터 봅니다.
