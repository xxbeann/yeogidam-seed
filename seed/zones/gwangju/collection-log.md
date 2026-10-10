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

## 5회차 05-refresh-1006: 적재완료 29개 계정 증분 갱신 (2026-10-06 수집, 적재)

| 단계 | 결과 |
|---|---|
| 채집 | 29계정, 9/21(gomgom, chyo.eun 은 9/23) 이후 게시물 503개, 처리 대상 479개. chyo.eun 이 chyo.eun_ 으로 개명해 새 이름으로 채집했고 accounts.csv 와 data/posts 파일 이름도 바꿨다 |
| 파싱 | 처음으로 별도 세션에서 진행(cloud/refresh-1006 브랜치). relevant 370, 캡션 장소 584, needs_media 8건 판독으로 94곳. 표본 대조 수정 1건 |
| 로컬 판단 | 전국 고속도로 휴게소 모음(DdoXhjVARqg, 88곳)은 권역 밖이라 제외 |
| 카카오 확정 | 이름 469 중 388 확정 |
| 감사 | 18건(keep 12, replace 1, drop 5), 직접 판정 |
| 조립 | 릴스 247, 장소 265(신규 48), 연결 351. 검토 권장 2곳(요아정 서구점, 지씨디커피 지산점) 모두 맞음 |

적재(2026-10-06 16:47~): 드라이런 통과 후 전체, 완료 247, 실패 0. 검증 SQL 은 부산 3회차와 합쳐 캐시 335, 연결 558, 장소 없는 캐시 0, 시드 썸네일 전부 스토리지. 시드 누적 v10 캐시 9,803.

## 6회차 06-tierCD: tier C, D 남은 계정 12개 백필 (2026-10-06 수집, 적재)

| 단계 | 결과 |
|---|---|
| 채집 | 남은 18계정을 12개월(2025-10-06 이후) 기준으로 채집. 6계정(park_spoon, its_gwangju, foodie_heaven_062, high_tech_tasty_road, hani.pick, mook.dda)은 12개월 안에 게시물이 없어 휴면제외. 12계정 게시물 2,068개 |
| 파싱 | claude.ai/code 클라우드 세션에서 진행(cloud/gwangju-06 브랜치, 환경 네트워크 Full, 설정 스크립트로 ffmpeg 설치). relevant 2,001, 캡션 장소 2,847, 위치 태그 6. 표본 대조 수정 5건, 후처리 힌트 151건, 모음 재판정 12건. needs_media 51건 판독으로 211곳(high 203), 내려받기 실패 0 |
| 로컬 확인 | 청크 23개 순서 일치, 형식 오류 0, 무작위 10건 대조 이상 없음. 전국 벚꽃 명소 105곳 모음(DVfoqprEZdz)은 권역 밖이라 제외 |
| 카카오 확정 | 이름 2,234 중 1,752 확정 |
| 감사 | 80건(keep 36, replace 12, drop 32), 직접 판정. drop 은 대부분 캡션 지점과 다른 지점이 잡힌 경우 |
| 조립 | 릴스 1,506, 장소 1,299(신규 356), 연결 1,953. 검토 권장 14곳 |

검토: 검토 권장 14곳을 정콩이가 확인해 이상 없음. 검토 완료 ID 기록 후 md 삭제(05-refresh-1006 의 2곳도 함께 기록).
적재(2026-10-06 19:04~20:45): 드라이런 1,506 통과 후 전체. 완료 1,503, 실패 3(fetch failed). 재실행으로 2건을 넣었고, 남은 DUadlGtj8rU 는 reels 행만 들어가고 응답이 끊겨 캐시 없이 남아 있었다. 로더에 2b 단계(이번 회차 시드 릴스 중 캐시 없는 행을 마저 채움)를 추가해 채웠다.
검증 SQL: 캐시 1,506, 연결 1,953, 장소 없는 캐시 0, 캐시 없는 시드 릴스 0, 시드 썸네일 전부 스토리지. 시드 누적 v10 캐시 11,309, 시드 장소 7,529.

## 2026-10-09 바로잡음: 행운분식 지점

