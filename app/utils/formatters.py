from datetime import date, datetime
import pytz

TASHKENT_TZ = pytz.timezone("Asia/Tashkent")


def format_money(amount: int) -> str:
    return f"{amount:,} so'm".replace(",", " ")


def format_date(dt: datetime | date) -> str:
    if isinstance(dt, datetime):
        local = dt.astimezone(TASHKENT_TZ)
        return local.strftime("%d.%m.%Y")
    return dt.strftime("%d.%m.%Y")


def format_datetime(dt: datetime) -> str:
    local = dt.astimezone(TASHKENT_TZ)
    return local.strftime("%d.%m.%Y %H:%M")


def format_phone(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    if len(digits) == 12 and digits.startswith("998"):
        return f"+{digits[:3]} ({digits[3:5]}) {digits[5:8]}-{digits[8:10]}-{digits[10:]}"
    return phone
