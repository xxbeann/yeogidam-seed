# seed 단계 본보기

`scripts/new_round.py` 가 이 폴더를 회차 작업 폴더(`data-migration/work/seedwork/<회차>/`)로 복사하고 지시문 자리표시를 채운다. 회차 작업 폴더의 파일을 고쳐 쓰고, 이 폴더의 본보기는 여러 회차에 두루 맞는 고침만 한다.

| 폴더 | 파일 | 하는 일 |
|---|---|---|
| (뿌리) | `roundcfg.py` | 저장소 뿌리를 찾고 `round.json` 을 읽어 경로와 파일 이름을 정한다. `load_media` 는 1단계 `media.json` 을 읽으면서 로그인 안내 문구 캡션을 `caption_override.json` 의 원본 캡션으로 바꾼다 |
| (뿌리) | `login_captions.py` | 1단계 `login_caption.tsv`(로그인 문구 캡션이 있을 때만 생김)의 게시물마다 받은 원본 캡션, 작성자, 첫 화면을 모아 `caption_override.json`(검사와 영업시간 채우기용)과 `meta_restore.json`(data-migration 의 캡션 되돌리기용, 권한 600)을 쓴다 |
| `linkaudit/` | `prefilter.py`, `collect.py`, `final.py` | 코드 넘김, Sonnet 결과 모으기와 Opus 묶음 만들기, seed 결과 쓰기 |
| `linkaudit/` | `SONNET.md`, `OPUS.md` | 캡션 대조와 사진 판독 서브에이전트 지시문 |
| `placeinfo/` | `kakao.sh`, `prefilter.py`, `merge.py`, `combine.py`, `final.py`, `normalize_place_info.py` | 카카오맵 상세 읽기, 캡션 단서 고르기, 캡션 값 합치기, 카카오맵 먼저 합치기, seed 결과 쓰기 |
| `placeinfo/` | `SONNET.md` | 캡션의 영업시간과 메뉴 서브에이전트 지시문 |
| `rdsfailed/` | `fetch.sh`, `kakao.sh`, `place_info.py` | 게시물 받기와 프레임, 붙인 장소의 카카오맵 상세, 영업시간과 메뉴 판정 파일 쓰기 |
| `rdsfailed/` | `PARSE.md`, `AUDIT.example.md` | 실패 게시물 판독 지시문, 어려운 칸 감사 지시문 본보기 |

스크립트는 seed-data 세션의 14차(2026-11-22) 도구를 회차 설정으로 바꾼 것이고, 같은 입력이면 2026-11-22 의 seed 결과와 같은 파일이 나오는 것을 확인했다. 회차마다 바뀌는 값(코드가 넘기면 안 되는 연결 `force`, 새 제보 게시물, 다시 볼 연결 `seed_check`, 결과 파일의 설명 글, 가격 고치기)은 `round.json` 과 `linkaudit/decisions.json` 에 적는다.
