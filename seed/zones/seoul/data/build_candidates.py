"""서울 zone 후보 판정(2026-10-07). 실사용자 공유 이력(data/shared_authors-*.csv)과 프로필(data/profiles-*.json, 팔로워, 게시물, 이름, 소개글),
첫 페이지 게시 속도(data/post_rate-*.csv)를 합쳐 data/candidates-<날짜>.csv 와 accounts.csv 를 만든다.
판정 기준
  포함: 공유된 장소가 서울, 경기, 인천이거나(공유 이력), 공유가 실패해 장소가 없어도 이름이나 소개글에 서울, 경기, 인천 지명이 있다.
  제외: 계정 없음, 팔로워 300 미만, 한 가게나 브랜드의 업체 계정, 다른 지역 중심 계정, 수도권 근거 없음(공유가 실패했고 소개글에도 지명이 없다).
  전용: 이름이나 소개글에 서울, 경기, 인천 지명만 있다. 광역: 전국, 여행, 국내외, 수도권 밖 지명이 있거나 지명이 아예 없다.
  tier 는 팔로워로 정한다(A 5만 이상, B 2만 이상, C 5천 이상, D 5천 미만).
사용: python3 zones/seoul/data/build_candidates.py
"""
import csv, json, pathlib
D = pathlib.Path(__file__).parent; Z = D.parent; DAY = "2026-10-07"
share = {r["handle"]: r for r in csv.DictReader(open(D / f"shared_authors-{DAY}.csv"))}
prof = json.load(open(D / f"profiles-{DAY}.json"))
rate = {r["handle"]: r for r in csv.DictReader(open(D / f"post_rate-{DAY}.csv"))} if (D / f"post_rate-{DAY}.csv").exists() else {}

