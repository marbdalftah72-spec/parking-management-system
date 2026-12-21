"""Shared utilities: time, money, identifiers."""
import math
import re
import uuid
from datetime import datetime, timezone, timedelta


def utcnow():
    return datetime.now(timezone.utc)


def ensure_aware(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = parse_datetime(value)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def parse_datetime(value):
    if isinstance(value, datetime):
        return ensure_aware(value)
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return ensure_aware(datetime.fromisoformat(text))
    except ValueError:
        raise ValueError(f"invalid datetime: {value!r}") from None


def format_datetime(value):
    if value is None:
        return None
    return ensure_aware(value).isoformat()


def new_id(prefix="id"):
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def round_money(amount):
    return round(float(amount) + 1e-9, 2)


def ceil_hours(delta):
    seconds = delta.total_seconds()
    if seconds <= 0:
        return 0
    return int(math.ceil(seconds / 3600.0))


def normalize_plate(plate):
    return re.sub(r"[^A-Z0-9]", "", str(plate).upper())


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).strip().lower()).strip("-")


def daterange(start, end):
    cur = start
    while cur < end:
        yield cur
        cur += timedelta(days=1)


def clamp(value, low, high):
    return max(low, min(high, value))
