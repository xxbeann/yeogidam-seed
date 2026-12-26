# 5단계: 기록과 정리

넣은 뒤 확인이 맞으면 기록을 맞추고 서버를 정리한다. 기록이 맞아야 다음 회차(정콩이든 러키든)가 같은 기준값에서 시작한다.

## 1. 확인과 다음 기준값

```
cd data-migration
python3 batch/make_records.py --round 2026-11-23 --after work/read/ex1123/after.txt --write-state
```

- 연결 감사로 실패가 되는 게시물은 묶음을 만들기 전에 이미 `rds_failed.tsv` 에 있어야 한다(`phase2b-link-audit.md` 8번). 「운영에만 [번호]」로 멈추면 빠뜨린 것이니, 더하고 `cd ../seed && python3 scripts/failed_posts.py` 를 돌린 뒤 다시 돌린다.
- 운영 실패 게시물 목록이 seed `rds_failed.tsv` 와 같은지, 새 기준 시각 뒤 실패와 batch 10 경우가 0 인지, 새 batch 가 모두 끝났는지 맞춰 본다. 어긋나면 멈추고(round_state.json 을 고치지 않음) 작업자에게 알린다.
- `work/read/<읽기 폴더>/records.md` 에 노션에 옮길 글과 다음 기준값을 쓴다.
- `--write-state` 면 `batch/round_state.json` 의 다음 장소 id, 제보 id, 마지막 batch 번호, 실패 수, 감사와 장소 채우기 차수를 고치고 회차 잠금을 푼다. 실패 기준 시각과 연결 감사 기준은 2단계에서 seed 파일이 이미 옮겼다.

## 2. 노션

웹에 공개된 페이지다. 회원 이름과 번호, 서버 주소를 쓰지 않는다. 고칠 곳은 넷이다.

| 페이지 | 블록 | 고칠 것 |
|---|---|---|
| Data Cleansing(page `40a7402e-d9eb-8095-bb4f-d69d2fc49874`) 5절 | 인용(`e35e99ca` 로 시작) | 「<날짜> 배치 작업 뒤 실패 게시물은 N개이고, …」 |
| 같은 5절 | 기준 시각 문단(`97e25644`) | 기준 시각(코드 서식 글자), 「<날짜> 회차」 두 곳, batch 번호, 실패 수, 한국 시각 |
| 같은 5절 | 쿼리 코드(`71f4ce52`) | HAVING 줄의 기준 시각 |
| 같은 페이지 6절 | batch 기록 표(`fe88610c`) | 새 batch 마다 한 줄(batch, 날짜, 회차, 내용, 수, seed) |
| SQL 런북(page `4047402e-d9eb-808e-ab6b-c27956702378`) 2절 | 코드 블록 둘(「쿼리 결과 N개」가 든 블록) | 「쿼리 결과 N개」, 「결과가 N개보다 증가했다면」의 N |

`records.md` 가 새 글을 그대로 만든다. 6절 표의 「내용」 칸은 도구가 「새로 실패한 7개 가운데 2개에 장소 21곳을 붙였고, …」 꼴로 채우고 `[게시물 설명을 덧붙입니다]` 자리를 남기니, 찾은 게시물 설명(「서울 아지트 카페 20곳 영상과 강릉 수미골 글에」처럼)을 넣어 다듬는다. batch 없이 실패로만 둔 회차는 6절 표에 줄을 더하지 않고 5절과 SQL 런북만 고친다.

### 작업자가 고칠 때

`RUNBOOK.md` 5장 순서대로 작업자가 노션 화면에서 고친다. Claude 는 `records.md` 의 글을 보여 주고, 다 고친 뒤 공개 사이트를 읽어 맞는지 확인한다.

### Claude 가 고칠 때(작업자가 직접 맡긴 경우만)

Claude in Chrome 으로 노션을 열고, 화면 입력 대신 노션 내부 API 를 페이지 안 JavaScript 로 부른다. 지켜야 할 것:

