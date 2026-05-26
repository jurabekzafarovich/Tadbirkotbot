from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

PAYMENT_LABELS = {"cash": "💵 Naqd", "card": "💳 Karta", "credit": "📅 Muddatli"}
UNIT_OPTIONS = ["dona", "kg", "litr", "metr", "quti", "juft"]
EXPENSE_CATEGORIES = {
    "ijara": "🏠 Ijara",
    "kommunal": "💡 Kommunal",
    "ish_haqi": "👷 Ish haqi",
    "ta'mirlash": "🔧 Ta'mirlash",
    "reklama": "📢 Reklama",
    "boshqa": "📦 Boshqa",
}


def shop_dashboard(shop_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Inventar", callback_data=f"shop:inventory:{shop_id}")],
        [
            InlineKeyboardButton(text="💰 Yangi savdo", callback_data=f"shop:sale_new:{shop_id}"),
            InlineKeyboardButton(text="📋 Smena", callback_data=f"shop:shift:{shop_id}"),
        ],
        [
            InlineKeyboardButton(text="💸 Xarajat", callback_data=f"shop:expense:{shop_id}"),
            InlineKeyboardButton(text="📊 Hisobot", callback_data=f"shop:report:{shop_id}"),
        ],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


def inventory_menu(shop_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Mahsulot qo'shish", callback_data=f"shop:product_add:{shop_id}")],
        [
            InlineKeyboardButton(text="📥 Kirim", callback_data=f"shop:stock_in:{shop_id}"),
            InlineKeyboardButton(text="📤 Chiqim", callback_data=f"shop:stock_out:{shop_id}"),
        ],
        [InlineKeyboardButton(text="📋 Mahsulotlar", callback_data=f"shop:products:{shop_id}:0")],
        [InlineKeyboardButton(text="🔍 Qidirish", callback_data=f"shop:search:{shop_id}")],
        [InlineKeyboardButton(text="⚠️ Kam zaxira", callback_data=f"shop:low_stock:{shop_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{shop_id}")],
    ])


def shift_menu(shop_id: int, has_open_shift: bool) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    if has_open_shift:
        buttons.append([InlineKeyboardButton(text="🔒 Smenani yopish", callback_data=f"shop:shift_close:{shop_id}")])
        buttons.append([InlineKeyboardButton(text="📋 Bugungi savdolar", callback_data=f"shop:shift_sales:{shop_id}")])
    else:
        buttons.append([InlineKeyboardButton(text="🔓 Smena ochish", callback_data=f"shop:shift_open:{shop_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{shop_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def payment_keyboard(shop_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💵 Naqd", callback_data=f"sale:pay:cash")],
        [InlineKeyboardButton(text="💳 Karta", callback_data=f"sale:pay:card")],
        [InlineKeyboardButton(text="📅 Muddatli", callback_data=f"sale:pay:credit")],
        [InlineKeyboardButton(text="❌ Bekor", callback_data=f"unit:dashboard:{shop_id}")],
    ])


def expense_category_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=label, callback_data=f"expense:cat:{key}")]
        for key, label in EXPENSE_CATEGORIES.items()
    ]
    buttons.append([InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def unit_keyboard() -> InlineKeyboardMarkup:
    rows = [UNIT_OPTIONS[i:i+3] for i in range(0, len(UNIT_OPTIONS), 3)]
    buttons = [
        [InlineKeyboardButton(text=u, callback_data=f"unit_type:{u}") for u in row]
        for row in rows
    ]
    buttons.append([InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def product_actions(product_id: int, shop_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📥 Kirim", callback_data=f"shop:stock_in_product:{shop_id}:{product_id}"),
            InlineKeyboardButton(text="📤 Chiqim", callback_data=f"shop:stock_out_product:{shop_id}:{product_id}"),
        ],
        [InlineKeyboardButton(text="📜 Tarix", callback_data=f"shop:product_history:{product_id}")],
        [InlineKeyboardButton(text="🚫 Arxivlash", callback_data=f"shop:product_archive:{product_id}:{shop_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"shop:products:{shop_id}:0")],
    ])


def report_menu(shop_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Bugungi hisobot", callback_data=f"shop:report_today:{shop_id}")],
        [InlineKeyboardButton(text="📆 Oylik hisobot", callback_data=f"shop:report_month:{shop_id}")],
        [InlineKeyboardButton(text="📥 Excel yuklab olish", callback_data=f"shop:report_excel:{shop_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{shop_id}")],
    ])
