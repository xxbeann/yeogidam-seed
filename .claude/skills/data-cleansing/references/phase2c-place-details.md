# 2c: 영업시간과 메뉴 채우기

앱이 새로 만든 KAKAO 장소 가운데 영업시간이나 메뉴가 빈 곳을 카카오맵 상세 값으로 채운다. 카카오맵에 없는 칸만 연결된 게시물 캡션 값으로 채운다(2026-11-09 정콩 결정). 결과는 3단계 `make_place_info.py` 가 읽어 비어 있는 컬럼에만 넣는다.

## 순서

회차 폴더는 `W=data-migration/work/seedwork/<회차>/placeinfo` 이다.

1. **카카오맵 상세**: `bash kakao.sh`(뒤에서). `kakao_ids.txt` 의 장소를 `seed/scripts/kakaomap_place_info.py` 가 2초 간격으로 읽어 `kakao.jsonl`(장소마다 #610 형식 영업시간과 메뉴, 근거, 표시)을 쓴다. 막히면(종료 코드 2) 우회하지 않고 멈춘 뒤 작업자에게 알리고, 응답 시간 초과만 다시 읽는다.
   - 규칙(페어 스킬 yeogidam-place-details 1~3번): 「기본 영업시간」이 있으면 그것을, 없으면 이번 주 일정을 쓴다. 날짜를 정한 예외, 「매달 첫째」 같은 휴무, 공휴일, 라스트오더는 쓰지 않고, 「매주 ○요일」 휴무는 휴무로 적는다. 임시 휴업, 폐업, 이전 안내가 붙으면 비운다. 「재료소진시 영업종료」, 「백화점 휴점일 휴무」, 「기상악화시 운영중단」처럼 평소 일정이 그대로인 안내는 비우지 않는다(2026-12-26 도구를 고침). 메뉴는 글자로 등록된 것만 카카오맵 순서대로 쓰고, 「변동가격」과 0원은 가격 null 이며, 「메뉴판」 같은 자리만 채운 항목과 안내 문장은 뺀다.
2. **캡션 단서**: `python3 prefilter.py 1`(게시물이 많으면 2). 대상 장소가 붙은 게시물 가운데 캡션에 시간 범위, 영업 낱말, 가격, 메뉴 낱말이 있는 것만 Sonnet 묶음으로 나눈다.
3. **캡션 값**(Sonnet): `SONNET.md` 를 맡겨 (게시물, 장소) 짝마다 영업시간과 메뉴를 읽게 한다. 결과는 `out/chunk_NN.json`. 요일 없이 시간만 있으면 hours 는 null 이고 원문을 hours_text 에 남긴다.
4. **합치기**: `python3 merge.py`(캡션 값을 #610 형식으로 바꾸고 장소별로 합침, `merged.json`), 이어서 `python3 combine.py --pick`(열마다 카카오맵 값 먼저, 카카오맵에 없는 칸만 캡션 값, `combined.json`). 카카오에 없거나(404) 장소 화면이 아니거나 이름과 주소가 모두 운영 값과 다르면 두 열 모두 비우고, 임시 휴업 같은 안내가 있으면 영업시간을 캡션으로도 채우지 않는다.
5. **감사**: `combine.py --pick` 가 적은 `audit_pick.json`(최종에 쓰이는 캡션 값의 짝)을 본 세션이 캡션 원문과 대조한다. 틀렸으면 `audit_decisions.json`(`{"decisions": [{"mediaId", "placeId", "verdict", "hours", "hours_text", "menus"}]}`)에 적고 `merge.py`, `combine.py` 를 다시 돌린다.
6. **결과 쓰기**: 연결 감사(2b) 결과가 나온 뒤 `python3 final.py`. 연결 감사에서 바꾸거나 빼는 연결에만 이어진 장소는 `excludedPlaces` 로 빼고, 운영에 이미 값이 있는 칸(`openingHoursMissing`, `menusMissing` 이 false)은 null 로 두고, #610 형식을 다시 검사해 seed `zones/_placeinfo/place_info_<날짜>.json` 을 쓴다. 설명 글을 바꿀 일이 있으면 `round.json` 의 `placeinfo.scope`, `method`, `rules` 에 적는다.

## 작업자에게 알릴 것

- 대상 장소 수, 뺀 장소 수(연결 감사 때문), 값이 있는 장소 수(영업시간 몇 곳, 메뉴 몇 곳, 그 가운데 캡션 값 몇 곳).
- 카카오맵 값이 이상해 보이는 것(가격 자릿수, 숙소 입실 시각이 영업시간으로 옴)은 넣기 전에 한 줄로 알린다. 이미 넣은 값은 되돌리지 않는다.