# 전용 = 서울, 경기, 인천 지명만. 나머지 포함 계정은 광역. 비고는 지역 중심이 있을 때만 적는다.
EXCLUSIVE = {
 "jack__foodie": "잠실, 강남", "bdcd.kr": "성남, 분당, 판교", "all.about.seoul.trip": "", "seoul__guide": "", "seongnam_bundang": "성남, 분당",
 "hoon_yummy": "", "thebiggestbaby_": "", "mattjun11": "서울, 경기", "mo_muknyang": "서울, 경기 데이트", "cream_matzip": "골목, 바",
 "gwangjin_nolja": "광진, 성동, 동대문, 중랑", "kimcoffee_c": "카페", "review__dimple": "군포, 안양, 수원, 의왕", "misik_oppa": "관악, 동작, 영등포",
 "min.ddo_o": "인천, 서울, 경기", "jamsilism": "송파", "muk._.suzy_": "서울, 경기", "horang_incheon": "인천", "misikmann": "서울, 경기",
 "limeunzzo": "", "seoul__log": "", "seongnam.gogo": "성남", "matddori_": "서울, 인천, 부천", "ha.liday": "핫플, 팝업", "hoonstafork_yamang": "서울, 경기, 인천",
 "uu.zzung_": "서울, 경기", "digging.lncheon": "인천", "hanspoon.seoul": "", "eunzzang_matzip": "노포", "mayong__mayong": "마포, 용산, 중구",
 "e___eunnnn": "", "matt.mutt_": "혼밥", "jjalrang.eat": "성북, 강북, 노원", "ggul.ggul_log": "경기 광주, 이천", "kim.h_jn": "서촌",
 "kkamyo": "술집", "mukkk__x": "성남, 경기 광주", "after_eat_log": "", "seoul_trends": "", "incheon.go": "인천", "sbpmatzip": "성남, 분당, 판교",
 "tturaveller": "수원, 화성, 용인", "gyeonggi.toctoc": "경기", "mini_chloe_pick": "카페", "seongnam99": "분당, 판교", "all.about.seongnam": "성남, 분당, 판교",
 "seogundong": "판교, 분당", "dongtan.picks": "동탄", "hankkiyo_food": "경기, 서울", "zeromoneyclub": "술집",
}
WIDE = {
 "eat_bite_gulp": "", "mukzido_": "서울, 경기, 전국", "gamsung_queen": "서울, 경기, 인천, 제주", "myung_en": "안주, 와인바", "gonguni": "카페",
 "knewnew.official": "F&B 매거진", "bbang.morning": "빵집", "matgool_": "서울, 경기, 전국", "muckza_zzae": "서울, 수원, 인천, 전국", "mo_.ong": "야장, 노포",
 "lilsucone": "일상, 게시물 적음", "cafe.flex": "카페", "whyiloveramen": "라멘", "nuua_eats": "맛집 검색 앱", "charles_is_loved": "개인 계정, 게시물 적음",
 "muckboeun": "", "hey_jihye__": "핫플, 팝업", "mukgenie": "전국", "matkook_": "전국 모음", "joonmattang": "", "yomagazine_": "라이프 매거진",
 "reneve__": "카페, 팝업, 전시", "muk_tteul": "서울, 수원, 인천, 전국", "iwill.jj": "", "han_coff__": "카페", "parkyeny": "데이트, 여행", "za_manco": "수원, 용인, 동탄, 전국",
 "wisutree": "공간", "kimjjambbong92": "", "maasi_.chaa": "혼밥", "nazacca": "일상", "ddu_unnie": "국내외", "_kkomadol": "송파, 강남, 강동, 전국",
 "d_careeer": "공간, 팝업", "a.0_daily": "서울 근교, 국내 여행", "trendspot.mag": "라이프 큐레이션", "_love.collector_": "팝업, 전시, 여행", "jeonga_ming": "여행, 게시물 적음",
 "catchtable_official": "예약 앱 큐레이션", "08__dec": "숙소, 여행", "48kcal": "뷰티 위주, 게시물 적음", "_kwange": "전국", "boongboong2_e": "일상",
 "gge.juck": "전국", "cafe_saenggak": "카페, 여행", "eat_gow": "데이트", "jerry.note": "핫플", "jin_s._.o": "카페, 여행", "coco._records": "F&B, 여행",
 "symsool.mag": "문화 매거진", "_de_raa_": "숙소, 국내외 여행", "picka_mag": "패션 매거진", "dazzi_pick": "핫플", "zzinmat_jido": "코스", "tmin_girl": "핫플",
 "nn0oyaa": "일상", "zziuda_zip": "데이트", "donghohoe_": "", "yedddoeat": "술집", "ssim_log": "", "soboro_zip": "여행", "jvnkm": "공간",
 "2i_chae_r0": "", "bongbong_log": "데이트", "yamshy__": "카페", "zzan_zzan20": "서울, 하남, 전국", "yeppi_kong": "일상, 여행", "serobonneung": "서울, 일산, 전국",
 "tastemaker.pic": "국내외", "pairi.q": "국내외 여행", "miffycoffeee": "카페", "2roun_pick": "전국", "by_genie.zip": "여행", "yooni_o.o": "개인 계정",
 "_seoulhotplace": "서울, 경기, 강원", "biteofyommy": "서울, 전국", "foofilll": "서울, 경기, 부산, 제주", "sikkugamm": "서울, 부산", "moo_boza": "광진, 전국",
 "i_love_ddalki": "서울, 수원, 대전, 천안",
}
EXCLUDE = {
 "memilnamu_official": "업체 계정(메밀나무 위례본점)", "yeonmoo_official": "업체 계정(분당 주점)", "youja_": "업체 계정(유자마켓, 풀빌라)",
 "aurumskin": "업체 계정(피부과)", "staybro.kr": "숙소 추천 계정(음식 아님)",
 "darraii__": "다른 지역 중심(부산 카페)", "sor0sor0": "다른 지역 중심(부산)", "bbangahee": "다른 지역 중심(대구)", "ph_tasty": "다른 지역 중심(포항, 경주)",
 "rirari_blog": "다른 지역 중심(목포, 광주)", "yumyum_yun_": "다른 지역 중심(광주)", "kjs5528": "다른 지역 중심(천안 트레이너)",
 "gwangju__gomgom": "다른 zone 적재 계정(광주)", "mukchaerin__gwangju": "다른 zone 적재 계정(광주)", "ahni_busan": "다른 zone 적재 계정(부산)",
 "053mag": "다른 지역 중심(대구)", "pohang.eats": "다른 지역 중심(포항)",
 "magu.magazine": "팔로워 300 미만", "sujipbu.nyam": "팔로워 300 미만", "babi_joa": "팔로워 300 미만", "daarchive___": "팔로워 300 미만",
 "muk._.captain_": "계정 없음(개명 또는 삭제)", "justonebottle_": "계정 없음(개명 또는 삭제)",
 "all.about.20s": "수도권 근거 없음(공유 실패, 지명 없음). 검색 단계 후보", "pinpage_official": "수도권 근거 없음(큐레이션 매거진)", "curation_club": "수도권 근거 없음",
 "yoongomii": "수도권 근거 없음(개인 계정)", "mukit_list": "수도권 근거 없음(공유 실패, 지명 없음). 검색 단계 후보", "mensnow_": "수도권 근거 없음(패션 매거진)",
 "hif.community": "수도권 근거 없음(패션 커뮤니티)", "igotshe.mag": "수도권 근거 없음(여성 라이프 매거진)", "a.zihyyyy": "수도권 근거 없음",
 "matjjaengeee": "수도권 근거 없음(마케팅, 가맹)", "noodlefighter87": "수도권 근거 없음(유튜버)", "daily_fnb": "수도권 근거 없음(F&B 커뮤니티)",
 "eateat.mag": "수도권 근거 없음(F&B 매거진)", "akieuni": "수도권 근거 없음(뷰티)", "marvel_vault_": "수도권 근거 없음(팬 페이지)", "a__deepwell": "수도권 근거 없음(사진 강의)",
 "pouring_archive": "수도권 근거 없음(덕질 큐레이션)", "charoro_haus": "수도권 근거 없음(육아, 생활)", "parktot0": "수도권 근거 없음(여행)",
 "gurls_food": "수도권 근거 없음", "lucylog.archive": "수도권 근거 없음", "lllolll__ja": "수도권 근거 없음",
}
dup = (set(EXCLUSIVE) & set(WIDE)) | (set(EXCLUSIVE) & set(EXCLUDE)) | (set(WIDE) & set(EXCLUDE))
assert not dup, dup
judged = set(EXCLUSIVE) | set(WIDE) | set(EXCLUDE)
cand = [h for h, r in share.items() if int(r["core"]) + int(r["outer"]) > 0 or r["shares"] == r["no_place"]]
missing = set(cand) - judged
assert not missing, f"판정 없는 후보: {sorted(missing)}"

