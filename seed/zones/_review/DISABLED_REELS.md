# 꺼 둔 시드 릴스 (2026-10-12 기준)

운영 DB 에서 시드 릴스의 미리 분석해 둔 결과(`reel_extractions`)를 `cacheable = false` 로 꺼 둔 릴스 목록이다. 지점을 바로잡다가 붙은 장소가 하나도 남지 않은 릴스를 꺼서, 사용자가 공유하면 "장소 없음"을 바로 보여 주지 않고 앱이 처음부터 분석하게 했다. 릴스 기록, 썸네일, 분석 결과 행은 지우지 않았다.

- 시드 파일(`seed_data.json`)은 장소가 없는 릴스를 빼므로 이 목록의 릴스는 시드 파일에 없다. Supabase 에서 RDS 로 옮기는 이관은 이 릴스를 옮기지 않는다(2026-10-10 결정, SEEDED 게시물은 장소가 있어야 한다). 컷오버 뒤 누가 공유하면 Spring 파이프라인이 새로 분석한다.
- 다시 켜기: 맞는 장소를 찾으면 `scripts/add_place_links.mjs` 로 연결을 붙인다. 정정으로 꺼 둔 결과는 이때 다시 켜진다. 같은 게시물에 재사용 중인 다른 분석 결과가 있으면 유일 인덱스(`reel_extractions_active_cache_key`) 때문에 켤 수 없다.
- 다시 뽑기: 릴스를 끄거나 켠 뒤 `python3 scripts/disabled_reels.py`. 운영 DB 를 읽을 수 없으면 `disabled_reels_db.json` 스냅샷을 쓴다.
- 이번 목록의 운영 DB 기준: 스냅샷 2026-10-10(`disabled_reels_db.json`). "DB 반영 대기"는 시드 파일에서는 장소가 다 빠졌지만 Supabase 가 막혀 운영 DB 에 아직 넣지 못한 변경으로, 넣으면 꺼진다.

## 이유별 개수

| 상태 | 이유 | 광주 | 부산 | 서울 | 합계 |
|---|---|---|---|---|---|
| 꺼 둠 | 카카오맵에 없음(등록 안 됨, 주소에 다른 가게만 있음) | 41 | 12 | 0 | 53 |
| 꺼 둠 | 맛집이 아닌 장소 | 6 | 6 | 0 | 12 |
| 꺼 둠 | 카카오맵에 없음(노점, 시장 가게) | 3 | 1 | 0 | 4 |
| 꺼 둠 | 사람 판정 대기 | 2 | 1 | 0 | 3 |
| 꺼 둠 | 카카오맵에 없음(기간 한정 팝업, 행사) | 1 | 1 | 0 | 2 |
| 꺼 둠 | 다른 분석 결과가 대신 쓰임 | 1 | 1 | 0 | 2 |
| 꺼 둠 | 폐업 | 1 | 0 | 0 | 1 |
| 꺼 둠 | 카카오맵에 없음(새로 연 가게) | 1 | 0 | 0 | 1 |
| DB 반영 대기 | 폐업(카카오에서 장소가 사라짐) | 33 | 7 | 0 | 40 |
| DB 반영 대기 | 카카오맵에 없음(등록 안 됨, 주소에 다른 가게만 있음) | 8 | 0 | 4 | 12 |
| DB 반영 대기 | 폐업 | 11 | 0 | 0 | 11 |
| DB 반영 대기 | 카카오맵에 없음(기간 한정 팝업, 행사) | 4 | 3 | 0 | 7 |
| DB 반영 대기 | 맛집이 아닌 장소 | 0 | 6 | 0 | 6 |
| | 합계 | 112 | 38 | 4 | 154 |

