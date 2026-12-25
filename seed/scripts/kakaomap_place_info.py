"""카카오맵 장소 상세에서 영업시간과 메뉴를 읽어 조회 API #610 형식으로 바꾼다(2026-11-09, 정콩 결정으로 카카오맵 먼저, 빈 칸은 캡션).
사용:
  python3 scripts/kakaomap_place_info.py 792204847 [카카오ID ...] [--raw 폴더]   → 장소마다 JSON 한 줄(opening_hours, menus, 근거, 표시)
  다른 스크립트에서는 place_info(panel3 JSON) 를 불러 쓴다.
읽는 곳은 장소 화면(place.map.kakao.com)이 부르는 panel3 JSON 이다. robots.txt 가 자동 수집을 막는 곳이라 정콩이 정한 일에만 쓰고,
요청 사이에 2초를 쉬며, 카카오가 막거나(403, 429, 5xx) JSON 이 아닌 화면을 돌려주면 우회하지 않고 멈춘다(종료 코드 2). 받은 JSON 은 --raw 폴더에
두고 다시 묻지 않는다(기본 /tmp/kakaomap_panel3, git 에 넣지 않는다).
규칙은 페어 스킬 yeogidam-place-details 1~3번과 같다.
- 영업시간: 「기본 영업시간」이 있으면 그것을, 없으면 이번 주 일정을 쓴다. 이번 주 「휴무일」은 날짜를 정한 예외가 아닐 때만 매주 쉬는 날로 보고,
  휴무 안내(여러 칸에 나뉘어 오는 것을 모두 읽는다)의 「매주 ○요일」도 휴무로 적는다. 날짜를 정한 예외, 「매달 첫째」 같은 휴무, 공휴일, 라스트오더는 쓰지 않는다. 임시 휴업, 폐업, 이전,
  일정 변경 안내나 운영시간 설명(계절, 시설 일부)이 붙으면 비운다. 브레이크타임은 구간에서 빼고, 자정을 넘기면 여는 요일에 적으며(02:00 마감은
  closesAt 02:00), 24시간 영업은 00:00~24:00 이다. 구간이 겹치면 형식 오류로 비운다.
- 메뉴: 글자로 등록된 메뉴만 카카오맵 순서대로 쓰고, 「변동가격」과 0원은 가격 null 이며, 「메뉴판」처럼 자리만 채운 항목은 뺀다. 사진과 리뷰는 보지 않는다.
"""
import datetime, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path

DAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
KDAY = dict(zip("월화수목금토일", DAYS))
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
SPAN = re.compile(r"(\d{1,2}):(\d{2})\s*~\s*(?:익일\s*)?(\d{1,2}):(\d{2})")
DATED = re.compile(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일")
NOTICE = re.compile(r"휴업|폐업|이전|변경\s*예정|리뉴얼|공사|영업\s*종료(?!\s*(?:시간|\d+\s*(?:분|시간)\s*전))|운영\s*중단|휴점")   # 「영업 종료 시간 30분 전 주문 마감」, 「영업종료 30분 전에 마지막 주문」은 라스트오더 안내라 휴업 안내로 보지 않는다(2026-11-11)
USUAL = re.compile(r"소진\s*시?\s*(?:조기\s*)?영업\s*종료|백화점\s*휴점일(?:\s*(?:참조|휴무))?|(?:우천|기상\s*악화)[^/\n]{0,25}운영\s*중단|영업\s*종료\s*[한두]\s*시간\s*전|주문\s*없을\s*시\s*영업\s*종료|\d+\s*분\s*이전에")   # 평소 일정이 그대로인 안내(「재료소진시 영업종료」, 「백화점 휴점일 휴무」, 「기상악화시 운영중단」)는 휴업 안내로 보지 않는다(2026-12-26)
DAY = 24 * 60
PLACEHOLDER = re.compile(r"(메뉴판?|가격표|메뉴(판)?(사진|보기|참고|이미지)|menu)", re.I)
PLACEHOLDER_TAIL = re.compile(r"(메뉴판|가격표|메뉴(판)?(사진|보기|참고|이미지))$")   # 「우물집 메뉴판」처럼 가게 이름 뒤에 붙은 메뉴판 자리 항목(값 없을 때만, 2026-11-11)
MENU_NOTICE = re.compile(r"안내|참고|읽어\s*주세요|문의|출시|니다|다양한\s*메뉴")   # 값 없는 안내 문장(「가격 안내」, 「임시휴무안내」, 「생맥주등은 가격이 변동될 수 있습니다.」)

def expand_days(label):   # 「월」, 「매일」, 「평일」, 「주말」, 「월~금」, 「월,수,금」을 요일 목록으로 푼다. 모르는 표기는 빈 목록
    s = (label or "").replace(" ", "")
    if s in ("매일", "연중무휴"): return list(DAYS)
    if s == "평일": return list(DAYS[:5])
    if s == "주말": return list(DAYS[5:])
    out = []
    for part in re.split(r"[,·∙/]", s):
        m = re.fullmatch(r"([월화수목금토일])[~\-]([월화수목금토일])", part)
        if m:
            i, j = "월화수목금토일".index(m[1]), "월화수목금토일".index(m[2])
            out += [DAYS[(i + n) % 7] for n in range((j - i) % 7 + 1)]
        elif part in KDAY: out.append(KDAY[part])
        else: return []
    return out

def span(text):
    if "24시간" in (text or ""): return "allday"
    m = SPAN.search(text or "")
    if not m: return None
    h1, m1, h2, m2 = map(int, m.groups())
    o, c = f"{h1:02d}:{m1:02d}", f"{h2:02d}:{m2:02d}"
    if o == "24:00": o = "00:00"
    if c == "00:00" and o != "00:00": c = "24:00"
    if o == "00:00" and c in ("24:00", "23:59"): return "allday"
    return [o, c]

def day_entry(on):
    s = span(on.get("start_end_time_desc", ""))
    if s is None: return None
    if s == "allday": return {"allDay": True}
    e = {"windows": [s]}
    br = [b for b in (span(x) for x in on.get("break_times_desc") or []) if isinstance(b, list)]
    if br: e["breaks"] = br
    return e

def observe_hours(oh):
    """open_hours 를 요일별 관측(windows, breaks, closed, allDay)으로 읽는다. 돌려주는 값: (관측 또는 None, 출처 설명, 표시 목록)"""
    flags = []
    if not oh: return None, "영업시간 없음", flags
    notes = " ".join(str(v) for v in [(oh.get("headline_addition") or {}).get("business_hours_desc"), (oh.get("all") or {}).get("business_hours_desc"),
                                      (oh.get("all") or {}).get("days_off_desc")] if v)
    if NOTICE.search(USUAL.sub(" ", notes)): return None, f"안내 문구로 평소 일정을 알 수 없음: {notes[:80]}", ["notice"]
    periods = (oh.get("all") or {}).get("periods") or []
    dated = set()
    for p in periods:
        m = DATED.search(p.get("period_title") or "")
        if m: dated.add(f"{int(m[2])}/{int(m[3])}")
    off_texts = []   # 휴무 안내는 여러 칸에 나뉘어 온다(매달 둘째와 넷째 월요일 휴무 안내가 headline_addition.current_off_day_desc 에만 있던 곳이 있다, 2026-11-09)
    for blk in ("headline_addition", "week_from_today", "all"):
        for k in ("current_off_day_desc", "days_off_desc", "upcoming_off_days_desc", "all_days_off_info"):
            v = (oh.get(blk) or {}).get(k)
            if isinstance(v, str) and v.strip() and v.strip() not in off_texts: off_texts.append(v.strip())
    off_info = ", ".join(off_texts)
    for m in re.finditer(r"(\d{1,2})/(\d{1,2})\(", off_info): dated.add(f"{int(m[1])}/{int(m[2])}")   # 「11/14(토)」처럼 날짜를 정한 휴무
    for m in re.finditer(r"(\d{1,2})/(\d{1,2})\([^)]*\)\s*~\s*(\d{1,2})/(\d{1,2})\(", off_info):   # 「11/11(수) ~ 11/14(토)」는 가운데 날짜까지
        year = datetime.date.today().year
        a, b = datetime.date(year, int(m[1]), int(m[2])), datetime.date(year, int(m[3]), int(m[4]))
        if b < a: b = b.replace(year=year + 1)
        while a <= b: dated.add(f"{a.month}/{a.day}"); a += datetime.timedelta(days=1)
    irregular = set()   # 「매달 첫째, 셋째 월요일」, 「격주 화요일」처럼 매주가 아닌 휴무 요일
    for seg in off_info.split(","):
        if re.search(r"첫째|둘째|셋째|넷째|다섯째|마지막|격주|매달|매월", seg):
            irregular |= {KDAY[ch] for ch in re.findall(r"([월화수목금토일])요일", seg)}
    weekly, on = set(), False   # 「매주 월요일, 화요일」처럼 매주 쉬는 요일(이어지는 맨 요일 이름도 같은 목록으로 본다)
    for seg in off_info.split(","):
        if "매주" in seg: on = True; weekly |= {KDAY[ch] for ch in re.findall(r"([월화수목금토일])요일", seg)}
        elif on and re.fullmatch(r"\s*[월화수목금토일]요일\s*", seg): weekly.add(KDAY[seg.strip()[0]])
        else: on = False
    wps = (oh.get("week_from_today") or {}).get("week_periods") or []
    if any(wp.get("period_desc") for wp in wps): return None, "운영시간 설명이 붙은 주간 일정(계절이나 시설 일부일 수 있음)", ["period_desc"]
    week = {}
    for day in (d for wp in wps for d in wp.get("days", [])):
        m = re.match(r"(.)\((\d{1,2}/\d{1,2})\)", day.get("day_of_the_week_desc", ""))
        if m and m[1] in KDAY: week[KDAY[m[1]]] = (day, m[2])
    base = next((p for p in periods if p.get("period_title") == "기본 영업시간"), None)
    obs = {}
    if base:
        for day in base.get("days", []):
            ks = expand_days(day.get("day_of_the_week"))
            if not ks: flags.append(f"day_label:{day.get('day_of_the_week')}")
            e = day_entry(day.get("on_days") or {}) if ks else None
            for k in ks:
                if e: obs[k] = e
                elif "off_days_desc" in day: obs[k] = {"closed": True}
        for k, (day, date) in week.items():   # 기본 일정에 없는 요일이 이번 주에 휴무일이면 매주 쉬는 날
            if k not in obs and "off_days_desc" in day and date not in dated and k not in irregular: obs[k] = {"closed": True}
        src = "기본 영업시간"
    else:
        if any(not DATED.search(p.get("period_title") or "") and p.get("period_title") != "공휴일" for p in periods): flags.append("seasonal_or_named_period")
        for k, (day, date) in week.items():
            if date in dated: continue   # 날짜를 정한 예외 일정이 있는 요일은 평소 일정을 알 수 없다
            if "off_days_desc" in day:
                if k not in irregular: obs[k] = {"closed": True}
            else:
                e = day_entry(day.get("on_days") or {})
                if e: obs[k] = e
        src = "이번 주 일정"
    for k in weekly - irregular:   # 휴무 안내의 매주 쉬는 요일은 일정에 여는 구간이 없을 때 휴무로 적는다
        obs.setdefault(k, {"closed": True})
    if not any("windows" in v or "allDay" in v for v in obs.values()): return None, "여는 구간 없음", flags
    return obs, src, flags

def _min(t, closing=False):
    if closing and t == "24:00": return DAY
    h, m = map(int, t.split(":"))
    if not (0 <= h <= 23 and 0 <= m <= 59): raise ValueError(f"시각 형식 {t}")
    return h * 60 + m

def _disjoint(ranges):
    r = sorted(ranges)
    if any(e > s2 for (_, e), (s2, _) in zip(r, r[1:])): raise ValueError("구간이 겹침")
    return r

def to_periods(obs):
    """요일별 관측을 #610 opening_hours 로 바꾼다. 브레이크를 빼고, 자정 뒤에 시작하는 조각은 다음 요일로 옮기며, 겹치면 ValueError"""
    if obs is None: return None
    by_day = {d: [] for d, v in obs.items() if v.get("closed")}
    for i, d in enumerate(DAYS):
        v = obs.get(d)
        if not v or v.get("closed"): continue
        if v.get("allDay"): segs = [(0, DAY)]
        else:
            wins = []
            for o, c in v["windows"]:
                a, b = _min(o), _min(c, closing=True)
                if a == b: raise ValueError("여는 시각과 닫는 시각이 같음")
                wins.append((a, b + DAY if b < a else b))
            segs = _disjoint(wins)
            for o, c in _disjoint([(_min(o), _min(c, closing=True) + (DAY if _min(c, closing=True) < _min(o) else 0)) for o, c in v.get("breaks", [])]):
                hits = [(n, o + off, c + off) for n, (s, e) in enumerate(segs) for off in (-DAY, 0, DAY) if s <= o + off and c + off <= e]
                if len(hits) != 1: raise ValueError("브레이크가 여는 구간 밖에 있거나 애매함")
                n, bo, bc = hits[0]; s, e = segs[n]
                segs[n:n + 1] = [x for x in ((s, bo), (bc, e)) if x[0] < x[1]]
            if not segs: raise ValueError("브레이크가 여는 구간을 다 지움")
        for s, e in segs:
            j = i
            if s >= DAY:
                j, s, e = (i + 1) % 7, s - DAY, e - DAY
                if DAYS[j] in by_day and not by_day[DAYS[j]] and obs.get(DAYS[j], {}).get("closed"): raise ValueError("자정 뒤 구간이 휴무 요일과 부딪힘")
            by_day.setdefault(DAYS[j], []).append((s, e))
    absolute, out = [], []
    for i, d in enumerate(DAYS):
        if d not in by_day: continue
        periods = []
        for s, e in _disjoint(by_day[d]):
            periods.append({"opensAt": f"{s // 60:02d}:{s % 60:02d}", "closesAt": "24:00" if e == DAY else f"{(e % DAY) // 60:02d}:{(e % DAY) % 60:02d}"})
            ws, we = i * DAY + s, i * DAY + e
            absolute.append((ws, min(7 * DAY, we)))
            if we > 7 * DAY: absolute.append((0, we - 7 * DAY))
        out.append({"dayOfWeek": d, "periods": periods})
    _disjoint(absolute)
    return out or None

def menus_of(menu):
    out, seen = [], set()
    for it in ((menu or {}).get("menus") or {}).get("items") or []:
        name = (it.get("name") or "").strip()
        if not name or PLACEHOLDER.fullmatch(name.replace(" ", "")): continue   # 「메뉴판」, 「메뉴」처럼 사진 메뉴판 자리만 채운 항목은 메뉴가 아니다(2026-11-09)
        price = it.get("price")
        if it.get("price_text") == "변동가격" or type(price) is not int or price <= 0: price = None
        if price is None and PLACEHOLDER_TAIL.search(name.replace(" ", "")): continue
        if price is None and MENU_NOTICE.search(name): continue   # 값 없는 안내 문장은 메뉴가 아니다(2026-11-10 정콩 결정, 장소 이름만 적은 항목은 감사가 본다)
        if (name, price) in seen: continue
        seen.add((name, price)); out.append({"name": name, "price": price})
    return out or None

def place_info(d):
    """panel3 JSON 한 개에서 {status, name, road, opening_hours, menus, hours_source, flags} 를 만든다"""
    if d.get("_status") == 404: return {"status": "not_found", "opening_hours": None, "menus": None, "flags": []}
    if "summary" not in d: return {"status": "other_panel", "opening_hours": None, "menus": None, "flags": [f"keys:{','.join(list(d)[:4])}"]}
    s = d["summary"]; r = {"status": "ok", "name": s.get("name"), "road": (s.get("address") or {}).get("road"), "jibun": (s.get("address") or {}).get("jibun"),
                           "kakao_status": s.get("status"), "updated_at": (s.get("meta") or {}).get("updated_at")}
    obs, src, flags = observe_hours(d.get("open_hours"))
    try: hours = to_periods(obs)
    except ValueError as e: hours, flags = None, flags + [f"hours_error:{e}"]
    return {**r, "opening_hours": hours, "menus": menus_of(d.get("menu")), "hours_source": src, "flags": flags}

def fetch(kid, raw_dir):
    f = Path(raw_dir) / f"{kid}.json"
    if f.exists(): return json.loads(f.read_text())
    time.sleep(2)
    try:
        body = urllib.request.urlopen(urllib.request.Request(f"https://place-api.map.kakao.com/places/panel3/{kid}",
                                      headers={"User-Agent": UA, "pf": "web", "Referer": "https://place.map.kakao.com/"}), timeout=20).read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404: body = json.dumps({"_status": 404})
        else: sys.exit(f"카카오가 막음(HTTP {e.code}) {kid}: 우회하지 않고 멈춘다")
    try: d = json.loads(body)
    except ValueError: sys.exit(f"JSON 이 아닌 화면 {kid}: 확인 화면일 수 있어 멈춘다")
    if not isinstance(d, dict) or any(k in d for k in ("error", "errorType", "errorCode", "message", "captcha")): sys.exit(f"오류 응답 {kid}: 멈춘다")
    f.parent.mkdir(parents=True, exist_ok=True); f.write_text(body)
    return d

if __name__ == "__main__":
    args = sys.argv[1:]; raw = "/tmp/kakaomap_panel3"
    if "--raw" in args: i = args.index("--raw"); raw = args[i + 1]; del args[i:i + 2]
    for kid in args:
        print(json.dumps({"kakao_place_id": kid, "url": f"https://place.map.kakao.com/{kid}", **place_info(fetch(kid, raw))}, ensure_ascii=False))
