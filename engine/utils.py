from __future__ import annotations

"""Miscellaneous helpers such as date parsing and time bucketing."""

import datetime as dt
from typing import Optional

from engine.tokenizer import DATE_RE, MONTH_DAY_RE, MONTHS


def parse_time(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def day_range(day: dt.date) -> tuple[dt.datetime, dt.datetime]:
    start = dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc)
    return start, start + dt.timedelta(days=1)


def normalize_date_window(query: str, default_year: int = 2026) -> Optional[tuple[dt.datetime, dt.datetime]]:
    """Extracts a simple day window from query text.

    This is deliberately conservative for eval harness use. Real production code
    should use a date parser and timezone tied to the source system/user.
    """
    iso = DATE_RE.search(query)
    if iso:
        return day_range(dt.date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))))

    month_day = MONTH_DAY_RE.search(query)
    if month_day:
        month = MONTHS[month_day.group(1).lower()[:3]]
        day = int(month_day.group(2))
        return day_range(dt.date(default_year, month, day))

    return None


def floor_time(value: dt.datetime, minutes: int) -> dt.datetime:
    minute = (value.minute // minutes) * minutes
    return value.replace(minute=minute, second=0, microsecond=0)

