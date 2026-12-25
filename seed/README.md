# seed — 지역별 사전 적재 관리

인스타그램 지역 맛집 계정의 게시물을 모아 장소를 확정하고, 여기담 운영 DB에 "이미 처리된 릴스"로 미리 넣어 두는 작업의 루트다. 현황은 `STATUS.md`, 결정과 근거는 `adr-seed-account-collection.md`, 실행 순서는 `RUNBOOK.md` 에 있다.

## 구조

```
seed/
├── STATUS.md                     zone별 현황판 + 할 일 (scripts/status.py 가 생성, TODO.md 를 뒤에 붙인다)
├── TODO.md                       할 일 목록 (손으로 고친다. STATUS.md 의 할 일 부분은 이 파일이 원본)
├── zones.csv                     zone 목록 (zone_id, 이름, 방식, 상태, 시작일)
├── RUNBOOK.md                    한 회차를 돌리는 순서 (채집 → 파싱 → 판독 → 확정 → 감사 → 조립 → 운영 적재 → 확인)
├── PARSE_GUIDE.md                캡션·이미지에서 장소를 뽑는 규칙 (서브에이전트용)
├── SEED_CRITERIA.md              zone 회차(광주, 부산, 서울)의 시드에 넣을 게시물과 장소를 고른 기준 (모은 범위, 뽑는 가게, 카카오 확정, 점검, 바뀐 이력)
├── adr-seed-account-collection.md 계정 기반 수집 결정, 갱신 주기 7일 근거, 모니터링
├── .env.local                    카카오 REST 키와 네이버 검색 키 (gitignore)
├── scripts/                      zone 공용 스크립트. 전부 --zone <id> --round <id> 로 대상을 받는다
│   ├── zonelib.py                zone.json / round.json 읽기, 경로 규칙
│   ├── make_chunks.py            피드 번들 → posts/ 갱신 + 파싱용 청크
│   ├── postprocess_chunks.py     힌트 채우기, 행사명 제거, 괄호 제거, needs_media 목록
│   ├── fetch_thumbs.py           대표 이미지, fetch_media.py 판독용 이미지·프레임
│   ├── build_registry.py         장소 후보 병합, kakao_resolve.py 카카오 확정
│   ├── audit_matches.py          감사 대상 추출, apply_audit.py 판정 반영
│   ├── find_dups.py              재업로드 중복, build_seed.py 시드 조립 + 검토 목록
│   ├── mark_reviewed.py          검토 완료 ID 기록, status.py 현황판, registry_md.py 계정 레지스트리 문서
│   ├── seed_loader_v10.mjs       운영 DB 적재 (v10 파이프라인 모양, --pipeline-version 은 배포본 버전과 같게) [출시 전에만 씀, 2026-10-19 부터 Supabase 에 쓰지 않는다]
│   ├── set_place_thumbs_s3.mjs   적재 전에 회차 장소 썸네일을 S3 카카오 사진으로 먼저 넣기(게시물 사진이 가게 사진이 아닐 때, 2026-10-19) [출시 전에만 씀, 2026-10-19 부터 Supabase 에 쓰지 않는다]
│   ├── db_seed_diff.mjs          시드 파일과 운영 DB 시드 계정 행 대조(읽기 전용), db_sync_changes.py 차이를 반영 목록으로 [출시 전에만 씀, 2026-10-19 부터 Supabase 에 쓰지 않는다]
│   ├── supabase_sync_rds.mjs     data-migration 이 준 운영 RDS 차이 목록을 운영 Supabase 에 반영(실사용자 행, 2026-10-17 사용자 결정, --dry-run 과 --verify) [출시 전에만 씀, 2026-10-19 부터 Supabase 에 쓰지 않는다]
│   ├── bump_seed_pipeline.mjs    배포본 PIPELINE_VERSION 이 오르면 시드 캐시 버전을 따라 올림 [출시 전에만 씀, 2026-10-19 부터 Supabase 에 쓰지 않는다]
│   ├── addr_distance_check.py    캡션 주소 거리 점검(addrlib.py), review_to_fixes.py 판정을 정정 목록으로, naver_search.py 네이버 검색 API
│   ├── usershare_*.py            실사용자 공유 실패 게시물 추출(fetch, chunks, frames, resolve, build, zones/_usershare/README.md), USERSHARE_ZONE 으로 다른 목록에도 쓰고 USERSHARE_ALL_TYPES=1 이면 장소 유형을 가리지 않는다(_rdsfailed)
│   ├── userpartial_*.py          실사용자 공유에서 장소를 일부만 찾은 게시물 다시 분석(supabase, compare, build, zones/_userpartial/README.md), kakao_form.py 웹 상세 장소를 검색 API 꼴로
│   ├── reco_*.py                 전국, 모든 장소 회차(_reco, _reco2)의 확정, 감사 묶음, Google 찾기, 조립, 점검, 장부. RECO_ZONE 과 RECO_ROUND 로 회차를 바꾼다(RUNBOOK 4단계)
│   ├── seed_guard.py             다시 조립할 때 이미 넣은 글의 표지 경로를 지키고, 글이 크게 줄면 멈춘다
│   ├── kakaomap_web.py           카카오맵 장소 상세(detail). search 는 2026-12-25 부터 막혀 크롬 화면으로 찾는다(zones/_reco/SCREEN.md)
│   ├── kakaomap_place_info.py    카카오맵 장소 상세에서 영업시간과 메뉴를 #610 형식으로 읽음(2026-11-09, 페어 스킬 yeogidam-place-details 1~3번 규칙, 2초 간격, 막히면 멈춤)
│   └── appstd_resolve.py         실사용자 공유 결과에서 앱 2.0.0 기준(장소 유형 제한 없음)으로 빠진 장소를 카카오로 확정(2026-10-19), appstd.py 가 두 조립 스크립트에서 게시물 순서 자리에 끼운다
└── zones/
    ├── _usershare/               실사용자 공유가 실패한 게시물을 시드 규칙으로 추출한 결과(seed_data.json, excluded.json). 시드 회차가 아니며 data-migration 이 따로 읽는다(2026-10-16)
    ├── _userpartial/             운영 Supabase 가 장소를 일부만 찾은 실사용자 게시물을 시드 규칙으로 다시 분석한 결과(seed_data.json). 시드 회차가 아니며 data-migration 이 따로 읽는다(2026-10-17)
    ├── _rdsfailed/               운영 RDS 에서 실패 상태인 실사용자 공유 게시물을 앱 2.0.0 기준으로 추출한 결과(seed_data.json, excluded.json, 원래 실패 사유 포함). 시드 회차가 아니며 data-migration 이 사용자 확인 뒤 운영에 넣는다(2026-10-26 41개, 2026-10-29 8개, 2026-10-31 1개, 2026-11-01 6개, 2026-11-03 10개, 2026-11-03-2 1개, 2026-11-04 1개, 2026-11-05 5개, 2026-11-06 5개, 2026-11-06-2 1개, 2026-11-06-3 1개, 2026-11-06-4 1개, 2026-11-06-5 1개, 2026-11-09 4개, 2026-11-09-2 2개, 2026-11-10 1개, 2026-11-11 7개, 2026-11-13 3개, 2026-11-13-2 3개, 2026-11-15 9개, 2026-11-15-2 2개, 2026-11-16 5개, 2026-11-17 4개, 2026-11-19 3개, 2026-11-19-2 3개와 해외라 실패로 두었던 19개의 다시 찾기(15개를 Google 장소 44곳으로 붙임, data/google_decisions_1119-2.json, seed_data.json 맨 위 google_places), 2026-11-19-3 2개(도쿄 판초 시부야점을 Google 장소로 붙임, data/google_decisions_1119-3.json), 2026-11-20 4개(신사동 대우복집과 대구 마코토 범어직영점, 도쿄 すず鬼 신주쿠요요기점을 Google 장소로 붙임, data/google_decisions_1120.json), 2026-11-20-2 1개(로그인한 크롬으로 읽은 합정 오꼬로), 2026-11-21 2개(스위스 마을 네 곳을 Google 장소로 붙임, data/google_decisions_1121.json), 2026-11-22 7개(로그인한 크롬으로 읽은 서울 아지트 카페 20곳 영상과 강릉 수미골), 회차는 targets.tsv 의 round 칸)
    ├── _expo/                    2026-11-20 우형 전시회 데모용 시드(seed_data.json 한 파일에 회차 expo-jamsil-1119, expo-top-1119, expo-region-1119 를 reel 의 round 칸으로 나눔). 앱 2.0.0 처럼 장소 종류를 가리지 않는다(2026-11-19 사용자 결정). 시드 회차가 아니며 data-migration 이 정콩 확인 뒤 Bean Google 계정에 붙인다
    ├── _reco/, _reco2/           전국 계정으로 만든 2차 시드(회차 reco-1224, reco2-1225). 장소 종류를 가리지 않고 해외는 Google 장소로 붙인다. 지시문(PARSE, AUDIT, AUDIT2, GOOGLE, FINAL, MEDIA, SCREEN)과 진행 기록(STATE, collection-log)이 함께 있고, 2026-12-26 에 운영에 넣었다(batch 106, 107)
    ├── _placeinfo/               운영 장소의 영업시간과 메뉴 빈 칸을 채울 값(place_info_20261109.json, 2026-11-09 우리 몫 place_id 10291~17769 의 1,282곳, place_info_20261111.json, 2026-11-11 batch 24 뒤 새 장소 185곳, place_info_20261113.json, 2026-11-13 그 뒤 새 장소와 값을 받지 못한 장소 72곳, place_info_20261113_2.json, 같은 날 두 번째 배치 작업의 새 장소 57곳, place_info_20261115.json, 2026-11-15 배치 작업의 새 장소 167곳, place_info_20261116.json, 2026-11-16 배치 작업의 새 장소 48곳, place_info_20261117.json, 2026-11-17 배치 작업의 새 장소 63곳, place_info_20261119.json, 2026-11-19 배치 작업의 새 장소 51곳, place_info_20261119_2.json, 같은 날 두 번째 배치 작업의 새 장소 9곳, place_info_20261119_3.json, 같은 날 세 번째 배치 작업의 새 장소 1곳, place_info_20261120.json, 2026-11-20 배치 작업의 새 장소 82곳, place_info_20261120_2.json, 같은 날 두 번째 배치 작업의 새 장소 3곳, place_info_20261121.json, 2026-11-21 배치 작업의 새 장소 2곳, place_info_20261122.json, 2026-11-22 배치 작업의 새 장소 84곳). 카카오맵 상세를 먼저 쓰고 빈 칸은 연결 게시물 캡션으로 채웠으며, data-migration 이 NULL 인 칸만 운영에 넣는다
    ├── _linkaudit/               회원 공유에서 앱이 뽑은 게시물의 장소 연결 감사(2026-11-09 게시물 723개, 연결 2,244건, 2026-11-11 2차 게시물 96개, 연결 305건과 빠진 장소 adds, 2026-11-13 3차 게시물 37개, 연결 86건, 같은 날 4차 게시물 23개, 연결 88건, 2026-11-15 5차 게시물 82개, 연결 257건, 2026-11-16 6차 게시물 38개, 연결 92건, 2026-11-17 7차 게시물 30개, 연결 100건, 2026-11-19 8차 게시물 72개, 연결 349건과 구글 지도에서 찾은 맞는 해외 장소 correct_google, 같은 날 9차 게시물 3개, 연결 11건, 10차 게시물 3개, 연결 3건, 2026-11-20 11차 게시물 49개, 연결 135건, 같은 날 12차 게시물 5개, 연결 5건, 2026-11-21 13차 게시물 2개, 연결 3건, 2026-11-22 14차 게시물 34개, 연결 139건과 제보 29번). 잘못 붙은 연결의 옳은 가게(wrong_links), 가를 수 없는 연결, 캡션으로 확인 못 한 연결, 다음 감사 기준(checkpoint.json), 바로잡으며 운영에 새로 넣은 장소 번호(new_places_20261110.tsv, new_places_20261111.tsv, new_places_20261113.tsv, new_places_20261113-2.tsv, new_places_20261115.tsv, new_places_20261116.tsv, new_places_20261117.tsv, new_places_20261119.tsv, new_places_20261119_google.tsv, new_places_20261120.tsv, new_places_20261120_2.tsv)
    ├── _review/                  zone 을 걸친 검토 문서: HUMAN_REVIEW.md(사람 판정 기록, 2026-10-12 완료), DISABLED_REELS.md(꺼 둔 시드 릴스, scripts/disabled_reels.py 가 생성), NAVER_CHECK.md(네이버 확인 기록, 2026-10-12 완료), FAILED_POSTS.md(운영 RDS 에 실패로 남은 게시물과 이유, scripts/failed_posts.py 가 rds_failed.tsv 로 생성, 2026-10-26)
    └── <zone_id>/
        ├── zone.json             중심 좌표, 반경, 주소 규칙(통합시 접두·핵심 구·외곽 접두 여러 개), 상권 용어, 장소 키에 붙일 시, 군, 구 토큰(region_terms, 여러 도시에 있는 구는 "부산 중구"처럼 도시와 묶고 도시 없이 적힌 구는 region_default_city 로 본다), 갱신 주기, 시드 계정, registry 문구
        ├── accounts.csv          계정 레지스트리 (handle, 팔로워, tier, 전용/광역, collect_status, collected_at, batch …)
        ├── collection-log.md     회차별 결과 기록
        ├── data/                 피드 원본, 청크, 파싱 결과, kakao_resolved.json(확정 누적. 키는 "이름 | 지역", 지역이 없으면 이름만), 감사 파일, reviewed_place_ids.json
        ├── media/<code>/         게시물 이미지와 프레임 (gitignore). 회차를 운영에 넣고 확인이 맞은 뒤에만 지운다. 2026-12-26 에 모두 비웠다
        └── rounds/<round_id>/    round.json(접미사·계정·날짜), seed_data.json, csv 3종, 로그, (검토 중이면) REVIEW_recommended.md
```