def tier(f): f = int(f or 0); return "A" if f >= 50000 else "B" if f >= 20000 else "C" if f >= 5000 else "D"
def share_note(r):
    parts = [f"서울 {r['core']}"] if int(r["core"]) else []
    if int(r["outer"]): parts.append(f"외곽 {r['outer']}")
    if int(r["other"]): parts.append(f"그 밖 {r['other']}")
    if int(r["no_place"]): parts.append(f"실패 {r['no_place']}")
    return f"공유 {r['shares']}건({', '.join(parts)}), 공유자 {r['sharers']}명"

rows = []
for h in sorted(judged & set(cand)):
    p = prof.get(h) or {}; r = share[h]
    name = (p.get("name") or "").replace(f" (@{h})", "").strip()
    if h in EXCLUDE: dec, exc, note = "제외", "", EXCLUDE[h]
    else: dec, exc, note = "포함", ("전용" if h in EXCLUSIVE else "광역"), (EXCLUSIVE.get(h) or WIDE.get(h) or "")
    rows.append({"handle": h, "followers": p.get("followers") or "", "posts": p.get("posts") or "", "verified": "", "display_name": name, "decision": dec,
                 "exclusivity": exc, "tier": tier(p.get("followers")) if dec == "포함" else "", "source": "공유이력", "note": "; ".join(x for x in [note, share_note(r)] if x),
                 "_shares": int(r["shares"]), "_sharers": int(r["sharers"]), "_zone": int(r["core"]) + int(r["outer"])})
with open(D / f"candidates-{DAY}.csv", "w", newline="") as f:
    cols = ["handle", "followers", "posts", "verified", "display_name", "decision", "exclusivity", "tier", "source", "note"]
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader()
    for x in sorted(rows, key=lambda x: (x["decision"] != "포함", -(int(x["followers"] or 0)))): w.writerow(x)

# accounts.csv: 포함 계정. 다른 zone 과 같이 tier, 팔로워 순이다. 공유 근거 순서는 plan_rounds.py 가 회차를 나눌 때 쓴다.
inc = sorted([x for x in rows if x["decision"] == "포함"], key=lambda x: ("ABCD".index(x["tier"]), -(int(x["followers"] or 0))))
cols = ["order", "zone", "handle", "followers", "exclusivity", "posts", "display_name", "tier", "source", "db_shares", "status", "note",
        "collect_status", "collect_range", "collected_at", "posts_collected", "reels_seeded", "places_seeded", "batch"]
with open(Z / "accounts.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for i, x in enumerate(inc, 1):
        w.writerow({"order": i, "zone": "서울", "handle": x["handle"], "followers": x["followers"], "exclusivity": x["exclusivity"], "posts": x["posts"],
                    "display_name": x["display_name"], "tier": x["tier"], "source": "공유이력", "db_shares": x["_shares"], "status": "확인", "note": x["note"],
                    "collect_status": "대기", "collect_range": "", "collected_at": "", "posts_collected": "", "reels_seeded": "", "places_seeded": "", "batch": ""})
est = sum(int((rate.get(x["handle"]) or {}).get("est_posts_12m") or 0) for x in inc)
print(f"후보 {len(rows)}개 → 포함 {len(inc)}(전용 {sum(1 for x in inc if x['exclusivity']=='전용')}, 광역 {sum(1 for x in inc if x['exclusivity']=='광역')}), 제외 {len(rows)-len(inc)}"
      f" | tier " + ", ".join(f"{t} {sum(1 for x in inc if x['tier']==t)}" for t in "ABCD") + (f" | 12개월 추정 게시물 {est:,}" if rate else ""))
