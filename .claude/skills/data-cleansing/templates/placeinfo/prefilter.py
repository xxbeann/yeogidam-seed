"""영업시간과 메뉴 채우기 1단계: 대상 장소가 붙은 게시물 캡션 가운데 영업시간이나 메뉴 단서가 있는 것만 골라 Sonnet 묶음으로 나눈다(seed-data pd14/prefilter.py 본보기).
사용: python3 prefilter.py [묶음 수, 기본 2]"""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
SRC = rc.WORK_PD
M = json.load(open(SRC / "media.json"))["media"]; P = {x["placeId"]: x for x in json.load(open(SRC / "places.json"))["places"]}
SIG = {
 "time_range": re.compile(r"(?:[01]?\d|2[0-4])\s*(?::|시)\s*\d{0,2}\s*(?:분)?\s*(?:~|-|–|—|부터|to)\s*(?:익일|새벽|오전|오후)?\s*(?:[01]?\d|2[0-4])\s*(?::|시)"),
 "hours_word": re.compile(r"영업|운영\s*시간|오픈|OPEN|open|Open|마감|CLOSE|close|휴무|쉬어요|쉽니다|정기\s*휴|브레이크|break|BREAK|라스트\s*오더|L\.?O|매일|연중무휴|24\s*시간|⏰|🕐|🕒|🕙|⏱"),
 "price": re.compile(r"\d{1,3}(?:,\d{3})+\s*원|\d+\s*원|\d+(?:\.\d+)?\s*만\s*원|₩\s*\d|\d+(?:\.\d)?\s*(?:k|K)\b|\b\d{1,2}[.,]\d\b"),
 "menu_word": re.compile(r"메뉴|MENU|menu|Menu|가격|💰|💸|🍽|추천\s*메뉴|시그니처"),
}
items = []
for x in sorted(M, key=lambda x: x["mediaId"]):
    c = x["caption"] or ""
    tg = [p for p in x["places"] if p.get("isTarget") and not p.get("wrongLink")]
    if not tg: continue
    s = [k for k, r in SIG.items() if r.search(c)]
    if not s: continue
    items.append({"mediaId": x["mediaId"], "shortcode": x["shortcode"], "sourceType": x["sourceType"], "signals": s, "caption": c,
                  "places": [{"placeId": p["placeId"], "name": P[p["placeId"]]["name"], "category": P[p["placeId"]].get("category"), "roadAddress": P[p["placeId"]].get("roadAddress"),
                              "landLotAddress": P[p["placeId"]].get("landLotAddress")} for p in tg]})
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2
total = sum(len(i["caption"]) + 120 * len(i["places"]) for i in items); cap = total / N
chunks, cur, size = [], [], 0
for it in items:
    w = len(it["caption"]) + 120 * len(it["places"])
    if cur and size + w > cap and len(chunks) < N - 1: chunks.append(cur); cur, size = [], 0
    cur.append(it); size += w
chunks.append(cur)
(HERE / "chunks").mkdir(exist_ok=True); (HERE / "out").mkdir(exist_ok=True)
for f in (HERE / "chunks").glob("*.json"): f.unlink()
for i, ch in enumerate(chunks, 1):
    json.dump({"chunk": i, "items": ch}, open(HERE / "chunks" / f"chunk_{i:02d}.json", "w"), ensure_ascii=False, indent=1)
    print(f"chunk_{i:02d}: media {len(ch)}, place links {sum(len(t['places']) for t in ch)}, caption chars {sum(len(t['caption']) for t in ch)}")
json.dump({"signal_media": [i["mediaId"] for i in items]}, open(HERE / "signal_media.json", "w"))
tg_all = {p["placeId"] for x in M for p in x["places"] if p.get("isTarget") and not p.get("wrongLink")}
print("media", len(M), "| with signals", len(items), "| target places", len(tg_all), "/", len(P), "| target places in signal media", len({p["placeId"] for i in items for p in i["places"]}))
