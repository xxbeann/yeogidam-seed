# 2차 시드(추천이 겹친 계정 55개, 최근 30일) 진행 상태

`seed/RUNBOOK.md` 의 0~8단계를 그대로 따른다(2026-12-25 사용자 지시 「런북대로, 하던 대로」). 감사는 런북보다 엄격하게 한다(같은 날 사용자 지시 「운영 데이터라 감사가 철저해야 한다, 높은 모델과 effort 를 써도 된다」). 런북보다 느슨한 기준은 만들지 않는다. 다른 점은 사용자가 정한 하나뿐이다: 식당과 카페만이 아니라 모든 장소를 넣는다(PARSE_GUIDE 5번과 `food_only` 를 쓰지 않음). 지역이 전국이라 zone 의 중심 좌표 대신 게시물 주소와 지역 낱말로 찾는다.

먼저 읽을 것: `RUNBOOK.md`, `SEED_CRITERIA.md`, `PARSE_GUIDE.md`, `.claude/skills/data-cleansing/references/` 의 phase2a 와 decisions, 메모리 「카카오 장소 번호 찾는 순서」.

| 런북 단계 | 할 일 | 상태 |
|---|---|---|
| 0 준비 | `rounds/reco-1224/round.json`(accounts, collected_at, loaded_at 은 커밋하는 날) | 끝(2026-12-25) |
| 1 채집 | 55계정, 2026-11-24 0시부터 4,292개 | 끝 |
| 2 청크와 캡션 파싱 | 70묶음, 표지 받기, `scripts/reco_check.py all` 오류 0 | 끝 |
| 3 표본 대조 | 묶음마다 4건, Opus(`SAMPLE.md`, `data/sample_out_N.json`) | 끝 |
| 3 이미지 판독 | 목록 이미지를 Opus 가 직접 읽음(`data/parsed_media/`) | 끝 |
| 3 해외 글 | 빼지 않고 Google 장소로 붙인다(2026-12-25 사용자 지시로 고침) | 끝(2026-12-25) |
| 3 20곳 넘는 글 | 장소가 20곳 넘는 글을 눈으로 확인 | 끝(2026-12-25) |
| 4 확정 | 카카오 API, 카카오맵 웹(화면, `SCREEN.md`), 네이버는 확인용 | 끝 |
| 4 감사 1차 | 자동 확정까지 글 단위로 전수(`AUDIT.md`, Opus effort high, `reco_audit_batches.py`, `data/audit/out_NNN.json`). 묶음마다 틀린 칸을 섞어 잡는 비율을 잰다(`~/.cache/yeogidam-reco/score.py all`, 감사에게 알리지 않음) | 000~021 끝(4,238칸, 맞음 3,674, 바꿈 297, 뺌 189, 섞은 칸 78/78 잡음, 자동 확정의 진짜 오류 83). 화면 검색을 기다리는 글 745개는 `reco_resolve.py` → `reco_merge_screen.py` → `reco_audit_batches.py --all` 뒤에 감사 |
| 4 감사 2차 | `AUDIT2.md`, `reco_audit2.py`, Fable effort high, 1차 판정 없이 다시 봄(`data/audit2/out_NNN.json`). `reco_adjudicate.py` 가 합쳐 `data/final.json` 을 쓰고, 엇갈린 칸은 본 세션이 정해 `data/final_overrides.json` 에 적음 | 첫 차례 끝(917칸, 무작위 153칸에서 다르게 본 칸 0, 엇갈린 110칸 정함). 4,238칸 중 장소 4,137. 남은 글 745개는 화면 검색 뒤 같은 순서로 한 번 더 |
| 4 상세 확인 | `scripts/reco_details.py`(2초 간격)로 없어진 장소, 휴업과 폐업과 이전, 옮긴 주소를 거르고 영업시간과 메뉴를 채움(`data/details.jsonl`) | 끝 |
| 5 재업로드 | 캡션 앞 200자와 표지가 같은 글은 가장 오래된 것만(`find_dups.py` 규칙) | 끝(2026-12-25) |
| 5 폐업 | `zones/*/data/closed_place_ids.json` 의 장소는 붙이지 않음 | 끝(2026-12-25) |
| 5 조립과 검토 | `rounds/reco-1224/seed_data.json`, 검토 권장 목록을 사용자가 확인 | 끝(2026-12-25) |
| 5 적재 전 점검 | 위치 태그 거리 300m, 캡션 주소 거리 300m, 목록 칸 수, 무작위 20개 원본 대조 비율 | 끝(2026-12-25) |
| 6 적재 | 커밋하고 올린 뒤 data-migration 에 알림, 보충 실행 숫자를 사용자가 확인 | 운영 반영 끝(2026-12-26 03:21 KST, batch 106, 새 게시물 3,006, 새 장소 5,382, 연결 9,107, 바뀐 회원 행 0) |
| 8 기록 | accounts.csv, round.json, collection-log.md, `python3 scripts/status.py` | 끝(2026-12-25) |