## 꺼 둠: 카카오맵에 없음(등록 안 됨, 주소에 다른 가게만 있음)

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DPLcD7zEwRk](https://www.instagram.com/p/DPLcD7zEwRk/) | 바보엄마칼국수 서면점 | 바보엄마칼국수 | 바보엄마칼국수 서면점: 게시물이 말한 서면 동천로107번길의 바보엄마칼국수 서면점이 카카오맵에 없어 붙일 장소가 없습니다. |
| busan | [DPa4lkfkQBX](https://www.instagram.com/p/DPa4lkfkQBX/) | 비빔 | 손영환비빔국수칼국수 | 비빔: 게시물의 퓨전한식주점은 같은 주소에도 이름 검색에도 나오지 않고, 같은 1층의 호암골칼국수는 이름과 업종이 달라 붙일 가게가 없습니다. |
| busan | [DQYFY4PE0OA](https://www.instagram.com/p/DQYFY4PE0OA/) | 꾸석지진짜한돈 | 꾸석지진짜한돈 광안직영점 | 꾸석지진짜한돈: 게시물이 말한 경성대의 꾸석지 대패 매장이 카카오맵에 없어 붙일 장소가 없습니다. |
| busan | [DQYsBb2kxZo](https://www.instagram.com/p/DQYsBb2kxZo/) | 어밤부 | 어밤부 | 어밤부: 게시물 두 개가 말한 서면 삼정타워 5층의 태국음식점 어밤부가 카카오맵에 없어 붙일 장소가 없습니다. |
| busan | [DSGwRwvj0l8](https://www.instagram.com/p/DSGwRwvj0l8/) | 키치니토키친 | 키치니토키친 울산점 | 키치니토키친: 기장군 동부산관광7로 17의 수플레 양식집은 카카오맵에 등록되어 있지 않아 붙일 장소가 없습니다. |
| busan | [DSt7h5Ykr0O](https://www.instagram.com/p/DSt7h5Ykr0O/) | 깃발집국수전골 서면점 | 깃발집국수전골 | 깃발집국수전골 서면점: 게시물이 말한 깃발집 국수전골 서면점이 카카오맵에 없어 붙일 장소가 없습니다. |
| busan | [DUhk7njj9hl](https://www.instagram.com/p/DUhk7njj9hl/) | 리쿠리식당 광안리점, 리쿠리식당 서면점 | 리쿠리식당 | 리쿠리식당 서면점: 전포동의 리쿠리식당 서면점은 카카오맵에 없고 같은 건물에는 다른 가게만 있어 붙일 장소가 없습니다. |
| busan | [DVQP4GXAf0l](https://www.instagram.com/p/DVQP4GXAf0l/) | 리쿠리식당 서면점, 리쿠리식당 광안리점 | 리쿠리식당 | 리쿠리식당 서면점: 전포동의 리쿠리식당 서면점은 카카오맵에 없고 같은 건물에는 다른 가게만 있어 붙일 장소가 없습니다. |
| busan | [DVhvXcpE2oi](https://www.instagram.com/p/DVhvXcpE2oi/) | 본가어탕 | 본가어탕 | 본가어탕: 게시물이 말한 해운대 좌동의 어탕칼국수집 본가어탕이 카카오맵에 없어 붙일 장소가 없습니다. |
| busan | [DVvQO7EE9xQ](https://www.instagram.com/p/DVvQO7EE9xQ/) | 어밤부 | 어밤부 | 어밤부: 게시물 두 개가 말한 서면 삼정타워 5층의 태국음식점 어밤부가 카카오맵에 없어 붙일 장소가 없습니다. |
| busan | [DXJQ5D3jTNS](https://www.instagram.com/p/DXJQ5D3jTNS/) | 아구아구 | 아구아구 | 아구아구: 게시물이 말한 서면 가야대로784번길의 아구 코스 요리집이 카카오맵에 없어 붙일 장소가 없습니다. |
| busan | [DduulIUOW8S](https://www.instagram.com/p/DduulIUOW8S/) | 표길순삼대갈비 | 표길순삼대갈비 장전점 | 표길순삼대갈비: 게시물이 말한 양산 물금 야리2길의 표길순삼대갈비가 카카오맵에 없어 붙일 장소가 없습니다. |
| gwangju | [DOnAA_SiSHr](https://www.instagram.com/p/DOnAA_SiSHr/) | 펭귄마을, 버들숲창작청년소, 고요상점, 펭귄당, 10년후그라운드 | 펭귄당 | 펭귄당: 두 게시물이 말한 양림동 백서로 81의 펭귄당이 카카오맵에 없습니다. |
| gwangju | [DOpjVNvEoaH](https://www.instagram.com/p/DOpjVNvEoaH/) | 충만치킨 | 충만치킨 오치점 | 충만치킨: 캡션이 말한 하남 충만치킨(하남산단1번로 61 102, 103호)이 카카오맵에 없습니다. |
| gwangju | [DPGex4gkSf_](https://www.instagram.com/p/DPGex4gkSf_/) | 공룡닭발 | 공룡닭발 | 공룡닭발: 무등시장 앞 남구 군분로 54의 공룡닭발은 카카오맵에 없습니다. |
| gwangju | [DPJN5_NCWdQ](https://www.instagram.com/p/DPJN5_NCWdQ/) | 노포생고기 | 노포생고기 | 노포생고기: 운암동 대자로 72의 노포생고기가 카카오맵에 없습니다. |
| gwangju | [DPTmbTOCWg8](https://www.instagram.com/p/DPTmbTOCWg8/) | 해남집 첨단점 | 해남집 | 해남집 첨단점: 광산구 임방울대로801번길 32의 제육 백반집 해남집 첨단점은 카카오맵에 없습니다. |
| gwangju | [DPVEKG2iZGw](https://www.instagram.com/p/DPVEKG2iZGw/) | 꾸석지진짜한돈 첨단 | 꾸석지진짜한돈 용봉점 | 꾸석지진짜한돈 첨단: 첨단 꾸석지진짜한돈(첨단중앙로106번길 42)이 카카오맵에 없고 같은 건물의 다른 고깃집과 이어 줄 근거도 없습니다. |
| gwangju | [DPdZrnlD1m0](https://www.instagram.com/p/DPdZrnlD1m0/) | 꾀꾀로 | 꾀꾀로 동명점 | 꾀꾀로: 북구 용봉동의 디저트 가게 꾀꾀로가 카카오맵에 없어 붙이지 않습니다. |
| gwangju | [DPij2LSEkPs](https://www.instagram.com/p/DPij2LSEkPs/) | 할매솥뚜껑삼겹살 풍암점 | 할매솥뚜껑삼겹살 광주오치점 | 할매솥뚜껑삼겹살 풍암점: 풍암동 할매솥뚜껑삼겹살(풍암2로57번길 7 1층)이 카카오맵에 없습니다. |
| gwangju | [DPlj1_WCUBa](https://www.instagram.com/p/DPlj1_WCUBa/) | 해남집 첨단점 | 해남집 | 해남집 첨단점: 광산구 임방울대로801번길 32의 제육 백반집 해남집 첨단점은 카카오맵에 없습니다. |
| gwangju | [DPnpsyUEwM4](https://www.instagram.com/p/DPnpsyUEwM4/) | 통큰솥뚜껑닭볶음탕 광주수완점 | 통큰솥뚜껑닭볶음탕 광주봉선점 | 통큰솥뚜껑닭볶음탕 광주수완점: 수완지구 먹자골목의 통큰솥뚜껑닭볶음탕 수완점이 카카오맵에 없습니다. |
| gwangju | [DQQNOZZjbLt](https://www.instagram.com/p/DQQNOZZjbLt/) | 마중 | 3917마중카페 | 마중: 게시물 2건이 말하는 쌍촌동 연어 술집 마중이 카카오맵에 없어서 붙일 장소가 없습니다. |
| gwangju | [DQd5NwHgfy0](https://www.instagram.com/p/DQd5NwHgfy0/) | 마중 | 3917마중카페 | 마중: 게시물 2건이 말하는 쌍촌동 연어 술집 마중이 카카오맵에 없어서 붙일 장소가 없습니다. |
| gwangju | [DRDtFVhkbVe](https://www.instagram.com/p/DRDtFVhkbVe/) | 옹구식당 | 옹구식당 | 옹구식당: 서구 매월동 유통단지(매월동 946)의 옹구식당은 카카오맵에 없습니다. |
| gwangju | [DRGR6FkjUCn](https://www.instagram.com/p/DRGR6FkjUCn/) | 유달식당 | 유달식당 | 유달식당: 구시청 낙지볶음 노포 유달식당(백서로125번길 31)이 카카오맵에 없습니다. |
| gwangju | [DRJl67NCRhH](https://www.instagram.com/p/DRJl67NCRhH/) | 공일백 화정본점 | 공일백 | 공일백 화정본점: 캡션의 공일백 화정본점(군분로179번길 5 1층)이 카카오맵에 없습니다. |
| gwangju | [DRMsKM3EgcY](https://www.instagram.com/p/DRMsKM3EgcY/) | 미소식당 | 미소식당 | 미소식당: 백운동 굴보쌈집 미소식당이 카카오맵에 없어서 붙일 장소가 없습니다. |
| gwangju | [DROCByMkkK9](https://www.instagram.com/p/DROCByMkkK9/) | 돌애 | 돌애 | 돌애: 수완지구 돌애가 카카오맵에 없고 신창점은 주소가 달라 붙이지 않습니다. |
| gwangju | [DRdblSIkoBX](https://www.instagram.com/p/DRdblSIkoBX/) | 산꼬작왕소금구이 첨단점 | 산꼬작왕소금구이 금호점 | 산꼬작왕소금구이 첨단점: 네 게시물이 말한 첨단 산꼬작왕소금구이(임방울대로826번길 30 109호, 월계동 881-1)가 카카오맵에 없습니다. |
| gwangju | [DRysDRnj26n](https://www.instagram.com/p/DRysDRnj26n/) | 산꼬작왕소금구이 첨단점 | 산꼬작왕소금구이 금호점 | 산꼬작왕소금구이 첨단점: 네 게시물이 말한 첨단 산꼬작왕소금구이(임방울대로826번길 30 109호, 월계동 881-1)가 카카오맵에 없습니다. |
| gwangju | [DS61wFLkfur](https://www.instagram.com/p/DS61wFLkfur/) | 산꼬작왕소금구이 첨단점 | 산꼬작왕소금구이 금호점 | 산꼬작왕소금구이 첨단점: 네 게시물이 말한 첨단 산꼬작왕소금구이(임방울대로826번길 30 109호, 월계동 881-1)가 카카오맵에 없습니다. |
| gwangju | [DSECMpXkqdK](https://www.instagram.com/p/DSECMpXkqdK/) | 소코아 | 소코아 동명본점 | 소코아: 게시물 3건이 말하는 소코아 상무지구점이 카카오맵에 올라 있지 않아서 붙일 장소가 없습니다. |
| gwangju | [DSHWRlrki2w](https://www.instagram.com/p/DSHWRlrki2w/) | 산꼬작왕소금구이 첨단점 | 산꼬작왕소금구이 금호점 | 산꼬작왕소금구이 첨단점: 네 게시물이 말한 첨단 산꼬작왕소금구이(임방울대로826번길 30 109호, 월계동 881-1)가 카카오맵에 없습니다. |
| gwangju | [DSHpxYxkiEd](https://www.instagram.com/p/DSHpxYxkiEd/) | 통큰솥뚜껑닭볶음탕 수완점 | 통큰솥뚜껑닭볶음탕 광주봉선점 | 통큰솥뚜껑닭볶음탕 수완점: 광산구 수완로74번길 38-7의 통큰솥뚜껑닭볶음탕 수완점은 카카오맵에 없습니다. |
| gwangju | [DSLzYx6D3tl](https://www.instagram.com/p/DSLzYx6D3tl/) | 꾀꾀로 | 꾀꾀로 동명점 | 꾀꾀로: 북구 용봉동의 디저트 가게 꾀꾀로가 카카오맵에 없어 붙이지 않습니다. |
| gwangju | [DSRqmS2Eqxl](https://www.instagram.com/p/DSRqmS2Eqxl/) | 꾸석지돌판한우 | 꾸석지돌판한우 문흥점 | 꾸석지돌판한우: 봉선동 꾸석지돌판한우(봉선2로 40 1층)가 카카오맵에 없습니다. |
| gwangju | [DSRtBOwkl_q](https://www.instagram.com/p/DSRtBOwkl_q/) | 소코아 | 소코아 동명본점 | 소코아: 게시물 3건이 말하는 소코아 상무지구점이 카카오맵에 올라 있지 않아서 붙일 장소가 없습니다. |
| gwangju | [DShOx7gEsax](https://www.instagram.com/p/DShOx7gEsax/) | 산꼬작왕소금구이 | 산꼬작왕소금구이 금호점 | 산꼬작왕소금구이: 첨단의 산꼬작왕소금구이(임방울대로826번길 30 109호, 월계동 881-1)가 카카오맵에 없습니다. |
| gwangju | [DSoBQjHjV6p](https://www.instagram.com/p/DSoBQjHjV6p/) | 이대성의진면목 | 이대성의진면목 순천직영점 | 이대성의진면목: 수완지구 수완동 1757의 이대성의진면목은 카카오맵에 없고 같은 자리에는 다른 오리고기집만 있습니다. |
| gwangju | [DTHYbz7EQ5N](https://www.instagram.com/p/DTHYbz7EQ5N/) | 통큰솥뚜껑닭볶음탕 광주첨단점 | 통큰솥뚜껑닭볶음탕 광주봉선점 | 통큰솥뚜껑닭볶음탕 광주첨단점: 광산구 월계로 124 1층의 통큰솥뚜껑닭볶음탕 광주첨단점은 카카오맵에 없습니다. |
| gwangju | [DTPgLXNE7hi](https://www.instagram.com/p/DTPgLXNE7hi/) | 이프 | 이프 | 이프: 동명동 197-24의 술집 이프는 카카오맵에 없고, 같은 건물의 술집 이층과 언더비는 이름이 달라 붙이지 않습니다. |
| gwangju | [DTRkAsAEkea](https://www.instagram.com/p/DTRkAsAEkea/) | 꾸석지돌판한우 | 꾸석지돌판한우 문흥점 | 꾸석지돌판한우: 봉선동 꾸석지돌판한우(봉선2로 40 1층)가 카카오맵에 없습니다. |
| gwangju | [DUczF0Cj-g1](https://www.instagram.com/p/DUczF0Cj-g1/) | 산꼬작왕소금구이 | 산꼬작왕소금구이 금호점 | 산꼬작왕소금구이: 첨단의 산꼬작왕소금구이(임방울대로826번길 30 109호, 월계동 881-1)가 카카오맵에 없습니다. |
| gwangju | [DUhRulOgUFQ](https://www.instagram.com/p/DUhRulOgUFQ/) | 백분민물장어 | 백분민물장어 수완운남점 | 백분민물장어: 진월동 백분민물장어(서문대로 629 2층)가 카카오맵에 없습니다. |
| gwangju | [DUj2JvPEsL9](https://www.instagram.com/p/DUj2JvPEsL9/) | 꾀꾀로, 마이엔 1호점 | 꾀꾀로 동명점 | 꾀꾀로: 북구 용봉동의 디저트 가게 꾀꾀로가 카카오맵에 없어 붙이지 않습니다. |
| gwangju | [DV5DVAzARxS](https://www.instagram.com/p/DV5DVAzARxS/) | 무해 | 무해 | 무해: 여수 흥국상가길의 브런치 카페 무해가 카카오맵에 없어 붙이지 않습니다. |
| gwangju | [DW2xJOEEeSa](https://www.instagram.com/p/DW2xJOEEeSa/) | 소코아 | 소코아 동명본점 | 소코아: 게시물 3건이 말하는 소코아 상무지구점이 카카오맵에 올라 있지 않아서 붙일 장소가 없습니다. |
| gwangju | [DWgQfKIkwjo](https://www.instagram.com/p/DWgQfKIkwjo/) | 동백카츠 | 동백카츠 광주용봉점 | 동백카츠: 동명동 동백카츠(동명동 72-18)가 카카오맵에 없습니다. |
| gwangju | [DYMg1IaPTi5](https://www.instagram.com/p/DYMg1IaPTi5/) | 소쿱 수완점, 소쿱 동명점 | 소쿱 | 소쿱 수완점: 광산구 수완로48번길 5의 소쿱 수완점은 카카오맵에 없습니다. |
| gwangju | [DYRn5kwRLjC](https://www.instagram.com/p/DYRn5kwRLjC/) | 읍천리382, 읍천리382, 읍천리382, 읍천리382, 읍천리382, 읍천리382 | 읍천리382 광주첨단점 | 읍천리382: 동구 금남로 250-8(충장로)의 읍천리382 매장은 카카오맵에 없습니다. |
| gwangju | [DYipgztiHRN](https://www.instagram.com/p/DYipgztiHRN/) | 골목 | 골목 | 골목: 쌍촌동 신상 술집 골목(GOLMOK)이 카카오맵에 없어서 붙일 장소가 없습니다. |
| gwangju | [DZgyb37y5Sa](https://www.instagram.com/p/DZgyb37y5Sa/) | 무한신쭈꾸미 | 무한신쭈꾸미 용봉점 | 무한신쭈꾸미: 캡션이 신상이라고 한 상무나이트 1층 무한신쭈꾸미(상무번영로 30)가 카카오맵에 없습니다. |

## 꺼 둠: 맛집이 아닌 장소

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DPTexI3EtcC](https://www.instagram.com/p/DPTexI3EtcC/) | 황산공원, 용소웰빙공원, 대저생태공원, 대산플라워랜드, 슬도, 팔공산 | 팔공산 숯불막창 | 팔공산: 음식점이 아니다. 게시물은 가을 명소인 산을 말하고 음식점이 아니어서 붙이지 않습니다. |
| busan | [DTC5SlQiKiw](https://www.instagram.com/p/DTC5SlQiKiw/) | 키키 | 루프탑키키 | 키키: 헬로키티 뽑기방 키키는 카카오맵에서 찾을 수 없고, 찾더라도 음식점이 아니라 붙이지 않습니다. |
| busan | [DTuL5n7jcrV](https://www.instagram.com/p/DTuL5n7jcrV/) | 키키 | 루프탑키키 | 키키: 헬로키티 뽑기방 키키는 카카오맵에서 찾을 수 없고, 찾더라도 음식점이 아니라 붙이지 않습니다. |
| busan | [DUcbWCYkhNG](https://www.instagram.com/p/DUcbWCYkhNG/) | 키키 | 루프탑키키 | 키키: 헬로키티 뽑기방 키키는 카카오맵에서 찾을 수 없고, 찾더라도 음식점이 아니라 붙이지 않습니다. |
| busan | [DWdw4lHAq8Z](https://www.instagram.com/p/DWdw4lHAq8Z/) | 해운대해수욕장, 그랜드조선 부산, 광안대교, 누리마루 APEC하우스, 부산타워, 벡스코 구름다리 | 구름다리 | 벡스코 구름다리: 음식점이 아니다. 게시물의 촬영 장소는 벡스코로 찾았지만 카카오 분류가 전시관이라 음식점이 아닙니다. |
| busan | [DbsX82hEqGE](https://www.instagram.com/p/DbsX82hEqGE/) | 광안리해수욕장, 이기대공원, 코오롱야외음악당, 구미역, 삼국유사테마파크, 대구iM뱅크파크 | 팔공산국립공원 | 정정으로 바꾼 장소가 음식점이 아니어서 뺐다 |
| gwangju | [DSvyJMUkwp1](https://www.instagram.com/p/DSvyJMUkwp1/) | 고기점빵 | 미리네고기점빵 | 고기점빵: 맞는 장소는 찾았지만 음식점이 아니거나 같은 게시물의 다른 분석 결과가 이미 쓰이고 있다. 장흥 토요시장 고기점빵은 토요시장1길 63의 명품한우고기점빵과 같은 가게입니다. |
| gwangju | [DTMQLPYjwj9](https://www.instagram.com/p/DTMQLPYjwj9/) | 머든 | 머든 상무점 | 정정으로 바꾼 장소가 음식점이 아니어서 뺐다 |
| gwangju | [DYeQrNVx0ap](https://www.instagram.com/p/DYeQrNVx0ap/) | 진월애 진곰탕 | 진월애진곰탕 | 피부과 광고이고 곰탕집은 "2층에"라는 위치 안내 자막일 뿐이다(골든셋 검증(2026-Yeogidam Backend/eval/golden/verification-20261010.md)). |
| gwangju | [DZwNaWOhlZg](https://www.instagram.com/p/DZwNaWOhlZg/) | 머뭄 | 머뭄 | 머뭄: 음식점이 아니다. 게시물의 머뭄은 향수공방이고 음식점이 아니어서 시드에 붙이지 않습니다. |
| gwangju | [DcQqswPJTPp](https://www.instagram.com/p/DcQqswPJTPp/) | 머뭄 | 머뭄 | 머뭄: 음식점이 아니다. 게시물의 머뭄은 향수공방이고 음식점이 아니어서 시드에 붙이지 않습니다. |
| gwangju | [Dd8e94lDFHX](https://www.instagram.com/p/Dd8e94lDFHX/) | 추월산용마루길, 담빛예술창고, 관방제림, 소쇄원 | 소쇄원 | 정정으로 바꾼 장소가 음식점이 아니어서 뺐다 |

## 꺼 둠: 카카오맵에 없음(노점, 시장 가게)

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DVxxn3qk70u](https://www.instagram.com/p/DVxxn3qk70u/) | 옹달샘 | 옹달샘 | 옹달샘: 황령산 푸드트럭존의 벚꽃 야장 옹달샘은 카카오맵에 등록되어 있지 않아 붙일 장소가 없습니다. |
| gwangju | [DQZbS8KEh5R](https://www.instagram.com/p/DQZbS8KEh5R/) | 참붕어빵 | 참붕어빵 | 전남대 후문 복개도로 노점이라 카카오에 없다. 붙어 있던 것은 담양읍의 다른 참붕어빵이다(골든셋 검증(2026-Yeogidam Backend/eval/golden/verification-20261010.md)). |
| gwangju | [DSBgN2slEoL](https://www.instagram.com/p/DSBgN2slEoL/) | 미미붕어빵 | 미미붕어빵 | 미미붕어빵: 양동시장 안의 미미붕어빵이 카카오맵에 없어 붙이지 않습니다. |
| gwangju | [DVDMF2MEVaj](https://www.instagram.com/p/DVDMF2MEVaj/) | 손이가꽈배기 | 손이가꽈배기 | 손이가꽈배기: 송정5일시장 장날에만 서는 꽈배기 노점이라 카카오맵에 장소가 없습니다. |

## 꺼 둠: 사람 판정 대기

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DUUlg2DgdRK](https://www.instagram.com/p/DUUlg2DgdRK/) | 몬스터치즈랩 | 몬스터치즈랩 용호점 | 사람 판정 대기(HUMAN_REVIEW.md). 게시물의 몬스터치즈랩은 시랑 안에 새로 연 기장 매장이라 용호점으로 되돌릴 수 없고, 캡션이 시랑 안이라고 밝히고 시랑 계정을 달았지만 이름이 다른 시랑을 고를 전화번호나 상호 변경 근거는 없어서 사람이 정해야 합니다. |
| gwangju | [DRMCS_Rkm3x](https://www.instagram.com/p/DRMCS_Rkm3x/) | 신안왕새우직판장 | 신안왕새우직판장 | 사람 판정 대기(HUMAN_REVIEW.md). 뺀 북구 매장은 전화번호가 달라 되돌릴 수 없고, 같은 주소의 왕새우랑굴이랑은 업종과 메뉴(왕새우, 굴)가 맞고 전화번호 끝 네 자리도 같지만 번호 전체가 달라서 같은 가게로 확정할 수 없습니다. |
| gwangju | [DRaxc0QkrBg](https://www.instagram.com/p/DRaxc0QkrBg/) | 신안왕새우직판장 | 신안왕새우직판장 | 사람 판정 대기(HUMAN_REVIEW.md). 뺀 북구 매장은 전화번호가 달라 되돌릴 수 없고, 같은 주소의 왕새우랑굴이랑은 업종과 메뉴(왕새우, 굴)가 맞고 전화번호 끝 네 자리도 같지만 번호 전체가 달라서 같은 가게로 확정할 수 없습니다. |

## 꺼 둠: 카카오맵에 없음(기간 한정 팝업, 행사)

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DPNrdBNkURv](https://www.instagram.com/p/DPNrdBNkURv/) | 푸니푸니 | 푸니푸니분식 | 푸니푸니: 게시물이 말한 신세계 센텀시티 지하 1층의 푸딩 팝업이 카카오맵에 없어 붙일 장소가 없습니다. |
| gwangju | [DYEmYbNRv51](https://www.instagram.com/p/DYEmYbNRv51/) | 엄지네포장마차 | 엄지네포차 | 엄지네포장마차: 게시물은 신세계백화점 광주점 지하1층에서 5/8~5/21에만 연 기간 한정 팝업이라 카카오맵에 광주 매장이 없습니다. |

## 꺼 둠: 다른 분석 결과가 대신 쓰임

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DU-AnaaAA39](https://www.instagram.com/p/DU-AnaaAA39/) | 앨리스사라다 | 앨리스사라다 김해율하점 | 맞는 장소를 다시 붙였지만, 같은 게시물을 앱이 따로 분석한 결과(같은 장소)가 먼저 재사용되고 있어 이 결과는 켤 수 없다(유일 인덱스). |
| gwangju | [DSW2pMuEhZA](https://www.instagram.com/p/DSW2pMuEhZA/) | 한우일번지식육식당 규이치 상무점 | 한우일번지식육식당X규이치 | 맞는 장소를 다시 붙였지만, 같은 게시물을 앱이 따로 분석한 결과(같은 장소)가 먼저 재사용되고 있어 이 결과는 켤 수 없다(유일 인덱스). |

## 꺼 둠: 폐업

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| gwangju | [DY-6QCEAbhv](https://www.instagram.com/p/DY-6QCEAbhv/) | 데이지 | 데이지더비스트로 일곡점 | 폐업 |

## 꺼 둠: 카카오맵에 없음(새로 연 가게)

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| gwangju | [DQaoQtAERNu](https://www.instagram.com/p/DQaoQtAERNu/) | 꾸석지진짜한돈 | 꾸석지진짜한돈 용봉점 | 꾸석지진짜한돈: 쌍촌동 먹자골목에 새로 생긴 꾸석지진짜한돈(상무대로868번길 25)이 카카오맵에 없습니다. |

## DB 반영 대기: 폐업(카카오에서 장소가 사라짐)

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DQMA7DegFO-](https://www.instagram.com/p/DQMA7DegFO-/) | 오지테이블 남천점 | 오지테이블 남천점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오에 남은 오지테이블은 해운대 해리단길점뿐이고, 수영구에서 남천점이 다시 등록된 곳을 찾지 못했습니다. |
| busan | [DQYyddRCkiw](https://www.instagram.com/p/DQYyddRCkiw/) | 밥상 | 밥상 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 서면 중앙대로 673의 밥상을 이름과 캡션 전화번호(051-806-8889)로 찾지 못했고, 부전동에 있는 다른 밥상들은 상호와 주소가 다릅니다. |
| busan | [DR3cZWeE_ET](https://www.instagram.com/p/DR3cZWeE_ET/) | 인사불성 | 인사불성 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 인사불성을 전포동에서도, 전국 검색에서도 찾지 못해 다시 등록된 곳이 없습니다. |
| busan | [DRlA_GWk_rF](https://www.instagram.com/p/DRlA_GWk_rF/) | 서고집안동갈비 동래 | 서고집 안동갈비 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 동래구에서 서고집 안동갈비를 찾지 못했고, 이름이 겹치는 안동갈비는 해운대 마린시티에 있는 다른 가게입니다. |
| busan | [DSovGceE4Zz](https://www.instagram.com/p/DSovGceE4Zz/) | 인사불성 | 인사불성 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 인사불성을 전포동에서도, 전국 검색에서도 찾지 못해 다시 등록된 곳이 없습니다. |
| busan | [DTzsQakExRH](https://www.instagram.com/p/DTzsQakExRH/) | 하이까눌레 | 하이까눌레 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에서 하이까눌레 이름으로도, 전포동 까눌레 가게로도 다시 등록된 곳을 찾지 못했습니다. |
| busan | [DVskrcwDPhW](https://www.instagram.com/p/DVskrcwDPhW/) | 느린마을양조장 화명점 | 느린마을양조장 부산화명점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 부산에 남은 느린마을양조장은 서면점, 광안리점, 해운대센텀점뿐이고 화명점이 다시 등록된 곳은 없습니다. |
| gwangju | [DP2dTtdDRgQ](https://www.instagram.com/p/DP2dTtdDRgQ/) | 빠리꼬미 | 빠리꼬미 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 빠리꼬미를 이름으로도, 동구 화덕피자 검색으로도 찾지 못했고 옛 주소에는 다른 가게인 카카오브릭(카페)만 있습니다. |
| gwangju | [DP3NV53Ee4s](https://www.instagram.com/p/DP3NV53Ee4s/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DPx7O1mj0Jv](https://www.instagram.com/p/DPx7O1mj0Jv/) | 지은초밥 푸른길점 | 지은초밥 푸른길점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오에 남은 지은초밥은 동명동 장동로 47의 다른 지점뿐이고, 계림동 푸른길점이 다시 등록된 곳은 찾지 못했습니다. |
| gwangju | [DQGov0Zkqer](https://www.instagram.com/p/DQGov0Zkqer/) | 지은초밥 푸른길점 | 지은초밥 푸른길점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오에 남은 지은초밥은 동명동 장동로 47의 다른 지점뿐이고, 계림동 푸른길점이 다시 등록된 곳은 찾지 못했습니다. |
| gwangju | [DQtLelXkeLH](https://www.instagram.com/p/DQtLelXkeLH/) | 하이킹 첨단 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DRbq5d9CeM4](https://www.instagram.com/p/DRbq5d9CeM4/) | 우일옥 | 우일옥 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 우일옥을 찾지 못했고, 옛 주소에는 다른 가게인 기가찬국밥과 청자다방만 있습니다. |
| gwangju | [DRwN89fCWd8](https://www.instagram.com/p/DRwN89fCWd8/) | 수암골쪽갈비마을 | 수암골쪽갈비 첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 광주에서 수암골쪽갈비를 찾지 못했고, 옛 자리(첨단강변로99번길 42, 102호)에는 다른 가게인 화굽 광주첨단본점이 영업 중입니다. |
| gwangju | [DS1J1Xuk60Q](https://www.instagram.com/p/DS1J1Xuk60Q/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DSHGOLRE2Fl](https://www.instagram.com/p/DSHGOLRE2Fl/) | 우일옥 | 우일옥 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 우일옥을 찾지 못했고, 옛 주소에는 다른 가게인 기가찬국밥과 청자다방만 있습니다. |
| gwangju | [DSW6ckhESo8](https://www.instagram.com/p/DSW6ckhESo8/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DSbR5r1krUe](https://www.instagram.com/p/DSbR5r1krUe/) | 참고깃간숯불갈비 | 참고깃간숯불갈비 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 담양에서 참고깃간숯불갈비를 찾지 못했고, 카카오에 남은 참고깃간은 수도권과 광주의 정육점뿐입니다. |
| gwangju | [DSorOCaEnXp](https://www.instagram.com/p/DSorOCaEnXp/) | 소쿱 | 소쿱 수완점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 수완동에서 소쿱을 찾지 못했고 카카오에 남은 광주 소쿱은 동구 제봉로의 다른 지점뿐이라 수완점이 다시 등록된 곳이 없습니다. |
| gwangju | [DT6hjFDjpmZ](https://www.instagram.com/p/DT6hjFDjpmZ/) | 빠리꼬미 | 빠리꼬미 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 빠리꼬미를 이름으로도, 동구 화덕피자 검색으로도 찾지 못했고 옛 주소에는 다른 가게인 카카오브릭(카페)만 있습니다. |
| gwangju | [DTHPXL7E7fl](https://www.instagram.com/p/DTHPXL7E7fl/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DT_3LggEvap](https://www.instagram.com/p/DT_3LggEvap/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DU4bjZbEYvf](https://www.instagram.com/p/DU4bjZbEYvf/) | 도깨비주점 | 도깨비주점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 화정동과 광주 전체에서 도깨비주점을 찾지 못했고, 옛 주소에는 다른 가게인 양푼이동태전문점만 있습니다. |
| gwangju | [DUEt6DTDpnL](https://www.instagram.com/p/DUEt6DTDpnL/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DUJ-TtNAUEj](https://www.instagram.com/p/DUJ-TtNAUEj/) | 하이킹 첨단 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DURl3wVDyyc](https://www.instagram.com/p/DURl3wVDyyc/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DWlVAU0AU4m](https://www.instagram.com/p/DWlVAU0AU4m/) | 도깨비주점 | 도깨비주점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 화정동과 광주 전체에서 도깨비주점을 찾지 못했고, 옛 주소에는 다른 가게인 양푼이동태전문점만 있습니다. |
| gwangju | [DXLuZjHEq01](https://www.instagram.com/p/DXLuZjHEq01/) | 강깍집 | 강깍집 광주본점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 2026년 7월 게시물까지 영업 중이었지만 카카오에는 강깍집 동탄호수공원점만 있고 광주 하남에서 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DXVcnStk7OY](https://www.instagram.com/p/DXVcnStk7OY/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DXd6_EMDxVt](https://www.instagram.com/p/DXd6_EMDxVt/) | 도깨비주점 | 도깨비주점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 화정동과 광주 전체에서 도깨비주점을 찾지 못했고, 옛 주소에는 다른 가게인 양푼이동태전문점만 있습니다. |
| gwangju | [DXdUTdlkeoy](https://www.instagram.com/p/DXdUTdlkeoy/) | 하이킹 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DY1YcAoROY8](https://www.instagram.com/p/DY1YcAoROY8/) | 무한신쭈꾸미 용봉점 | 무한신쭈꾸미 용봉점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 광주에서 무한신쭈꾸미 용봉점을 찾지 못했고, 옛 주소에는 현덕 쭈삼천국 용봉점과 꾸석지대패 같은 다른 이름의 가게만 있어 같은 가게라는 근거가 없습니다. |
| gwangju | [DYT4GcczxZ7](https://www.instagram.com/p/DYT4GcczxZ7/) | 무한신쭈꾸미용봉점 | 무한신쭈꾸미 용봉점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 광주에서 무한신쭈꾸미 용봉점을 찾지 못했고, 옛 주소에는 현덕 쭈삼천국 용봉점과 꾸석지대패 같은 다른 이름의 가게만 있어 같은 가게라는 근거가 없습니다. |
| gwangju | [DZmyd2BJlei](https://www.instagram.com/p/DZmyd2BJlei/) | 하이킹 첨단 | 하이킹 광주첨단점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 카카오맵에 하이킹이라는 이름의 가게가 없고, 옛 주소에는 다른 가게인 종착역(고기집)과 고요커피만 있어 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DZv5c2RhgxW](https://www.instagram.com/p/DZv5c2RhgxW/) | 꾀꾀로 | 꾀꾀로 동명점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 2026년 6월 게시물에 동명동으로 다시 문을 열었다는 말이 있지만, 카카오에는 담양의 다른 꾀꾀로만 있고 동명동 새 등록은 아직 없습니다. |
| gwangju | [Db7D5llIFI1](https://www.instagram.com/p/Db7D5llIFI1/) | 해탄 무안남악점 | 해탄 무안남악점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 2026년 8월 신규 오픈 게시물이 있지만 카카오에는 수도권 해탄 지점만 있고 무안 남악에서 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [DbUo92kJKn8](https://www.instagram.com/p/DbUo92kJKn8/) | 강깍집 | 강깍집 광주본점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 2026년 7월 게시물까지 영업 중이었지만 카카오에는 강깍집 동탄호수공원점만 있고 광주 하남에서 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [Dc0qK6eyKTZ](https://www.instagram.com/p/Dc0qK6eyKTZ/) | 홈플러스 목포점 | 롯데리아 홈플러스목포B1점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 목포 영산로 313에는 음식점으로 등록된 롯데리아가 없고, 연결된 게시물도 홈플러스 목포점 폐점 세일을 알리는 내용입니다. |
| gwangju | [DcfBHsDH2V8](https://www.instagram.com/p/DcfBHsDH2V8/) | 해탄 무안 남악점 | 해탄 무안남악점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 2026년 8월 신규 오픈 게시물이 있지만 카카오에는 수도권 해탄 지점만 있고 무안 남악에서 다시 등록된 곳을 찾지 못했습니다. |
| gwangju | [Dcx7uEJxGZb](https://www.instagram.com/p/Dcx7uEJxGZb/) | 무한신쭈꾸미 | 무한신쭈꾸미 용봉점 | 카카오 장소 상세가 404 로 사라졌다(2026-10-10). 광주에서 무한신쭈꾸미 용봉점을 찾지 못했고, 옛 주소에는 현덕 쭈삼천국 용봉점과 꾸석지대패 같은 다른 이름의 가게만 있어 같은 가게라는 근거가 없습니다. |

## DB 반영 대기: 카카오맵에 없음(등록 안 됨, 주소에 다른 가게만 있음)

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| gwangju | [DOxDbb9kpXX](https://www.instagram.com/p/DOxDbb9kpXX/) | 명품한우 | 대동명품한우 | 캡션의 하서로 372에 있는 명품한우는 카카오에서 정육점으로 분류된 한우 선물세트 가게라 음식점으로 붙일 수 없고, 지금 붙은 대동명품한우는 해남의 다른 가게라서 뺍니다. |
| gwangju | [DOxH8Ank4DT](https://www.instagram.com/p/DOxH8Ank4DT/) | 명품한우 | 대동명품한우 | 캡션의 하서로 372에 있는 명품한우는 카카오에서 정육점으로 분류된 한우 선물세트 가게라 음식점으로 붙일 수 없고, 지금 붙은 대동명품한우는 해남의 다른 가게라서 뺍니다. |
| gwangju | [DPvRRCSjf03](https://www.instagram.com/p/DPvRRCSjf03/) | 우리술과힐링 | 우리술과힐링 | 캡션은 군서면 왕인로 476의 구림한옥스테이에서 여는 전통주 빚기 체험을 소개하는데 카카오에서 해당 주소에는 숙소와 월출도가만 있고 우리술과힐링이 없으며, 지금 붙은 장소는 7.7km 떨어진 영암읍 중앙로의 술집이라 체험 장소가 아니어서 뺍니다. |
| gwangju | [DSeV105iVl4](https://www.instagram.com/p/DSeV105iVl4/) | 슈네케 | 슈네케 하남점 | 캡션 주소의 풍암중앙로 41 4층에는 슈네케아트와 전화번호가 같은 공예 공방 달팽이만 있어 음식점으로 붙일 수 없고, 게시물도 공방 원데이클래스를 소개하며 지금 붙은 슈네케 하남점은 10km 떨어진 디저트카페라서 뺍니다. |
| gwangju | [DUCWxm0kQ-N](https://www.instagram.com/p/DUCWxm0kQ-N/) | 명품한우 | 대동명품한우 | 캡션의 하서로 372에 있는 명품한우는 카카오에서 정육점으로 분류된 한우 선물세트 가게라 음식점으로 붙일 수 없고, 지금 붙은 대동명품한우는 해남의 다른 가게라서 뺍니다. |
| gwangju | [DUE9ph5Eo9L](https://www.instagram.com/p/DUE9ph5Eo9L/) | 명품한우 | 대동명품한우 | 캡션의 하서로 372에 있는 명품한우는 카카오에서 정육점으로 분류된 한우 선물세트 가게라 음식점으로 붙일 수 없고, 지금 붙은 대동명품한우는 해남의 다른 가게라서 뺍니다. |
| gwangju | [DXvQAVEBs3s](https://www.instagram.com/p/DXvQAVEBs3s/) | 명품한우 | 대동명품한우 | 캡션의 하서로 372에 있는 명품한우는 카카오에서 정육점으로 분류된 한우 선물세트 가게라 음식점으로 붙일 수 없고, 지금 붙은 대동명품한우는 해남의 다른 가게라서 뺍니다. |
| gwangju | [Dc9-L2UvGDD](https://www.instagram.com/p/Dc9-L2UvGDD/) | 명품한우 | 대동명품한우 | 캡션의 하서로 372에 있는 명품한우는 카카오에서 정육점으로 분류된 한우 선물세트 가게라 음식점으로 붙일 수 없고, 지금 붙은 대동명품한우는 해남의 다른 가게라서 뺍니다. |
| seoul | [DR6gGQjE1Ys](https://www.instagram.com/p/DR6gGQjE1Ys/) | 킴스델리마켓 롯데백화점 잠실점 | 킴스델리마켓 | 캡션의 킴스델리마켓 롯데백화점 잠실점(올림픽로 240 지하 1층)은 카카오맵에 없고, 지금 붙은 곳은 약 1km 떨어진 송리단길 본점(백제고분로45길 13)이라 다른 지점입니다. |
| seoul | [DUaFGa-k1qx](https://www.instagram.com/p/DUaFGa-k1qx/) | 킴스델리마켓 롯데백화점 잠실점 | 킴스델리마켓 | 캡션의 킴스델리마켓 롯데백화점 잠실점(올림픽로 240 지하 1층)은 카카오맵에 없고, 지금 붙은 곳은 약 1km 떨어진 송리단길 본점(백제고분로45길 13)이라 다른 지점입니다. |
| seoul | [DYuRUEFzdCE](https://www.instagram.com/p/DYuRUEFzdCE/) | 킴스델리마켓 롯데백화점 잠실점 | 킴스델리마켓 | 캡션의 킴스델리마켓 롯데백화점 잠실점(올림픽로 240 지하 1층)은 카카오맵에 없고, 지금 붙은 곳은 약 1km 떨어진 송리단길 본점(백제고분로45길 13)이라 다른 지점입니다. |
| seoul | [DaSLZZ4zInS](https://www.instagram.com/p/DaSLZZ4zInS/) | 킴스델리마켓 롯데백화점 잠실점 | 킴스델리마켓 | 캡션의 킴스델리마켓 롯데백화점 잠실점(올림픽로 240 지하 1층)은 카카오맵에 없고, 지금 붙은 곳은 약 1km 떨어진 송리단길 본점(백제고분로45길 13)이라 다른 지점입니다. |

## DB 반영 대기: 폐업

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| gwangju | [DVS71nlAF2s](https://www.instagram.com/p/DVS71nlAF2s/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DVnsL7RgonL](https://www.instagram.com/p/DVnsL7RgonL/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DVzpy2tgPrY](https://www.instagram.com/p/DVzpy2tgPrY/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DW0k4GYkW6G](https://www.instagram.com/p/DW0k4GYkW6G/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DWaR1zVkdmK](https://www.instagram.com/p/DWaR1zVkdmK/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DWfbXUsBf1t](https://www.instagram.com/p/DWfbXUsBf1t/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DWxc5wkk4Dw](https://www.instagram.com/p/DWxc5wkk4Dw/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DXGzU_jEjJG](https://www.instagram.com/p/DXGzU_jEjJG/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DZMYD2cjUOV](https://www.instagram.com/p/DZMYD2cjUOV/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DZj36lnzo4h](https://www.instagram.com/p/DZj36lnzo4h/) | 중앙동갈비 | 중앙동갈비 | 카카오 장소가 사라졌고 다시 등록된 곳도 없어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |
| gwangju | [DbVK8xES4O8](https://www.instagram.com/p/DbVK8xES4O8/) | 샤브온당 광주충장로점 | 샤브온당 광주충장로점 | 카카오 장소가 사라졌고 카카오맵에는 샤브온당 광주봉선점만 남아 있어 폐업으로 보고 연결을 뺍니다(사람 판정(2026-10-12)). |

## DB 반영 대기: 카카오맵에 없음(기간 한정 팝업, 행사)

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DYjOJOKxNTH](https://www.instagram.com/p/DYjOJOKxNTH/) | 광안제일분식 | 광안제일분식 | 캡션의 광안제일분식은 서면 삼정타워 5층에서 6월 11일까지 연 기간 한정 팝업이라 카카오에 없고, 지금 붙은 곳은 수영구 수영로540번길 77의 다른 매장입니다. |
| busan | [DZyiOYFJ3Fn](https://www.instagram.com/p/DZyiOYFJ3Fn/) | 월리24번지 | 월리24번지 | 캡션의 월리24번지는 서면 롯데백화점 지하 1층에서 일주일만 연 누가크래커 팝업이라 카카오에 없고, 지금 붙은 곳은 거제시 거제중앙로3길의 다른 매장입니다. |
| busan | [DbFt9v0kpQZ](https://www.instagram.com/p/DbFt9v0kpQZ/) | 소마 | 소마드로잉카페 부산서면점 | 캡션의 소마는 롯데백화점 부산본점 지하 2층에서 7월 24일부터 2주만 연 옥수수소금빵 팝업이라 카카오에 없고, 지금 붙은 소마드로잉카페는 이름만 비슷한 다른 가게입니다. |
| gwangju | [DRwdAQXEt0D](https://www.instagram.com/p/DRwdAQXEt0D/) | 카페눈치 | 눈치 조대점 | 게시물은 롯데백화점 광주점의 기간 한정 팝업을 소개하고 특정 매장을 적지 않았는데, 카카오에 팝업 장소가 없고 지금 붙은 눈치 조대점은 여러 매장 가운데 하나일 뿐이라서 뺍니다. |
| gwangju | [DS_oYzXkq5B](https://www.instagram.com/p/DS_oYzXkq5B/) | 그랩앤고 | 그랩앤고 | 캡션의 그랩앤고는 롯데백화점 광주점 지하 1층에서 한 달 동안 연 기간 한정 팝업이고 카카오에 해당 매장이 없으며, 지금 붙은 동명동 그랩앤고는 다른 상설 매장이라서 PARSE_GUIDE 5번 기준에 따라 뺍니다. |
| gwangju | [DYuCDXbzszB](https://www.instagram.com/p/DYuCDXbzszB/) | 알럽땡, 초안당, 달콤테이블 | 달콤테이블, 초안당 | 게시물의 달콤테이블은 롯데백화점 광주점의 기간 한정 팝업이고 순천 카페와 같은 브랜드라는 근거가 없어서 연결을 뺍니다. / 캡션의 초안당은 롯데백화점 광주점 지하 1층의 기간 한정 망고 팝업 매장이고 카카오에 해당 매장이 없으며, 지금 붙은 지산로 초안당은 2km 떨어진 상설 매장이라서 PARSE_GUIDE 5번 기준에 따라 뺍니다. |
| gwangju | [DaxC4Ycz-5k](https://www.instagram.com/p/DaxC4Ycz-5k/) | 미미붕 | 미미붕어빵 | 캡션의 미미붕은 광주신세계백화점 지하 1층에서 일주일 동안 연 팝업이고 카카오에 해당 매장이 없으며, 지금 붙은 동명동 미미붕어빵은 4km 떨어진 상설 매장이라서 PARSE_GUIDE 5번 기준에 따라 뺍니다. |

## DB 반영 대기: 맛집이 아닌 장소

| zone | 게시물 | 게시물이 소개한 것 | 뺀 장소 | 이유 |
|---|---|---|---|---|
| busan | [DS8rEynlWRS](https://www.instagram.com/p/DS8rEynlWRS/) | 해운대해수욕장, 삼락생태공원, 광안리해수욕장, 수영사적공원, 삼광사, 송도해수욕장 | 투썸플레이스 송도해수욕장점 | 게시물은 축제 모음이고 이 칸은 송도해수욕장 일원에서 열리는 송도달집축제를 소개하는데, 축제 장소 대신 근처의 투썸플레이스 송도해수욕장점이 붙어 뺍니다. (이미지 주소: 송도해수욕장 일원, 목록 점검 16) |
| busan | [DUklN-Hkrah](https://www.instagram.com/p/DUklN-Hkrah/) | 덕스 부산, 롯데백화점 부산본점, 센텀시티몰, 아난티 컬처클럽, 삼정타워, 포디움다이브 | 카페051 문현BIFC점 | 이미지의 BIFC 칸은 장유재 전시가 열리는 전시장이고 카페051 문현BIFC점은 게시물 어디에도 없으며, 맞는 장소는 음식점이 아니어서 뺍니다. (이미지 주소: 부산 남구 문현동 1229-1 (BIFC), 목록 점검 03) |
| busan | [DUzHoUvlJp4](https://www.instagram.com/p/DUzHoUvlJp4/) | 민락수변공원, CGV 부산명지, CGV 드라이브인 영도, 씨네드쉐프 템퍼시네마 센텀시티, CGV 서면상상마당, 시글루 | 명륜진사갈비 부산명지CGV점 | 이미지는 같은 건물 9층의 영화관 CGV 부산명지점을 소개하는데 게시물에 없는 고깃집 명륜진사갈비 부산명지CGV점이 붙어 있고, 영화관은 음식점이 아니며 지금 붙은 장소도 카카오 상세 조회에서 나오지 않아 뺍니다. (이미지 주소: 강서구 명지국제8로10번길 38 9층, 목록 점검 01) |
| busan | [Da6gcHzD2Yc](https://www.instagram.com/p/Da6gcHzD2Yc/) | 초록공원, 광안리해수욕장, 온천천 자전거대여소, 청사포, 영화의전당, 소담공원 | 다방 연제만화도서관점 | 이미지는 무료 데이트 장소로 연제만화도서관(도서관)을 소개할 뿐 카페는 나오지 않는데, 같은 건물 1층의 다방 연제만화도서관점이 붙어 있고 도서관은 음식점이 아니라 뺍니다. (이미지 주소: 연제구 연수로208번길 16, 목록 점검 01) |
| busan | [Ddcuf6xDR6M](https://www.instagram.com/p/Ddcuf6xDR6M/) | 광안리해수욕장, 삼락생태공원, 신세계센텀시티, 영화의전당, 동래읍성 북문, 동래문화회관 | 투썸플레이스 송도해수욕장점 | 이미지 칸은 송도해수욕장 일원에서 열리는 부산고등어축제를 소개할 뿐 카페를 소개하지 않는데, 시드에는 근처의 투썸플레이스 송도해수욕장점이 붙어 있어 뺍니다. (이미지 주소: 부산 송도해수욕장 일원, 목록 점검 15) |
| busan | [Ddngq9aBsYQ](https://www.instagram.com/p/Ddngq9aBsYQ/) | 단디 전포점 | 단디 | 캡션의 단디 전포점은 무게로 옷을 파는 빈티지 옷가게로 카카오에서도 서전로46번길 80의 의류판매점이라 음식점이 아니고, 지금 붙은 일본식주점 단디는 다른 가게라서 연결을 뺍니다. |
