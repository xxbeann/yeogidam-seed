# 수집 진행 로그

회차마다 한 항목씩 적는다. 계정별 상태는 accounts.csv의 collect_status, collect_range, collected_at, posts_collected, reels_seeded, places_seeded, batch 컬럼에 있다. 결정은 adr-seed-account-collection.md에 적고 여기에는 결과만 적는다.

## 광주 1차 (2026-09-15) 실사용자 공유 이력 계정 4개

대상: mukchaerin__gwangju, 062mag, omazing.gwangju, all.about.gwangju
범위: 메타데이터 24개월(all.about.gwangju는 12개월), 미디어와 적재는 12개월

| 단계 | 수 |
|---|---|
| 피드 게시물(메타데이터) | 3,195 |
| 12개월 안 게시물 | 2,485 |
| 캡션에서 장소가 나온 게시물 | 2,151 |
| 이미지·프레임 판독 게시물 | 53 |
| 고유 장소 후보 | 4,120 |
| 카카오 확정 | 3,134 |
| 감사 대상 / keep / replace / drop | 332 / 151 / 76 / 105 |
| 강한 매칭 표본 | 30건 중 30건 정답 |
| 시드 릴스 | 1,227 (비음식 장소 제외 후) |
| 시드 장소 | 2,004 (광주 1,765, 전남 187, 전북 33, 그 외 19) |
| 연결 | 4,601 |

적재: seed_loader_v10.mjs, PIPELINE_VERSION 10. 검증 SQL 전부 통과. 타 계정이 DOqRxAcEh1e를 공유해 0초에 SEED_HIT 확인.
결정: 대형 모음 게시물 포함, 비음식 제외, 광주 전남 밖 장소 유지.
산출물: seed/zones/gwangju/ (seed_data.json, RUNBOOK.md, REVIEW_recommended.md, data/, media/).
남은 것: tier A 13계정(2차에서 처리), tier B 12계정.

계정별 결과

| handle | 게시물 | 시드 릴스 | 시드 장소 |
|---|---|---|---|
| all.about.gwangju | 1,353 | 410 | 1551 |
| 062mag | 522 | 277 | 366 |
| mukchaerin__gwangju | 561 | 283 | 275 |
| omazing.gwangju | 759 | 257 | 283 |

## 광주 2차 (2026-09-15) tier A 13개 계정

대상: gwangju_food_stop, sugartokiee, bbo.log, jiyoon_foodstory, magazine.gwangju, hyanggu_foodie, gwangju_matzip, roadney_, gwangju_tasty, gwangju_nadri, gwangju._holic, hotgwangju, matmanbolga
범위: 12개월. magazine.gwangju는 최근 12개월 게시물이 0개라 시드가 없다.

| 단계 | 수 |
|---|---|
| 피드 게시물(메타데이터) | 4,617 |
| 12개월 안 게시물 | 4,339 |
| 캡션에서 장소가 나온 게시물 | 3,968 |
| 이미지·프레임 판독 게시물 | 141 |
| 고유 장소 후보 | 3,147 |
| 카카오 확정 | 2,590 (1차 확정 961개는 호출 없이 재사용) |
| 감사 대상 / keep / replace / drop | 138 / 46 / 38 / 43 (교체 대상 못 찾아 드롭 11) |
| 강한 매칭 표본 | 30건 중 30건 정답 |
| 재업로드 중복 제외 | 112 게시물 (gwangju._holic이 같은 광고를 최대 8번 재업로드) |
| 시드 릴스 | 2,766 |
| 시드 장소 | 1,765 (광주 1,463, 전남 249, 전북 33, 그 외 20). 그중 929곳이 1차에 없던 새 장소 |
| 연결 | 3,397 |

모델 배분: 캡션 파싱은 Sonnet 5 에이전트 4개, 품질 표본 대조 220건과 이미지 판독과 감사는 Opus 5.
표본 대조 결과 주요 오류 1.8%로 재파싱은 하지 않고, 상권 힌트 1,125건 채우기와 주소 없는 행사명 제거만 후처리했다.

적재: seed_loader_v10.mjs --zone gwangju --round 02-tierA, PIPELINE_VERSION 10. 드라이런 → 파일럿 3건 → 전량 순서.
스토리지 일시 오류로 장소 1곳과 릴스 1건이 실패했으나 재실행으로 채웠다.
검증: 캐시 2,766, 연결 3,397, reel_places 3,397, 썸네일 전부 스토리지, 장소 연결 없는 캐시 0.
누적: 시드 계정의 v10 캐시 4,103건(군자 110 + 광주 1차 1,227 + tier A 2,766), 운영 장소 3,521곳.

남은 것: tier B 12계정(3차에서 처리), tier C 8계정, tier D 10계정.

## 광주 3차 (2026-09-21) tier B 12개 계정 + 적재완료 17개 계정 첫 증분 갱신