`kakao_resolved.json`의 "행운분식" 키가 광주 남구 서동 지점(842510749)으로 확정되어 있었는데, 같은 기록의 주소와 힌트는 "나주시 중앙동 50-1", "전남 나주"였다. 이 키로 확정된 게시물 11건 중 파싱 기록에 나주 주소나 나주 힌트가 있는 8건(DQvpI89D4ta, DSZiPVhj0Ml, DYYzhPPDzTS, DYYziAvgk2Z, DUFniCPkfkW, DTl4xYqkrQz, DXyZ7rMS3A5, DPxX8UZgRF6)을 나주 지점(1444276767)으로 바꿨다. 광주 분식집 목록 게시물 2건(DXyJX9eAVRs, DXyJZOnDIRF)과 구례 힌트 게시물 1건(DWSuvqvj8NH)은 남구가 맞을 수 있어 그대로 두었다. 고친 파일은 `kakao_resolved.json`(picked와 method만 manual_fix로)과 01-shared, 03-tierB-refresh, 06-tierCD 회차의 `reel_places.csv`, `seed_data.json`, `places.csv`(01과 06 회차에 나주 장소 추가)다. 운영 DB는 `reel_extraction_places`와 `reel_places`의 해당 8건을 나주 장소로 바꿔야 하며, 시드 계정 행만 있고 실사용자 행은 없다. 골든셋 채점(2026-Yeogidam `Backend/eval`)에서 드러났다.

2026-10-10에 남겨 둔 3건을 다시 확인했다. 구례 여행 게시물 DWSuvqvj8NH는 캡션의 "들릴곳" 아래에 "행운분식 (사라다빵)"이 있고 위치 태그도 구례라 구례읍 지점(1848582878)으로 바꿨다(06-tierCD의 `reel_places.csv`, `seed_data.json`, `places.csv`). 광주 데이트 215가지 카드 2건(DXyJX9eAVRs, DXyJZOnDIRF)은 카드에 주소가 없고 광주 안에 행운분식이 남구 서동(842510749, 분식)과 북구 말바우점(1727627461, 제과) 둘이라, 카드의 칸 이름 "분식맛집"과 카카오 분류를 기준으로 남구 서동점에 그대로 두고 파싱 기록의 hint에 "남구"를 적었다(근거는 약하다). 01-shared와 03-tierB-refresh의 남구 행에 남아 있던 source_address "나주시 중앙동 50-1"은 비웠다. 운영 DB의 DWSuvqvj8NH 연결(reel_extraction_places, reel_places)은 구례 장소를 새로 넣고 바꿔야 하며 시드 계정 행만 있다. 이 사고를 계기로 장소 확정 키를 "검색 이름 | 지역"으로 나눴고(ADR 결정 8), `kakao_resolved.json`의 행운분식은 지역 없는 키(남구로 되돌림), 나주, 구례, 남구, 북구의 다섯 키로 정리했다.


## 2026-10-10 바로잡음: 옛 이름 키의 지역 어긋남

ADR 결정 8(키를 "이름 | 지역"으로 나눔) 이전에 이름만으로 확정한 줄을 점검했다. `scripts/region_mismatch.py`가 파싱 기록의 캡션 주소(없으면 시, 군, 구 힌트)와 확정 장소 주소의 시, 군, 구가 다른 줄을 뽑았고(상권 이름 "OO지구"와 도로명, 번지가 같은 행정구역 개편 건은 제외), "이름 + 그 지역"으로 카카오를 다시 찾은 후보를 붙여 Opus 서브에이전트가 묶음마다 판정했다.

| 항목 | 값 |
|---|---|
| 어긋난 옛 키, 판정 묶음 | 426개, 476묶음 |
| 판정 | replace 189, drop 216, keep 35, unsure 36 |
| 반영에서 뺀 게시물 | 같은 게시물의 다른 가게 주소가 붙은 경우 2건, 후보 좌표를 못 찾은 판정 3건 |
| 운영 DB(시드 계정 행만) | 교체 305건, 연결 제거 329건, 장소가 다 빠져 cacheable=false 로 내린 캐시 259건, 새로 넣은 장소 62곳(썸네일 없음) |
| 실사용자 행 | 고친 캐시를 재사용한 실사용자 릴스 0건은 건드리지 않음 |

