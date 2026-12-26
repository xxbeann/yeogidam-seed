"""구글 Places API 를 이번 달에 얼마나 썼는지 저장소의 장부(seed/google_usage.json)로 세고, 한도에 닿으면 멈춘다(2026-12-26 정콩 결정).
2026년 12월에 시드 검색으로 무료 5,000건을 넘겨 요금이 나온 뒤에 만들었다. 노트북마다 따로 세면 합쳐지지 않으므로 장부를 커밋해 정콩과 러키가 함께 쓴다. 부른 뒤에는 장부를 커밋하고 push 한다.
- 검색(places:searchText): 시드와 배치 작업을 합쳐 한 달 2,500건. 운영 앱이 한 달 2,000~2,200건을 쓰므로 합쳐서 무료 5,000건 안이다. 2026-12-31 까지는 부르지 않는다.
- 상세(places/<장소 ID>, Pro 등급): 무료 5,000건 가운데 4,000건.
- 구글은 달을 미국 태평양 시간으로 끊는다. 한국 시간 1월 1일 17시부터 1월 몫이다.
- 장부에는 스크립트가 부른 수만 있다. 앱까지 더한 실제 수는 Google Cloud 결제 보고서에서 읽어 report 로 적어 두면 함께 보여 준다.
사용 (어디서나):
  python3 seed/scripts/google_usage.py                       → 이번 달 쓴 수와 남은 수. 배치 작업과 시드 회차를 시작할 때 본다
  python3 seed/scripts/google_usage.py --search 300 --details 100   → 이만큼 더 써도 되는지. 모자라면 종료 코드 1
  python3 seed/scripts/google_usage.py --report search=1800 details=300   → 결제 보고서에서 읽은 프로젝트 전체 수를 적는다
스크립트에서는 부르기 직전에 google_usage.take("search") 나 take("details") 를 부른다.
"""
import argparse, datetime, fcntl, json, os, pathlib, sys, zoneinfo
LEDGER = pathlib.Path(__file__).resolve().parent.parent / "google_usage.json"
LOCK = pathlib.Path.home() / ".cache" / "yeogidam-google" / "usage.lock"
NAME = {"search": "검색", "details": "상세"}
SEARCH_FROM = "2027-01-01"

def today(): return datetime.datetime.now(zoneinfo.ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")
def load(): return json.loads(LEDGER.read_text(encoding="utf-8"))
def save(d):
    t = LEDGER.with_suffix(".tmp"); t.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); os.replace(t, LEDGER)
def used(d, kind, month): return d["months"].get(month, {}).get(kind, 0)
def why_not(d, kind, need=1):   # 부르면 안 되는 까닭. 되면 빈 글자
    day = today(); n, lim = used(d, kind, day[:7]), d["limits"][kind]
    if kind == "search" and day < SEARCH_FROM: return "구글 검색 API 는 2026-12-31 까지 부르지 않는다(미국 태평양 시간)"
    if n + need > lim: return f"구글 {NAME[kind]} API 를 이번 달에 {n:,}건 썼고 한도는 {lim:,}건이라 {need:,}건을 더 쓸 수 없다"
    r = d["reports"].get(day[:7], {}).get(kind)
    if r is not None and r + need > d["free"][kind]: return f"결제 보고서로 보면 앱까지 더해 이번 달에 {r:,}건을 써서 {need:,}건을 더 쓰면 무료 {d['free'][kind]:,}건을 넘는다"
    return ""
def take(kind):   # 한 번 부르기 직전에 센다. 실패한 요청도 구글이 셀 수 있어 먼저 적는다
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX); d = load(); stop = why_not(d, kind)
        if stop: raise SystemExit(stop + ". 크롬으로 구글 지도를 열어 직접 찾는다(decisions.md 「해외 장소」)" if kind == "search" else stop + ". 정콩과 한도를 다시 정한다")
        m = d["months"].setdefault(today()[:7], {}); m[kind] = m.get(kind, 0) + 1; save(d)
def main():
    p = argparse.ArgumentParser(); p.add_argument("--search", type=int, default=0); p.add_argument("--details", type=int, default=0); p.add_argument("--report", nargs="+"); a = p.parse_args(); d = load(); day = today(); month = day[:7]
    if a.report:
        r = {k: int(v.replace(",", "")) for k, v in (x.split("=") for x in a.report)}
        if set(r) - set(NAME): raise SystemExit("search 와 details 만 적는다")
        d["reports"][month] = {**d["reports"].get(month, {}), **r, "read_at": datetime.date.today().isoformat()}; save(d)
    print(f"구글 Places API 사용량({month}, 미국 태평양 시간으로 끊음)"); bad = False
    for k in NAME:
        n, lim, need = used(d, k, month), d["limits"][k], getattr(a, k); stop = why_not(d, k, max(need, 1)); left = max(lim - n, 0)
        print(f"- {NAME[k]}: {n:,} / {lim:,}건 씀, {left:,}건 남음" + (f", 이번에 쓸 {need:,}건" if need else "") + (f" → 멈춤: {stop}" if stop else " → 80% 를 넘었으니 아껴 쓴다" if n >= lim * 0.8 else " → 써도 된다")); bad |= bool(stop and need)
        r = d["reports"].get(month, {})
        if k in r: free = d["free"][k]; print(f"  결제 보고서({r['read_at']} 에 읽음, 앱까지 더한 수): {r[k]:,} / 무료 {free:,}건" + (", 무료 몫을 넘겼다" if r[k] > free else ", 무료 몫의 80% 를 넘었다" if r[k] > free * 0.8 else ""))
    sys.exit(1 if bad else 0)
if __name__ == "__main__": main()
