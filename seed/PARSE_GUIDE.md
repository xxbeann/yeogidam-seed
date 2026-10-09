# 게시물 → 장소 후보 추출 규칙 (서브에이전트용)

입력: `data/posts/{handle}.json`의 게시물(캡션, location, usertags)과 `media/{code}/`의 이미지·프레임.
출력: `data/parsed/{code}.json` 하나. 형식은 군자 1차와 같다.

```json
{
  "shortcode": "Dc0MR4VTrL8",
  "relevant": true,
  "places": [
    {"name_as_written": "로컬타코야끼군자", "search_name": "로컬타코야끼 군자",
     "address_raw": "서울 광진구 군자로 166 1층", "hint": "군자역", "order": 0,
     "from": "caption", "confidence": "high"}
  ],
  "skip_reason": null,
  "media_read": ["cover.jpg", "f03.jpg"]
}
```

규칙
1. 캡션을 먼저 읽는다. 상호가 캡션에 있으면 캡션 표기 그대로 `name_as_written`에 적고, 검색용 이름 `search_name`은 지점명 정리(띄어쓰기, 해시태그 제거, "광주" 접두 제거 금지)만 한다. 주소가 있으면 원문 그대로 `address_raw`. 주소가 없고 캡션에 시, 군, 구 이름(나주, 남구, 구례)이 있으면 `hint`에 그 이름을 그대로 적는다. 같은 이름의 가게가 여러 지역에 있을 때 이 말로 지점을 구분한다.
2. `location`(인스타 위치 태그)이 있으면 그 이름과 주소를 후보로 넣고 `from: "location_tag"`. `usertags`에 업체 계정이 태그돼 있으면 상호 추정에 참고만 하고 확실할 때만 후보로 넣는다(`from: "usertag"`).
3. 캡션에 상호가 없거나 "N곳 모음"처럼 이미지·영상에만 있으면 `media/{code}/`의 파일을 본다. 사진 게시물은 `0.jpg`, 캐러셀은 `slide_NN.jpg`, 영상은 `cover.jpg`와 `fNN.jpg` 프레임이다. 읽은 파일을 `media_read`에 적는다. 화면 글자로 읽은 상호는 `from: "image"` 또는 `"video"`, 판독 확신도를 `confidence`(high/medium/low)에 적는다.
4. 노출 순서대로 `order`를 0부터 매긴다. 모음 게시물의 번호가 있으면 그 순서다.
5. 장소로 치는 것: 식당, 카페, 술집, 디저트, 팝업, 전시, 숙소처럼 주소가 있는 실물 공간. 치지 않는 것: 온라인 공구 상품, 배달 전용, 브랜드 자체(지점 없음), 행사 이름만 있는 것. 광주와 전남 밖 장소도 그대로 뽑는다(zone은 나중에 주소로 붙인다).
6. 장소가 없으면 `relevant: false`와 `skip_reason`을 적고 `places: []`.
7. 추측으로 상호를 만들어내지 않는다. 화면 글자가 흐려 확신이 없으면 `confidence: "low"`로 두고 읽은 그대로 적는다.