판정, 반영 목록, 운영 DB 변경 전후 기록은 `data/region_audit/`(decisions_*, changes.json, db_fix_log.json)에 있고, 사람이 다시 볼 unsure 36묶음은 `data/region_audit/unsure.json`에 모았다.

### 2026-10-10 후속: 카카오맵 웹으로 되살리기, 보류 재판정, 음식점 아닌 교체 정리

- 되살리기: 연결을 뺀 묶음을 카카오맵 웹 검색(`scripts/kakaomap_web_candidates.py`, 검색 API 에 없는 새 가게 포함)으로 다시 찾고 서브에이전트가 판정했다. 찾음 76묶음 중 음식점이 아닌 11묶음은 뺐고, 게시물 151개에 연결을 되살렸다(재사용을 다시 켠 캐시 130건, 새 장소 44곳). 반영은 `scripts/apply_web_recovery.py`, `scripts/add_place_links.mjs`.
- 음식점 아닌 교체 정리: 앞선 정정에서 교체한 장소가 음식점이 아닌 연결 6건(만화카페, 방탈출카페, 산 등)은 시드 규칙에 따라 뺐다(재사용을 끈 캐시 2건).
- 보류 재판정: 서브에이전트가 `scripts/kakaomap_web.py`로 검색과 상세 조회를 해서 replace 17, split 2, drop 1, keep 3, human 13로 정했다. 운영 DB 반영은 교체 18, 제거 1, 새 장소 9곳(`scripts/apply_unsure_review.py`, `fix_place_links.mjs --changes unsure_changes.json`). 남은 human 13건은 `zones/_review/HUMAN_REVIEW.md`에 있다.
- 새 장소 썸네일은 모두 게시물 대표 이미지로 채웠다(`scripts/fill_place_thumbs.mjs`).
- 폐업 처리: 데이지더비스트로 일곡점(12670025)은 게시물 DY-6QCEAbhv 가 영업 종료를 알렸는데 카카오에는 아직 영업 중으로 남아 있어, `data/closed_place_ids.json`에 넣고 `build_seed.py`가 다음 회차부터 붙이지 않게 했다. 03-tierB-refresh 의 그 게시물 연결을 빼고 운영 DB 도 연결을 지웠다(재사용을 끈 캐시 1건, `data/region_audit/closed_fix_log.json`).
- 2차 되살리기: 1차에서 찾지 못한 140묶음을 캡션 주소(도로명과 번지, 동과 지번)와 줄인 이름으로 카카오맵 웹에서 다시 찾고(`scripts/kakaomap_web_candidates2.py`) 서브에이전트가 판정했다(match 52, split 2, 음식점 아님 12, 없음 71, 보류 3). 운영 DB 에는 게시물 100개의 연결을 되살리고, 옛 장소가 음식점이 아니라 처음부터 장소가 안 붙었던 게시물 8개에 새 장소를 덧붙였다(재사용을 다시 켠 캐시 79건, 새 장소 25곳). DSW2pMuEhZA 는 같은 게시물의 파이프라인 캐시가 이미 재사용 중이라 유일 인덱스(reel_extractions_active_cache_key)에 걸려 시드 캐시의 재사용을 다시 켜지 못했다. "이름 | 지역" 키 41개를 새 장소로 확정했다. 반영은 `apply_web_recovery.py --prefix web2`, `add_place_links.mjs --changes web2_changes.json`(기록 `web2_fix_log.json`).
- 1차 보충: 1차 match 묶음 가운데 반영에서 빠졌던 게시물 2개(돌곱1991 서구직영점)를 덧붙였다(`web_extra_fix_log.json`).
- 여러 지점 게시물: 한 게시물이 같은 이름의 여러 지점을 소개하면 시드에는 연결이 하나뿐이라, 지역 묶음마다 내린 정정이 그 연결 하나를 두고 겹쳐 첫 묶음만 반영되었다. 옛 장소가 맞던 언급의 지점과 두 번째 묶음의 지점 14곳을 게시물 10개에 덧붙였다(`scripts/fix_multi_branch.py`, `multi_fix_log.json`). 돌곱1991 전 지점 게시물 2개, 스시바다 세 지점 게시물 2개, 소미담, 룸즈에이, 무두, 행복한빵집, 네이비소셜클럽, 라이드올스테이카페클럽이다.
- 새 장소 40곳(광주, 부산, 서울 합계)의 썸네일은 게시물 대표 이미지로 채웠다.
- 골든셋 검증 반영: 골든셋 40건을 인스타 원본과 카카오맵 웹으로 검증한 결과(2026-Yeogidam `Backend/eval/golden/verification-20261010.md`)를 받아 카카오맵 웹과 캡션으로 다시 확인하고 게시물 10개에 반영했다. 잘못 붙은 장소는 바꾸기 3(김금자숯불갈비 양산점, 커프커프하우스 동명점, 코모레비 동명동)과 빼기 3(전남대 후문 붕어빵 노점에 붙은 담양 참붕어빵, 피부과 광고에 붙은 진월애진곰탕, 카카오에서 사라진 소쿱 수완점)이고, 게시물이 소개하는데 빠져 있던 장소 19곳(강진 예향, 목림, 해오름식당, 담양 대나무국수, 기차여행 코스의 뚜쥬루 빵돌가마점, 성심당 본점, 카페파밀리에 등)을 덧붙였다. 장소가 다 빠진 캐시 2건은 재사용을 껐다. 반영은 `scripts/apply_manual_fixes.py --spec golden_fixes.json`, `fix_place_links.mjs --changes golden_changes.json`, `add_place_links.mjs --changes golden_add_changes.json`. 이름 키(`kakao_resolved.json`)는 다른 게시물도 쓰므로 고치지 않았다.
- 2차 보류 재판정(이미지): 보류 3묶음 가운데 커피창고(목포 유달제면소 옆 커피창고로, 520387007)를 붙였고, 돈명당은 캡션 주소에 다른 가게만 있어 없음으로, 신안왕새우직판장은 사람 확인으로 남겼다(`zones/_review/HUMAN_REVIEW.md`).
- 사람 판정 이미지 확인(2026-10-10): 사람 판정으로 남긴 광주 13곳을 이미지와 캡션 전문으로 다시 보고 10곳을 정했다(뺌 7, 바꿈 2, 나눔 1). 으뜸브루어스, 삼희불낙, 꼬케키만 사람 판정으로 남았다. 운영 DB 반영은 Supabase 저장 용량 초과로 API 가 막혀 대기 중이다(`human_changes.json`).
- 위치 태그 점검과 못 찾은 이름 다시 찾기(2026-10-10): 가게 이름이 담긴 위치 태그와 300m 넘게 떨어진 연결 6건은 모두 그대로 두었다(`scripts/location_tag_check.py`, `tagcheck_review.json`). 파싱했지만 처음 확정에서 못 찾은 이름 862묶음(게시물 연결 1,171)을 카카오맵 웹으로 다시 찾아(`scripts/unresolved_web_candidates.py`), 이름과 캡션 주소가 같은 69묶음은 바로 정하고 이름만 겹치는 186묶음은 서브에이전트가 판정해(match 93) 게시물 연결 238개를 덧붙였다(`unres_fixes.json`, 새 장소 138곳). 이름이 겹치는 음식점이 없는 607묶음은 관광지, 행사, 폐업, 카카오맵에 없는 가게가 대부분이라 그대로 두었다. 운영 DB 반영은 대기 중이다(`unres_add_changes.json`).
- 카카오에서 사라진 장소(2026-10-10): 이관 작업에서 카카오 장소 상세가 404 로 나온 시드 장소를 다시 찾아, 광주에서는 폐업으로 본 22곳의 연결 53개를 시드 파일에서 빼고 `data/closed_place_ids.json` 에 넣었다. 중앙동갈비(게시물 10개)와 샤브온당 광주충장로점은 사람 판정으로 넘겼다(`zones/_review/HUMAN_REVIEW.md`). 운영 DB 반영은 대기 중이다(`kakao404_changes.json`).
