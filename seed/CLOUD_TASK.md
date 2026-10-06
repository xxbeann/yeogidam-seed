# 클라우드 작업: 10/6 증분 갱신 파싱과 이미지 판독

대상 회차는 두 개다. 모든 명령은 `seed/` 에서 실행한다.

| zone | round | suffix | 청크 |
|---|---|---|---|
| gwangju | 05-refresh-1006 | _05 | data/chunks_05/chunk_00~05.json (479건) |
| busan | 03-refresh-1006 | _03 | data/chunks_03/chunk_00~02.json (237건) |

게시물 원본(이미지 URL 포함)은 `zones/<zone>/data/feed-bundle<suffix>.json` 에 있고, `scripts/zonelib.py` 의 `ctx.load_posts()` 가 읽는다.

## 1. 캡션 파싱

`PARSE_GUIDE.md` 규칙대로 청크 하나마다 `zones/<zone>/data/parsed_chunks<suffix>/chunk_NN.json` 을 만든다. 형식은 입력 청크와 같은 순서의 배열이고, 원소마다 아래 키를 가진다.

```json
{"code": "...", "handle": "...", "relevant": true,
 "places": [{"name_as_written": "...", "search_name": "...", "address_raw": "... 또는 null", "hint": "상권 또는 null", "order": 0, "from": "caption|location_tag|usertag", "confidence": "high|medium|low"}],
 "needs_media": false, "media_reason": null, "skip_reason": null}
```

캡션에 상호가 없고 이미지나 영상에만 있을 것 같은 게시물(모음 캐러셀, "N곳" 영상 등)은 `needs_media: true` 와 `media_reason` 을 적는다. 형식 예시는 기존 회차가 아니라 이 문서를 따른다.

## 2. 표본 대조

청크마다 4건을 골라 캡션 원문과 파싱 결과를 다시 대조하고, 틀린 건은 고친다. 청크 하나가 통째로 밀려 있는지(code 와 결과가 어긋나는지) 꼭 확인한다.

## 3. 후처리와 이미지 판독

```bash
python3 scripts/postprocess_chunks.py --zone gwangju --round 05-refresh-1006
python3 scripts/postprocess_chunks.py --zone busan --round 03-refresh-1006
python3 scripts/fetch_media.py --zone gwangju --round 05-refresh-1006   # ffmpeg 필요
python3 scripts/fetch_media.py --zone busan --round 03-refresh-1006
```

`data/needs_media<suffix>.json` 의 게시물마다 `zones/<zone>/media/<code>/` 이미지를 직접 보고 `data/parsed_media<suffix>/<code>.json` 을 만든다. 형식은 `{"code","handle","relevant","places":[...]}` 이고 `from` 은 `image` 또는 `video` 다. 추측으로 상호를 만들지 않고, 흐리면 `confidence: "low"` 로 둔다.

인스타 CDN 이 막혀 이미지를 못 받으면 판독은 건너뛰고 받지 못한 code 목록을 `data/media_fetch_failed<suffix>.json` 에 남긴다.

## 4. 결과 올리기

`parsed_chunks*`, `parsed_media*`, `needs_media*`, `media_fetch_failed*` 는 `.gitignore` 대상이므로 `git add -f` 로 이 브랜치에 커밋하고 푸시한다. `media/` 이미지는 올리지 않는다. 커밋 메시지에 Co-Authored-By, Claude-Session 같은 서명 줄을 넣지 않는다.

## 하지 않을 것

Supabase 에 접속하거나 적재하지 않는다. 카카오 검색(kakao_resolve 이후 단계)은 로컬에서 한다. 이 문서에 없는 파일은 고치지 않는다.