- 뺀 글: 던킨 매장 330곳(DgWw7NDh6tg), 제주 공영주차장 178곳(DgMzhZdB12_)은 2026-12-25 사용자 결정.
- 카카오 API 와 카카오맵 웹에 없는 국내 장소는 Google 장소로 붙인다(앱 2.x 와 같음). 네이버에만 있으면 비워 둔다.
- 사용량은 서브에이전트를 부르기 전마다 확인하고, 5시간 한도 90% 나 주간 95% 에서 멈춘다.
- ADR 탭의 수집 숫자는 고쳤다(4,292개). 운영에 넣으면 판정일과 상태(「장소 확인 단계」)를 고친다.
- 화면 검색과 합치기 모두 끝(2026-12-25 05:35). 지금부터 `reco_resolve.py` 를 돌리면 `resolved.json` 이 덮이므로 돌리지 않는다(돌렸으면 `reco_merge_screen.py` 를 다시 돌린다).
- 남은 글 1차 감사: 묶음 022~042(글 746, 칸 4,729, 새로 섞은 칸 17개, 025, 026, 027, 030, 032~036, 039 에만 있음. 모자라서 2차의 무작위 비율을 12%로 올림)를 Opus effort high 에이전트에 하나씩 맡김. 사용자가 「남은 글 감사까지 쭉 진행해」라고 허락함(2026-12-25). 어느 묶음이 남았는지는 `ls data/audit/out_0*.json` 로 본다.
- 1차가 끝나면: `python3 scripts/reco_check_audit.py all`, `~/.cache/yeogidam-reco/score.py all`(놓친 섞은 칸이 있는 묶음은 다시 감사), `data/audit/missing_*.json` 의 빠진 가게를 확인해 더하기, `reco_audit2.py`(카카오 키 필요) → Fable effort high 로 `AUDIT2.md` → `reco_adjudicate.py` → `adjudicate.json` 의 엇갈린 칸을 정해 `final_overrides.json` 에 적기.
- 그 뒤: 새 장소 상세 읽기, 폐업 목록 대조, 회차 폴더 `rounds/reco-1224` 조립, 위치 태그와 주소 거리 점검, 무작위 20개 원본 대조, 최종 숫자를 사용자에게 보이고 운영 반영을 묻기.
- 상세 읽기(`detail_ids_all.txt`)는 뒤에서 도는 중이고, 끊기면 같은 명령으로 이어서 돈다. 2,662곳까지 폐업 0.
- 5시간 한도와 주간 한도는 묶음을 맡기기 전에 확인한다(05:32 에 5%, 63%).
- 남은 글 순서: `reco_resolve.py --workers 10` → `reco_merge_screen.py` → `reco_audit_batches.py --all` → 1차 감사(Opus high, `missing_NNN.json` 도 모음) → `~/.cache/yeogidam-reco/score.py all` → `reco_audit2.py` → 2차 감사(Fable high) → `reco_adjudicate.py` → 엇갈린 칸 정하기.
- 넣는 날 전에 끝난 행사 글은 뺀다(행사 글의 기준은 아래 「행사 글 기준」). 스키장 개장 글은 스키장 등록으로 붙인다.
- 상세 읽기: 새로 고른 장소는 `detail_ids_2.txt` 로 만들어 이어 읽는다(`reco_details.py`).
- 사용자 요청(2026-12-25): 감사(1차, 2차, 엇갈린 칸)가 끝나면 최종 게시물 수와 장소 수를 보고한다. 받은 글 4,292개에서 줄어든 단계, 새로 늘어나는 장소와 이미 시드에 있는 장소, 비운 칸 수를 함께 적고, 운영 반영은 숫자를 본 사용자에게 묻는다.
- 행사 글 기준(정해짐): decisions.md 2026-11-09 사용자 결정대로, 행사 이름이 적힌 칸은 카카오에 같은 행사가 있으면 그 행사를 붙이고 없으면 열리는 곳 본체를 붙인다. 장소 이름(DDP, 광화문, 석촌호수)이 적힌 칸은 장소를 붙인다. 합칠 때 같은 행사는 모든 글에서 같은 번호로 맞춘다: 2026 광화문 마켓 382215473, 서울라이트 광화문 382327531, 2026 서울빛초롱축제 672786381, 서울라이트 DDP 2026 겨울 2023337616, 로맨틱 한강 크리스마스 마켓 1673945989. 000~021 에서 후보가 없어 광화문광장이나 청계천으로 붙인 행사 칸도 바꾼다.
- 남은 글 1차 감사 끝(4,729칸: 맞음 2,977, 바꿈 1,058, 뺌 677, 섞은 칸 17개 중 16개, 놓친 하나는 잘못 섞은 마량진항, 036 의 3개는 단서를 봐서 셈에서 뺌). 빠진 곳 8곳은 `data/extra_places.json`. 표지만 있던 글 314개의 안쪽 사진과 시트를 받음.
- 2차 감사 묶음 011~028(18묶음)을 Fable effort high 에 하나씩 맡긴다(`AUDIT2.md`, 결과 `data/audit2/out_NNN.json`). 끝나면 `python3 scripts/reco_adjudicate.py` → 엇갈린 칸 정하기 → 행사 번호 맞추기 → 최종 수 보고.
- 2차 정리 때 정한 것(본 세션): 붕어빵 글의 홈런1등로또와 행운부동산(DgZRPGKo7t7)은 비움, 잠실 롯데타운 팝업과 칸쵸 탐정하우스는 월드파크 1101819611, 양은이네 영등포타임스퀘어(DgSBgyAzcd5:9) 1116481399, 귀산 요트(DhDBcZxR8s2:1)와 속초 시외버스터미널(Dg9PZ5iI3Bo:0)과 숙소 고요, 꿀잠(DgXXOKwGpLP)은 비움, 1100고지 라면(Dg_4E86E3LM:5) 306284155, 시골집(DhCaX2SSnTc:82) 15639253, 그때그집(:55) 16342722, 서울빛초롱축제(DgNG-2Ej0Aw:0) 672786381, 용산 아이파크몰 7990380, 신세계백화점 강남점 22386977, 터틀힙(Dgo4PcbI2XA:18)은 세 지점 모두(PARSE_GUIDE 12번).
- **지금 상태(2026-12-26)**: 운영 반영까지 끝났다. 판정은 2027-01-25 부터 외부 공유 1,000건이 넘으면 한다. 아래는 넣기 전 기록이다.
- 넣기 전 상태(2026-12-25 저녁): 해외 글, 앱 기준으로 되살린 글, 카카오에 없던 국내 칸의 Google 장소까지 넣은 최종 조립이 끝났다. 게시물 3,008(국내 2,806, 해외 77, 되살린 글 125), 카카오 장소 6,645, Google 장소 346(해외 286, 국내 60), 연결 9,109, `reco_ledger.py` 빈틈 0, 새로 더한 글 45개의 원본 대조까지 끝(`data/final_check/out_new_0~2.json`). 사용자에게 최종 수를 보고했고 검토 권장 17곳도 확인을 마쳤다(4곳 바꿈). 사용자가 커밋과 올리기, data-migration 드라이런, 이어서 운영 반영까지 허락했다(2026-12-25). 12월 28일 뒤에 넣으면 `reco_build.py <적재일>` 로 다시 조립한다(27일까지인 행사 글 28개가 빠진다).
  - 되살린 칸의 자료: 뽑은 칸 `data/app_cells.json`(344), 뺀 글과 까닭 `data/app_drop.json`, 카카오맵 웹에서 찾은 칸 `data/app_extra.json`, 비운 까닭 `data/app_blank.json`, 두 감사 `data/google/app_out_0~4.json`(Opus)과 `app_out2_0~4.json`(Fable), 엇갈린 칸을 정한 것 `data/google/overrides.json`, 거리와 도시의 한국어 이름 `data/google/names.json`.
  - 기준(본 세션이 정함, 최종 보고 때 사용자에게 알림): 끝난 할인 행사 때문에 지점을 나열한 글(애슐리 DgTtOxTQUCX, DgTtPXFAMfl, DgUI0KDmdFC, 롯데리아 DghR1ygFCBg)과 끝난 행사에 참여한 지점 목록은 뺀다. 안 끝난 행사의 지점 목록은 모두 넣는다. 할인이 끝났어도 매장을 들러 보여 주거나 이름과 자리로 소개했으면 넣는다. 아파트 청약, 지하철 지연, 인파 소식, 공항 인터뷰의 배경은 뺀다.
  - 해외 도시: 2026-11-19 결정(「도시나 현 같은 넓은 지역도 게시물이 소개했으면 붙인다」)대로 도시를 소개한 글(DgjIi_coySx, DgewpykFXwv, DghR1oFo8oP, Dg9z6RcsUzr, Dgo3PUZI2YQ, DgHQoxvI4c1)을 되살리고 DgPAHHeo4C- 에 나고야, DgmPnIUI9ug 에 나가사키를 더했다.
- 다시 조립할 때: `reco_adjudicate.py` → `reco_event_periods.py` → `reco_build.py <적재일>` → `reco_prechecks.py` → `reco_round_files.py <커밋하는 날>` → `reco_review.py`(카카오 키 필요).
