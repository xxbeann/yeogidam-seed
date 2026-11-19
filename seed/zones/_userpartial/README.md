# 실사용자 공유에서 장소를 일부만 찾은 게시물 다시 분석 (2026-10-17)

운영 Supabase 가 분석에는 성공했지만 장소를 일부만 찾은(cacheable=false) 실사용자 게시물을 시드 규칙으로 다시 분석한다. 사용자 결정(data-migration 결정 5-1)에 따라 이런 게시물은 성공으로 옮기되, Supabase 가 못 찾은 가게도 찾아 게시물의 장소를 모두 채운다. 카카오맵에 정말 없는 가게는 이유를 적고 못 찾은 채로 둔다. data-migration 이 `seed_data.json` 을 따로 읽는다. 이번 작업은 운영 Supabase 를 읽지도 쓰지도 않았고, 결과로 운영 Supabase 를 고칠지(분석 결과 표만 고칠지, 회원의 공유 장소와 보관함까지 고칠지)는 사용자가 결과 숫자를 보고 정한다.

## 대상

`supabase_found.tsv` 에는 data-migration 목록(`data-migration/work/lists/real_partial_shortcodes.tsv`, 10월 17일 읽기)을 그대로 옮겼다. 시드 밖 실사용자 게시물 가운데 성공한 분석이 일부만 찾은 것뿐인 35개를 담았고, 열은 shortcode, Supabase 가 찾은 카카오 장소 번호(순서대로), 실패한 시도도 있는지(Y, 2개)다. Supabase 가 찾은 장소는 199곳(서로 다른 장소 196곳)이고, 사용자 ID 는 들어 있지 않다. `targets.tsv` 에는 같은 목록을 usershare_* 스크립트가 읽는 꼴(shortcode, status, failure_reason)로 바꿔 두었다.

## 순서 (seed/ 에서)

1. `USERSHARE_ZONE=_userpartial python3 scripts/usershare_fetch.py` 뒤에 `usershare_frames.py`, `usershare_chunks.py --size 18` 을 같은 zone 으로 돌린다. `_usershare` 와 같은 방법으로 인스타 공개 페이지를 로그인 없이 읽는다.
2. 캡션 파싱(Sonnet 2개)이 `data/parsed/chunk_NN.json` 을 쓰고, 캡션에 상호가 없는 판교 목록 게시물 2개는 이미지 판독(Opus)이 `data/parsed_media/<code>.json`(git 제외)을 쓴다.
3. `python3 scripts/userpartial_supabase.py` 가 Supabase 가 찾은 장소의 이름, 분류, 주소를 카카오맵 웹 상세에서 받아 `data/supabase_places.json` 에 쓴다.
4. `USERSHARE_ZONE=_userpartial KAKAO_REST_API_KEY=... python3 scripts/usershare_resolve.py` 가 게시물의 가게를 모두 시드 규칙으로 다시 찾는다(`data/resolved.json`).
5. `python3 scripts/userpartial_compare.py --batch 16 --verify-same DRjkcdJkg4C` 가 가게마다 시드가 고른 장소와 Supabase 장소를 짝짓고(`data/compare.json`), 서로 다르거나 새로 찾았거나 못 찾은 것을 감사 대상(`data/check_batch_NN.json`)으로 고른다. 캡션 지역이 "서울"뿐이고 슬라이드에 주소가 있는 블루리본 게시물은 시드와 Supabase 가 같다고 본 26곳도 다시 보게 했다(`data/check_batch_same.json`).
6. 감사(Opus 7개)가 `data/check_decisions_NN.json`, `data/check_decisions_same.json` 을 쓴다. 가게가 맞으면 카카오 분류가 음식점이 아니어도 넣기로 한 사용자 결정(2026-10-17)은 `data/check_decisions_zz_nonfood.json` 에 적어 감사 판정 위에 덮어쓴다.
7. `KAKAO_REST_API_KEY=... python3 scripts/userpartial_build.py` 가 `seed_data.json` 을 쓴다.

## 결과 모양

`seed_data.json` 은 `_usershare` 와 같은 places, reels 꼴이고, reels 에 아래 칸을 더했다.

- kakao_place_ids: Supabase 가 찾은 장소와 새로 찾은 장소를 게시물 순서대로 모두 담는다.
- supabase_place_ids: Supabase 가 찾은 장소를 목록 순서대로 담는다(같은 게시물 안의 중복은 뺐다).
- new_place_ids: 새로 찾은 장소를 담는다.
- unresolved_places: 끝내 못 찾은 가게와 이유(reason_code, reason)를 담는다.
- disputed: 감사가 시드 규칙으로 틀렸다고 본 Supabase 장소와 이유를 담고, 맞는 장소를 찾았으면 suggested_kakao_place_id 에 적는다. 여기 적은 Supabase 장소도 kakao_place_ids 에서는 빼지 않았다.
- reanalyzed: 인스타에서 열리지 않아 다시 분석하지 못한 게시물이면 false 이고, 그런 게시물에는 Supabase 장소만 둔다.
- also_failed_attempt: 실패한 분석 시도도 있는 게시물이면 true 다.

