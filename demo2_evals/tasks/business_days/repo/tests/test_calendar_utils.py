from datetime import date

from calendar_utils import business_days_between


def test_one_full_week():
    # Monday to the next Monday: five business days
    assert business_days_between(date(2026, 12, 7), date(2026, 12, 14)) == 5
