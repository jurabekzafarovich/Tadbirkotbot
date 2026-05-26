from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

CAR_STATUS_LABELS = {
    "free": "🟢 Bo'sh",
    "rented": "🔵 Ijarada",
    "service": "🔧 Texnik xizmatda",
    "repair": "🛠 Ta'mirda",
}

CAR_SERVICE_TYPE_LABELS = {
    "oil": "🛢 Moy almashtirish",
    "tires": "🔄 Shinalar",
    "brakes": "🛑 Tormoz",
    "annual": "📋 Yillik ko'rik",
    "repair": "🛠 Ta'mirlash",
    "other": "📦 Boshqa",
}

CAR_PAYMENT_METHOD_LABELS = {
    "cash": "💵 Naqd",
    "bank": "🏦 Bank",
    "card": "💳 Karta",
}


def car_dashboard(car_id: int, status: str) -> InlineKeyboardMarkup:
    status_label = CAR_STATUS_LABELS.get(status, status)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📋 Holat: {status_label}", callback_data=f"car:status:{car_id}")],
        [InlineKeyboardButton(text="📄 Shartnoma", callback_data=f"car:contract:{car_id}")],
        [InlineKeyboardButton(text="💰 To'lovlar", callback_data=f"car:payments:{car_id}")],
        [InlineKeyboardButton(text="📸 Holat yozuvi", callback_data=f"car:conditions:{car_id}")],
        [InlineKeyboardButton(text="🔧 Texnik xizmat", callback_data=f"car:service:{car_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


def car_contract_menu(car_id: int, has_active: bool) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    if has_active:
        buttons += [
            [InlineKeyboardButton(text="👤 Ijarachi ma'lumoti", callback_data=f"car:tenant_view:{car_id}")],
            [InlineKeyboardButton(text="➕ To'lov kiritish", callback_data=f"car:pay_add:{car_id}")],
            [InlineKeyboardButton(text="📸 Topshirish yozuvi", callback_data=f"car:handover:{car_id}")],
            [InlineKeyboardButton(text="📸 Qaytarish yozuvi", callback_data=f"car:return_log:{car_id}")],
            [InlineKeyboardButton(text="📅 Shartnomani uzaytirish", callback_data=f"car:contract_extend:{car_id}")],
            [InlineKeyboardButton(text="🚫 Shartnomani yopish", callback_data=f"car:contract_close:{car_id}")],
        ]
    else:
        buttons += [
            [InlineKeyboardButton(text="➕ Yangi shartnoma", callback_data=f"car:contract_new:{car_id}")],
            [InlineKeyboardButton(text="👥 Ijarachilar", callback_data=f"car:tenants:{car_id}")],
        ]
    buttons.append([InlineKeyboardButton(text="📜 Tarix", callback_data=f"car:contract_history:{car_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{car_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def car_service_menu(car_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi xizmat", callback_data=f"car:svc_add:{car_id}")],
        [InlineKeyboardButton(text="📋 Xizmat tarixi", callback_data=f"car:svc_list:{car_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{car_id}")],
    ])


def service_type_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=label, callback_data=f"svctype:{key}")]
        for key, label in CAR_SERVICE_TYPE_LABELS.items()
    ]
    buttons.append([InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def car_payment_method_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💵 Naqd", callback_data="carpay:cash")],
        [InlineKeyboardButton(text="🏦 Bank o'tkazma", callback_data="carpay:bank")],
        [InlineKeyboardButton(text="💳 Karta", callback_data="carpay:card")],
        [InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")],
    ])


def car_tenants_list_keyboard(tenants: list, car_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=t.full_name, callback_data=f"car:select_tenant:{car_id}:{t.id}")]
        for t in tenants
    ]
    buttons.append([InlineKeyboardButton(text="➕ Yangi ijarachi", callback_data=f"car:tenant_add:{car_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"car:contract:{car_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def fuel_level_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🟢 100%", callback_data="fuel:100"),
            InlineKeyboardButton(text="🟢 75%", callback_data="fuel:75"),
        ],
        [
            InlineKeyboardButton(text="🟡 50%", callback_data="fuel:50"),
            InlineKeyboardButton(text="🟡 25%", callback_data="fuel:25"),
        ],
        [InlineKeyboardButton(text="🔴 Xoʻrak", callback_data="fuel:5")],
    ])
