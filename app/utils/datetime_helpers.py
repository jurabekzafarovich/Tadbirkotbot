from datetime import datetime, timezone
import pytz

TASHKENT_TZ = pytz.timezone("Asia/Tashkent")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_tashkent() -> datetime:
    return datetime.now(TASHKENT_TZ)


def to_tashkent(dt: datetime) -> datetime:
    return dt.astimezone(TASHKENT_TZ)


def to_utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc)
