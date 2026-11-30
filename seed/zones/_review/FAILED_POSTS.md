# 운영 RDS 에 실패로 남은 게시물 (128개)

운영 RDS 의 `media` 에서 `extraction_status = 'FAILED'` 인 게시물마다 seed 에서 왜 장소를 붙이지 않았는지 적는다. `scripts/failed_posts.py` 가 `rds_failed.tsv`(사용자가 조회한 실패 게시물)와 seed 파일의 제외 이유를 묶어 만든다. 서버 실패 사유는 서버가 남긴 값이고, 분류와 이유는 seed-data 가 게시물을 직접 보고 정한 것이다.

서버 실패 사유에서 PLACE_NOT_EXTRACTED 는 서버가 게시물에서 장소 이름을 뽑지 못했다는 뜻이고, PLACE_NOT_MATCHED 는 뽑은 이름을 카카오에서 맞추지 못했다는 뜻이다. 2026-10-16 에 본 게시물의 "먹고 마시는 가게가 없음"은 10-19 에 앱 2.0.0 기준(장소 종류 제한 없음)으로 다시 봐도 장소가 없어서 "소개한 장소가 없음"으로 적는다.

## 분류별 개수

| 분류 | 게시물 |
|---|---|
| 장소가 없는 글(뉴스, 정보, 일상) | 45 |
| 장소 이름을 적지 않음 | 34 |
| 상품 소개 | 14 |
| 폐업 | 11 |
| 카카오에 없음 | 9 |
| 레시피와 집밥 | 5 |
| 기간 한정 행사 | 4 |
| 지점을 정할 수 없음 | 3 |
| 해외 | 2 |
| 지워진 게시물 | 1 |

카카오에 없음과 지점을 정할 수 없음은 카카오에 가게가 새로 올라오거나 지점 단서가 생기면 다시 볼 수 있다. 나머지는 게시물에 국내 장소가 없어서 서버가 실패로 둔 판단이 맞다.

## 게시물별 이유

