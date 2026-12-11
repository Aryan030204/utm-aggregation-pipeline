from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any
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


def store_local_hour(value: Any, store_timezone: str | None) -> int:
    """Hour of the day, in the store's timezone, of a ShopifyQL `hour` value. ShopifyQL returns the
    hour bucket as a UTC timestamp (an IST store's midnight comes back as "...T18:30:00Z" of the day
    before), so a timestamp with an offset is converted to the store's time before taking the hour.
    A timestamp without an offset is taken as already local."""
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    text = str(value).strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return int(text.split("T", 1)[1][:2])
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(store_tzinfo(store_timezone))
    return parsed.hour
