"""붙인 장소 가운데 카카오맵 상세의 영업시간 안내에 행사 기간(「2026.12.12.(토) ~ 2026.12.13.(일)」)이 적힌 곳을 뽑아 data/event_periods.json 에 끝나는 날을 적는다.
적재일 전에 끝난 행사는 reco_build.py 가 붙이지 않는다(그 장소뿐인 글은 함께 빠진다). 상세(data/panel3/, git 제외)가 하나도 없으면 앞서 만든 파일을 지키려고 멈춘다. 사용 (seed/ 에서): python3 scripts/reco_event_periods.py"""
from reco_env import KEYD, RR, RZ
import concurrent.futures as cf, json, pathlib, re
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; F = json.load(open(D / "final.json")); F.update({k: v for n in ("google_final.json", "app_extra.json") if (D / n).exists() for k, v in json.load(open(D / n)).items() if (v["id"] or "").isdigit() and not (F.get(k) or {}).get("id")}); ids = sorted({v["id"] for v in F.values() if v["id"]})
P = re.compile(r"(20\d\d)\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})[^~]{0,8}~\s*(?:(20\d\d)\s*[.\-/년]\s*)?(\d{1,2})\s*[.\-/월]\s*(\d{1,2})")
def one(i):
    f = D / "panel3" / f"{i}.json"
    if not f.exists(): return None
    p = json.load(open(f)); o = p.get("open_hours") or {}; t = " / ".join(dict.fromkeys(str(x) for x in [(o.get(k) or {}).get("business_hours_desc") for k in ("all", "week_from_today", "headline_addition")] if x)); ms = list(P.finditer(t))
    if not ms: return None
    fin = lambda m: (m[4] or (str(int(m[1]) + 1) if int(m[5]) < int(m[2]) else m[1]), int(m[5]), int(m[6])); m = max(ms, key=fin)   # 기간이 둘이면 늦게 끝나는 쪽
    y1, m1, d1, y2, m2, d2 = m.groups(); y2 = y2 or (str(int(y1) + 1) if int(m2) < int(m1) else y1); s = p.get("summary") or {}
    return i, {"name": s.get("name"), "category": [v for k, v in sorted((s.get("category") or {}).items()) if k.startswith("name")], "start": f"{y1}-{int(m1):02d}-{int(d1):02d}", "end": f"{y2}-{int(m2):02d}-{int(d2):02d}", "text": t[:200]}
lost = [i for i in ids if not (D / "panel3" / f"{i}.json").exists()]
if len(lost) == len(ids): raise SystemExit(f"멈춤: 붙인 장소 {len(ids)}곳의 상세가 {D / 'panel3'} 에 하나도 없어 event_periods.json 을 고치지 않았다. 상세를 읽은 노트북에서 돌리거나 reco_details.py 로 먼저 읽는다.")
if lost: print(f"주의: 상세가 없어 기간을 보지 못한 장소 {len(lost)}곳", lost[:10])
with cf.ThreadPoolExecutor(8) as ex: R = dict(x for x in ex.map(one, ids) if x)
json.dump(R, open(D / "event_periods.json", "w"), ensure_ascii=False, indent=1); print("기간이 적힌 장소", len(R))
for i, x in sorted(R.items(), key=lambda t: t[1]["end"]): print(x["end"], i, x["name"], "|", (x["category"] or ["?"])[0], "|", x["text"][:70].replace("\n", " "), "| 칸", [k for k, v in F.items() if v["id"] == i][:4])
