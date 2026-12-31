"""운영 RDS 에 실패로 남은 게시물마다 seed 에서 왜 장소를 붙이지 않았는지 한 문서로 모은다 → zones/_review/FAILED_POSTS.md
입력: zones/_review/rds_failed.tsv(운영 RDS 의 실패 게시물 조회 결과 중 media_id, shortcode, failure_reason 세 칸, 사용자가 조회해 붙인 값)
이유는 seed 파일에서 찾는다: zones/_usershare/excluded.json(2026-10-16), zones/_rdsfailed/excluded.json(2026-10-26 부터 회차마다 round 칸이 있다, 같은 게시물이면 이쪽이 이긴다),
zones/_userpartial/seed_data.json 에서 장소를 모두 뺀 게시물(removed_place_ids, 2026-10-26), zones/_placeinfo 와 zones/_linkaudit 의 wrong_links_*.json 에서 옳은 가게를 찾지 못해 연결을 뺀 게시물(2026-11-09, 장소가 남지 않아 운영에서 실패로 바뀐 게시물만 rds_failed.tsv 에 들어간다). 이유가 흐린 게시물은 zones/_review/failed_posts_notes.json 에 덧붙인다.
이유가 없는 게시물은 "아직 보지 않음"으로 따로 적는다. FAILED_POSTS.md 의 "새로 생긴 실패만 보기" 조회문은 failed_posts_checked.json 의 시각 뒤에 공유가 들어온
실패 게시물만 보여 준다. 결과가 나오면 맨 아래 조회문으로 rds_failed.tsv 를 바꾸고 checked_until 을 옮긴 뒤 다시 돌린다.
사용 (seed/ 에서): python3 scripts/failed_posts.py
"""
import collections, json, pathlib, re
import decision_files

ZONES = pathlib.Path(__file__).resolve().parent.parent / "zones"
REVIEW = ZONES / "_review"
rows = [l.split("\t")[:3] for l in (REVIEW / "rds_failed.tsv").read_text().splitlines()[1:] if l.strip()]
notes = json.load(open(REVIEW / "failed_posts_notes.json")) if (REVIEW / "failed_posts_notes.json").exists() else {}
NONE_KO = {"closed": "폐업", "not_on_kakao": "카카오에 없음", "ambiguous_branch": "같은 이름 지점이 여럿이라 정할 수 없음", "moved_unknown": "옮긴 곳을 못 찾음"}

FIRST = {"_usershare": "2026-10-16", "_rdsfailed": "2026-10-26"}   # zone 의 첫 회차(날짜가 없는 판정 파일의 회차)
def none_reasons(zone, code):   # 감사가 none 으로 둔 이유(closed, not_on_kakao, ambiguous_branch ...). 다시 공유되어 다시 본 게시물은 마지막 회차의 이유만 쓴다
    out, last = [], None
    for rank, f in decision_files.ordered(ZONES / zone / "data", "review_decisions", FIRST[zone]):
        for d in json.load(open(f)):
            if d.get("code") != code: continue
            if rank != last: out, last = [], rank
            if d.get("decision") == "none" and d.get("none_reason") and d["none_reason"] not in out: out.append(d["none_reason"])
    return out

why = {}   # shortcode → (이유 원문, 감사가 none 으로 둔 이유, 본 곳)
for zone, day in (("_usershare", "10-16"), ("_rdsfailed", "10-26")):
    for e in json.load(open(ZONES / zone / "excluded.json")):   # _rdsfailed 는 회차마다 본 날이 달라서 round 칸(2026-10-29 부터)을 쓴다
        why[e["shortcode"]] = (e["why"], none_reasons(zone, e["shortcode"]), f"{zone} {(e.get('round') or '')[5:] or day}")
for r in json.load(open(ZONES / "_userpartial" / "seed_data.json"))["reels"]:
    if r.get("removed_place_ids") and not r["kakao_place_ids"]:
        gone = [d for d in r.get("disputed") or [] if d.get("removed")]
        names = ", ".join(d["supabase_name"] for d in gone)
        lead = "해외 게시물인데 " if gone and all(d.get("reason_code") == "overseas" for d in gone) else ""
        why[r["shortcode"]] = (f"{lead}1.1.x 앱이 붙인 국내 가게({names})를 사용자 결정으로 빼서 장소가 남지 않음", [], "_userpartial 10-26")

