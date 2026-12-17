"""Calendar helpers for scheduling deliveries."""
from datetime import timedelta


def business_days_between(start, end, holidays=()):
    if end < start:
        raise ValueError("end is before start")
    days, d = 0, start
    while d < end:
        if d.weekday() < 5 and d not in holidays:
            days += 1
        d += timedelta(days=1)
    return days