| media_id | 게시물 | 서버 실패 사유 | 분류 | 이유 | 본 곳 |
|---|---|---|---|---|---|
| 18820 | [Dfliom4hjmw](https://www.instagram.com/p/Dfliom4hjmw/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 조석식을 주는 서울 근교 펜션 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「[댓글+공유] DM문의 폭발한 바로 그곳!」, 「❤️댓글 ➡️ 예약정보 ✔️추천객실 ✔️주변여행 이용팁 보내드릴게요」를 적고 펜션 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「다시 돌아왔습니다」 자막과 고기 접시를 든 사람이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-30-2 |
| 18819 | [DgQ_P3UzzIT](https://www.instagram.com/p/DgQ_P3UzzIT/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 코다리정식 식당 영상 소개이고 캡션이 없고 화면에도 가게 이름을 적지 않음이라서 뽑지 않음(캡션 없음, 위치 태그와 계정 태그 없음. 모든 프레임 자막이 「코다리정식 1인 15,000원」, 「코다리+솥밥+시래기+무+가래떡」, 「+막걸리무한 +셀프바 무한」이고, 셀프바 안내판 「적당히 드실 만큼만」, 탁자 차림표의 「지평막걸리」 문구와 「35,000」 가격 말고는 간판이나 상호가 0.25초 간격 29장에도 나오지 않음) | _rdsfailed 11-30-2 |
| 18808 | [DeloVIPhdFb](https://www.instagram.com/p/DeloVIPhdFb/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 서울 근교 글램핑장 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「📌 숙소 정보가 궁금하신 분들은 아무 댓글이나 남겨주세요.☺️」, 「⚠️ DM이 길을 잃지 않도록 팔로우 먼저 부탁드려요! 🥹💌」를 적고 글램핑장 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「지하철 타고 빈손으로 갔는데 바비큐에 조식까지?」 자막과 글램핑 객실 사진이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-30-2 |
| 18769 | [DdLpbQXAi0i](https://www.instagram.com/p/DdLpbQXAi0i/) | PLACE_NOT_MATCHED | 카카오에 없음 | 순옥포차: 카카오에 없음 | _rdsfailed 11-30-2 |
| 18755 | [DfR1OKpsnhH](https://www.instagram.com/p/DfR1OKpsnhH/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 11월 제철 수산물 7가지 정보 영상 소개이고 영상에 가게 간판, 상호, 주소가 나오지 않아 장소가 없는 글이라서 뽑지 않음(캡션 「11월에 꼭 먹어야 할 제철 수산물 7가지! 🐟🔥」, 「호래기부터 삼치, 가숭어, 홍가리비, 도루묵, 과메기, 양미리까지!」, 「20년 수산 전문가가 추천하는 11월 제철 해산물!」. 영상은 가슴에 「수부해」 자수를 단 조리복 차림 진행자가 흰 타일 벽 주방에서 설명하는 장면과 수산물 사진, 자막 「11월에 꼭 먹어야 할 제철수산물 7가지!!」, 「호래기」, 「대삼치」, 「가숭어」, 「홍가리비」, 「도루묵」, 「과메기」, 「양미리」, 「진정한 수산물의 시작은 겨울이다」뿐이고, 2초 간격 프레임과 1초 간격 88초 뒤 끝까지 가게 간판이나 위치 표시가 없음. 위치 태그 「수부해」(포항 좌표)는 계정 이름과 같은 태그이고 영상에 그 가게가 나오지 않음) | _rdsfailed 11-30-2 |
| 18683 | [DgUDd3oTeCC](https://www.instagram.com/p/DgUDd3oTeCC/) | PROCESSING_FAILED | 장소 이름을 적지 않음 | 서울 실내 테마파크 데이트 영상 소개이고 캡션과 영상 어디에도 장소 이름을 적지 않음이라서 뽑지 않음(캡션 「다음주에 또 가자고....?🎡」, 영상 자막 「서울에 3000평 테마파크가 생겼다」, 「남친이 더 좋아한 액티비티 데이트」, 0.25초 간격 첫 8초 프레임에도 간판 글자 없음) | _rdsfailed 11-30 |
| 18605 | [DZZkvf4jDJ3](https://www.instagram.com/p/DZZkvf4jDJ3/) | PLACE_NOT_MATCHED | 카카오에 없음 | 칸은 인천 장수동의 오리 가게 버드나무집인데 경기 시흥 대야동의 버드나무집이 붙었다. 옳은 가게는 네이버 지역 검색에만 있고(수현로12번길 22, 장수동 354-1) 카카오 검색 API, 카카오맵 웹, 반경 200m 음식점 목록에 없어서 correct 는 null 이다. | _linkaudit 11-29 |
| 18498 | [DQSp2cnE14w](https://www.instagram.com/p/DQSp2cnE14w/) | PLACE_NOT_MATCHED | 카카오에 없음 | 글은 동묘앞 숭인동의 남도식당을 소개했는데 앱이 2.5km 떨어진 관수동의 다른 남도식당을 붙였고, 동묘앞 남도식당은 카카오 검색 API 와 카카오맵 웹에 없어(not_on_kakao) 연결을 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-29 relink_linkaudit_20261129) | _rdsfailed 11-30-2 |
| 18387 | [DOpgoJqkd7v](https://www.instagram.com/p/DOpgoJqkd7v/) | PLACE_NOT_MATCHED | 폐업 | 캡션과 영상이 소개한 곳은 우두동 매장인데 붙은 Google 장소는 후평동의 만두이섬 춘천후평점(후석로326번길 11, 블로그로 보면 2026-06 무렵 연 지점)이다. 우두동 매장은 카카오 검색 API, 카카오맵 웹(「만두이섬」, 「만두이섬 우두」, 「HY프라자 춘천」, 전화)과 네이버 지역 검색에 없고 HY프라자에는 다른 가게만 있어 문을 닫은 것으로 보인다. 다른 지점이 붙은 연결이라 뺀다. 게시물의 장소가 이것 하나라 빼면 게시물과 공유가 실패로 바뀐다. | _linkaudit 11-29 |
| 18227 | [DgCV1sWBBoN](https://www.instagram.com/p/DgCV1sWBBoN/) | PLACE_NOT_MATCHED | 지점을 정할 수 없음 | 뉴뉴 줄이어폰 영상인데 앱이 붙인 뉴뉴(왕십리로 125 4층)는 매장이 아니라 IT 업체 사무실이라 빼고, 영상과 캡션에 매장 지점 단서가 없어 뉴뉴 매장 여러 곳 가운데 고를 수 없어(ambiguous_branch) 장소가 남지 않아 실패로 바뀜(2026-11-29 relink_linkaudit_20261129) | _linkaudit 11-29 |
| 18224 | [CyLDKh6yUPL](https://www.instagram.com/p/CyLDKh6yUPL/) | PLACE_NOT_MATCHED | 폐업 | 앱이 붙인 Google 장소 압구정수산시장(성수일로 87)이 구글 지도에서 「폐업함」이고 카카오와 네이버에도 없어 문을 닫은 것으로 보고 연결을 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-29 relink_linkaudit_20261129) | _linkaudit 11-29 |
| 18174 | [C1RnZINh9Qu](https://www.instagram.com/p/C1RnZINh9Qu/) | PLACE_NOT_MATCHED | 카카오에 없음 | 캡션 가게는 금남로5가 1-31(독립로264번길 4-5)의 한식집 골목길이고, 붙은 장소는 약 1.4km 떨어진 동명동 동계천로 143-34 의 골목길로 네이버에서 2019년부터 테라스 술집으로 소개된 다른 가게다. 캡션 주소의 골목길은 카카오 검색 API, 카카오맵 웹, 네이버 지역 검색 어디에도 없어 옳은 장소를 붙이지 못한다. 빼면 이 게시물에 장소가 남지 않는다. | _linkaudit 11-29 |
| 18635 | [DdTnijFh7nG](https://www.instagram.com/p/DdTnijFh7nG/) | PLACE_NOT_EXTRACTED | 해외 | 도쿄 가챠샵 한 곳 소개이고 해외 가게인데 영상 자막의 「하비코로」 말고 가게 이름, 현지 표기, 주소가 화면에 없어 구글 지도와 웹에서 가게를 특정하지 못해서 뽑지 않음(캡션이 「꽝 없이 내가 원하는 가챠 골라서 구매할 수 있는 도쿄 가챠샵 추천」, 「정확한 구글지도 위치 필요하신 분은 💌댓글에 [ 가챠 ] 남겨주시면」을 적음. 4fps 프레임 38장에 간판이 없음) | _rdsfailed 11-29 |
| 18632 | [DgTYiT0vmhQ](https://www.instagram.com/p/DgTYiT0vmhQ/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 예능 방송 기사 카드 소개이고 장소가 없는 글이라서 뽑지 않음(캡션이 「28일 방송된 tvN '놀라운 토요일' 444회에는」처럼 방송 내용만 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. slide_00.jpg 는 「태연, 촬영 중 후배들 무례함에 버럭..."XX들이 싸가지 없게"」 기사 표지이고 slide_01.jpg ~ slide_03.jpg 는 방송 화면 캡처뿐임) | _rdsfailed 11-29 |
| 18522 | [DemQugZMpPq](https://www.instagram.com/p/DemQugZMpPq/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 인천 맛집 리스트를 보내 준다는 계정 홍보 글이고 장소 이름을 적지 않음, 리스트는 팔로우하고 댓글을 남기면 DM 으로 보내 준다고 해서 뽑지 않음(캡션이 「@incheon.seki < 팔로우 하시고」, 「댓글에 ‘인천맛집’을 남겨주세요.」를 적고 가게 이름과 주소가 없으며, 위치 태그는 지역 「부평」뿐임. 영상 표지는 「인천분들 맛집 리스트 2,000개 받아가세요」 자막과 백반 상차림이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18449 | [DU2JFpEEh_5](https://www.instagram.com/p/DU2JFpEEh_5/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 효소 찜질방 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「”효소“ 라고 댓글 달아주시면 정보 자동 발송됩니다」를 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「효과미친 100% 효소찜질방」 자막이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18448 | [DU2EBtIAsg_](https://www.instagram.com/p/DU2EBtIAsg_/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 글라스톤 근막 관리샵 소개이고 샵 이름을 적지 않음, 샵 정보는 댓글을 남기면 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「댓글에 글라스톤을 적어주면 풀영상과 샵 정보를 알려드릴께요」를 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 글자 없는 시술 장면이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18441 | [Db77YFspe03](https://www.instagram.com/p/Db77YFspe03/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 충북 산골 참숯가마 한 곳 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「진짜 참숯을 뽑아내는 숯가마 인데」, 「조용히 DM으로 정보 드릴께요!」, 「위치는 충북 입니다!」를 적고 숯가마 이름과 주소가 없으며, 위치 태그가 없고 계정 태그 meju.camping 은 숯가마 업체라는 단서가 없음. 영상 표지는 「병도 낫게 해주는 50년 전통 참숯가마」 제목과 숯가마 안 나무 발판이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18424 | [DeQYveQz14Y](https://www.instagram.com/p/DeQYveQz14Y/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 산골 황토 촌캉스 숙소 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「황토와 짚으로 지은 황토 촌캉스 숙소🪵」, 「📌정보가 궁금하신 분들은 댓글에」, 「✔️팔로우를 하셔야 DM 오류가 없더라구요」를 적고 숙소 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「1인 4만원대..??」, 「갓성비 황토 촌캉스」 제목과 초가 지붕 숙소 마당이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18414 | [DfEhRuphiyS](https://www.instagram.com/p/DfEhRuphiyS/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 대나무 숯가마 찜질방 한 곳 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「할인링크 & 이용꿀팁까지 DM 보내드릴게요❤️」, 「이곳이 궁금하다면 댓글에 아무거나 남겨주세요! 💌」를 적고 찜질방 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「전국 유일 대나무 숯가마 찜질방 뭔가 다르네...!!」 제목과 숯불 가마 입구이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18412 | [DfHMHIQv-Yc](https://www.instagram.com/p/DfHMHIQv-Yc/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 해수찜질, 왕쑥뜸, 효소찜질 장소 여러 곳 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「해수찜질, 왕쑥뜸, 효소찜질까지」, 「영상 속 장소 정보는 팔로우 후 DM 💌 주세요!」를 적고 장소 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「필라테스 원장이 추워지면 가는 곳」 제목과 나무 찜질 욕조이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18411 | [Dey8LYqgfnY](https://www.instagram.com/p/Dey8LYqgfnY/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 효도여행 황토방 한옥 숙소 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「부모님 모시고 오면 칭찬받을 수밖에 없는 효도여행 숙소🤎🌿」, 「숙소 정보가 궁금하다면 댓글에 아무 말이나 남겨주세요! 💌」를 적고 숙소 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「방 전체가 황토방 효도여행 끝판왕」 제목과 단풍 속 초가 지붕 숙소이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18410 | [DfHiT_IhH_h](https://www.instagram.com/p/DfHiT_IhH_h/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 야외 바비큐가 되는 참숯가마 찜질방 한 곳 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「🌳 숲속 낭만 터지는 2,000평 규모의 찜질방」, 「“찜질” 댓글 남겨주세요! 정보 보내드릴게요❤️」, 「댓글 남겨주시면 정보 바로 보내드릴게요❤️」를 적고 찜질방 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「요즘 같은 날씨엔 여기 무조건 가야 함」, 「찜질하고 삼겹살까지 먹는 곳?」 제목과 찜질복 차림 야외 고기 상이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18402 | [DgM6kBJTeNZ](https://www.instagram.com/p/DgM6kBJTeNZ/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 서울 근교 스파 세 곳 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「♨️서울에서 지하철로 갈 수 있는 핫한 스파 3곳」, 「💙댓글에 76 남겨주시면 정보하고 전용 할인 링크 보내드릴게요」를 적고 스파 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「지하철로 갈 수 있는」, 「서울근교 핫한 스파 성지 3곳!」 제목과 강과 산이 보이는 노천탕이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18297 | [Dc3hxWXS0td](https://www.instagram.com/p/Dc3hxWXS0td/) | PLACE_NOT_MATCHED | 기간 한정 행사 | 안양 엔터식스 디저트 팝업 「브라운트리 안양 엔터식스점」 소개이고 2026-09 에 연 기간 한정 팝업이 끝나 카카오, 카카오맵 웹, 네이버 어디에도 그 자리 매장이 없어서 뽑지 않음(캡션이 「엥?! 안양에 이런 팝업이 생겼다고?!👀」, 「📍브라운트리 안양 엔터식스점 : 1층 스타벅스 바로 옆」을 적음. 감사 묶음 A 가 확인함) | _rdsfailed 11-29 |
| 18200 | [DeOx8Erj78C](https://www.instagram.com/p/DeOx8Erj78C/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 인스타 공개 페이지에서 열리지 않음(지워졌거나 비공개) | _rdsfailed 11-29 |
| 18199 | [C-wkusoB-Ig](https://www.instagram.com/p/C-wkusoB-Ig/) | PLACE_NOT_MATCHED | 폐업 | 유영이네 삼촌카세: 폐업 | _rdsfailed 11-29 |
| 18108 | [Df2TM2fi-UB](https://www.instagram.com/p/Df2TM2fi-UB/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 핀란드식 사우나와 탄산온천 소개이고 위치를 고정 댓글에만 두어 시설 이름을 적지 않음이라 뽑지 않음(캡션이 「핀란드식 사우나 이렇게 좋은걸 나만 몰랐나?!」, 「온천수에 탄산이 포함된 독특함이 있고」, 「(주말 3만원으로 올랐네요)」, 「위치는 고정 댓글에♡」를 적고 시설 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지 「핀란드식 사우나 이렇게 좋은걸 나만 몰랐나?? (평일기준 1만원대 사우나+탄산온천)」과 프레임 8장은 통나무 사우나, 돔형 사우나, 장작 난로 장면뿐이라 시설 이름이 보이지 않음) | _rdsfailed 11-29 |
| 18105 | [De8yw1_qtEo](https://www.instagram.com/p/De8yw1_qtEo/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 아기랑 가는 천연 탄산온천과 가족탕 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「서울에서 1시간 30분,최근 리뉴얼 한 곳인데」, 「📍장소 궁금하신 분은」 「자유롭게 댓글 남겨주세요.」 「위치랑 이용정보 정리해서 DM으로 보내드릴게요💌」를 적고 시설 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지 「여기 아기랑 갈 수 있다구요…?」 「초신상 돔 사우나+프라이빗 온천」과 프레임 6장은 돔 사우나, 가족탕 입구, 솥밥 상차림 장면이며 PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-29 |
| 18103 | [DgPmAPdP3jP](https://www.instagram.com/p/DgPmAPdP3jP/) | PLACE_NOT_EXTRACTED | 상품 소개 | 다이소 목욕과 사우나 용품 여덟 가지 소개이고 매장이 아니라 상품을 소개한 글이라서 뽑지 않음(캡션이 「단돈 오처넌으로 현명한 목욕하는법-」, 「[제품정보]」 아래 「01. 러블리 하트 샴푸 브러시 1069029 1,000원」부터 「08.우레아 풋크림 1035083 2000원」까지 품번과 가격만 적고 매장 이름이나 주소가 없으며, 위치 태그는 없고 계정 태그는 상품 브랜드 계정 b.ready__official, prepbybready_official 이며, 영상 표지 「다이소 역대급 목욕&사우나템 총정리쇼.zip」 「남대문. 긴장하세요.」와 f01.jpg, f02.jpg 의 다이소 건물 외벽, 나머지 프레임의 진열대 앞 상품 소개 장면뿐이라, 찍은 곳이 남대문 다이소 건물로 보이지만 캡션과 자막이 매장을 소개하지 않음) | _rdsfailed 11-29 |
| 18072 | [DgOLs1YHzvn](https://www.instagram.com/p/DgOLs1YHzvn/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 책 「인생에 한번은 동양철학」 내용 카드뉴스 소개이고 찾아갈 장소가 없는 글이라서 뽑지 않음(캡션이 「절에 갔더니 한 스님이 말해준 버려도 되는 고민 7」, 「이 콘텐츠는 책 #인생에한번은동양철학 의 내용을 참고하여 제작한 카드뉴스 입니다.」를 적고 절 이름이나 주소가 없으며, 위치 태그와 계정 태그가 없고, 사진 10장은 스님과 청년 그림, 「1. 이미 지나간 일」부터 「7. 완벽해야 한다는 생각」까지의 글, 책 표지뿐이라 장소가 보이지 않음) | _rdsfailed 11-29 |
| 18045 | [DdQ6s0WD1eP](https://www.instagram.com/p/DdQ6s0WD1eP/) | PLACE_NOT_EXTRACTED | 해외 | 해외 브랜드 Folds 의 할루미 메뉴 광고 소개이고 매장 위치 없이 온라인 주문만 안내하는 해외 브랜드 광고라서 뽑지 않음(캡션이 「Grilled halloumi + fresh flavors = pure Folds goodness. 🌿🧀」, 「Order your Halloumi Med Now!」와 주문 사이트 주소만 영어로 적고 매장 이름이나 지점, 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지 「Halloumi Med」 「FOLDS」와 프레임 8장은 화덕 빵에 소스, 할루미 치즈, 토마토, 올리브를 넣는 조리 장면뿐이라 매장 간판이나 지점이 보이지 않음) | _rdsfailed 11-29 |
| 17960 | [DejcrBLssE3](https://www.instagram.com/p/DejcrBLssE3/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 대전 경락 피부관리샵 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「📌(저장•공유)갓성비샵 6탄❤️‍🔥 네이버 리뷰도 거의 없는!」, 「얼굴+목+데콜테💆🏻‍♀️」와 해시태그 「#대전경락」 「#대전피부관리」만 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지 「대전 ⭐3만원대⭐ 경락샵(6탄)」 「얼굴+목+데콜테」와 프레임 17장은 관리 장면과 「오늘도 대전 갓성비 경락샵 찾아왔어요!」, 「여긴 3만원대!」 같은 자막뿐이고 마지막 f17.jpg 말풍선이 「댓글주시면! 샵 정보 쏠게용」이라, 지시의 「이름이 끝까지 없으면 실패」와 같은 결론이지만 화면대로 DM 글로 분류하고 PARSE_GUIDE 14번대로 이름을 찾지 않음) | _rdsfailed 11-29 |
| 17952 | [Dd-5qAMxoqi](https://www.instagram.com/p/Dd-5qAMxoqi/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 부산 사상 화덕 피자집 소개이고 가게 이름을 적지 않음, 캡션과 영상 어디에도 상호와 지점이 없어서 뽑지 않음(캡션이 「믿기 힘들겠지만? 요게 재주문율 1위래요🤣」, 「지점이 몇군대 있더라구요」, 「블루베리+크림치즈+치즈 조합이라」와 해시태그 「#사상맛집」 「#사상구맛집」만 적고 가게 이름과 주소가 없으며, 위치 태그는 도시 이름 「Busan 釜山, South Korea」뿐이고 계정 태그가 없고, 영상 프레임 12장과 0.5초 간격 프레임 43장(w_parse/Dd-5qAMxoqi/d001.jpg ~ d043.jpg)의 자막은 「부산에 있는 특이한 피자집」, 「부산 신라대 근처」, 「블루베리...?」, 「크림치즈+블루베리」, 「화덕으로 구운 거라」, 「시금치 소스도 주시고」, 「메이플 시럽..♥」뿐이며 가게 안 장면과 그릇, 마지막 장면(w_parse/Dd-5qAMxoqi/full_end.jpg)에도 간판이나 메뉴판 이름이 보이지 않아 지시대로 이름을 정할 수 없음) | _rdsfailed 11-29 |
| 17944 | [DgG8FevE7pJ](https://www.instagram.com/p/DgG8FevE7pJ/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 성남 복정동 주거형 오피스텔 분양 광고 소개이고 단지 이름을 적지 않음, 댓글을 남긴 사람에게만 알려 주는 글이라서 뽑지 않음(캡션이 「(광고) 성남 복정동 8호선 초역세권 뜸❗」, 「전용 84타입 + 남측향 100% 배치」, 「💬댓글에 ’위례‘ 남기기!」와 해시태그 「#위례분양」만 적고 단지 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 사진 7장은 조감도와 「성남 복정동 8호선 초역세권 뜸」, 「8호선 남위례역 초역세권!」, 「전용 84m²의 주거형 오피스텔」, 「여기가 궁금하다면?」 「위례 댓글 남기기!」 같은 광고 문구, 노선도와 지도의 「SITE」 표시뿐이라 단지 이름이 보이지 않음) | _rdsfailed 11-29 |
| 17852 | [DgKdx9NzaLT](https://www.instagram.com/p/DgKdx9NzaLT/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 성남 모란역 경락 마사지 숍 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「모란역 1분거리라」, 「아무댓글 남기시면 정보 보내드려요💌」를 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「모란역 60분 48,000원 갓성비 경락샵」 자막이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-26 |
| 17827 | [Df1c9WKkyrS](https://www.instagram.com/p/Df1c9WKkyrS/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 두루두루 아티스트 컴퍼니 채용 공고 소개이고 찾아가 먹거나 즐길 장소가 없는 글이라서 뽑지 않음(캡션이 「➊ 모집 분야」 「• 음원반 유통 및 사업 담당 (경력)」, 「➋ 서류 접수」 「• 기간: ~ 11/24(화) 자정」, 「• 지원 방법: 프로필 링크 내 두루두루 커리어 페이지」를 적고 장소 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 캐러셀 4장은 「2026 DRDR RECRUIT」 「인재영입」 표지와 「모레코즈 / 음원반 유통 및 사업 담당」, 「글로벌 파트너십, 마케팅 프로젝트 리드」, 「비주얼 팀 / 비주얼 크리에이티브, 팩토리 리드」 직무 설명뿐이라 소개한 가게가 보이지 않음) | _rdsfailed 11-25 |
| 17820 | [Dfy4h0gywdy](https://www.instagram.com/p/Dfy4h0gywdy/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 강원도 북유럽 감성 글램핑 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「💬 댓글에 [ “핀란드” ] 남겨주시면」, 「💌 장소 정보 + 예약 링크 1초만에 DM 보내드릴게요」를 적고 글램핑 이름과 주소가 없으며, 위치 태그와 계정 태그가 없음. 영상 표지는 「핀란드야? 한국이야! 북유럽 5성급 글램핑 찾았다」 제목과 눈 덮인 돔 텐트 단지이고, PARSE_GUIDE 14번대로 프레임에서 이름을 찾지 않음) | _rdsfailed 11-25 |
| 17819 | [DgHllmcz8_1](https://www.instagram.com/p/DgHllmcz8_1/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 강원 고성 스파 리조트 한 곳 소개이고 리조트 이름을 적지 않음이라서 뽑지 않음(캡션이 「눈이 내려앉으면 창밖이 스위스처럼 바뀌는 리조트가 있더라구요.」, 「✔️ 거대한 바위산이 정면으로 보이는 객실」, 「#고성펜션 #스파리조트」를 적고 리조트 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지와 프레임 6장, 1초 간격으로 더 뽑은 11초 전체 프레임은 「창밖이 스위스 같은 설산뷰 리조트」 제목과 「창밖 바위산에」, 「온 것 같은」, 「곳이에요」, 「하얀 산을」, 「바라보다가」, 「산이 보이는」, 「실내 스파에서」, 「높은 층 카페에서」, 「커피 한 잔이면」, 「하루가」, 「완성돼요」 자막과 바위산, 호텔 건물, 객실, 스파, 카페 장면뿐이라 간판, 로고, 객실 안내문으로 이름이 보이지 않음. f02 건물 탑의 세로 글자는 확대해도 읽히지 않아 바위산 모양으로 리조트를 추측하지 않음) | _rdsfailed 11-25 |
| 17789 | [DfHF22wzbhh](https://www.instagram.com/p/DfHF22wzbhh/) | PLACE_NOT_EXTRACTED | 상품 소개 | 전자레인지 알리오올리오 레시피와 올리브오일 공구 소개이고 레시피와 공구 상품만 다룬 글이라서 뽑지 않음(캡션이 「해외에서 핫한 그 레시피! 직접 만들어봤는데...」, 「🔥영상속 갓성비 유기농 올리브오일 만원대로 최저가 공구중🙋🏻‍♀️」, 「➡️프로필 링크에서 구매 가능합니다!」와 「🛒 재료」, 「👩‍🍳 만드는 법」 여섯 단계만 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지 「해외에서 난리난 렌지로 만드는 알리오올리오」와 프레임 15장은 집 주방에서 마늘 오일과 파스타를 만드는 장면, 「FINCA LA ROCA」 올리브오일 병, 「민사장」 표시와 만드는 과정 자막뿐이라 가게 간판이나 주소가 보이지 않음) | _rdsfailed 11-24 |
| 17775 | [DfLtzEYIDoi](https://www.instagram.com/p/DfLtzEYIDoi/) | PLACE_NOT_EXTRACTED | 상품 소개 | 올리브영 블랙 프라이데이 추천 상품 네 가지 소개이고 매장이 아니라 상품을 소개한 글이라서 뽑지 않음(캡션이 「올리브영 블랙 프라이데이때」 「사야 할 추천템 4가지 모아왔습니다」 아래 「1️⃣ 쿠보타 딸기 찹쌀떡」, 「2️⃣ 가히 블루콰티카 솔리드 퍼퓸」, 「3️⃣ 체이싱래빗 글로우 프렙 비타 버블 마스크」, 「4️⃣ 필리밀리 멀티 트래블 파우치 헬로키티」를 적고 매장 이름이나 지점, 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지 「11월 올영 블랙프라이데이 꼭 사야하는 추천템 4가지」와 프레임 18장은 책상 위에서 네 상품을 보여 주는 장면과 상품 이름 자막, 「올영 블프 기간 11/1 ~ 11/7 13,000원으로 구매 가능」 자막뿐이라 매장 간판이나 지점이 보이지 않음) | _rdsfailed 11-24 |
| 17769 | [DfyO_VQAI8C](https://www.instagram.com/p/DfyO_VQAI8C/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | AI NLP 엔지니어 부트캠프 모집 광고 소개이고 찾아가 먹거나 즐길 장소가 없는 글이라서 뽑지 않음(캡션이 「10주로 완성하는 RAG, LLM 실무 경험,」, 「AI NLP 엔지니어 부트캠프🔥」, 「✅ 역 도보 2분 거리 전문 교육장」, 「📌 모집 일정」 「~ 2026.12.21(월) 18시」를 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지와 프레임 14장은 「AI 엔지니어 채용 공고 역량 다 준비됐나요?」 체크리스트, 「멋사 AI NLP 부트캠프에서는 10주면 돼요」, 「12월 21일(월) 18시 모집 마감」, 「12.23 개강 ,  동대문역사문화공원역 도보 2분」, 「지금 지원하기」 버튼 같은 광고 화면뿐이라 소개한 가게가 보이지 않음) | _rdsfailed 11-24 |
| 17717 | [Deg9AE_TC0j](https://www.instagram.com/p/Deg9AE_TC0j/) | PROCESSING_FAILED | 장소가 없는 글(뉴스, 정보, 일상) | 네이버 AI탭에 넣는 혼놀 코스 프롬프트 소개이고 장소는 네이버 AI 답변과 네이버지도 화면의 예시로만 나와서 뽑지 않음(캡션이 「[프롬프트 공유] 여러분 공강날 누워있지 마세요!!!! 🙏🏻🥺」와 「사용 방법: 네이버 홈 화면 검색창 오른쪽 AI탭 아이콘 누르기 > 이 프롬프트를 넣고! 가고 싶은 지역만 바꿔서 실행 > 혼놀 코스 추천받기 ♡」만 적고 가게 이름과 주소가 없으며, 「댓글에 ‘혼놀’ 적어주시면 프롬프트 링크 보내드릴게요!」는 장소가 아니라 프롬프트를 보내 준다는 말이고, 위치 태그와 계정 태그가 없으며, 영상 표지 「야무진 혼놀코스 대신 짜드립니다」와 프레임 15장 가운데 f08 「네이버 AI탭이 짜준 혼놀코스」(망원동, 을지로, 시청역, 용산역, 대전역 코스를 적은 AI 답변), f10 망원역 혼놀 코스를 묻는 AI 답변, f11 네이버지도의 국립현대미술관 서울 화면(「전시나 관람 같은 것들은 바로 예약까지 가능」)은 앱 화면 예시이고, 나머지 프레임은 길, 버스 안, 한옥 마당, 지하철역, 벚꽃 길에서 찍은 장면과 「혼놀 코스 야물딱지게 짜주는 프롬프트를요」, 「혼자 시간은 보내고 싶은데 어디서 뭐할지 모르겠다면」 같은 자막뿐이라 따로 소개한 장소가 없음) | _rdsfailed 11-22 |
| 17712 | [DffDKSJKSW1](https://www.instagram.com/p/DffDKSJKSW1/) | PROCESSING_FAILED | 장소 이름을 적지 않음 | 다시 문을 연 크리스마스 빌리지 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「📩 좋아요 + 저장 후 아무댓글 남겨주시면」, 「위치와 링크보내드릴게요!」라고 적어 댓글을 단 사람에게만 위치와 링크를 보내 준다고 하고, 「🎄 크리스마스 빌리지 안내」 아래 「운영시간 13:00 ~ 22:00」과 어트랙션 이용권 가격, 눈 내리는 시간만 적을 뿐 빌리지 이름을 적지 않음, 주소, 위치 태그, 계정 태그도 없음) | _rdsfailed 11-22 |
| 17702 | [Df-26ZOyHnp](https://www.instagram.com/p/Df-26ZOyHnp/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 서울 근교 크리스마스 마을 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「📌 장소 정보가 궁금하신 분들은 아무 댓글이나 남겨주세요☺️」, 「⚠️팔로우를 하셔야 DM 오류가 없더라구요 😂」, 「❤️ 프로필링크 199번에서도 확인할 수 있어요!」라고 적어 장소를 댓글을 단 사람에게 DM 으로 보내거나 프로필 링크로만 알려 주고, 「✔️ 핀란드 산타 재단 공식 파트너」, 「✔️ 서울 근교 1시간 거리」 같은 설명만 있을 뿐 마을 이름을 적지 않음, 주소, 위치 태그, 계정 태그도 없음) | _rdsfailed 11-22 |
| 17693 | [Dd82M32oJeV](https://www.instagram.com/p/Dd82M32oJeV/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 잠들기 전에 듣는 팝송 플레이리스트 소개이고 찾아갈 장소가 없는 글이라서 뽑지 않음(캡션이 「밤 새벽 감성 폭발 극락 팝송 플리 상태」와 「하루 잘 보내구 침대에서 잠 자기전 생각하거나 감성빠지고 싶을때 듣고싶은 이런 갬성 팝송음악 띵곡 명곡 추천」만 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 영상 표지와 프레임 33장은 침대 위 개구리 그림과 「밤 새벽 극락가는 팝송 플리 상태」, 「잠들기 전 듣기좋은 감성 POP」 자막, 음악 재생 화면의 가수와 곡 이름(Hotel Ugly의 Shut up My Moms Calling, Lauv의 Never Not, Henry Moodie의 drunk text, vaultboy의 everything hits me at once, she & him의 i thought i saw your face today, wave to earth의 seasons, Hayd의 Closure, Fran Vasilić의 Hypotheticals, sapientdream, Slushii의 past lives)뿐이라 간판, 주소, 가게 이름이 보이지 않음, Hotel Ugly는 숙소가 아니라 가수 이름임) | _rdsfailed 11-22 |
| 17692 | [DfpWyeohbbh](https://www.instagram.com/p/DfpWyeohbbh/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 지식 유튜브 채널 다섯 개 소개이고 찾아갈 장소가 없는 글이라서 뽑지 않음(캡션이 「<지적 호기심을 채워줄 유튜브 채널 TOP 5>를 소개합니다!」 아래 「<조승연의 탐구생활>」, 「<최성운의 사고실험>」, 「<장동선의 궁금한 뇌>」, 「<셜록현준>」, 「<김지윤의 지식Play>」를 적고 가게 이름과 주소가 없으며, 위치 태그가 없고 계정 태그는 totalintelli, cloud.choi, hyunjoon88, curious.brain.lab 네 개이며, 영상 표지 「지식 유튜브 채널 추천 TOP 5 !!」와 프레임 45장은 방 안에서 채널을 하나씩 설명하는 자막(「다섯 곳을 소개 드리겠습니다.」, 「오늘 소개 드린 다섯 채널 외에도」)과 유튜브 채널 화면뿐이라 간판, 주소, 가게 이름이 보이지 않음) | _rdsfailed 11-22 |
| 17672 | [Df6xOF_s6nE](https://www.instagram.com/p/Df6xOF_s6nE/) | PLACE_NOT_EXTRACTED | 상품 소개 | 복분자주 「분자」의 방어페스타 상품 광고이고 가게 이름이 캡션과 화면 어디에도 없어서 뽑지 않음(캡션이 「대방어에 분자 안먹어봤으면 방어 안먹은거임」, 「지금 분자가 방어페스타 기간으로」, 「한병만 사도 방어 식당 무료 이용권 준다니까」, 「자세한 건 공식몰 확인해보세요!」만 적고 가게 이름과 주소가 없으며, 위치 태그와 계정 태그가 없고, 해시태그는 #분자 #boonza #방어페스타 #아부리방어 #방어 이며, 17.8초 영상을 초당 4장(71장)으로 다시 봐도 방어회 접시, 분자 병, 파김치가 놓인 식탁 장면과 「미식가 최자님이 출시했다는 복분자주 분자」, 「지금 분자가 방어페스타를 해서 한병만 사도 식당 무료 이용권 준다네요..」 같은 자막뿐이라 간판, 메뉴판, 가게 이름이 보이지 않음) | _rdsfailed 11-21 |
| 17659 | [Df9JCSTMu42](https://www.instagram.com/p/Df9JCSTMu42/) | PLACE_NOT_EXTRACTED | 레시피와 집밥 | 쫀득한 소금 카라멜 만들기 레시피 글이라 소개한 장소가 없음(캡션이 「쫀득한 소금 카라멜 만들기」와 사각틀 1개 분량의 [재료] 목록, [만들기] 일곱 단계, 초콜릿 코팅 방법만 적고 가게 이름과 주소가 없으며, 해시태그는 #베이킹 #baking #레시피 이고, 위치 태그와 계정 태그가 없고, 영상의 표지와 프레임 18장에는 주방에서 카라멜을 끓이고 굳혀 자르는 장면과 만드는 과정 자막(「연말에 선물하기 좋은 베이킹이요?」, 「전 이 카라멜 추천드려요」 등)뿐이라 가게 이름, 간판, 주소가 보이지 않음) | _rdsfailed 11-20 |
| 17603 | [Dei5MbUghP-](https://www.instagram.com/p/Dei5MbUghP-/) | PLACE_NOT_MATCHED | 카카오에 없음 | 초목소옥: 카카오에 없음 | _rdsfailed 11-19-3 |
| 17503 | [CtyKMj5Aksx](https://www.instagram.com/p/CtyKMj5Aksx/) | PLACE_NOT_MATCHED | 폐업 | 내사랑: 폐업 | _rdsfailed 11-19-2 |
| 17431 | [DfuFN0WzeB9](https://www.instagram.com/p/DfuFN0WzeB9/) | PLACE_NOT_MATCHED | 지점을 정할 수 없음 | 일본에 사는 한국인이 요시노야(吉野家)에서 카쿠니(厚切り豚角煮定食)를 먹는 영상인데, 캡션과 자막과 영상 어디에도 지점 이름, 간판, 창밖, 위치 태그가 없고 카쿠니 정식은 일본 전국 매장의 저녁 메뉴라서 지점을 정할 수 없음(ambiguous_branch) | _rdsfailed 11-19-2 |
| 17424 | [Df05N6LS-2H](https://www.instagram.com/p/Df05N6LS-2H/) | PLACE_NOT_MATCHED | 카카오에 없음 | 마이두쫀쿠: 카카오에 없음 | _rdsfailed 11-17 |
| 17412 | [Dc8p_gay1vw](https://www.instagram.com/p/Dc8p_gay1vw/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 하우스 음악 플레이리스트 소개이고 소개한 장소가 없음(캡션이 「자동차 하우스의 세계로~」와 해시태그 음악추천, 플레이리스트, 하우스뮤직, housemusic, rallyhouse 뿐이라 가게나 공연장 이름과 주소가 없고, 위치 태그와 계정 태그도 없음) | _rdsfailed 11-17 |
| 17411 | [DfCJSBAp8C_](https://www.instagram.com/p/DfCJSBAp8C_/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 저점매수 아티스트 5선 추천 영상이고 소개한 장소가 없음(캡션이 「(저장) 저점매수 아티스트 5선」과 시청자에게 저점매수 아티스트를 추천해 달라는 말, 마이크 협찬 인사뿐이라 가게나 공연장 이름과 주소가 없고, 위치 태그가 없으며, 계정 태그 여섯 개 가운데 hollyland.kr 은 마이크 협찬 업체이고 나머지 다섯 개(arc.wnsday, itspluggboi, arc.hype, kimbanourke, bandsanbo)는 5선과 같은 수라 소개한 아티스트 계정으로 보이며 장소로 소개한 말이 없음) | _rdsfailed 11-17 |
| 17407 | [DcI32AEAzzG](https://www.instagram.com/p/DcI32AEAzzG/) | PLACE_NOT_MATCHED | 장소가 없는 글(뉴스, 정보, 일상) | 도쿄 여행 앱 뚜르제이를 홍보하는 릴스이고 캡션과 자막은 앱 기능만 설명하는데, 앱이 영상 속 앱 화면의 예시 일정에만 나온 Google 장소 긴자 이토야와 긴자 라이온 비어홀 본점을 붙여서, 사용자 결정(앱 화면 예시에만 나온 장소는 소개한 장소가 아님)으로 두 연결을 연결 감사 7차에서 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-17 relink_linkaudit_20261117) | _linkaudit 11-17 |
| 17344 | [DftJUPAybh7](https://www.instagram.com/p/DftJUPAybh7/) | PLACE_NOT_MATCHED | 장소가 없는 글(뉴스, 정보, 일상) | 부산 장전동 에그타르트 가게 후기인데 가게 이름이 캡션과 사진 어디에도 없음(캡션은 「<장전동편>」과 에그타르트를 100개쯤 사 먹었다는 후기와 해시태그뿐이고, 사진 한 장에는 접시 위 에그타르트 두 개와 「부산 에그타르트 1위」, 「심지어 2천원임」 같은 후기 글자만 있으며 간판, 포장, 영수증, 위치 태그, 계정 태그가 없음) | _rdsfailed 11-16 |
| 17331 | [DfmBHzwI6v0](https://www.instagram.com/p/DfmBHzwI6v0/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 에디터가 자주 찾아보는 유튜브 채널 다섯 곳을 모은 글이고 찾아가라고 소개한 장소가 없음(캡션이 채널 이름과 운영자 계정 이름만 적었고, 위치 태그는 시 단위 「서울」이며, 계정 태그 다섯 개는 모두 채널 운영자의 개인 계정이라 가게나 시설이 아님) | _rdsfailed 11-15 |
| 17329 | [DfSAmOePfQL](https://www.instagram.com/p/DfSAmOePfQL/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 클래식 곡 세 개를 추천하는 음악 글이고 소개한 장소가 없음(캡션이 곡 목록과 해시태그만 적었고 가게나 공연장 이름과 주소가 없으며, 위치 태그와 계정 태그도 없음) | _rdsfailed 11-15 |
| 17271 | [DfSgeuSzOEg](https://www.instagram.com/p/DfSgeuSzOEg/) | PLACE_NOT_MATCHED | 장소 이름을 적지 않음 | RELAX 라는 타이 마사지 가게 영상인데 가게 이름과 위치를 고정 댓글에만 둔다고 해서 캡션과 영상에는 장소 이름을 적지 않음(영상 끝 자막 「위치랑 매장명은 고정 댓글에 적어둘게요」), 앱이 영상의 「RELAX」 낱말로 붙인 북한산 우이동의 베이커리 카페 옥류헌릴렉스 연결을 연결 감사 5차에서 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-15 relink_linkaudit_20261115) | _linkaudit 11-15 |
| 17266 | [DdqxuLisqkQ](https://www.instagram.com/p/DdqxuLisqkQ/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 둥근 금속 쟁반의 쌀밥 위에 구운 고기 덩어리를 올려 두고 포크와 검은 장갑 낀 손으로 가른 뒤 볶은 아몬드 조각을 뿌리는 14.1초 영상이고, 가게 이름이 캡션과 화면 어디에도 없음(캡션과 위치 태그와 계정 태그가 없고, 화면에 자막, 간판, 메뉴판, 그릇 글자가 없으며, 위쪽 배경은 어두운 옷과 흐린 바닥뿐이고, 소리로는 말소리 없는 노래만 들림) | _rdsfailed 11-15 |
| 17245 | [DdbmE0nMU30](https://www.instagram.com/p/DdbmE0nMU30/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 검은 장갑을 낀 두 손이 스테인리스 쟁반에 담긴 빨간 소스 고기 덩어리를 결대로 찢는 8.5초 영상이고, 가게 이름이 캡션과 화면 어디에도 없음(캡션과 위치 태그와 계정 태그가 없고, 화면에 자막, 간판, 메뉴판, 포장 글자가 없으며, 뒤쪽 선반의 흰 통 라벨은 흐려 읽을 수 없고, 소리로는 말소리 없는 음악만 들림) | _rdsfailed 11-15 |
| 17241 | [DfovOsHSDL-](https://www.instagram.com/p/DfovOsHSDL-/) | PROCESSING_FAILED | 장소가 없는 글(뉴스, 정보, 일상) | 흰 티셔츠를 입은 사람이 나무 책상 앞에 앉아 머리카락을 넘기는 모습을 목 아래부터 찍은 7.7초 영상이고, 캡션의 도서관은 찍은 자리를 가리킬 뿐이며 이름이 캡션과 화면 어디에도 없음(캡션은 「도서관 찐따자리 내꼬」 한 줄이고 위치 태그와 계정 태그가 없으며, 화면 글자는 처음부터 끝까지 같은 제목 자막 한 줄뿐이고, 책상 뒤 빨간 의자 등받이와 흰 칸막이에도 읽을 수 있는 글자가 없음) | _rdsfailed 11-15 |
| 17236 | [DcslOK8MoSj](https://www.instagram.com/p/DcslOK8MoSj/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 진열대와 상자가 놓인 매장 안 탁자에서 배달 온 빨간 국물 해장국과 밥 두 공기, 김치와 파김치를 먹는 60.5초 먹방인데 가게 이름이 캡션과 화면 어디에도 없음(캡션은 「2시간 뒤에 또 먹방...?!!」 한 줄이고 위치 태그와 계정 태그가 없으며, 화면 글자는 제목 「2시간 뒤 또 먹는다고?」와 「배달인데도」, 「또 시켜 먹자 여기」 같은 자막뿐이고, 그릇과 포장에서 읽히는 글자는 흰 뚜껑 옆 띠의 「…ㅅ집」과 빨간 밥그릇 그림, 그 뒤 흐려 읽을 수 없는 두 글자뿐이라 가게 이름을 가를 수 없음) | _rdsfailed 11-13-2 |
| 17230 | [DfonApVk-Ru](https://www.instagram.com/p/DfonApVk-Ru/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 용산 청년안심주택 일반공급 입주자 모집(만 19~39세 무주택, 무작위 추첨, 11/15 밤 12시 마감)을 안내하는 카드 여덟 장이고, 주택 입주자 모집 안내는 찾아가라고 소개한 장소가 아닌 정보 글이라 뽑지 않음(단지 이름은 슬라이드에 「용산 청년주택」과 「청년안심주택」으로만, 캡션에 「용산 청년안심주택」으로만 적혀 있고, 위치는 슬라이드의 「효창공원앞역 도보 5분!」, 「용산 효창공원앞역 5분」, 「용산 역세권」과 캡션의 「효창공원앞역 도보 5분」뿐이라 도로명이나 지번 주소가 없으며, 위치 태그와 계정 태그가 없음) | _rdsfailed 11-13-2 |
| 17229 | [Dfn-ZMUo8-W](https://www.instagram.com/p/Dfn-ZMUo8-W/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 세무사 시험 수석 합격자의 AI 안경 부정행위 의혹과 2023년 중국 대입 시험 가오카오 고사장에 등장한 EMP 총을 다룬 뉴스 카드 네 장이고, 찾아가라고 소개한 장소가 없어 뽑지 않음(캡션은 조선일보 기사를 옮긴 글로 장소는 이름 없는 「산둥성 지난의 한 고사장」뿐이고 위치 태그와 계정 태그가 없으며, 슬라이드는 보안요원 사진과 제목 「"Ai 100프로 막는다" 중국의 Ai 대처 근황」, 온라인 게시판의 합격수기 캡처, 기사 캡처 「"부정행위 절대 못해" 中대입 시험장에 등장한 '첨단무기' 정체는?」, 댓글 캡처뿐이라 가게, 시설, 주소가 나오지 않음) | _rdsfailed 11-13-2 |
| 17198 | [DcJAxxAy3l2](https://www.instagram.com/p/DcJAxxAy3l2/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 남양주의 한 사찰에서 고양이들이 쉬고 간식을 받아먹는 모습을 담은 14.2초 영상인데 사찰 이름이 캡션과 화면 어디에도 없고, 화면 글자는 제목 「Namyangju」와 자막 「냥플스테이 하기 좋은 남양주 사찰」, 여러 절에 두루 쓰는 대웅전 현판과 주련뿐임 | _rdsfailed 11-13 |
| 17171 | [DafaxMzEj2T](https://www.instagram.com/p/DafaxMzEj2T/) | PLACE_NOT_MATCHED | 폐업 | 앱이 붙인 유원티씨에스(광나루로4나길 16 101호)는 같은 건물의 청소대행 업체라 연결 감사 3차에서 뺐고, 캡션이 소개한 북성수 카페 스프레이하우스는 카카오와 네이버에 없고 블로그가 폐업과 영업 종료를 적어 문을 닫은 것으로 봄(2026-11-13 relink_linkaudit_20261113 뒤 장소가 남지 않아 실패로 바뀜) | _linkaudit 11-13 |
| 17069 | [DfhMHiotdxj](https://www.instagram.com/p/DfhMHiotdxj/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 클래식 음악을 취미로 권하며 입문곡 네 곡(라흐마니노프 교향곡 2번 3악장, 차이콥스키 교향곡 6번 3악장, 베토벤 피아노 협주곡 5번 2악장, 차이콥스키 바이올린 협주곡)을 공연 영상과 함께 추천하는 영상이고, 찾아가라고 소개한 장소가 없어 뽑지 않음(캡션은 「무슨 취미를 가져야 할지 모르겠다는 답답한 소리들 하지 말고 클래식 한 번 들어봐」 한 문장이고 위치 태그와 계정 태그가 없으며, 자막에도 공연장, 음반 가게, 카페 이름이 없음. 3.2~5.0초 자막 뒤에 끼운 공연장 사진은 지난 공연 안내가 뜬 배경이고, 곡마다 붙인 방송 공연 영상의 연주회장도 이름이 나오지 않음) | _rdsfailed 11-11 |
| 17056 | [DM2lPuRJk0m](https://www.instagram.com/p/DM2lPuRJk0m/) | PLACE_NOT_MATCHED | 폐업 | CGV 명동역 씨네라이브러리: 폐업 | _rdsfailed 11-11 |
| 17037 | [DfeSgl7Owyf](https://www.instagram.com/p/DfeSgl7Owyf/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 온천 노천탕이 딸린 카라반 숙소 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션이 「댓글에 '정보' 남겨주시면」 숙소 이름과 링크를 DM 으로 보내 준다고 적었고, 숙소 이름과 지역과 주소가 캡션 어디에도 없으며, 위치 태그와 계정 태그가 없음) | _rdsfailed 11-11 |
| 17012 | [DfbKlIaAttt](https://www.instagram.com/p/DfbKlIaAttt/) | PLACE_NOT_MATCHED | 기간 한정 행사 | 캡션은 홍대 AK PLAZA 1층에서 11/6~11/19 에 여는 오도넛 기간 한정 팝업을 소개했는데 앱이 한남동의 오도넛 한남을 붙였고, 팝업 장소는 지도에 올라 있지 않아 정콩 결정으로 연결을 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-09 relink_linkaudit_20261109) | _linkaudit 11-09 |
| 17011 | [DfWxsvgj71J](https://www.instagram.com/p/DfWxsvgj71J/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 5년 차 약사 수민 님 인터뷰 소개이고 장소 이름을 적지 않아 뽑지 않음(캡션은 병원과 약국을 오가며 일하는 이야기, 「약사님 보러 이 약국 와요!」라는 말에서 얻는 보람, 책과 글과 작은 요리로 쉬는 시간을 소개할 뿐 약국, 병원, 카페 이름이 없고, 위치 태그가 없으며 계정 태그와 공동 작성자는 인터뷰이 개인 계정 suemiinn 뿐임. 슬라이드 12장은 「FASHION SANGSA」 표기가 붙은 인물 사진 위에 질문과 답을 적은 칸인데, 일하는 곳은 「병원과 약국」, 「이 약국」으로만, 쉬는 곳은 「카페」로만 적었고, 카페 두 곳의 실내 사진에도 간판, 컵 로고, 메뉴판 글자가 없음) | _rdsfailed 11-09-2 |
| 16979 | [DfeMycBNcKf](https://www.instagram.com/p/DfeMycBNcKf/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 인천 방어회 가게 소개이지만 가게 이름을 적지 않음(캡션은 「저만알고싶어서 치졸하게 팔로우+아무댓글달면 알려드릴게요」와 해시태그 #인천맛집 #방어 #방어맛집 #인천방어, 도시 단위 위치 태그 「인천」뿐이고, 15.8초 영상은 「인천 히든맛집 풀기 (5/100)」, 「인천에서 아직 안유명한 이집」 자막 아래 방어회와 묵은지를 먹는 장면이라 간판, 메뉴판, 영수증, 워터마크에 가게 이름이 없음) | _rdsfailed 11-09 |
| 16881 | [DfZXbXmHSDq](https://www.instagram.com/p/DfZXbXmHSDq/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 개발자 취업 준비생에게 회사 기술 블로그를 근거로 다음 프로젝트를 제안하는 서비스(원티드 AI Championship 2026 TOP 20) 소개이고 가게나 장소 이름이 캡션과 슬라이드 어디에도 없음(캡션은 111개 회사 기술 블로그 조사와 필자 표기, 프로필 링크 안내, 해시태그 #SYDE #사이드프로젝트뿐이고 위치 태그와 계정 태그가 없으며, 슬라이드 10장은 표지, SYDE blog 글 「Refactor.me 1편」 화면 7장, 글쓴이 소개, @syde.kr 로고뿐이라 가게 간판, 상호, 주소가 나오지 않음) | _rdsfailed 11-06-5 |
| 16841 | [DfWSwNOPMg6](https://www.instagram.com/p/DfWSwNOPMg6/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 캡션은 「손도 못씻는데 왜 백만원일까」 한 줄과 「by Higgsfield」 표기, 해시태그 다섯 개(#softwareengineer #fyp #developerlife #programmingmemes #개발자)뿐이고, 영상은 「POV: 개발자가 고급 호텔을 안가는 이유」 자막 아래 헤드폰을 쓴 남자가 노출 콘크리트 세면대에서 천장에 매달린 물방울 모양 수전 밑에 손을 내밀거나 수전을 잡아 보는 장면이며, 간판, 상호, 워터마크, 주소가 없어 호텔 이름을 비롯한 장소 이름이 화면과 캡션 어디에도 없음 | _rdsfailed 11-06 |
| 16825 | [DfTymHkoJor](https://www.instagram.com/p/DfTymHkoJor/) | PLACE_NOT_EXTRACTED | 상품 소개 | 캡션은 「꿀벌이 꿀찾아왔어요」 한 줄과 꿀단지 이모지, 해시태그 두 개(#레전드 #꿀팁)뿐이고, 영상은 흰 벽 앞에서 한 사람이 「레전드 꿀벌이 알려주는 날먹 앱 TOP3」 자막과 앱스토어 화면으로 설문조사 앱 패널파워, 페이백 쇼핑 앱 챌린저스, 강의 요약 앱 유니브 AI를 차례로 소개하는 장면이며, 화면 글자는 앱 이름과 상품 정보뿐이고 가게 간판, 상호, 주소가 나오지 않아 장소 이름이 화면과 캡션 어디에도 없음 | _rdsfailed 11-06 |
| 16822 | [DfAC5iKpw84](https://www.instagram.com/p/DfAC5iKpw84/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 타이베이 만두집(꿔티에와 비빔 우육면) 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음, 가게 이름을 적지 않음(캡션 「위치가 궁금하다면 팔로우 + ‘만두꼭’ 댓글 남겨주세요. DM으로 알려드릴게요!」, 중국어 캡션 「追蹤我＋留言「鍋貼」，就私訊告訴你！」, 영상 끝 자막도 같은 안내) | _rdsfailed 11-19-2 |
| 16820 | [DfMMk8lpA4q](https://www.instagram.com/p/DfMMk8lpA4q/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 타이베이 시장 볶음밥 가게 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음, 가게 이름을 적지 않음(캡션 「가게 위치가 궁금하시다면? 팔로우하고 댓글에 ‘시장볶음밥’ 남겨주세요!」, 중국어 캡션 「記得追蹤我，並在留言區留下「市場炒飯」，我就把店家資訊傳給你！」, 영상 끝 자막 「어딘지 궁금하시다면? 팔로우하고 댓글에 '시장볶음밥' 남겨주세요!」) | _rdsfailed 11-19-2 |
| 16802 | [DfBMugby4aX](https://www.instagram.com/p/DfBMugby4aX/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 캡션은 인도네시아어 명언 한 줄과 해시태그(#udangronggeng #lobster #reels), 멘션 @sorotan 뿐이고, 영상은 갯가재로 보이는 갑각류가 든 페트병 상자를 시멘트 바닥에 쏟는 장면이며, 간판, 메뉴판, 자막, 워터마크가 없어 장소 이름이 화면과 캡션 어디에도 없음 | _rdsfailed 11-05 |
| 16758 | [DfG47Osn0TS](https://www.instagram.com/p/DfG47Osn0TS/) | PLACE_NOT_MATCHED | 카카오에 없음 | 캡션은 경남 밀양의 한옥 스테이 고요담을 소개했는데 앱이 창원 사파동의 카페 고요담을 붙였고, 밀양의 고요담은 카카오 검색 API 와 카카오맵 웹에 없어(not_on_kakao) 정콩 결정으로 연결을 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-09 relink_linkaudit_20261109) | _linkaudit 11-09 |
| 16744 | [DchUTeiytOR](https://www.instagram.com/p/DchUTeiytOR/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 숙소 정보를 DM 으로만 알려 주고, 캡션과 영상 어디에도 숙소 이름과 지역이 없음 | _rdsfailed 11-03 |
| 16742 | [DcB7ff-uvYZ](https://www.instagram.com/p/DcB7ff-uvYZ/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 에폭시 레진 테이블 제작 영상이고 캡션과 프레임에 장소 이름이 없음 | _rdsfailed 11-03 |
| 16737 | [DfM8h6AT2FY](https://www.instagram.com/p/DfM8h6AT2FY/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 제주 독채 숙소 한 곳을 둘러보는 영상인데 숙소 이름이 캡션과 화면 어디에도 없고, 화면 글자는 제목 'JEJU 제주도' 뿐임 | _rdsfailed 11-03 |
| 16722 | [DfGH62PE0q8](https://www.instagram.com/p/DfGH62PE0q8/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 구글 AI 모델 Gemini 4 Carbon 출시 소식 카드뉴스이고 캡션과 10칸 어디에도 장소가 없음 | _rdsfailed 11-03 |
| 16713 | [Dc8QNbGPdgH](https://www.instagram.com/p/Dc8QNbGPdgH/) | PROCESSING_FAILED | 장소 이름을 적지 않음 | 숙소 이름과 예약 링크를 DM 으로만 알려 주고, 캡션과 영상 어디에도 숙소 이름과 지역이 없음 | _rdsfailed 11-03 |
| 16694 | [DeaVvXfgQ7L](https://www.instagram.com/p/DeaVvXfgQ7L/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 캡션, 위치 태그, 계정 태그가 없고 사진은 안경을 쓰고 담배를 문 개를 찍은 밈 사진이라 장소를 알 글자가 없음 | _rdsfailed 11-01 |
| 16693 | [De5dhcjIfbm](https://www.instagram.com/p/De5dhcjIfbm/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | AI 고양이 영상이고 프레임에 장소 이름이 없음 | _rdsfailed 11-01 |
| 16692 | [CrIewXWuLEU](https://www.instagram.com/p/CrIewXWuLEU/) | PLACE_NOT_MATCHED | 폐업 | 문래동멘: 폐업 | _rdsfailed 11-01 |
| 16679 | [DVczPBrD1nb](https://www.instagram.com/p/DVczPBrD1nb/) | PLACE_NOT_MATCHED | 폐업 | 클라이밍파크: 폐업 | _rdsfailed 11-01 |
| 16673 | [DADLkn5zNUV](https://www.instagram.com/p/DADLkn5zNUV/) | PLACE_NOT_MATCHED | 카카오에 없음 | 서울 숙소 모음 글이고 위홈 숙소 마루하우스와 다온HOUSE 가 카카오에 없어(not_on_kakao) 앱이 붙인 다른 장소 연결 두 개를 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-09 relink_photo_20261109) | _linkaudit 11-09 |
| 16664 | [DeRSn2Fg930](https://www.instagram.com/p/DeRSn2Fg930/) | PLACE_NOT_EXTRACTED | 상품 소개 | 연무(스모그)를 주제로 한 밈 영상과 9 Star 고양이수염차 제품 광고이고, 프레임에 장소 이름이 없음 | _rdsfailed 11-01 |
| 16621 | [De86Jx0mRZ1](https://www.instagram.com/p/De86Jx0mRZ1/) | PLACE_NOT_MATCHED | 기간 한정 행사 | 성수 기간 한정 팝업 8곳 모음이고 상시 영업하는 장소를 소개하지 않음 | _rdsfailed 10-29 |
| 16607 | [Ddm1Ejuz9Pg](https://www.instagram.com/p/Ddm1Ejuz9Pg/) | PLACE_NOT_EXTRACTED | 상품 소개 | 토마토콩피 집 요리 레시피이고 만토바 올리브오일(브랜드 제품) 소개라 소개한 장소가 없음(계정 태그 mantova_korea 는 브랜드 계정) | _rdsfailed 10-29 |
| 16604 | [Dc-h-29jyQ0](https://www.instagram.com/p/Dc-h-29jyQ0/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 꽃 사진 11장과 캡션 어디에도 꽃을 찍은 장소(공원, 수목원, 카페 등)의 이름이 없음 | _rdsfailed 10-29 |
| 16597 | [CyIGincSOL8](https://www.instagram.com/p/CyIGincSOL8/) | PLACE_NOT_MATCHED | 폐업 | 앱이 붙인 누데이크 티 하우스(뚝섬로 433)는 캡션이 소개한 매장이 아니라서 정콩 결정으로 연결을 뺐고, 캡션의 성수이로7길 26 누데이크 매장은 카카오와 네이버에 없고 같은 주소에 다른 가게가 있어 문을 닫은 것으로 봄(2026-11-09 relink_20261109 뒤 장소가 남지 않아 실패로 바뀜) | _placeinfo 11-09 |
| 16594 | [DHr4D1HSeix](https://www.instagram.com/p/DHr4D1HSeix/) | PLACE_NOT_MATCHED | 폐업 | 고스트멜로우 성수: 폐업 | _rdsfailed 10-29 |
| 16536 | [De6SHjHiTPR](https://www.instagram.com/p/De6SHjHiTPR/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 축구 뉴스(레알 마드리드 선수 기사)이고 소개한 장소가 없음 | _rdsfailed 10-26 |
| 16534 | [DeNw17fsqNY](https://www.instagram.com/p/DeNw17fsqNY/) | PLACE_NOT_EXTRACTED | 상품 소개 | 장소 이름이 게시물에 없음(카고 팬츠 상품 소개 사진 한 장이고 캡션, 위치 태그, 계정 태그가 모두 없음) | _rdsfailed 10-26 |
| 16529 | [C92E4cwsJLs](https://www.instagram.com/p/C92E4cwsJLs/) | PLACE_NOT_MATCHED | 폐업 | 섬타르 서울숲점: 폐업 | _rdsfailed 10-26 |
| 16520 | [DdS2z-gto7p](https://www.instagram.com/p/DdS2z-gto7p/) | PLACE_NOT_EXTRACTED | 상품 소개 | 미국 미니소의 핑구 굿즈 상품 소개(해외, 브랜드 상품 리뷰) | _rdsfailed 10-26 |
| 16467 | [DbvCErjTIHn](https://www.instagram.com/p/DbvCErjTIHn/) | PLACE_NOT_EXTRACTED | 레시피와 집밥 | 레몬버터파스타 요리 레시피이고 소개한 장소가 없음 | _rdsfailed 10-26 |
| 16466 | [DdlN1c4Tn06](https://www.instagram.com/p/DdlN1c4Tn06/) | PLACE_NOT_EXTRACTED | 레시피와 집밥 | 크림카레 새우파스타 요리 레시피이고 소개한 장소가 없음(위치 태그는 도시 이름인 서울) | _rdsfailed 10-26 |
| 16461 | [DeXObXDJFti](https://www.instagram.com/p/DeXObXDJFti/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 교토 온천 소개이고 장소를 DM 으로만 알려 준다고 해서 뽑지 않음(캡션 「Comment “KYOTO” and we’ll send you our full Kyoto guide, with this onsen and the other places worth knowing.」), 가게 이름을 적지 않음 | _rdsfailed 11-19-2 |
| 226 | [DeL2nS6kz5S](https://www.instagram.com/p/DeL2nS6kz5S/) | PLACE_NOT_EXTRACTED | 상품 소개 | 일본 가챠 상품 소개 | _usershare 10-16 |
| 221 | [DeJgozsgQU9](https://www.instagram.com/p/DeJgozsgQU9/) | PLACE_NOT_EXTRACTED | 상품 소개 | 헤어케어 상품 공구 광고 | _usershare 10-16 |
| 219 | [DeiMjCxD3La](https://www.instagram.com/p/DeiMjCxD3La/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 연예인 방송 뉴스 | _usershare 10-16 |
| 218 | [Dei6KKMGVJZ](https://www.instagram.com/p/Dei6KKMGVJZ/) | PLACE_NOT_EXTRACTED | 기간 한정 행사 | 향수 박람회 어코드 서울 안내(기간 한정 행사)이고 캡션이 행사장을 소개하지 않음(계정 태그에 sfactory_seongsu 가 있음) | _rdsfailed 10-26 |
| 204 | [DeBK0Ofn0uq](https://www.instagram.com/p/DeBK0Ofn0uq/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 마블 캐릭터 소개 | _usershare 10-16 |
| 203 | [Debf_5Fp9eb](https://www.instagram.com/p/Debf_5Fp9eb/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 방송 콘텐츠 편지 영상 | _usershare 10-16 |
| 200 | [DdyV6RID_XW](https://www.instagram.com/p/DdyV6RID_XW/) | PLACE_NOT_EXTRACTED | 장소 이름을 적지 않음 | 숙소 이름이 게시물에 없음(댓글 DM 으로만 안내) | _rdsfailed 10-26 |
| 188 | [DdRdYoeirLX](https://www.instagram.com/p/DdRdYoeirLX/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 천체 사진(블루 말머리 성운) 게시물이고 장소가 없음 | _rdsfailed 10-26 |
| 175 | [DdENhyahBDU](https://www.instagram.com/p/DdENhyahBDU/) | PLACE_NOT_MATCHED | 지점을 정할 수 없음 | 긴자료코: 같은 이름 지점이 여럿이라 정할 수 없음 | _usershare 10-16 |
| 163 | [Dd53FXNvh2I](https://www.instagram.com/p/Dd53FXNvh2I/) | PLACE_NOT_EXTRACTED | 레시피와 집밥 | 상호 없음: 캡션, 표지, 영상 65.8초 전체에 가게 이름이 없고 배달 밀면과 만두를 집에서 먹는 장면과 동네 위치 태그(신불당동)만 있음 | _usershare 10-16 |
| 158 | [Dd3EzTTEwl4](https://www.instagram.com/p/Dd3EzTTEwl4/) | PLACE_NOT_MATCHED | 장소가 없는 글(뉴스, 정보, 일상) | 릴스 콘텐츠 트렌드 마케팅 글 | _usershare 10-16 |
| 153 | [DcyUxu2mdaY](https://www.instagram.com/p/DcyUxu2mdaY/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 인플루언서 채널 운영 팁 | _usershare 10-16 |
| 152 | [DcYUTbZAwS9](https://www.instagram.com/p/DcYUTbZAwS9/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 구글 타임라인 영상 일상 글 | _usershare 10-16 |
| 146 | [DcvdBrzGRO6](https://www.instagram.com/p/DcvdBrzGRO6/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 로맨스 만화 랭킹 | _usershare 10-16 |
| 122 | [DcLi7ipyN4G](https://www.instagram.com/p/DcLi7ipyN4G/) | PLACE_NOT_EXTRACTED | 지워진 게시물 | 인스타에서 지워짐(로그아웃 페이지가 열리지 않고, 로그인한 크롬에서도 Media not found) | _rdsfailed 10-26 |
| 101 | [DCEOgagiy6W](https://www.instagram.com/p/DCEOgagiy6W/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 부산 길거리 음식 물떡을 소개하지만 가게 이름 없이 '부산 여기저기'라고만 적혀 있음 | _usershare 10-16 |
| 99 | [DcdLda6CkMB](https://www.instagram.com/p/DcdLda6CkMB/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 여행 크리에이터 이동 거리 기사 | _usershare 10-16 |
| 97 | [DcddkAeyRn3](https://www.instagram.com/p/DcddkAeyRn3/) | PLACE_NOT_EXTRACTED | 상품 소개 | 에이블리 상의 패션 소개(온라인 상품)이고 장소가 없음 | _rdsfailed 10-26 |
| 55 | [DbAoq36TUHc](https://www.instagram.com/p/DbAoq36TUHc/) | PLACE_NOT_EXTRACTED | 레시피와 집밥 | 라면 레시피 영상, 가게 아님 | _usershare 10-16 |
| 40 | [Db-tSlUodpE](https://www.instagram.com/p/Db-tSlUodpE/) | PLACE_NOT_EXTRACTED | 상품 소개 | 틈새라면 제품 먹방 영상, 가게 아님 | _usershare 10-16 |
| 36 | [DaVIvseqwb8](https://www.instagram.com/p/DaVIvseqwb8/) | PLACE_NOT_MATCHED | 장소 이름을 적지 않음 | 광안리 소품샵 6곳 영상이고 캡션이 「댓글에 ‘소품샵’이라고 남겨주시면 dm으로 보내드릴게요」라며 가게와 지도를 DM 으로만 알려 준다고 해서 사용자 결정으로 찾지 않았고(PARSE_GUIDE 14번), 앱이 붙인 광안리해양레포츠센터는 영상에 없어 연결을 뺐더니 장소가 남지 않아 실패로 바뀜(2026-11-09 relink_photo_20261109) | _linkaudit 11-09 |
| 21 | [DabgA8SErAj](https://www.instagram.com/p/DabgA8SErAj/) | PLACE_NOT_MATCHED | 상품 소개 | 소개한 장소 없음: 집 레시피 유행, 편의점 상품, 해외 피클 브랜드 영상만 있고 태그 계정은 사진 출처임 | _usershare 10-16 |
| 19 | [Da7T85sGYbI](https://www.instagram.com/p/Da7T85sGYbI/) | PLACE_NOT_EXTRACTED | 장소가 없는 글(뉴스, 정보, 일상) | 블로거 소개 게시물, 소개한 장소 없음 | _usershare 10-16 |
| 7 | [CgMCR3zrqLG](https://www.instagram.com/p/CgMCR3zrqLG/) | PLACE_NOT_MATCHED | 카카오에 없음 | 버터풀앤크리멀러스 판교 파미어스몰점: 카카오에 없음 | _usershare 10-16 |

## 새로 생긴 실패만 보기

2026-11-30 07:20:47.406767 까지 들어온 실패 공유는 위 표에 이유를 적었다. 아래 조회문은 그 뒤에 공유가 들어온 실패 게시물만 보여 준다. 결과가 0줄이면 새로 생긴 실패가 없다.
줄이 나오면 먼저 위 표에 있는 게시물인지 본다. 이미 본 실패 게시물을 다른 회원이 다시 공유한 경우에도 나오기 때문이다. 새 게시물을 보고 나면 `zones/_review/failed_posts_checked.json` 의 checked_until 을 결과에서 가장 늦은 공유 시각으로 바꾸고 문서를 다시 만든다.

```sql
SELECT m.id AS media_id, m.media_shortcode, m.failure_reason, m.created_at,
       COUNT(DISTINCT sm.id) AS shares, MAX(sm.created_at) AS last_shared_at
FROM media m
JOIN shared_media sm ON sm.media_id = m.id
WHERE m.extraction_status = 'FAILED'
GROUP BY m.id
HAVING MAX(sm.created_at) > '2026-11-30 07:20:47.406767'
ORDER BY last_shared_at DESC;
```

## 게시물은 성공인데 회원 공유만 실패로 남은 것

다른 회원의 공유로 게시물이 나중에 성공해도, 먼저 실패한 회원의 공유 행은 실패로 남는다. 같은 회원이 같은 게시물을 다시 공유해 성공한 기록이 없는 공유만 아래 조회문에 나오고, 그 회원은 장소를 받지 못한 채 실패만 보고 있다. 줄이 나오면 data-migration 이 공유를 성공으로 바꾸고 보관함에 게시물 장소를 넣는다(2026-10-26 사용자 결정). 처음 나온 3건은 2026-10-26 batch 10 으로 고쳤고(회원 2명 보관 15곳, 연결 17건), 같은 회원의 성공 공유가 있는 실패 공유 53건은 이력으로 두었다.

```sql
SELECT sm.id AS shared_media_id, sm.member_id, m.id AS media_id, m.media_shortcode,
       sm.failure_reason AS share_reason, sm.created_at AS shared_at,
       (SELECT COUNT(*) FROM media_places mp WHERE mp.media_id = m.id) AS places
FROM shared_media sm
JOIN media m ON m.id = sm.media_id
WHERE sm.extraction_status = 'FAILED'
  AND m.extraction_status = 'SUCCEEDED'
  AND NOT EXISTS (SELECT 1 FROM shared_media s2
                  WHERE s2.member_id = sm.member_id AND s2.media_id = sm.media_id
                    AND s2.extraction_status = 'SUCCEEDED')
ORDER BY sm.created_at DESC;
```

## 다시 만드는 법

운영 RDS 에서 아래 조회문을 돌려 media_id, media_shortcode, failure_reason 세 칸을 `zones/_review/rds_failed.tsv` 에 붙이고 `python3 scripts/failed_posts.py` 를 돌린다.

```sql
SELECT m.id AS media_id, m.media_shortcode, m.failure_reason, m.source_type, m.created_at,
       COUNT(DISTINCT sm.id) AS shares, COUNT(DISTINCT sm.member_id) AS members, COUNT(DISTINCT r.id) AS reports,
       MAX(sm.created_at) AS last_shared_at
FROM media m
LEFT JOIN shared_media sm ON sm.media_id = m.id
LEFT JOIN shared_media_reports r ON r.shared_media_id = sm.id
WHERE m.extraction_status = 'FAILED'
GROUP BY m.id
ORDER BY m.created_at DESC;
```
