# 운영 RDS 실패 게시물 추출 (2026-10-26)

운영 RDS 의 `media` 에서 `extraction_status = 'FAILED'` 인 게시물 59개 가운데 `zones/_usershare` 에서 이미 다룬 35개를 뺀 24개를 사용자 요청으로 시드와 같은 방법으로 추출했다(ask-anything 세션이 목록을 전함). 35개 중 인스타 로그아웃 페이지가 열리지 않아 뺐던 17개도 사용자가 로그인한 크롬으로 열어 보자고 해서 함께 다뤘다. 실사용자 공유 결과라서 앱 2.0.0 처럼 장소 유형을 가리지 않는다(2026-10-19 사용자 결정).

운영 RDS 와 S3 에는 쓰지 않았다. data-migration 에 넘기는 시점과, 공유한 회원의 공유를 성공으로 바꿔 보관함에 넣을지는 사용자가 정한다.

## 대상

`targets.tsv` 에는 사용자가 2026-10-26 에 운영 RDS 에서 조회한 결과를 옮겼다(shortcode, status, failure_reason, media_id, created_at(UTC), 공유 수, 공유한 회원 수, 제보 수, group). 회원 ID 는 넣지 않았다. 게시물을 시드로 바꾸면 운영 `media` 의 실패 사유가 지워지는데, 실패 게시물을 골든셋과 프롬프트 개선 지표로 쓸 수 있게 원래 실패 사유를 남긴다. 결과 파일에도 게시물마다 `app_failure_reason`, `rds_media_id`, `group` 을 적었다.

- `A_export` 9개: 1.1.x 앱에서 공유했고 마지막 Supabase 내보내기(20261019T070246Z)에 있다.
- `B_spring` 15개: Spring 운영 서버에서 처음 생겨(2026-10-13 부터 10-26 까지) 내보내기에 없다.
- `C_usershare_login` 17개: `_usershare` 에서 로그아웃 페이지가 열리지 않아 뺀 게시물이다.

ask-anything 이 옮긴 목록에는 16407 이 `DZ_corEEw0e`(숫자 0)로 적혀 있었지만, 사용자가 붙인 조회 결과대로 `DZ_corEEwOe`(영문 O)로 바로잡았다.

## 순서 (seed/ 에서)

1. `USERSHARE_ZONE=_rdsfailed python3 scripts/usershare_fetch.py`: 앱 서버처럼 로그인 없이 공개 페이지를 읽어 24개 중 23개를 받았다.
2. 로그아웃 페이지가 열리지 않는 18개(DetVEHpSRqK 와 C 묶음 17개)는 로그인한 크롬(claude-in-chrome)에서 인스타 웹 API(`/api/v1/media/<id>/info/`)로 캡션, 위치 태그, 계정 태그, 사진 주소를 읽어 `data/posts/usershare.json` 에 같은 꼴로 더했다(`fetched_from: ["chrome_login"]`). 브라우저에서 옮긴 값은 SHA-256 으로 원본과 같은지 확인했고, 사진은 1번 스크립트를 다시 돌려 받았다. 17개가 열렸고, DcLi7ipyN4G 는 로그인해도 "Media not found" 가 나와 지워진 게시물로 봤다.
3. `USERSHARE_ZONE=_rdsfailed python3 scripts/usershare_chunks.py` 뒤에 캡션 파싱(Sonnet)으로 `data/parsed/chunk_00.json` 을, 이미지 판독(Opus, 4개)으로 `data/parsed_media/` 를 만들었다. 규칙은 `PARSE_GUIDE.md` 를 따르되 5번 대신 앱 2.0.0 기준을 썼다. 본체만 뽑고, 상품과 브랜드 소개, 길 안내 기준점, 배경 장소, 해외 장소, 기간 한정 행사는 뺐다. 시장이나 호텔 안의 가게를 소개한 게시물은 시설 대신 가게를 뽑았다(방이시장의 아리꿀꿀꽈배기, 호텔 1층의 카페 델마르).
4. `USERSHARE_ZONE=_rdsfailed USERSHARE_ALL_TYPES=1 KAKAO_REST_API_KEY=... python3 scripts/usershare_resolve.py`: 음식점 거름을 끄고, 하위 시설이나 큰 장소 안의 가게가 잡히면 바로 확정하지 않는다(`inside_doubt`, `appstd_resolve.py` 의 막이와 같다).
5. 감사(Opus): 감사 대상 15곳의 판정은 `data/review_decisions_00.json` 에, 바로 확정한 47곳을 전수로 다시 본 판정은 `data/review_decisions_auto.json` 에 있다. 감사가 간판을 보고 이름을 바로잡은 쭈악쭈악(처음에 "쪼악쪼악"으로 읽음)은 판독 결과를 고친 뒤 다시 돌려 바로 확정됐다.
6. `USERSHARE_ZONE=_rdsfailed USERSHARE_ALL_TYPES=1 KAKAO_REST_API_KEY=... python3 scripts/usershare_build.py` 로 `seed_data.json` 과 `excluded.json` 을 만들었다.

`data/posts/`(서명 URL), `media/`, `data/parsed_media/` 는 git 에 넣지 않는다.

## 결과 (2026-10-26)

