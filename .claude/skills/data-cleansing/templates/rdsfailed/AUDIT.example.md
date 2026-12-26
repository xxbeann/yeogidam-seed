<!-- 본보기: 2026-11-22 회차에 영상 자막에만 이름이 나온 카페 다섯 곳을 Opus 하나에 맡긴 감사 지시문이다. 확정 스크립트가 바로 정하지 못한 칸이나
판단이 어려운 칸을 따로 감사시킬 때 이 꼴(자료, 칸 표, 할 일, 출력)을 본떠 회차마다 새로 쓴다. 출력은 seed zones/_rdsfailed/data/review_decisions_<회차>.json 이 된다. 회차는 해를 넣어 20270103 처럼 쓴다. -->

# 운영 실패 게시물 2026-11-22 회차: 영상 자막에만 이름이 나온 카페 다섯 곳 감사

게시물 De6INvMB3t1(운영 media 17706, 계정 nemo_in_haru, 2026-10-25, 「혼자가 익숙해진 너에게, 서울 아지트 카페 20곳」)은 캡션이 1~15번 칸에 이름, 계정, 영업시간, 주소를 적고 「16. 댓글 확인해주세요!」로 끝난다. 16~20번은 캡션에 없고 영상 자막에만 이름이 나온다. 파싱이 영상에서 읽은 다섯 칸을 카카오 장소로 확정하는 감사를 맡는다. 운영 DB 와 저장소에는 아무것도 쓰지 않는다.

## 자료

- 캡션과 계정 태그: `{{SEED}}/zones/_rdsfailed/data/chunks/chunk_29.json` 의 De6INvMB3t1 항목. 계정 태그 19개 가운데 캡션 1~15번 칸에 없는 계정은 jvflower, ba.sum.m, soyojae_cafe, thekey_coffee_, mccoys_coffee 다섯 개다.
- 파싱 결과: `{{SEED}}/zones/_rdsfailed/data/parsed/chunk_29.json` 의 order 15~19(`seen` 에 자막을 읽은 프레임)
- 프레임: `seed/zones/_rdsfailed/media/De6INvMB3t1/`(2초 간격 f01~f24)와 1초 간격으로 다시 뽑은 `{{WORK}}/rdsfailed/w_parse/dense/De6INvMB3t1/`
- 확정 스크립트가 고른 후보: `seed/zones/_rdsfailed/data/review_batch_13.json` 의 De6INvMB3t1 order 15~19
- 카카오맵 상세(영업 상태, 영업시간, 메뉴)는 이미 읽어 `{{WORK}}/rdsfailed/kakao.jsonl` 에 있다(아래 후보 ID 와 소요재 두 곳 821854809, 1915599153).

| order | 자막 | 계정 태그 | 스크립트 후보 |
|---|---|---|---|
| 15 | 16. 부암동 제비꽃다방 | jvflower | 제비꽃다방 24944966, 종로구 창의문로 146(부암동 274-1), 카페 |
| 16 | 17. 바숨 | ba.sum.m | 바숨 1498386336, 양천구 목동동로12길 43, 와인바 |
| 17 | 18. 소요재 | soyojae_cafe | 여러 곳(성북구 동소문로 37 카페 821854809, 서초구 논현로11길 10 레코드샵 1915599153, 경주 숙박, 송파 사우나 등) |
| 18 | 19. 덕희커피 | thekey_coffee_ | 덕희커피 34271774, 마포구 성지5길 17(합정동), 커피전문점 |
| 19 | 20. 맥코이 한남 | mccoys_coffee | 맥코이 한남2호점 771315844, 용산구 한남대로27가길 34, 카페 |

## 할 일

1. 프레임에서 칸마다 자막과 함께 나오는 실내, 외관, 간판, 메뉴판, 창밖 풍경을 본다. 주소나 동네가 화면에 있는지 다시 확인한다.
2. 카카오 검색 API(저장소 `seed` 에서 `set -a; . ./.env.local; set +a` 로 키를 읽고 `https://dapi.kakao.com/v2/local/search/keyword.json`, 헤더 `Authorization: KakaoAK $KAKAO_REST_API_KEY`, 키 값은 절대 출력하거나 파일에 쓰지 않음), 카카오맵 상세(`python3 scripts/kakaomap_web.py detail <ID>`), 네이버 공식 API(`python3 scripts/naver_search.py local "<검색어>"`, 블로그는 `blog`)로 같은 이름 가게를 모두 찾는다. 카카오맵 웹 검색(`kakaomap_web.py search`)은 2026-12-25 부터 막혔고 브라우저는 열지 않는다. 검색 API 에 없으면 none 으로 두고 reason 에 「화면 검색 필요」와 이름, 주소를 적는다. 본 세션이 크롬의 카카오맵 화면에서 찾고, 화면에도 없으면 Google 에서 한 번 더 찾는다(`phase2a-failed-posts.md` 7번).
3. 칸마다 정한다. 이름이 겹치는 서울 후보 가운데 화면(외관, 실내, 메뉴판), 계정 이름, 자막의 동네(부암동, 한남)와 맞고 영업 중인 곳을 고른다. 같은 이름 지점이 여럿인데 단서로 가를 수 없으면 가장 가까운 곳이나 하나뿐인 검색 결과를 고르지 말고 none 과 이유를 적는다. 맥코이는 한남동에 1호점과 2호점이 따로 있는지, 자막 「맥코이 한남」이 어느 매장인지 특히 본다. 바숨은 목동 와인바가 게시물이 소개한 「아지트 카페」와 같은 가게인지(화면과 계정), 소요재는 카페 계정 soyojae_cafe 와 맞는 곳이 어디인지 본다.
4. 계정 태그만으로 가게를 정하지 않는다. 계정 이름은 화면과 검색 결과를 잇는 단서로만 쓴다. 인스타 페이지를 열어 보지 않는다.

## 출력

`{{WORK}}/rdsfailed/review_decisions_1122_video.json` 에 다섯 줄의 JSON 목록을 쓴다. 줄마다 `{"code": "De6INvMB3t1", "order": 15, "decision": "keep" | "replace" | "none", "kakao_place_id": "…" 또는 null, "name": "카카오 이름" 또는 null, "reason": "본 화면, 검색 결과, 고른 근거를 두세 문장으로"}` 이다. 스크립트 후보를 그대로 쓰면 keep, 다른 카카오 장소로 고치면 replace, 붙이지 않으면 none 이다. reason 은 존댓말 아닌 평서문으로, 대시와 가운뎃점 없이 쓴다.

보조 파일은 `{{WORK}}/rdsfailed/w_audit/` 아래에만 둔다. 끝나면 칸마다 결정 한 줄과 사용자에게 물어야 할 것이 있으면 그것만 한국어로 짧게 답한다.
