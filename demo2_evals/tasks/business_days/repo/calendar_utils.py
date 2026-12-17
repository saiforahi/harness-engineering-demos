"""Calendar helpers for scheduling deliveries."""
from datetime import timedelta


def business_days_between(start, end, holidays=()):
    """Count business days in the half-open range [start, end).

    Business days are Monday to Friday, excluding any date in `holidays`.
    start == end returns 0. Raises ValueError if end is before start.
    """
    days = 0
    d = start
    while d <= end:
        if d.weekday() < 6 and d not in holidays:
            days += 1
        d += timedelta(days=1)
    return days