seed/ 밖의 `woowa-prototype/data-migration/` 은 시드와 데이터 클렌징 결과를 운영 RDS 와 S3 에 넣는 도구다. 2026-11-01 부터 같은 저장소에 있고 data-migration 세션이 맡으며, seed/ 는 읽기만 한다.

`data/` 안의 회차별 파일은 `round.json` 의 `suffix` 로 구분된다(예: `parsed_chunks_round3/`, `place_registry_round3.json`). 새 회차는 suffix 를 `_<round_id>` 로 두면 된다.

## 새 zone 추가

1. `zones.csv` 에 한 줄 추가하고 `zones/<zone_id>/zone.json` 을 만든다(광주 것을 복사해 중심 좌표, 주소 접두, 핵심 구, 상권 용어를 바꾼다).
2. 인스타에서 계정을 모아 `accounts.csv` 를 만든다(컬럼은 광주 것과 같게). 검색 API에 "<지역>맛집/카페/술집/핫플/데이트" 를 넣는 것만으로는 부족하고, 팔로워 많은 계정의 연관 계정(추천 계정 API)을 2~3단계 따라가야 tier A 가 거의 다 잡힌다(부산은 tier A 53개 중 37개가 연관 계정 경로). 판정을 붙인 전체 후보는 `data/candidates-<날짜>.csv` 에, 판정 근거는 같은 폴더의 `build_candidates.py` 에 남긴다.
   `zone.json` 의 `registry` 블록(후보 수집 방법, 전용·광역 기준, 다음 단계)을 채우고 `python3 scripts/registry_md.py --zone <zone_id>` 로 `계정-레지스트리.md` 를 만든다.
3. `RUNBOOK.md` 순서대로 회차를 돌린다. 첫 회차는 12개월 백필, 이후는 7일 증분.
4. `python3 scripts/status.py` 로 현황판을 갱신한다.

## 단일 진실원

적재가 끝난 장소와 게시물의 진실은 운영 RDS(`places` 의 map_provider 와 external_place_id, `media`, `media_places`)다. seed/ 의 seed_data.json 과 csv 는 적재 입력이고, `data/kakao_resolved.json` 과 감사 파일은 "왜 그 카카오 ID로 정했는가"의 근거 기록이다.