for f in sorted([*(ZONES / "_placeinfo").glob("wrong_links_*.json"), *(ZONES / "_linkaudit").glob("wrong_links_*.json")]):   # 잘못 붙은 연결을 옳은 가게로 바꾸다 못 찾아 뺀 게시물(2026-11-09)
    for x in json.load(open(f))["items"]:
        if x.get("correct") is None and not x.get("already_linked") and x["shortcode"] not in why:
            reason = notes.get(x["shortcode"]) or x["reason"]   # 문체를 맞춘 이유가 notes 에 있으면 그것으로 분류한다
            if "문을 닫" in reason: nr = ["closed"]
            elif "기간 한정" in reason or "팝업" in reason: nr = []   # 팝업은 기간 한정 행사로 분류된다
            else: nr = ["not_on_kakao"] if re.search(r"카카오[^.]{0,30}(없|찾지 못)", reason) else []
            why[x["shortcode"]] = (reason, nr, f"{f.parent.name} {f.stem.split('_')[-1][4:6]}-{f.stem.split('_')[-1][6:8]}")

def category(text, nr):
    if "지워짐" in text: return "지워진 게시물"
    if "영상을 끝까지 보지 못함" in text: return "영상을 끝까지 보지 못함"   # 장소가 없는 글로 단정하지 않는다(2026-12-31)
    if "closed" in nr: return "폐업"
    if "not_on_kakao" in nr or "not_on_kakao" in text: return "카카오에 없음"
    if "ambiguous_branch" in nr or "ambiguous_branch" in text: return "지점을 정할 수 없음"
    if re.search(r"상품|굿즈|공구|패션|제품", text): return "상품 소개"
    if "해외" in text: return "해외"
    if re.search(r"레시피|집에서", text): return "레시피와 집밥"
    if "기간 한정" in text: return "기간 한정 행사"
    if "DM" in text or "이름을 적지 않음" in text: return "장소 이름을 적지 않음"   # 팔로우와 댓글을 단 사람에게만 알려 주는 글(2026-11-09)
    return "장소가 없는 글(뉴스, 정보, 일상)"

def detail(text, nr):
    nr = nr + [c for c in re.findall(r"\((closed|not_on_kakao|ambiguous_branch|moved_unknown)\)", text) if c not in nr]
    text = text.replace("먹고 마시는 가게가 없음", "소개한 장소가 없음").replace("먹고 마시는 가게 없음", "소개한 장소 없음")
    for pre in ("소개한 장소가 없음(", "먹고 마시는 가게가 없음("):   # 10-16 의 "먹고 마시는 가게가 없음"은 10-19 앱 2.0.0 기준으로 다시 봐도 장소가 없었다
        if text.startswith(pre) and text.endswith(")"): return text[len(pre):-1]
    if text.startswith("카카오에서 장소를 확정하지 못함: "):
        names = list(dict.fromkeys(re.sub(r"\([a-z_]+\)$", "", x).strip() for x in text.split(": ", 1)[1].split(", ")))
        return f"{', '.join(names)}: {', '.join(NONE_KO.get(n, n) for n in nr) or '카카오에서 확정하지 못함'}"
    return text

table, missing, cats = [], [], collections.Counter()
for mid, code, reason in rows:
    if code not in why: missing.append((mid, code, reason)); continue
    text, nr, seen = why[code]
    cat = category(text, nr); cats[cat] += 1
    d = notes.get(code) or detail(text, nr)
    table.append(f"| {mid} | [{code}](https://www.instagram.com/p/{code}/) | {reason} | {cat} | {d.replace('|', '/').replace('·', ', ')} | {seen} |")

out = [f"# 운영 RDS 에 실패로 남은 게시물 ({len(rows)}개)", "",
       "운영 RDS 의 `media` 에서 `extraction_status = 'FAILED'` 인 게시물마다 seed 에서 왜 장소를 붙이지 않았는지 적는다. `scripts/failed_posts.py` 가 "
       "`rds_failed.tsv`(사용자가 조회한 실패 게시물)와 seed 파일의 제외 이유를 묶어 만든다. 서버 실패 사유는 서버가 남긴 값이고, 분류와 이유는 seed-data 가 게시물을 직접 보고 정한 것이다.", "",
       "서버 실패 사유에서 PLACE_NOT_EXTRACTED 는 서버가 게시물에서 장소 이름을 뽑지 못했다는 뜻이고, PLACE_NOT_MATCHED 는 뽑은 이름을 카카오에서 맞추지 못했다는 뜻이다. "
       "2026-10-16 에 본 게시물의 \"먹고 마시는 가게가 없음\"은 10-19 에 앱 2.0.0 기준(장소 종류 제한 없음)으로 다시 봐도 장소가 없어서 \"소개한 장소가 없음\"으로 적는다.", "",
       "## 분류별 개수", "", "| 분류 | 게시물 |", "|---|---|"]
