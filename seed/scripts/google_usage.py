"""구글 Places API 를 무료 몫 안에서만 쓰게 막는다(2026-12-26 정콩 결정). 2026년 12월에 시드 검색으로 무료 5,000건을 넘겨 요금이 나온 뒤에 만들었다.
회차를 시작할 때 크롬으로 구글 결제 보고서를 읽어 적는다(순서는 data-cleansing 스킬 rules.md 「외부 서비스」). 보고서에는 운영 앱과 정콩과 러키가 쓴 수가 모두 합쳐져 있어서 장부를 나눠 쓰지 않는다.
보고서는 하루쯤 늦게 반영되므로, 스크립트가 부른 수는 이 노트북에서 따로 세어 보고서의 수에 더한다(~/.cache/yeogidam-google/usage.json, 커밋하지 않음). 최근 24시간에 부른 것은 보고서에 이미 들어갔더라도 더한다.
- 검색(places:searchText, Text Search Pro): 무료 5,000건에서 운영 앱이 이번 달 남은 날에 쓸 몫(하루 80건)을 뺀 수까지. 1월 1일이면 우리 몫이 2,500건쯤이다. 한 노트북이 한 달에 2,500건을 넘기지도 않는다. 2026-12-31 까지는 부르지 않는다.
- 상세(places/<장소 ID>, Place Details Pro): 무료 5,000건 가운데 4,500건까지.
- 보고서를 읽은 지 24시간이 지났거나 달이 바뀌었으면 멈춘다. 구글은 달을 미국 태평양 시간으로 끊는다(한국 시간 1월 1일 17시부터 1월 몫).
사용 (어디서나):
  python3 seed/scripts/google_usage.py --report search=1800 details=300   → 결제 보고서에서 읽은 수를 적고 남은 수를 보여 준다
  python3 seed/scripts/google_usage.py                                    → 남은 수
  python3 seed/scripts/google_usage.py --search 300 --details 100         → 이만큼 더 써도 되는지. 모자라면 종료 코드 1
스크립트에서는 부르기 직전에 google_usage.take("search") 나 take("details") 를 부른다.
"""
import argparse, calendar, datetime, fcntl, json, os, pathlib, sys, zoneinfo
STATE = pathlib.Path.home() / ".cache" / "yeogidam-google" / "usage.json"
NAME = {"search": "검색", "details": "상세"}
FREE, APP_PER_DAY, OURS, DETAILS, FRESH = 5000, 80, 2500, 4500, 24   # 무료 몫, 앱이 하루에 쓰는 검색(12월 1~23일 평균 66건), 우리 검색 한도, 상세 한도, 보고서를 믿는 시간
SEARCH_FROM = "2027-01-01"
def now(): return datetime.datetime.now(zoneinfo.ZoneInfo("America/Los_Angeles"))
def load(): return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"report": {}, "calls": {}}
def save(d): STATE.parent.mkdir(parents=True, exist_ok=True); t = STATE.with_suffix(".tmp"); t.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); os.replace(t, STATE)
def limit(kind):   # 앱까지 더한 수가 넘으면 안 되는 선
    t = now(); return DETAILS if kind == "details" else FREE - APP_PER_DAY * (calendar.monthrange(t.year, t.month)[1] - t.day + 1)
def ours(d, kind, since): return sum(n for h, n in d["calls"].get(kind, {}).items() if h >= since)   # 이 노트북이 부른 수(시간마다 셈)
def total(d, kind):   # 보고서의 수와, 보고서에 아직 없을 수 있는 최근 호출
    t = max(datetime.datetime.fromisoformat(d["report"]["read_at"]) - datetime.timedelta(hours=24), now().replace(day=1, hour=0)); return d["report"][kind] + ours(d, kind, t.strftime("%Y-%m-%dT%H"))
def why_not(d, kind, need=1):   # 부르면 안 되는 까닭. 되면 빈 글자
    t = now(); r = d["report"]
    if kind == "search" and t.strftime("%Y-%m-%d") < SEARCH_FROM: return "구글 검색 API 는 2026-12-31 까지 부르지 않는다(미국 태평양 시간)"
    if kind not in r or r["read_at"][:7] != t.strftime("%Y-%m") or t - datetime.datetime.fromisoformat(r["read_at"]) > datetime.timedelta(hours=FRESH): return "구글 결제 보고서를 읽은 지 하루가 지났거나 이번 달에 읽지 않았다. 크롬으로 보고서를 읽어 --report 로 적는다"
    n, lim, mine = total(d, kind), limit(kind), ours(d, kind, t.strftime("%Y-%m"))
    if n + need > lim: return f"구글 {NAME[kind]} API 를 앱까지 더해 이번 달에 {n:,}건 썼고 오늘 쓸 수 있는 선이 {lim:,}건이라 {need:,}건을 더 쓸 수 없다"
    if kind == "search" and mine + need > OURS: return f"이 노트북이 이번 달에 구글 검색 API 를 {mine:,}건 썼고 우리 한도는 {OURS:,}건이라 {need:,}건을 더 쓸 수 없다"
    return ""
def take(kind):   # 한 번 부르기 직전에 센다. 실패한 요청도 구글이 셀 수 있어 먼저 적는다
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE.with_suffix(".lock"), "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX); d = load(); stop = why_not(d, kind)
        if stop: raise SystemExit(stop + (". 크롬으로 구글 지도를 열어 직접 찾는다(decisions.md 「해외 장소」)" if kind == "search" else ""))
        c = d["calls"].setdefault(kind, {}); h = now().strftime("%Y-%m-%dT%H"); c[h] = c.get(h, 0) + 1; save(d)
def main():
    p = argparse.ArgumentParser(); p.add_argument("--search", type=int, default=0); p.add_argument("--details", type=int, default=0); p.add_argument("--report", nargs="+"); a = p.parse_args(); d = load()
    if a.report:
        r = {k: int(v.replace(",", "")) for k, v in (x.split("=") for x in a.report)}
        if set(r) != set(NAME): raise SystemExit("search 와 details 를 모두 적는다. 보고서에 줄이 없으면 0 이다")
        d["report"] = {**r, "read_at": now().isoformat(timespec="minutes")}; save(d)
    t = now(); bad = False; print(f"구글 Places API 사용량({t:%Y-%m}, 미국 태평양 시간으로 끊음, 운영 앱까지 더한 수)")
    for k in NAME:
        need = getattr(a, k); stop = why_not(d, k, max(need, 1)); bad |= bool(stop and need); same = k in d["report"] and d["report"]["read_at"][:7] == f"{t:%Y-%m}"
        print(f"- {NAME[k]}: " + (f"{total(d, k):,}건 씀, 무료 {FREE:,}건" if same else "이번 달 보고서를 아직 읽지 않음") + (f", 이번에 쓸 {need:,}건" if need else "") + (f" → 멈춤: {stop}" if stop else f" → {max(min(limit(k) - total(d, k), OURS - ours(d, k, f'{t:%Y-%m}') if k == 'search' else FREE), 0):,}건 더 써도 된다"))
    sys.exit(1 if bad else 0)
if __name__ == "__main__": main()
