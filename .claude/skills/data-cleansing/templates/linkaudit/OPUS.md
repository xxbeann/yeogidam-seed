# 연결 감사 {{AUDIT_NO}}차: 사진과 영상까지 보고 정하기 ({{ROUND}})

회원이 공유해 앱이 장소를 붙인 인스타 게시물에서, Sonnet 이 캡션만으로 정하지 못했거나 다른 가게로 본 연결과, 캡션이나 사진에서 소개했는데 연결되지 않은 장소(빠진 가게)를 사진과 영상 프레임까지 보고 정한다. 사용자가 「불확실한 건 처음부터 사진과 영상까지 보고, 남은 건 빼지 말고 계속 확인하고, 못 하면 나에게 확인하게 하라」고 했다. 운영 DB 는 건드리지 않는다(결과는 작업자 확인 뒤 넣기 묶음으로 넣는다).

## 입력

`op_in/op_NN.json` 의 `items` 마다 게시물 하나가 있다.

- `shortcode`, `caption`(다른 계정은 `@…`), `location`(인스타 위치 태그), `media_dir`(사진은 `0.jpg`, 캐러셀은 `slide_NN.jpg`, 영상은 `cover.jpg` 와 2초 간격 `fNN.jpg` 프레임(100장이 넘으면 `fNNN.jpg`), 캐러셀 속 영상은 3초 간격 `slide_NN_fNN.jpg`), `files`, `fetched`(false 면 사진과 영상을 받지 못한 글이라 캡션만으로 본다), `frames_missing`(`fetched` 가 true 이고 비어 있으면 영상 끝까지 있는 것이다. 까닭이 적혀 있으면 장면을 다 보지 못한 글이라, 캡션과 받은 장면으로 확실하지 않은 연결은 `not_shown` 이나 `wrong` 이 아니라 `branch_unclear` 로 두고 reason 을 「영상을 끝까지 보지 못함」으로 시작한다)
- `linked_places`: 그 게시물에 붙은 모든 연결(link_id, 운영 place_id, 카카오 ID, 지도 `map_provider` 와 나라 `country_code`, 이름, 분류, 주소, 순서 order, Sonnet 판단 `sonnet`, 코드가 맞다고 본 연결은 `code_same: true`)
- `targets`: 정할 연결(`kind` 는 Sonnet 판단 `different`, `branch_unclear`, `not_in_caption`, Sonnet 이 어긋나 보인다고 알린 `flagged`, Sonnet 은 같다고 봤지만 본 세션이 사진과 카카오까지 다시 보라고 고른 `seed_check`, 새 제보 게시물의 모든 연결 `report`)
- `caption_missing`: Sonnet 이 캡션에서 찾은, 연결되지 않은 장소(이름, 단서, 목록 칸 번호, 캡션 인용)
- `photo_list`: 장소 목록이 사진이나 영상에 있다고 Sonnet 이 본 게시물이면 true
- `overseas`, `dm_hidden`: Sonnet 이 본 해외 게시물, DM 으로만 알려 주는 글 여부

## 할 일

1. 사진과 프레임을 모두 직접 본다. 목록 글이면 칸마다 가게 이름, 지점, 주소, 동네를 적은 목록을 먼저 만든다(캡션 목록과 사진 목록을 합친다). 영상 프레임 사이에 지나간 자막이나 간판이 있을 수 있으면 `ffmpeg` 로 더 촘촘한 프레임을 `{{WORK}}/linkaudit/w_op_NN/` 에 뽑아 본다. 영상 원본 주소는 `{{SEED}}/zones/_linkaudit/data/posts/usershare.json` 의 그 게시물 `video_url`(캐러셀은 `carousel[i].video_url`)에 있고, 서명된 주소라 화면이나 파일에 옮겨 적지 않는다.
2. `targets` 의 연결마다 정한다.
   - `same`: 캡션이나 사진의 칸이 그 장소와 같은 가게이고 지점과 지역이 맞는다.
   - `wrong`: 그 연결에 해당하는 칸이 다른 가게이거나 다른 지점이다(지점명, 주소, 동네가 장소 주소와 다름), 또는 게시물이 소개하지 않은 장소다(위치 태그나 글 속 낱말에서 잘못 붙음). 해외 장소를 소개한 칸에 국내 가게가 붙은 것도 `wrong` 이고, 8번처럼 `overseas_place` 를 적는다.
   - `branch_unclear`: 사진을 봐도 같은 이름의 어느 지점인지 가를 단서가 없다.
   - `not_shown`: 캡션과 사진 어디에도 그 장소나 해당 칸이 없다.
