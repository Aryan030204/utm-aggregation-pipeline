from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Any, Iterable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_GMT_OFFSET = re.compile(r"GMT\s*([+-])(\d{1,2}):?(\d{2})?")


def store_tzinfo(store_timezone: str | None) -> tzinfo:
    """The store's timezone from values like "Asia/Kolkata" or "(GMT+05:30) Asia/Kolkata".
    Falls back to the GMT offset in the text, then to UTC."""
    text = (store_timezone or "").strip()
    name = text.split(")", 1)[1].strip() if ")" in text else text
    if name:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    match = _GMT_OFFSET.search(text)
    if match:
        sign = -1 if match.group(1) == "-" else 1
        minutes = int(match.group(2)) * 60 + int(match.group(3) or 0)
        return timezone(sign * timedelta(minutes=minutes))
    return timezone.utc


def _parse(value: Any) -> datetime | None:
    if value is None or isinstance(value, int):
        return None
    try:
        return datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def naive_hours_are_utc(values: Iterable[Any], start: date | str, end: date | str) -> bool:
    """Whether ShopifyQL `hour` values without an offset are UTC rather than store time.
    ShopifyQL buckets the store's own hours, and the store's dashboard hours were found stored 5:30 early,
    i.e. the values are UTC. A store-time hour bucket always starts on the hour and falls inside the requested
    days, so a naive value off the hour (a :30 offset such as IST) or outside those days can only be UTC."""
    first, last = str(start)[:10], str(end)[:10]
    for value in values:
        parsed = _parse(value)
        if parsed is None or parsed.tzinfo is not None:
            continue
        if parsed.minute != 0 or not (first <= parsed.date().isoformat() <= last):
            return True
    return False


def store_local_datetime(value: Any, store_timezone: str | None, naive_is_utc: bool = False) -> datetime | None:
    """A ShopifyQL `hour` value in the store's time. Values with an offset ("...Z") are converted; values
    without one are converted only when naive_is_utc (see naive_hours_are_utc), else taken as store time."""
    parsed = _parse(value)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        if not naive_is_utc:
            return parsed
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(store_tzinfo(store_timezone)).replace(tzinfo=None)


def store_local_hour(value: Any, store_timezone: str | None, naive_is_utc: bool = False) -> int:
    """Hour of the day, in the store's time, of a ShopifyQL `hour` value."""
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    local = store_local_datetime(value, store_timezone, naive_is_utc)
    if local is None:
        return int(str(value).split("T", 1)[1][:2])
    return local.hour
