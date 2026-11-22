"""Normalize hours and menus to the Yeogidam place detail JSON contract."""

import re

DAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
DAY = 24 * 60
WEEK = 7 * DAY
TIME = re.compile(r"([01]?[0-9]|2[0-3]):([0-5][0-9])")
WON = re.compile(r"([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\s*원)?")


def minute(value, *, closing=False):
    if closing and value == "24:00":
        return DAY
    match = TIME.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError(f"Unsupported time: {value!r}")
    hour, minute_of_hour = map(int, match.groups())
    return 60 * hour + minute_of_hour


def interval(pair):
    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError("A time range must contain exactly two endpoints")
    start, end = minute(pair[0]), minute(pair[1], closing=True)
    if start == end:
        raise ValueError("Equal endpoints do not prove 24-hour opening")
    return start, end + DAY if end < start else end


def sorted_disjoint(ranges):
    ordered = sorted(ranges)
    if any(end > next_start for (_, end), (next_start, _) in zip(ordered, ordered[1:])):
        raise ValueError("Overlapping time ranges")
    return ordered


def subtract_breaks(windows, breaks):
    for start, end in breaks:
        placements = [
            (index, start + offset, end + offset)
            for index, (opens, closes) in enumerate(windows)
            for offset in (-DAY, 0, DAY)
            if opens <= start + offset and end + offset <= closes
        ]
        if len(placements) != 1:
            raise ValueError("Break is outside or ambiguous within the open windows")
        index, start, end = placements[0]
        opens, closes = windows[index]
        windows[index:index + 1] = [
            (left, right) for left, right in [(opens, start), (end, closes)]
            if left < right
        ]
    return windows


def day_windows(entry):
    if entry == {"closed": True} and entry.get("closed") is True:
        return []
    if entry == {"allDay": True} and entry.get("allDay") is True:
        return [(0, DAY)]
    if not isinstance(entry, dict) or set(entry) - {"windows", "breaks"}:
        raise ValueError("Unsupported day observation")
    windows, breaks = entry.get("windows"), entry.get("breaks", [])
    if not isinstance(windows, list) or not windows or not isinstance(breaks, list):
        raise ValueError("Explicit open windows are required")
    result = subtract_breaks(sorted_disjoint(map(interval, windows)),
                             sorted_disjoint(map(interval, breaks)))
    if not result:
        raise ValueError("Breaks erased all open windows")
    return result


def time_string(value):
    hour, minute_of_hour = divmod(value, 60)
    return f"{hour:02d}:{minute_of_hour:02d}"


def append_period(periods_by_day, day_index, start, end):
    if start >= DAY:
        day_index = (day_index + 1) % len(DAYS)
        start, end = start - DAY, end - DAY
        if DAYS[day_index] in periods_by_day and not periods_by_day[DAYS[day_index]]:
            raise ValueError("Post-midnight reopening conflicts with an explicit closed day")
    periods_by_day.setdefault(DAYS[day_index], []).append((start, end))


def normalize_hours(hours):
    if hours is None:
        return None
    if not isinstance(hours, dict) or set(hours) - set(DAYS):
        raise ValueError("Hours must be keyed by valid weekdays")
    windows_by_day = {day: day_windows(entry) for day, entry in hours.items()}
    periods_by_day = {day: [] for day, windows in windows_by_day.items() if not windows}
    for day, windows in windows_by_day.items():
        for start, end in windows:
            append_period(periods_by_day, DAYS.index(day), start, end)

    absolute = []
    result = []
    for day_index, day in enumerate(DAYS):
        if day not in periods_by_day:
            continue
        periods = []
        for start, end in sorted_disjoint(periods_by_day[day]):
            close = end if end <= DAY else end - DAY
            periods.append({"opensAt": time_string(start), "closesAt": time_string(close)})
            week_start = day_index * DAY + start
            week_end = day_index * DAY + end
            absolute.append((week_start, min(WEEK, week_end)))
            if week_end > WEEK:
                absolute.append((0, week_end - WEEK))
        result.append({"dayOfWeek": day, "periods": periods})
    sorted_disjoint(absolute)
    return result or None


def normalize_price(raw):
    if raw is None:
        return None
    if type(raw) is int:
        price = raw
    elif isinstance(raw, str) and (match := WON.fullmatch(raw.strip())):
        price = int(match[1].replace(",", ""))
    else:
        raise ValueError("Price is not an exact amount in KRW")
    if not 0 <= price <= 2_147_483_647:
        raise ValueError("Price is outside Java Integer range")
    return price


def normalize_menus(menus):
    if menus is None or menus == []:
        return None
    if not isinstance(menus, list):
        raise ValueError("Menus must be an array")
    result = []
    seen = set()
    for row in menus:
        if not isinstance(row, dict) or set(row) != {"name", "price"}:
            raise ValueError("A menu item must provide its name and price field")
        name = row["name"].strip() if isinstance(row["name"], str) else ""
        if not name:
            raise ValueError("Missing menu item name")
        price = normalize_price(row["price"])
        if (name, price) not in seen:
            seen.add((name, price))
            result.append({"name": name, "price": price})
    return result