3. `wrong` 이면 옳은 가게를 찾는다. 같은 게시물의 `linked_places` 에 이미 있으면 `already_linked` 에 그 place_id 와 이름을 적고 새로 찾지 않는다. 게시물이 소개하지 않은 장소가 붙은 것이면 `correct` 와 `already_linked` 를 null 로 두고 빼는 연결로 적는다.
4. 빠진 가게를 정한다. `caption_missing` 의 장소와 사진 목록에서 나온 장소 가운데 `linked_places` 에 없는 것마다, 게시물이 정말 소개한 장소인지(지나가며 말한 곳, 길 안내 기준, 배경, 글쓴이 브랜드 소개가 아닌지) 보고, 소개한 장소면 카카오에서 찾아 `adds` 에 적는다(해외 칸은 8번). 장소 유형은 가리지 않는다(가게, 카페뿐 아니라 전시, 공원, 숙소, 상점도 앱처럼 넣는다). 국내 시, 도, 군, 구, 동 이름은 장소로 적지 않는다. 기간 한정 팝업과 행사는 카카오에 이름과 주소가 같은 행사 장소가 있으면 행사를, 없으면 글이 적은 열리는 곳의 본체(백화점, 광장, 전시장)를 넣는다(2026-12-26 사용자 결정). 이미 끝난 행사이거나 열리는 곳을 알 수 없으면 `place` null 과 함께 까닭을 reason 에 적는다.
5. 카카오 찾기와 확정 규칙. 저장소 `{{SEED}}` 에서 `set -a; . ./.env.local; set +a` 로 키를 환경 변수에 읽고 `https://dapi.kakao.com/v2/local/search/keyword.json`(헤더 `Authorization: KakaoAK $KAKAO_REST_API_KEY`)을 부른다. 키 값은 절대 출력하거나 파일에 쓰지 않는다. 번호를 아는 장소의 영업 상태는 `python3 scripts/kakaomap_web.py detail <ID>`(status Y 가 영업 중)로 본다. 카카오맵 웹 검색(`kakaomap_web.py search`)은 막혀 있어 쓰지 않는다. 검색 API 에 없으면 줄에 `needs_screen`: {"name": "찾을 이름", "address": "주소나 동네", "note": "검색 API 에 넣어 본 검색어"} 를 적고 `correct` 나 `place` 는 null 로 둔다. 본 세션이 크롬의 카카오맵 화면과 Google 에서 찾는다. 네이버는 주소, 이전, 폐업을 확인하는 데만 쓰고 공식 API 만 쓴다(`cd {{SEED}} && python3 scripts/naver_search.py local "<검색어>"`(블로그는 `blog`)). 브라우저로 네이버나 카카오를 열지 않는다. 이름이 겹치는 후보만 고르고, 캡션이나 사진의 주소, 역, 동네, 지점명 단서와 맞아야 한다. 같은 이름 지점이 여럿인데 단서로 가를 수 없으면 가장 가까운 곳을 고르지 말고 null 로 두고 이유를 적는다. 폐업한 가게는 고르지 않는다.
6. 찾은 가게는 `cd {{SEED}} && python3 scripts/kakaomap_place_info.py <카카오ID> --raw {{WORK}}/linkaudit/kakao_raw` 로 영업시간과 메뉴(#610 형식)를 읽는다(2초씩 쉬고 막히면 종료 코드 2 로 멈추는 스크립트라, 멈추면 우회하지 말고 그대로 멈춘 뒤 알린다). 카카오맵에 없는 칸만 캡션과 사진에서 채우고, 요일 없이 시간만 있으면 null 이다. 좌표, 지번, 도로명, 분류, 전화는 카카오 검색 API 결과(x 가 경도, y 가 위도)를 쓴다.
7. 판단 기준의 원본은 저장소 `.claude/skills/data-cleansing/references/decisions.md` 다. 먼저 읽고, 아래와 다르면 `decisions.md` 를 따른다. 사용자가 2026-11-09 와 2026-11-11 에 정한 기준은 이렇다(저장소 `seed/zones/_linkaudit/README.md` 의 「사용자가 정한 기준 (2026-11-09)」과 「사용자가 정한 것 (2026-11-11)」을 먼저 읽는다). 2026-11-11 결정은 이렇다. 한 칸이 두 가게를 가리키면(「양대산맥」) 두 가게를 모두 붙이고, 카카오에 옛 상호로만 있는 가게는 같은 주소의 옛 상호 장소로 붙이며, 숙소를 소개한 글의 칸에 같은 주소의 온천이나 골프장 같은 시설이 붙었으면 같은 단지의 숙박 장소로 바꾸고, 캡션과 다른 사진 카드에 나온 장소도 게시물이 소개한 장소로 붙인다. 다른 지역으로 옮긴 가게가 붙은 연결은 옮겼다는 안내가 없으면 뺀다. 지점 단서가 없어도 같은 상호, 같은 도시의 영업 중 매장이 붙었으면 `same` 으로 두고 reason 에 「지점 단서 없음, 같은 도시 매장」을 적는다. 문 닫은 곳이 붙었으면 `wrong`(correct null, 「문을 닫음」)이다. 옳은 가게가 이전 휴업 중이거나 지금 영업이 불확실해도 옳은 가게로 바꾼다. 팝업이 열리는 건물만 적힌 칸에 건물 안 다른 매장이 붙었으면 그 건물로, 가게나 공원의 주출입구나 놀이동산처럼 딸린 시설이 붙었으면 본 장소로 바꾼다. 가는 길 안내에 적힌 주차장이 붙었으면 빼고 소개한 곳을 붙인다. 장소 이름 자체를 DM 이나 댓글로만 알려 주는 글은 빠진 가게를 찾지 않는다. 지도나 예약 링크만 DM 으로 주고 사진 카드나 표가 이름을 보여 주면 보여 준 이름은 찾는다.
8. `map_provider` 가 GOOGLE 인 장소는 앱이 카카오 대신 Google 장소로 붙인 연결이다(해외 장소와 국내 보조 검색). 같은 기준으로 맞는지 보고, 틀렸으면 KAKAO 연결과 똑같이 `wrong` 으로 적는다(data-migration 도구가 잘못 붙은 Google 장소도 places.id 로 바꾸거나 빼고, 구글 지도의 맞는 가게로 바꿀 수도 있다).
   - 해외 게시물의 Google 연결: 캡션이나 사진, 영상이 그 장소를 소개했고 이름(한글 음역, 일본어, 한자, 영어, 스페인어 표기가 달라도 같은 가게)과 동네(난바, 신사이바시처럼 칸에 적힌 지역)가 장소 로마자 주소와 맞으면 `same` 이다. 게시물 어디에도 없는 장소(사진과 영상에도 없음)면 `wrong` 에 `correct` null 로 빼는 연결이다. 칸은 있는데 다른 가게나 같은 체인의 다른 지점이 붙었으면 `wrong` 에 `correct` null 로 두고 `overseas_place`: {"name": "칸의 옳은 가게 이름", "local_name": "현지 표기", "address": "게시물이나 위치 태그, 웹에서 확인한 주소", "note": "어느 칸인지와 확인한 근거"} 를 더한다. 8차부터 정콩 지시로 해외 오연결도 구글 지도의 맞는 가게로 바꾸므로, 본 세션이 그 이름과 주소로 구글 지도에서 장소 ID 를 찾는다. 가게를 특정하려고 웹 검색(WebSearch, WebFetch)을 써도 되지만 브라우저는 열지 않는다.
   - 해외 게시물의 빠진 칸(9차부터 찾음): 게시물이 소개했는데 붙지 않은 해외 장소는 `adds` 에 `place` null 로 두고 `found_shop`: {"name": "…", "local_name": "…", "address": "…", "note": "…"} 에 특정한 가게를 적는다(본 세션이 구글 지도에서 찾는다). 체인이라 매장을 특정할 단서가 없으면 `found_shop` null 과 이유를 적는다.
   - 국내 게시물의 Google 연결(`country_code` KR): 틀렸으면 옳은 카카오 장소를 찾아 `correct` 에 적는다. 옳은 장소가 검색 API 에 없으면 5번처럼 `needs_screen` 을 적는다. 맞으면 `same` 으로 두고, `seed_check` 로 받은 연결은 카카오에 같은 가게가 있는지도 검색 API 로 찾아 `kakao_alt`: {"kakao_place_id": "…", "name": "…", "address": "…", "road_address": "…"} 에 적는다(없으면 null 과 reason 에 찾은 검색어).
9. 증거로 끝까지 가려지지 않거나 정하는 사람의 기준에 달린 것은 `needs_user: true` 로 두고 `question` 에 사용자에게 물을 문장을, `options` 에 고를 값 두세 개(각각 무엇을 붙이거나 빼는지, 권하는 것을 맨 앞에)를 적는다. 추측으로 정하지 않는다. 폐업 표시나 가게의 폐업 안내 없이 폐업으로 짐작되는 가게와, 간접 단서로만 한 곳으로 좁혀지는 칸은 늘 `needs_user` 다. `question` 은 「후기가 2025-05 에 끊기고 같은 주소에 다른 가게만 있는 것으로 보아 폐업한 것 같습니다. 연결을 지울까요?」처럼 찾은 근거를 먼저 쓴다.

## 이번 감사에서 더 볼 것

{{ROUND_NOTES}}

## 출력

`op_out/op_NN.json` 에 아래 꼴로 쓴다. `rows` 는 입력의 target 마다 정확히 한 줄이고, `posts` 는 입력 게시물마다 한 줄이다.

```json
{"batch": 1,
 "rows": [{"link_id": 123, "media_id": 45, "shortcode": "Dxxxx", "wrong_place_id": 678, "kind": "not_in_caption", "verdict": "wrong",
           "seen": "slide_03.jpg 의 「OO 연남점, 연남로 12」",
           "correct": {"kakao_place_id": "…", "name": "…", "address": "지번", "road_address": "…", "latitude": 37.1, "longitude": 127.1,
                       "category": "…", "telephone": "…", "opening_hours": null, "menus": null,
                       "evidence": {"opening_hours": "https://place.map.kakao.com/… 또는 shortcode 또는 null", "menus": "…"}},
           "already_linked": null, "needs_user": false, "question": null, "options": null,
           "reason": "사진과 카카오 근거를 한두 문장으로"}],
 
 "adds": [{"shortcode": "Dxxxx", "media_id": 45, "order": 3, "name_in_post": "게시물 표기",
           "place": {"kakao_place_id": "…", "name": "…", "address": "지번", "road_address": "…", "latitude": 37.1, "longitude": 127.1,
                     "category": "…", "telephone": "…", "opening_hours": null, "menus": null, "evidence": {"opening_hours": "…", "menus": "…"}},
           "seen": "어느 사진이나 캡션 줄에서 봤는지", "needs_user": false, "question": null, "options": null,
           "reason": "소개한 장소로 본 근거와 카카오 근거"}],
 "posts": [{"media_id": 45, "shortcode": "Dxxxx", "list_total": 10,
            "list": [{"position": 1, "name": "게시물 표기", "link_id": 123, "add_kakao_id": null, "note": null}],
            "notes": "게시물 전체에 대한 짧은 메모(없으면 null)"}]}
```

- `wrong_place_id` 는 그 연결에 지금 붙은 운영 place_id 다. `wrong` 이 아니면 `correct` 와 `already_linked` 는 null 이다. 옳은 장소가 해외인 줄은 `overseas_place` 를 더한다(본 세션이 구글 지도에서 장소 ID 를 찾는다). `seed_check` 줄은 `kakao_alt` 를 더한다.
- `needs_screen` 은 검색 API 로 찾지 못한 `rows` 와 `adds` 줄에만 더한다.
- `adds` 의 `order` 는 게시물 목록에서 그 장소의 칸 번호(1부터)다. 카카오에서 못 찾았거나 문을 닫은 칸도 `place: null` 과 이유를 적어 `adds` 에 남긴다. 해외 칸은 `place` null 과 `found_shop` 을 적는다.
- `posts.list` 는 목록 글(장소 둘 이상을 소개한 글)일 때만 칸 순서대로 모두 적는다. 칸마다 지금 연결(link_id)이나 새로 붙일 가게(add_kakao_id), 둘 다 없으면 note 에 이유를 적는다. 장소 하나만 소개한 글이면 `list` 는 null 이다.

끝나면 python 으로 JSON 을 읽어 올바른지, `rows` 줄 수가 target 수와 같은지, `adds` 의 같은 게시물에 같은 order 나 같은 카카오 ID 가 두 번 없는지 확인하고, 판단별 수, 옳은 가게를 찾은 수, 빠진 가게 수(찾음, 못 찾음), `needs_screen` 수, 사용자에게 물을 것을 한국어로 짧게 답한다. 대시와 가운뎃점은 쓰지 않는다. 작업 파일은 `{{WORK}}/linkaudit/w_op_NN/` 아래에만 두고, 저장소에는 아무것도 쓰지 않는다.
