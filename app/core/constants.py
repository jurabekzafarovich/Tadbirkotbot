from enum import StrEnum


class Role(StrEnum):
    SUPER_ADMIN = "super_admin"   # bot xizmati egasi (siz)
    TADBIRKOR = "tadbirkor"       # ro'yxatdan o'tgan biznes egasi
    MANAGER = "manager"
    ACCOUNTANT = "accountant"
    STAFF = "staff"


class BusinessType(StrEnum):
    SHOP = "shop"
    RESTAURANT = "restaurant"
    PROPERTY = "property"
    CAR = "car"


BUSINESS_TYPE_ICONS: dict[str, str] = {
    BusinessType.SHOP: "🏪",
    BusinessType.RESTAURANT: "🍽️",
    BusinessType.PROPERTY: "🏠",
    BusinessType.CAR: "🚗",
}

BUSINESS_TYPE_LABELS: dict[str, str] = {
    BusinessType.SHOP: "Do'kon",
    BusinessType.RESTAURANT: "Restoran",
    BusinessType.PROPERTY: "Ijara uy",
    BusinessType.CAR: "Ijara mashina",
}

ROLE_LABELS: dict[str, str] = {
    Role.SUPER_ADMIN: "🛡 Super Admin",
    Role.TADBIRKOR: "👑 Tadbirkor",
    Role.MANAGER: "👔 Menejer",
    Role.ACCOUNTANT: "📊 Buxgalter",
    Role.STAFF: "👷 Xodim",
}

INVITE_TOKEN_TTL_HOURS = 24
DEFAULT_BIG_EXPENSE_LIMIT = 5_000_000
DEFAULT_DAILY_SUMMARY_HOUR = 21
DEFAULT_QUIET_START = 22
DEFAULT_QUIET_END = 8
PAGE_SIZE = 8
RATE_LIMIT_SECONDS = 1