reason_code 로는 not_on_kakao(카카오맵에 없음), closed(폐업이나 이전), not_food(카카오 분류가 음식점이 아님), ambiguous_branch(같은 이름 지점이 여럿인데 가를 단서가 없음), not_in_post(게시물에 없는 가게), popup(기간 한정 팝업), overseas(해외 게시물에 국내의 같은 이름 가게가 붙음), different_place(감사가 다른 카카오 장소를 맞다고 봄)를 쓴다.

## 결과 (2026-10-17)

- 35개 가운데 29개를 다시 분석했다. 나머지 6개는 인스타에서 두 번 열어도 열리지 않아 Supabase 장소 21곳만 그대로 두었다.
- 다시 분석한 29개에서 가게 213곳을 읽었다. Supabase 와 시드가 같은 장소를 고른 131곳은 캡션 주소(61곳)나 지역 안에 하나뿐인 같은 이름 음식점(67곳 등)으로 정해졌고, 감사로 넘긴 97곳과 다시 본 26곳은 Opus 가 판정했다(다시 본 26곳은 모두 맞았다).
- 게시물 18개에서 장소 40곳을 새로 찾았다. 38곳은 카카오 음식점 분류이고, 서울떡집과 브런치카페 덴토는 사용자 결정으로 넣었다. 다시 분석한 29개 가운데 23개는 소개한 가게를 모두 채웠다.
- 끝내 못 찾은 가게는 10곳으로, 폐업이나 이전이 6곳(한량석쇠 종로점, 르빵드파파, 청수당공명, 연남방앗간, 벌스가든, 일로이), 카카오맵에 없는 곳이 3곳(포라운지, 노머시부어스트, 유락), 먹고 마시는 가게가 아닌 소품숍이 1곳(옥탑방 야옹이)이다.
- Supabase 장소 199곳 가운데 19곳(게시물 10개)은 감사가 시드 규칙으로 틀렸다고 봤다. 먹고 마시는 가게가 아닌 곳 4곳(사진관, 주차장, 소품숍, 공방), 게시물에 없는 가게 5곳, 팝업 게시물의 참여 브랜드 매장 4곳, 다른 지점 3곳(롯데호텔부산 도림 대신 더그랜드롯데 서울 도림, 김천 오롯이 대신 강릉 주문진 오롯이, 미쁘동 연남2호점 대신 연남본점), 해외 게시물 2곳, 지점 단서가 없는 곳 1곳(구디스파이)이다.
- 장소는 모두 235곳이고, 시드에 이미 있는 장소가 24곳, `_usershare` 에 이미 있는 장소가 4곳이다. 카카오맵 웹에서 받은 장소는 검색 API 꼴(시도부터 쓴 지번, 층을 뺀 도로명)로 맞췄다.

## 판단이 갈릴 수 있는 것

- 떡집 3곳(풍년떡집, 성심떡집, 서울떡집), 북카페 일글책, 브런치카페 덴토(카카오 분류 서비스,산업), 아이스크림을 파는 식품점 찰리스그로서리는 가게는 맞지만 카카오 분류가 음식점이 아니라 감사에서 뺐다. 2026-10-17 사용자 결정으로 모두 넣었고, Supabase 가 찾은 4곳은 disputed 에서 뺐다.
- 떡지순례 팝업 게시물(DeRGDAxPlUg)에 참여한 떡집 4곳은 실제 매장이 맞지만 팝업 규칙으로 뺐다. 대흥떡집은 카카오에 같은 이름 가게가 세 곳 있어 어느 곳인지 가를 단서도 없다.
- 오죽이네(종로3가 본점, 신관, 3호점)는 사진 출처 블로그와 게시 시기로 본점을 골랐고, 메이타왕(성수 스토어와 크래프트)은 영상 속 입간판으로 스토어를 골랐다. 더 엄격하게 보면 둘 다 지점 단서가 없는 것으로 볼 수 있다.
- 홍박사생고기는 같은 주소, 같은 전화번호의 금토한우로, 가게 이름 RT5 는 카카오 이름 알티파이브로, 소울다이닝은 카카오 이름 소울로 정했다.

## 앱 2.0.0 기준으로 다시 본 결과 (2026-10-19)

`_usershare` 와 같은 사용자 결정으로 다시 분석한 29개를 같은 방법(`data/appstd_found.json`, `scripts/appstd_resolve.py --zone _userpartial`, `data/appstd_decisions.json`)으로 다시 봤다. Supabase 장소와 이미 넣은 장소는 바꾸거나 빼지 않았다.

