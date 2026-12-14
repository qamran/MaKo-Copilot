"""The MaKo Werktag (GPKE Teil 1 p. 27, WiM Teil 1 p. 11): not Saturday, not Sunday, not a public holiday in
any Bundesland (it then counts nationwide), and 24.12 and 31.12 count as holidays.

The holiday list is the verified union of all states (docs/research/2026-10-13-1552-deadline-verification.md);
city-only holidays such as the Augsburger Friedensfest do not count. hupe1980/mako crates/mako-fristen
uses the same list.
"""

from datetime import date, timedelta
from functools import lru_cache

FIXED = {
    (1, 1): "Neujahr",
    (1, 6): "Heilige Drei Könige (BW, BY, ST)",
    (3, 8): "Internationaler Frauentag (BE, MV)",
    (5, 1): "Tag der Arbeit",
    (8, 15): "Mariä Himmelfahrt (SL, teils BY)",
    (9, 20): "Weltkindertag (TH)",
    (10, 3): "Tag der Deutschen Einheit",
    (10, 31): "Reformationstag (BB, HB, HH, MV, NI, SN, ST, SH, TH)",
    (11, 1): "Allerheiligen (BW, BY, NW, RP, SL)",
    (12, 24): "Heiligabend (in der MaKo ein Feiertag)",
    (12, 25): "1. Weihnachtstag",
    (12, 26): "2. Weihnachtstag",
    (12, 31): "Silvester (in der MaKo ein Feiertag)",
}
EASTER_OFFSETS = {
    -2: "Karfreitag",
    1: "Ostermontag",
    39: "Christi Himmelfahrt",
    50: "Pfingstmontag",
    60: "Fronleichnam (BW, BY, HE, NW, RP, SL, teils SN/TH)",
}


def easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def buss_und_bettag(year: int) -> date:
    """The Wednesday before 23 November."""
    day = date(year, 11, 22)
    while day.weekday() != 2:
        day -= timedelta(days=1)
    return day


@lru_cache(maxsize=64)
def holidays(year: int) -> dict[date, str]:
    days = {date(year, month, day): name for (month, day), name in FIXED.items()}
    easter = easter_sunday(year)
    days.update({easter + timedelta(days=offset): name for offset, name in EASTER_OFFSETS.items()})
    days[buss_und_bettag(year)] = "Buß- und Bettag (SN)"
    return days


def non_werktag_reason(day: date) -> str | None:
    if day.weekday() == 5:
        return "Samstag"
    if day.weekday() == 6:
        return "Sonntag"
    return holidays(day.year).get(day)


def is_werktag(day: date) -> bool:
    return non_werktag_reason(day) is None


def _step_werktage(day: date, n: int, direction: int) -> date:
    count = 0
    while count < n:
        day += timedelta(days=direction)
        if is_werktag(day):
            count += 1
    return day


def add_werktage(day: date, n: int) -> date:
    """The n-th Werktag after day (day itself excluded)."""
    return _step_werktage(day, n, 1)


def sub_werktage(day: date, n: int) -> date:
    """The n-th Werktag before day (day itself excluded)."""
    return _step_werktage(day, n, -1)


def non_werktage_between(a: date, b: date) -> list[tuple[date, str]]:
    start, end = min(a, b), max(a, b)
    days = []
    day = start
    while day <= end:
        reason = non_werktag_reason(day)
        if reason:
            days.append((day, reason))
        day += timedelta(days=1)
    return days
