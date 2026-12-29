# yeogidam-seed

인스타그램 릴스를 공유하면 소개된 장소를 찾아 저장해 주는 앱 「여기담」의 장소 데이터를 모으고 고치는 저장소입니다.

- **시드**: 지역 맛집 계정의 게시물에서 장소를 미리 찾아 운영 DB에 넣습니다.
- **배치 작업**: 앱이 장소를 찾지 못했거나 잘못 붙인 게시물을 다시 보고 고치며, 비어 있는 영업시간과 메뉴를 채웁니다.

운영 DB에 장소를 넣거나 빈 값을 채울 때마다 batch 번호를 붙여, 언제 무엇을 넣었는지 번호로 찾습니다. 잘못 붙은 장소를 바꾸는 일에는 batch 번호가 없어 회차 기록에만 적습니다.

## 지금 상태

회차가 끝나면 `data-migration/batch/batches.py`가 다시 쓰는 자리라서 손으로 고치지 않습니다.

<!-- 지금 상태: 시작 -->

| 항목 | 값 |
|---|---|
| 마지막 회차 | 2026-12-29 |
| 운영 DB를 읽은 시각 | 2026-12-29 09:10(한국 시각) |
| 마지막 batch | 116 |
| 장소를 찾지 못한 게시물 | 173개([이유](seed/zones/_review/FAILED_POSTS.md)) |

최근 batch 5개입니다. 전체 기록은 [BATCHES.md](data-migration/BATCHES.md)에 있습니다.

| batch | 날짜 | 회차 | 한 일 | 넣은 것 | seed 커밋 |
|---|---|---|---|---|---|
| 116 | 2026-12-29 | 장소 상세(111) | 12/28 회차 뒤 앱이 새로 만든 장소 111곳의 빈 영업시간과 메뉴를 카카오맵 상세 값으로 채웠습니다 | 장소 111(영업시간 109, 메뉴 103) | 2be1b61 |
| 115 | 2026-12-29 | 12/29(2) | 실패 게시물 2개에 장소 2곳을 붙였습니다 | 게시물 2, 장소 2(새 2), 공유 2, 보관 2 | 2be1b61 |
| 114 | 2026-12-28 | 장소 상세(29) | 12/27 회차 뒤 앱이 새로 만든 장소 29곳의 빈 영업시간과 메뉴를 카카오맵 상세 값으로 채웠습니다 | 장소 29(영업시간 29, 메뉴 29) | 1c84677 |
| 113 | 2026-12-28 | 12/28(1) | 12/27 에 실패한 기프트치킨 글(DhRkCH6yruY)에 디스코드 답으로 기프트치킨 본점을 붙였고, 새로 실패한 5개는 실패로 둡니다 | 게시물 1, 장소 1(새 1), 공유 1, 보관 1 | 1c84677 |
| 112 | 2026-12-26 | 장소 상세(20) | 새 장소 20곳의 빈 영업시간과 메뉴를 카카오맵 값으로 채움 | 영업시간 20, 메뉴 4 | be8583d |

<!-- 지금 상태: 끝 -->

## 어디에 무엇이 있나

| 찾는 것 | 위치 |
|---|---|
| batch 전체 기록 | [data-migration/BATCHES.md](data-migration/BATCHES.md) |
| 회차마다 무엇을 보고 어떻게 고쳤는지 | [data-migration/README.md](data-migration/README.md) |
| 장소를 찾지 못한 게시물과 이유 | [FAILED_POSTS.md](seed/zones/_review/FAILED_POSTS.md) |
| 지역별 시드 현황과 할 일 | [seed/STATUS.md](seed/STATUS.md) |
| 시드 폴더 구조와 회차 순서 | [seed/README.md](seed/README.md), [seed/RUNBOOK.md](seed/RUNBOOK.md) |
| 배치 작업 순서 | [data-cleansing 스킬](.claude/skills/data-cleansing/SKILL.md), [작업자용 순서](.claude/skills/data-cleansing/RUNBOOK.md) |
| 장소를 붙이고 빼는 판단 기준 | [decisions.md](.claude/skills/data-cleansing/references/decisions.md) |

## 함께 쓰는 규칙

- 매일 오전 9시에 자동 배치 작업이 `main`을 받아 돌고, 끝나면 `main`에 push합니다. **오전 9시부터 10시까지는 시드 적재, 배치 작업, `main` push를 하지 않습니다.** 같은 시간에 올리면 `round_state.json`, `BATCHES.md`, `README.md`가 충돌해 회차가 멈출 수 있습니다.
- 10시가 지났어도 회차가 아직 돌고 있을 수 있으니, 시작하기 전에 `git pull`을 하고 `python3 data-migration/batch/round_lock.py show`로 확인합니다. 진행 중인 회차가 있으면 끝날 때까지 기다립니다.
- 스킬 문서나 회차 도구를 고치면 `main`에 올리기 전에 새 세션에서 콜드 리뷰를 합니다. 문서만 보고 한 회차가 처음부터 기록까지 그대로 재현되는지 확인합니다. `main`에 올린 내용은 다음 자동 회차부터 바로 쓰입니다.

공개 저장소이므로 회원 정보, 서버 주소, 비밀번호, API 키는 올리지 않습니다.
