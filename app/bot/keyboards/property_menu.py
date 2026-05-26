from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

PROPERTY_STATUS_LABELS = {
    "free": "🟢 Bo'sh",
    "rented": "🔵 Ijarada",
    "maintenance": "🔧 Ta'mirda",
}
UTILITY_TYPE_LABELS = {
    "gas": "🔥 Gaz",
    "electricity": "💡 Elektr",
    "water": "💧 Suv",
    "internet": "🌐 Internet",
    "other": "📦 Boshqa",
}
PAYMENT_METHOD_LABELS = {"cash": "💵 Naqd", "bank": "🏦 Bank", "card": "💳 Karta"}
MAINTENANCE_STATUS_LABELS = {
    "open": "🔴 Ochiq",
    "in_progress": "🟡 Jarayonda",
    "done": "🟢 Bajarildi",
}


def property_dashboard(prop_id: int, status: str) -> InlineKeyboardMarkup:
    status_label = PROPERTY_STATUS_LABELS.get(status, status)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📋 Holat: {status_label}", callback_data=f"prop:status:{prop_id}")],
        [InlineKeyboardButton(text="📄 Shartnoma", callback_data=f"prop:contract:{prop_id}")],
        [InlineKeyboardButton(text="💰 To'lovlar", callback_data=f"prop:payments:{prop_id}")],
        [
            InlineKeyboardButton(text="💡 Kommunal", callback_data=f"prop:utility:{prop_id}"),
            InlineKeyboardButton(text="🔧 Ta'mirlash", callback_data=f"prop:maintenance:{prop_id}"),
        ],
        [InlineKeyboardButton(text="💸 Qarzlar", callback_data=f"prop:debts:{prop_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


def contract_menu(prop_id: int, has_active: bool) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    if has_active:
        buttons += [
            [InlineKeyboardButton(text="👤 Ijarachi ma'lumoti", callback_data=f"prop:tenant_view:{prop_id}")],
            [InlineKeyboardButton(text="➕ To'lov kiritish", callback_data=f"prop:pay_add:{prop_id}")],
            [InlineKeyboardButton(text="📅 Shartnomani uzaytirish", callback_data=f"prop:contract_extend:{prop_id}")],
            [InlineKeyboardButton(text="🚫 Shartnomani yopish", callback_data=f"prop:contract_close:{prop_id}")],
        ]
    else:
        buttons += [
            [InlineKeyboardButton(text="➕ Yangi shartnoma", callback_data=f"prop:contract_new:{prop_id}")],
            [InlineKeyboardButton(text="👥 Ijarachilar", callback_data=f"prop:tenants:{prop_id}")],
        ]
    buttons.append([InlineKeyboardButton(text="📜 Tarix", callback_data=f"prop:contract_history:{prop_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{prop_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def utility_menu(prop_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Kommunal kiritish", callback_data=f"utility:add:{prop_id}")],
        [InlineKeyboardButton(text="📋 Bu oyniki", callback_data=f"utility:list:{prop_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{prop_id}")],
    ])


def utility_type_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=label, callback_data=f"uttype:{key}")]
        for key, label in UTILITY_TYPE_LABELS.items()
    ]
    buttons.append([InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def paid_by_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Ijarachi to'laydi", callback_data="paid_by:tenant")],
        [InlineKeyboardButton(text="🏠 Egasi to'laydi", callback_data="paid_by:owner")],
        [InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")],
    ])


def maintenance_menu(prop_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi ish", callback_data=f"maint:add:{prop_id}")],
        [InlineKeyboardButton(text="🔴 Ochiq ishlar", callback_data=f"maint:list:{prop_id}:open")],
        [InlineKeyboardButton(text="🟡 Jarayondagilar", callback_data=f"maint:list:{prop_id}:in_progress")],
        [InlineKeyboardButton(text="🟢 Bajarilganlar", callback_data=f"maint:list:{prop_id}:done")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{prop_id}")],
    ])


def maintenance_action_keyboard(req_id: int, status: str, prop_id: int) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    if status == "open":
        buttons.append([InlineKeyboardButton(text="🟡 Boshlash", callback_data=f"maint:start:{req_id}:{prop_id}")])
    if status in ("open", "in_progress"):
        buttons.append([InlineKeyboardButton(text="🟢 Bajarildi", callback_data=f"maint:done:{req_id}:{prop_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"prop:maintenance:{prop_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def payment_method_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💵 Naqd", callback_data="paymethod:cash")],
        [InlineKeyboardButton(text="🏦 Bank o'tkazma", callback_data="paymethod:bank")],
        [InlineKeyboardButton(text="💳 Karta", callback_data="paymethod:card")],
        [InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")],
    ])


def tenants_list_keyboard(tenants: list, prop_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=t.full_name, callback_data=f"prop:select_tenant:{prop_id}:{t.id}")]
        for t in tenants
    ]
    buttons.append([InlineKeyboardButton(text="➕ Yangi ijarachi", callback_data=f"prop:tenant_add:{prop_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"prop:contract:{prop_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
