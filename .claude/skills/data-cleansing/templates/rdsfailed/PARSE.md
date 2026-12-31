# 운영 실패 게시물 다시 뽑기 {{ROUND}} 회차: 캡션과 사진, 영상 판독

여기담 앱에서 장소 뽑기에 실패한 회원 공유 게시물 {{N_POSTS}}개를 다시 읽어 장소를 뽑는다. 결과는 작업자 확인 뒤 넣기 묶음으로 운영 DB 에 넣는다. 운영 DB 와 저장소에는 아무것도 쓰지 않는다.

## 먼저 읽을 것

- `{{SEED}}/PARSE_GUIDE.md` 전체(특히 1~4, 6~14번). 다만 5번(먹고 마시는 가게만)은 이번에 쓰지 않는다. 실사용자 공유 결과는 앱처럼 장소 유형을 가리지 않고 게시물이 소개한 장소를 모두 넣는다(2026-10-19 사용자 결정). 책방, 음악 감상실, 공원, 숙소도 넣는다. 국내 시, 도, 군, 구, 동 이름은 장소로 적지 않는다.
- 판단 기준: 저장소 `.claude/skills/data-cleansing/references/decisions.md` 의 「공통」, 「실패 게시물」, 「해외 장소」(DM 글, 지점 목록 글, 체인 지점, 행사). PARSE_GUIDE 와 다르면 `decisions.md` 를 따른다.
- 입력: `{{SEED}}/zones/_rdsfailed/data/chunks/{{CHUNK}}.json`(게시물 {{N_POSTS}}개, 캡션, 위치 태그, 계정 태그, 앱 실패 사유)
- 사진과 프레임: `{{SEED}}/zones/_rdsfailed/media/<code>/`(영상은 `cover.jpg` 와 2초 간격 `fNN.jpg`, 캐러셀은 `slide_NN.jpg` 와 영상 칸의 3초 간격 `slide_NN_fNN.jpg`, 100장이 넘으면 `fNNN.jpg`). 입력의 `frames_missing` 이 비어 있으면 영상 끝까지 있는 것이다. 까닭이 적혀 있으면 장면을 다 보지 못한 글이라, 캡션과 받은 장면으로 확실한 장소만 뽑고 `skip_reason` 에 「장소 없음」으로 단정하지 말고 「영상을 끝까지 보지 못함」을 함께 적는다
- 꼴 예시: `{{SEED}}/zones/_rdsfailed/data/parsed/` 의 지난 회차 파일(가장 큰 번호 둘)

## 출력

`{{WORK}}/rdsfailed/parsed_{{CHUNK}}.json` 에 입력 순서대로 {{N_POSTS}}개 항목의 JSON 목록을 쓴다. 항목은 `code`, `handle`, `relevant`, `places`, `needs_media`(false), `media_reason`(null), `skip_reason`, `media_read`(본 파일 목록)이다. 장소 항목은 `name_as_written`, `search_name`, `address_raw`, `hint`, `order`(0부터), `from`(caption, video, image, location_tag), `confidence`, 있으면 `phone`, 그리고 `opening_hours`, `menus`(PARSE_GUIDE 13번 형식, 없으면 null), 요일 없이 시간만 있으면 `opening_hours` null 과 `opening_hours_text` 원문이다. 영상이나 사진에서 읽은 장소는 `seen`에 파일 이름과 화면 글자를 적는다.

보조 파일이 필요하면 `{{WORK}}/rdsfailed/w_parse/` 아래에만 둔다. 영상을 더 촘촘히 봐야 하면 `seed/zones/_rdsfailed/data/posts/usershare.json` 의 그 게시물 `video_url` 로 `ffmpeg` 를 돌려 `w_parse/` 에 프레임을 뽑는다. 서명된 주소(cdninstagram, fbcdn, oe=)는 화면이나 파일에 옮겨 적지 않는다.

## 게시물마다 이미 정한 것(작업자가 시작할 때 확인함)

{{ROUND_NOTES}}

## skip_reason 쓰는 법

FAILED_POSTS 분류는 `skip_reason` 낱말로 정해진다. 「상품」, 「굿즈」, 「공구」, 「패션」, 「제품」이 있으면 상품 소개, 「해외」가 있으면 해외, 「레시피」, 「집에서」가 있으면 레시피와 집밥, 「기간 한정」이 있으면 기간 한정 행사, 「DM」이나 「이름을 적지 않음」이 있으면 장소 이름을 적지 않음, 나머지는 장소가 없는 글이다. 꼴은 「<무엇> 소개이고 <이유>라서 뽑지 않음(<캡션 인용과 본 화면>)」이다. 인용은 캡션 글자 그대로 쓴다.

## 끝나면

python 으로 JSON 이 올바른지, 항목이 {{N_POSTS}}개이고 code 가 입력과 같은 순서인지, 장소 order 가 0부터 겹치지 않는지, `opening_hours` 가 PR #610 형식인지(요일 대문자 dayOfWeek 와 periods 의 opensAt, closesAt, 24:00 은 closesAt 에만) 확인한다. 답에는 게시물마다 판단 한 줄(뽑은 장소 수 또는 실패 이유)만 한국어로 짧게 적는다. 대시와 가운뎃점은 쓰지 않는다.