대상 41개에서 22개가 성공하고 19개가 빠졌으며, 장소 59곳을 찾았다. 57곳은 음식점이고, 쑥고개사우나 24시찜질방과 아우름의원은 앱 2.0.0 기준이라 넣었다. 시드 회차, `_usershare`, `_userpartial` 어디에도 없는 장소는 47곳이다.

| 묶음 | 대상 | 성공 | 제외 |
|---|---|---|---|
| A_export | 9 | 0 | 9 |
| B_spring | 15 | 7 | 8 |
| C_usershare_login | 17 | 15 | 2 |

- 요청한 24개에서 성공한 7개는 모두 B 묶음이다. 슬라이드에만 상호가 있던 종로 디저트 9곳(DeglieYFD-9), 처리 중에 실패했던 분식 4곳(DeLXVeDO7gz)과 서대문한식뷔페(DZ_corEEwOe), 카카오 이름과 달라 못 맞췄던 노아이디어피자, 카페 델마르, 연희온달, 로그아웃으로 열리지 않던 쑥고개사우나가 여기에 들어간다.
- 요청한 24개 중 나머지 17개는 해외 게시물 8개, 소개한 장소가 없는 게시물 8개, 문을 닫은 섬타르 서울숲점 1개라서 서버가 실패로 둔 판단이 맞았다. 장소가 없는 8개는 축구 뉴스, 파스타 레시피 2개, 천체 사진, 바지 사진, 미국 미니소 굿즈, 향수 박람회 안내, 숙소 이름을 DM 으로만 알려 주는 온천 숙소 게시물이다.
- C 묶음은 지금 로그아웃 페이지가 열리지 않아 2026-10-16 에 다루지 못한 게시물인데, 로그인하면 16개가 열렸고 15개가 성공했다. 빠진 2개는 지워진 DcLi7ipyN4G 와 옷을 소개한 DcddkAeyRn3 이다.
- 성공한 게시물에서 못 찾은 장소 2곳 가운데 홍대 조폭떡볶이는 본점과 홍대2호점이 모두 영업 중인데 지점 단서가 없어서 비워 뒀고, 몽주막은 카카오에 없다.

## 판단이 갈릴 수 있는 것

- 다다랩(DNnVcTfzk7g): 슬라이드 주소는 망원이지만 2026-09-15 에 연희동(성산로 384-2)으로 옮겼고 같은 카카오 장소가 주소만 바뀌어서 새 주소로 넣었다. 슬라이드 주소에서 2.1km 떨어져 있어 주소 거리 점검에 걸린다.
- 연희온달(DeatNZXn3B3): 캡션 상호는 "온달 소갈비와 제철음식"이고 주소(증가로 28 1층)가 같아서 넣었다.
- 카페 델마르(De0xN6Fkz7Z): 위치 태그인 호텔은 넣지 않고 1층 카페만 넣었다.
- 아리꿀꿀찹쌀꽈배기(DbmM1_ZyAzC): 카카오에 아리꿀꿀이 하나뿐이고 방이시장 태그에서 121m 떨어져 있다.
- 향수 박람회(Dei6KKMGVJZ)는 끝난 행사이고 캡션이 행사장을 소개하지 않아서 뺐다.

## 로그아웃으로 열리지 않는 게시물

로그아웃 페이지와 embed 는 "링크가 깨졌거나 게시물이 삭제되었을 수 있다"는 안내만 보여 준다. 로그인하면 열리고 같은 계정의 게시물이 한꺼번에 막혀 있어서(파인예플 5개, 네모의 하루 2개) 계정에 건 나이 제한으로 보지만, 인스타가 이유를 알려 주지 않아 확정하지는 못했다. 앱 서버도 로그인 없이 읽기 때문에 이런 게시물은 다시 공유해도 CONTENT_UNAVAILABLE 로 실패한다.

## 운영 반영 (2026-10-26, batch 9)

사용자가 공유한 회원의 공유도 성공으로 바꾸고 보관함에 장소를 넣기로 정했고, PROCESSING_FAILED 인 DZ_corEEwOe(16407)와 DeLXVeDO7gz(16385)도 다시 분석을 기다리지 않고 추출 결과를 쓰기로 했다. 41개 모두 운영 `media` 에 실패 상태로 있어서, data-migration 이 실패 게시물을 시드 결과로 바꾸는 단계를 새로 만들었다. Spring 이 만든 B 묶음은 `sql/25_convert_failed.sql` 이, 이관으로 들어간 C 묶음은 기존 `20_apply.sql` 이 바꾼다.

data-migration 이 사용자 확인을 받아 운영 RDS 와 S3 에 넣었다(2026-10-26, 내보내기 20261026T072118Z, seed fad9374, 검증 38개 통과).

- 성공한 22개를 모두 SEEDED, 성공, 버전 0 으로 바꿨다. 공유 33건을 성공으로 바꿨고(B 11, C 22), 회원 9명에게 보관 64곳과 연결 92건을 넣었다.
- 새 장소 46곳의 카카오 사진과 게시물 표지 13장을 S3 에 올렸다. 표지는 `seed_data.json` 의 `thumbnail_file` 이 가리키는 파일을 썼다.
- 반영 뒤 운영 숫자(07:2x UTC)는 게시물 13,882, 장소 10,676, 공유 816, 보관 1,640, 연결 1,932 이다.
- 빠진 19개는 운영에서 그대로 실패로 남는다.