out += [f"| {c} | {n} |" for c, n in cats.most_common()]
out += ["", "카카오에 없음과 지점을 정할 수 없음은 카카오에 가게가 새로 올라오거나 지점 단서가 생기면 다시 볼 수 있다. 나머지는 게시물에 국내 장소가 없어서 서버가 실패로 둔 판단이 맞다."]
out += ["", "## 게시물별 이유", "", "| media_id | 게시물 | 서버 실패 사유 | 분류 | 이유 | 본 곳 |", "|---|---|---|---|---|---|"] + table
if missing:
    out += ["", "## 아직 보지 않은 게시물", "", "seed 에 이유가 없는 실패 게시물이다. `_rdsfailed` 와 같은 순서로 추출한다.", "", "| media_id | 게시물 | 서버 실패 사유 |", "|---|---|---|"]
    out += [f"| {m} | [{c}](https://www.instagram.com/p/{c}/) | {r} |" for m, c, r in missing]
checked = json.load(open(REVIEW / "failed_posts_checked.json"))["checked_until"]   # 이 시각까지 들어온 실패 공유는 이유를 적었다
out += ["", "## 새로 생긴 실패만 보기", "",
        f"{checked} 까지 들어온 실패 공유는 위 표에 이유를 적었다. 아래 조회문은 그 뒤에 공유가 들어온 실패 게시물만 보여 준다. 결과가 0줄이면 새로 생긴 실패가 없다.",
        "줄이 나오면 먼저 위 표에 있는 게시물인지 본다. 이미 본 실패 게시물을 다른 회원이 다시 공유한 경우에도 나오기 때문이다. 새 게시물을 보고 나면 "
        "`zones/_review/failed_posts_checked.json` 의 checked_until 을 결과에서 가장 늦은 공유 시각으로 바꾸고 문서를 다시 만든다.", "",
        "```sql",
        "SELECT m.id AS media_id, m.media_shortcode, m.failure_reason, m.created_at,",
        "       COUNT(DISTINCT sm.id) AS shares, MAX(sm.created_at) AS last_shared_at",
        "FROM media m",
        "JOIN shared_media sm ON sm.media_id = m.id",
        "WHERE m.extraction_status = 'FAILED'",
        "GROUP BY m.id",
        f"HAVING MAX(sm.created_at) > '{checked}'",
        "ORDER BY last_shared_at DESC;",
        "```"]
out += ["", "## 게시물은 성공인데 회원 공유만 실패로 남은 것", "",
        "다른 회원의 공유로 게시물이 나중에 성공해도, 먼저 실패한 회원의 공유 행은 실패로 남는다. 같은 회원이 같은 게시물을 다시 공유해 성공한 기록이 없는 공유만 아래 조회문에 나오고, "
        "그 회원은 장소를 받지 못한 채 실패만 보고 있다. 줄이 나오면 data-migration 이 공유를 성공으로 바꾸고 보관함에 게시물 장소를 넣는다(2026-10-26 사용자 결정). 처음 나온 3건은 2026-10-26 batch 10 으로 고쳤고(회원 2명 보관 15곳, 연결 17건), 같은 회원의 성공 공유가 있는 실패 공유 53건은 이력으로 두었다.", "",
        "```sql",
        "SELECT sm.id AS shared_media_id, sm.member_id, m.id AS media_id, m.media_shortcode,",
        "       sm.failure_reason AS share_reason, sm.created_at AS shared_at,",
        "       (SELECT COUNT(*) FROM media_places mp WHERE mp.media_id = m.id) AS places",
        "FROM shared_media sm",
        "JOIN media m ON m.id = sm.media_id",
        "WHERE sm.extraction_status = 'FAILED'",
        "  AND m.extraction_status = 'SUCCEEDED'",
        "  AND NOT EXISTS (SELECT 1 FROM shared_media s2",
        "                  WHERE s2.member_id = sm.member_id AND s2.media_id = sm.media_id",
        "                    AND s2.extraction_status = 'SUCCEEDED')",
        "ORDER BY sm.created_at DESC;",
        "```"]
out += ["", "## 다시 만드는 법", "",
        "운영 RDS 에서 아래 조회문을 돌려 media_id, media_shortcode, failure_reason 세 칸을 `zones/_review/rds_failed.tsv` 에 붙이고 `python3 scripts/failed_posts.py` 를 돌린다.", "",
        "```sql",
        "SELECT m.id AS media_id, m.media_shortcode, m.failure_reason, m.source_type, m.created_at,",
        "       COUNT(DISTINCT sm.id) AS shares, COUNT(DISTINCT sm.member_id) AS members, COUNT(DISTINCT r.id) AS reports,",
        "       MAX(sm.created_at) AS last_shared_at",
        "FROM media m",
        "LEFT JOIN shared_media sm ON sm.media_id = m.id",
        "LEFT JOIN shared_media_reports r ON r.shared_media_id = sm.id",
        "WHERE m.extraction_status = 'FAILED'",
        "GROUP BY m.id",
        "ORDER BY m.created_at DESC;",
        "```", ""]
(REVIEW / "FAILED_POSTS.md").write_text("\n".join(out))
print(f"실패 게시물 {len(rows)} / 이유 있음 {len(table)} / 아직 보지 않음 {len(missing)} / {dict(cats.most_common())}")
