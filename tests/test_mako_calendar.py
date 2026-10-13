from datetime import date

from src.tools.mako_calendar import add_werktage, buss_und_bettag, easter_sunday, holidays, is_werktag, non_werktage_between, sub_werktage


def test_easter_and_buss_und_bettag():
    assert easter_sunday(2026) == date(2026, 4, 5)
    assert easter_sunday(2027) == date(2027, 3, 28)
    assert buss_und_bettag(2026) == date(2026, 11, 18)


def test_holiday_union_includes_regional_and_mako_days():
    days = holidays(2026)
    for d in [date(2026, 1, 6), date(2026, 3, 8), date(2026, 4, 3), date(2026, 6, 4), date(2026, 9, 20), date(2026, 10, 31), date(2026, 12, 24), date(2026, 12, 31)]:
        assert d in days, d
    assert date(2026, 8, 8) not in days  # Augsburger Friedensfest: city-only, not counted


def test_matches_the_holidays_package_for_the_next_five_years():
    """Guard against legislation changes (decision D6, option a): holidays is a dev dependency only."""
    import holidays as reference

    states = [s for s in reference.country_holidays("DE").subdivisions if s != "Augsburg"]  # city-only, not MaKo
    for year in range(2026, 2031):
        union = set()
        for state in states:
            union |= set(reference.country_holidays("DE", subdiv=state, years=year, categories=("public",)))
        weekdays = lambda days: {d for d in days if d.weekday() < 5}
        assert weekdays(set(holidays(year))) - weekdays(union) == weekdays({date(year, 12, 24), date(year, 12, 31)}), year
        assert weekdays(union) - weekdays(set(holidays(year))) == set(), year


def test_werktag_excludes_weekends_and_holidays():
    assert is_werktag(date(2026, 11, 17))
    assert not is_werktag(date(2026, 11, 18))  # Buß- und Bettag (only SN, but nationwide for MaKo)
    assert not is_werktag(date(2026, 10, 17))  # Saturday


def test_werktag_arithmetic_excludes_the_start_day():
    assert add_werktage(date(2026, 12, 23), 5) == date(2027, 1, 5)
    assert sub_werktage(date(2027, 1, 1), 9) == date(2026, 12, 16)
    assert add_werktage(date(2027, 1, 1), 9) == date(2027, 1, 15)


def test_non_werktage_between_lists_reasons():
    skipped = dict(non_werktage_between(date(2026, 12, 23), date(2026, 12, 28)))
    assert set(skipped) == {date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 26), date(2026, 12, 27)}
    assert "Heiligabend" in skipped[date(2026, 12, 24)]