대상: ko.on, minggeurae, gwangjuplanet_, matgwangin, sirudduk_, ggo.rrrr, _gwangju_hot, labongbong___, cocoro.zip, date.in.gwangju, neong_dam_e, chyo.eun (12개월) + 적재완료 17계정(9월 14일 이후 새 게시물)

| 단계 | 수 |
|---|---|
| 피드 게시물(tier B 12개월 + 갱신) | 3,590 + 151 = 3,741 |
| 처리 대상(기시드 제외) | 3,736 |
| 캡션에서 장소가 나온 게시물 | 3,440 |
| 이미지·프레임 판독 게시물 | 65 |
| 고유 장소 후보 | 3,483 |
| 카카오 확정 | 2,722 (1,540개는 이전 확정 재사용) |
| 감사 대상 / keep / replace / drop | 126 / 56 / 37 / 26 (교체 대상 못 찾아 드롭 7) |
| 강한 매칭 표본 | 30건 중 30건 정답 |
| 사용자 검수 | 검토 권장 29곳 확인, 1곳(송정 곱창구이)은 봉선점·송정 본점 두 곳으로 연결 |
| 시드 릴스 | 2,590 (tier B 2,510 + 갱신 80) |
| 시드 장소 | 1,686 (광주 1,408, 전남 244, 전북 26, 그 외 8). 그중 518곳이 새 장소 |
| 연결 | 3,226 |

모델 배분: 캡션 파싱 Sonnet 5 에이전트 4개(서브에이전트 금지 명시), 표본 대조 168건·이미지 판독·감사는 Opus 5.
표본 대조 major 0.6%(1건, 검색 이름에 괄호 수식어). 같은 유형 20건의 괄호를 걷어내고 재조회.
증분 갱신 첫 회: 17계정에서 7일간 새 게시물 151개(예측 주당 136개와 부합), 그중 80건이 시드.
브라우저 채집은 IndexedDB에 계정 단위로 저장하도록 바꿔 페이지 이동에도 결과가 남는다.

적재: seed_loader_v10.mjs --zone gwangju --round 03-tierB-refresh. 드라이런 → 파일럿 3건 → 전량. 메모리 압박으로 세션 감시가 세 번 끊겨 로더를 세션과 분리해(nohup, 힙 512MB) 돌렸고, 스토리지 504 1건은 재실행으로 채웠다.
검증: 캐시 2,590, 연결 3,226, reel_places 3,226, 썸네일 전부 스토리지, 장소 연결 없는 캐시 0, 시드 장소 1,686곳 전부 보관함 저장.
누적: 시드 계정의 v10 캐시 6,693건(군자 110 + 광주 1차 1,227 + tier A 2,766 + 3차 2,590), 시드 고유 장소 3,616곳, 운영 장소 4,112곳.

남은 것: tier C 8계정, tier D 10계정. 다음 증분 갱신은 2026-09-28.

## 4회차 04-gomgom: gwangju__gomgom 신규 + chyo.eun 증분 (2026-09-23 수집·적재)

운영 DB에서 실패한 릴스 2건(DdlL3OuS7Nt gwangju__gomgom, DdkgtPvpaUf chyo.eun)을 보고 그 계정들을 시드에 넣었다. 실패 원인은 Gemini 호출이 클라이언트 마감(PLACE_AI_TIMEOUT_MS 30초)을 넘겨 끊긴 것이고(status null, 정상 호출은 1~1.7초), 재시도 루프와 폴백 제공자가 없어 한 번에 FAILED 로 끝났다. failure_reason 에 타임아웃 코드가 없어 UNKNOWN 으로 기록된다.

| 단계 | 결과 |
|---|---|
| 채집 | gwangju__gomgom 12개월 369개(전체 396개 중), chyo.eun 증분 3개(9/21 이후) |
| 캡션 파싱(Sonnet 5) | relevant 355, 장소 360곳, needs_media 0(두 계정 모두 캡션 끝에 상호·주소 고정 양식) |
| 카카오 확정 | 고유 이름 339 → 289 확정. 감사 대상 1건(아디다스 폐점 세일 임시 매장)은 카카오 미등재로 drop |
| 조립·적재 | 릴스 262 → 적재 261, 스킵 1(DdkgtPvpaUf 는 사용자가 9/23 재공유해 이미 활성 캐시). 장소 249(광주·전남 248, 전북 1), 연결 265. 실패 0 |

검증: gomgom+chyo 시드 캐시 505, 연결 541, 장소 없는 캐시 0, 썸네일 전부 스토리지. 시드 누적 v10 캐시 9,468, 시드 장소 7,067, places 7,510.

남은 것: DdlL3OuS7Nt(포밀, 광주 동구 준법로 31 소금빵집)는 카카오에 아직 등록이 없어 시드에도 못 들어갔다. 운영에서도 같은 이유로 KAKAO_PLACE_NOT_FOUND 가 난다(9/23 재시도 4회 모두). 카카오에 등록되면 다음 증분에서 들어온다.
