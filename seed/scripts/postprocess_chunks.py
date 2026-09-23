"""파싱 결과 후처리(표본 대조에서 나온 규칙): 상권 힌트 채우기, 주소 없는 행사명 제거, 검색 이름의 괄호 수식어 제거, 모음 캐러셀 재판정, needs_media 목록 생성.
사용: python3 scripts/postprocess_chunks.py --zone gwangju --round 04-tierC
"""
import json, glob, re
from zonelib import ctx_from_args
ctx, a = ctx_from_args()
AREA = ctx.area_regex()
EVENT = re.compile(r"(페스타|축제|페스티벌|박람회|강연|콘서트|마라톤|플리마켓|엑스포|공연|세미나|설명회|채용)")
COLL = re.compile(r"(모음|\d+\s*곳|리스트|총정리|정리|추천\s*\d|BEST|TOP|top\s*\d|best\s*\d|zip|투어|맛집\s*\d+|\d+\s*선)", re.I)
PAREN = re.compile(r"\s*[\(（][^)）]*[\)）]\s*$")
caps = {e["code"]: e for f in glob.glob(str(ctx.ddir("chunks") / "*.json")) for e in json.load(open(f))}
hint = ev = paren = flagged = 0
files = sorted(glob.glob(str(ctx.ddir("parsed_chunks") / "*.json")))
for f in files:
    d = json.load(open(f))
    for e in d:
        src = caps.get(e["code"], {}); cap = src.get("caption") or ""
        area = None
        if AREA:
            m = AREA.search(cap.split("\n")[0]) or AREA.search(cap); area = m.group(1) if m else None
        keep = []
        for pl in e.get("places") or []:
            sn = pl.get("search_name") or ""; nsn = PAREN.sub("", sn).strip()
            if nsn and nsn != sn: pl["search_name"] = nsn; paren += 1
            if not pl.get("hint") and area: pl["hint"] = area; hint += 1
            if not pl.get("address_raw") and EVENT.search(pl.get("search_name") or ""): ev += 1; continue
            keep.append(pl)
        e["places"] = keep; n = len(keep)
        if e.get("relevant", True) and not e.get("needs_media") and ((n == 0) or (n <= 1 and src.get("media_type") == 8 and (src.get("carousel_count") or 0) >= 8 and COLL.search(cap))):
            e["needs_media"] = True; e["media_reason"] = e.get("media_reason") or f"캐러셀 모음 추정(캡션 장소 {n}개, 재판정)"; flagged += 1
    json.dump(d, open(f, "w"), ensure_ascii=False, indent=0)
entries = [e for f in files for e in json.load(open(f))]
nm = [{"code": e["code"], "handle": e["handle"], "reason": e.get("media_reason")} for e in entries if e.get("needs_media")]
json.dump(nm, open(ctx.d("needs_media"), "w"), ensure_ascii=False, indent=1)
print(f"hint 채움 {hint}, 행사명 제거 {ev}, 괄호 제거 {paren}, 모음 재판정 {flagged} | 게시물 {len(entries)}, relevant {sum(1 for e in entries if e['relevant'])}, 장소 {sum(len(e['places']) for e in entries)}, needs_media {len(nm)} → {ctx.d('needs_media').name}")