- 게시물 12개에서 20곳을 찾아 19곳을 넣었다. 바로 확정한 것은 3곳이고 나머지 17곳은 직접 판정했다. 카카오에 없는 미스머리방 노상 공영주차장은 못 찾은 가게에 넣었다.
- 예전 감사가 먹고 마시는 가게가 아니라서 틀렸다고 본 5곳은 `data/check_decisions_zz_appstd.json` 으로 맞다고 바꿨다. 오토마티코(사진 부스), 효죽공영주차장, 모노카의다락방(소품숍), 아티스트존(공방)은 disputed 에서 빠졌고, 옥탑방 야옹이(소품숍)는 새 장소가 됐다.
- 다른 지점 3곳(더그랜드롯데 서울 도림, 강릉 주문진 오롯이, 미쁘동 연남본점)도 게시물이 소개한 맞는 지점이라 이번에 넣었다. 앱이 고른 지점은 그대로 두고 disputed 에 남겼다.
- 결과는 새로 찾은 장소 60곳(게시물 25개), 장소 254곳, 못 찾은 가게 10곳(폐업 6, 카카오에 없음 4), Supabase 장소 이견 15곳이다.
- 판단이 갈릴 수 있는 것: 석촌호수는 카카오에 한 호수가 서호와 동호로 나뉘어 있어 검색 첫 번째인 서호를, 탄천은 게시물의 정자동 가게에서 가까운 구미동 점을 골랐다. 통큰게장은 지점 표기가 없지만 영종도 간장게장 가게를 소개하며 함께 권한 가게라 영종도본점을 골랐다. 주차장은 앱 기준대로 게시물이 직접 추천한 것만 넣었다(북구청 용봉천, 송파여성문화회관). 팝업 게시물은 팝업이 열린 롯데백화점 잠실점과 롯데월드몰을 넣었다. 잠실 코스의 서령과 한정선은 영상에만 나와 예전에 빠졌던 가게로, 롯데월드몰 지점을 골랐다.
- 따로 볼 것: 해외 박물관 카페 모음(DedubjHk7Le)에 앱이 붙인 구미 루체와 창원 오데뜨과자점은 disputed 에만 있고 kakao_place_ids 에서는 빼지 않았다. 빼려면 회원 보관함에서 지워야 해서 사용자가 정한다.
- 운영 RDS 에는 `_usershare` 와 함께 batch 8 로 들어갔다(2026-10-19 08:10 UTC, 검증 33개 통과).

## 잘못 붙은 Supabase 장소 빼기 (2026-10-26)

10/19 에 disputed 에만 남겨 둔 장소 가운데 1.1.x 앱이 잘못 붙인 5곳을 사용자 결정으로 뺐다(`data/remove_decisions.json`). `userpartial_build.py` 가 kakao_place_ids 에서 빼고 removed_place_ids 에 적으며, disputed 에는 removed 를 적는다.

- 해외 박물관 카페 모음(DedubjHk7Le)에 붙은 구미 루체와 창원 오데뜨과자점을 뺐고, 이 게시물에는 장소가 남지 않는다.
- 다른 지점 3곳을 뺐다. 롯데호텔부산 도림(DRjkcdJkg4C)의 맞는 곳은 더그랜드롯데 서울 도림이고, 김천 오롯이(Ddin_vqE5VE)의 맞는 곳은 강릉 오롯이이며, 미쁘동 연남2호점(Degg1dYsQ0g)의 맞는 곳은 미쁘동 연남본점이다. 맞는 지점은 10/19 에 이미 더했다.

장소는 254곳에서 249곳이 됐다. data-migration 이 사용자 확인을 받아 운영 RDS 에서 게시물의 장소 5, 공유 연결 2, 보관 2를 지웠고(다른 공유로 남긴 보관은 없었다), DedubjHk7Le 게시물과 공유 1건을 PLACE_NOT_EXTRACTED 실패로 바꿨다(2026-10-26 batch 9). data-migration 의 `10_build.sql` 이 removed_place_ids 를 빼므로 다음 보충 실행이 지운 행을 되살리지 않는다.

## 해외 박물관 카페 모음 다시 찾기 (2026-11-19)

정콩 지시(「구글 Places API 로 못 찾으면 웹에서 검색하든지 해서 찾아내」)로 DedubjHk7Le(운영 media 210)의 박물관 카페와 레스토랑 10곳을 구글 지도에서 찾아, `zones/_rdsfailed` 의 2026-11-19-2 회차에 Google 장소 10곳으로 붙였다. _userpartial 의 reel 은 10-26 기록이라 고치지 않았고, data-migration 의 `make_batch.py` 는 `_rdsfailed/seed_data.json` 만 읽는다.
