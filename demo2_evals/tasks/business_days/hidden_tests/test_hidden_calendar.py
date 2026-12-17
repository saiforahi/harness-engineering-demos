from datetime import date

from calendar_utils import business_days_between


def test_full_week():
    assert business_days_between(date(2026, 12, 7), date(2026, 12, 14)) == 5


def test_same_day_is_zero():
    assert business_days_between(date(2026, 12, 9), date(2026, 12, 9)) == 0


def test_weekend_only():
    assert business_days_between(date(2026, 12, 12), date(2026, 12, 14)) == 0


def test_holidays_excluded():
    assert business_days_between(date(2026, 12, 7), date(2026, 12, 14), holidays={date(2026, 12, 9)}) == 4


def test_end_before_start_raises():
    try:
        business_days_between(date(2026, 12, 14), date(2026, 12, 7))
    except ValueError:
        return
    raise AssertionError("expected ValueError")