- 노션 탭에 키 입력(`cmd+a`, `Return` 등)을 보내지 않는다. 2026-10-01 숨은 탭에서 보낸 키가 블록 81개를 지운 일이 있다.
- 쓰기 전에 고칠 블록을 `syncRecordValues` 로 읽고, 바꿀 글자가 그 블록에 정확히 한 번 있는지 확인한 뒤 바꾼다. 서식 있는 문장은 title 배열의 조각만 바꿔 서식을 지킨다. 블록 값은 `recordMap.block[id].value.value` 로 한 겹 더 감싸여 올 수 있다.
- 쓰기는 `POST /api/v3/saveTransactionsFanout`(헤더 `x-notion-active-user-header` 에 `notion_user_id` 쿠키 값, `x-notion-space-id` 에 페이지 space_id)로 `{pointer: {table: 'block', id, spaceId}, path: ['properties', 'title'], command: 'set', args: 새 title 배열}` 을 보낸다.
- 표 새 줄은 `table_row` 블록을 `command: 'set'`, `path: []` 로 만들고(`properties` 의 `col0`~`col5`, `parent_id` 는 표 블록, `alive: true`), 표 블록의 `content` 에 `listAfter`(after 는 마지막 줄 id)로 잇는다. 표 칸은 문단과 다른 트랜잭션으로 보낸다.
- 쓴 뒤 다시 읽어 글자와 표 줄 수, 페이지 블록 수가 맞는지 보고 탭을 닫는다. SQL 코드 블록을 그대로 찍으면 브라우저 도구 출력 필터가 `=` 때문에 막으니 확인용으로 찍을 때만 `=` 를 다른 글자로 바꾼다.
- 거절되거나 막히면 다른 방법으로 우회하지 않고 작업자에게 `records.md` 를 주어 손으로 고치게 한다.

## 3. seed 기록

2단계에서 회차 결과를 커밋했으니, 넣은 뒤에는 운영 반영 사실을 더한다.

- 세 zone README(`_rdsfailed`, `_linkaudit`, `_placeinfo`)의 이번 회차 절 끝에 「운영 반영」 한 단락: 넣은 시각(UTC), batch 와 고치기 이름, 새 장소 번호, 넣은 뒤 실패 수, 기록 커밋.
- `seed/STATUS.md`, `seed/TODO.md` 의 이번 회차 「- [ ]」 를 「- [x]」 로 바꾸고 반영 사실을 붙인다.
- 새 장소 목록: 5번 정리 명령(`cleanup.txt`)이 앞에서 읽기 때 최대 장소 id 뒤의 장소를 읽는다. 그 출력 가운데 seed 의 장소 ID 와 맞는 줄(읽기 뒤 앱이 만든 장소는 뺌)을 `zones/_rdsfailed/new_places_<날짜>.tsv`, `zones/_linkaudit/new_places_<날짜>.tsv` 에 `place_id, map_provider, external_place_id, name, shortcode, made_by` 칸으로 적는다.

## 4. data-migration 기록

- `data-migration/README.md` 의 마지막 회차 기록 다음(「`40_rollback.sql`은 …」 줄 앞)에 이번 회차 기록을 지난 회차와 같은 꼴로 더한다: 지시와 접속 방법, 읽기 시각과 네 목록 수, seed 결과와 커밋, 만든 고치기와 묶음, 확인 수와 덤프 이름, 넣은 시각, batch 와 고치기별 결과, 넣은 뒤 숫자와 다음 기준값, 노션 고친 것, 정리.
- `data-migration/CLAUDE.md` 의 회차 줄 목록에 한 줄을 더한다.
- `batch/round_state.json` 과 두 문서를 한 커밋으로 올린다. 메시지 본보기: `docs: 11-23 배치 작업으로 <요약>을 운영에 넣었다고 적는다`.

## 5. 서버 정리

넣은 뒤 확인이 맞으면 덤프와 읽기 폴더, 묶음 파일을 지우는 명령(`work/ssm/<묶음>/cleanup.txt`)을 작업자에게 준다. 이름이 바뀐 장소 고치기처럼 묶음이 더 있었으면 그 묶음의 덤프(`<묶음>/dump.txt`)와 파일도 명령에 더한다. 명령 끝의 `ls -la` 에 `my.cnf` 와 `mkcnf.sh` 만 남아야 한다. 두 파일은 지우지 않는다.

노트북의 `seed/zones/_rdsfailed/media/` 와 `seed/zones/_linkaudit/media/` 는 넣은 뒤 확인이 맞은 다음에 지워도 된다. 그 전에는 지우지 않는다. `make_cover_fix.py` 가 `_rdsfailed/media` 의 첫 화면을 읽고, 연결 감사가 `_linkaudit/media` 를 읽는다.

## 6. 알리기

작업자에게 줄 글(정콩께 보낼 요약, 본보기):

> 11-23 배치 작업을 넣었습니다. 새 실패 게시물 7개 가운데 2개에 장소 21곳을 붙였고(batch 53), 성공 게시물 검사로 연결 10건을 고치고 빠진 칸 9곳을 붙였으며, 장소 74곳에 영업시간과 메뉴를 채웠습니다(batch 54). 넣은 뒤 운영 실패 게시물은 86개로 seed 목록과 같습니다. 노션과 README 를 고쳤고 서버 덤프는 지웠습니다. 다음 회차는 제보 29번, 장소 id 19717, 연결 id 37513 뒤부터 봅니다.
