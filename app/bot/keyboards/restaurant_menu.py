from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

ORDER_STATUS_LABELS: dict[str, str] = {
    "new": "🆕 Yangi",
    "cooking": "👨‍🍳 Tayyorlanmoqda",
    "ready": "✅ Tayyor",
    "paid": "💰 To'landi",
    "cancelled": "❌ Bekor",
}

ORDER_STATUS_NEXT: dict[str, str] = {
    "new": "cooking",
    "cooking": "ready",
}

PAYMENT_METHOD_LABELS: dict[str, str] = {
    "cash": "💵 Naqd",
    "card": "💳 Karta",
}


def restaurant_dashboard(unit_id: int, has_open_shift: bool) -> InlineKeyboardMarkup:
    shift_btn = (
        InlineKeyboardButton(text="💰 Smena (ochiq)", callback_data=f"rest:shift:{unit_id}")
        if has_open_shift
        else InlineKeyboardButton(text="💰 Smena ochish", callback_data=f"rest:shift:{unit_id}")
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🍽 Menyu", callback_data=f"rest:menu:{unit_id}"),
            InlineKeyboardButton(text="🧪 Ingredientlar", callback_data=f"rest:ing:{unit_id}"),
        ],
        [
            InlineKeyboardButton(text="📋 Buyurtmalar", callback_data=f"rest:orders:{unit_id}"),
            shift_btn,
        ],
        [InlineKeyboardButton(text="📈 Hisobot", callback_data=f"rest:report:{unit_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


def menu_list_keyboard(unit_id: int, items: list, back: str = "") -> InlineKeyboardMarkup:
    back = back or f"unit:dashboard:{unit_id}"
    buttons = []
    for item in items:
        avail = "✅" if item.is_available else "🔴"
        buttons.append([
            InlineKeyboardButton(
                text=f"{avail} {item.name} — {item.price:,}",
                callback_data=f"rest:item:view:{item.id}:{unit_id}",
            )
        ])
    buttons.append([InlineKeyboardButton(text="➕ Taom qo'shish", callback_data=f"rest:menu:add:{unit_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=back)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def menu_item_keyboard(item_id: int, unit_id: int, is_available: bool) -> InlineKeyboardMarkup:
    toggle_text = "🔴 O'chirish" if is_available else "✅ Yoqish"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=toggle_text, callback_data=f"rest:item:toggle:{item_id}:{unit_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"rest:menu:{unit_id}")],
    ])


def ingredients_keyboard(unit_id: int, ings: list) -> InlineKeyboardMarkup:
    buttons = []
    for ing in ings:
        low = " ⚠️" if ing.stock <= ing.min_stock else ""
        buttons.append([
            InlineKeyboardButton(
                text=f"{ing.name} — {ing.stock:.1f} {ing.unit}{low}",
                callback_data=f"rest:ing:view:{ing.id}:{unit_id}",
            )
        ])
    buttons.append([InlineKeyboardButton(text="➕ Ingredient qo'shish", callback_data=f"rest:ing:add:{unit_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{unit_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def ingredient_keyboard(ing_id: int, unit_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Kirim (zaxira+)", callback_data=f"rest:ing:stock:{ing_id}:{unit_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"rest:ing:{unit_id}")],
    ])


def active_orders_keyboard(unit_id: int, orders: list) -> InlineKeyboardMarkup:
    buttons = []
    for o in orders:
        status = ORDER_STATUS_LABELS.get(o.status, o.status)
        table = f"Stol {o.table_number}" if o.table_number else "Yetkazib berish"
        buttons.append([
            InlineKeyboardButton(
                text=f"#{o.id} {table} — {status}",
                callback_data=f"rest:order:view:{o.id}:{unit_id}",
            )
        ])
    buttons.append([InlineKeyboardButton(text="➕ Yangi buyurtma", callback_data=f"rest:order:new:{unit_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{unit_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def order_detail_keyboard(order_id: int, unit_id: int, status: str) -> InlineKeyboardMarkup:
    buttons = []
    next_status = ORDER_STATUS_NEXT.get(status)
    if next_status:
        next_label = ORDER_STATUS_LABELS[next_status]
        buttons.append([
            InlineKeyboardButton(
                text=f"➡️ {next_label}",
                callback_data=f"rest:order:next:{order_id}:{unit_id}",
            )
        ])
    if status == "ready":
        buttons.append([
            InlineKeyboardButton(text="💵 Naqd", callback_data=f"rest:order:paid:{order_id}:cash:{unit_id}"),
            InlineKeyboardButton(text="💳 Karta", callback_data=f"rest:order:paid:{order_id}:card:{unit_id}"),
        ])
    if status in ("new", "cooking", "ready"):
        buttons.append([
            InlineKeyboardButton(text="❌ Bekor qilish", callback_data=f"rest:order:cancel:{order_id}:{unit_id}")
        ])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"rest:orders:{unit_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def shift_keyboard(unit_id: int, shift_id: int | None) -> InlineKeyboardMarkup:
    if shift_id is None:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="▶️ Smena ochish", callback_data=f"rest:shift:open:{unit_id}")],
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{unit_id}")],
        ])
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏹ Smena yopish", callback_data=f"rest:shift:close:{shift_id}:{unit_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{unit_id}")],
    ])


def cart_keyboard(unit_id: int, has_items: bool) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    if has_items:
        buttons.append([
            InlineKeyboardButton(text="✅ Buyurtma berish", callback_data=f"rest:cart:done:{unit_id}")
        ])
    buttons.append([
        InlineKeyboardButton(text="❌ Bekor", callback_data=f"rest:orders:{unit_id}")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def menu_select_keyboard(unit_id: int, items: list, cart: dict) -> InlineKeyboardMarkup:
    """Menu items for order creation. cart = {item_id: qty}"""
    buttons = []
    for item in items:
        qty = cart.get(item.id, 0)
        qty_txt = f" ×{qty}" if qty else ""
        avail = "✅" if item.is_available else "🔴"
        buttons.append([
            InlineKeyboardButton(
                text=f"{avail} {item.name} {item.price:,}{qty_txt}",
                callback_data=f"rest:cart:add:{item.id}:{unit_id}",
            )
        ])
    has_items = bool(cart)
    if has_items:
        buttons.append([
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"rest:cart:done:{unit_id}"),
            InlineKeyboardButton(text="🗑 Tozalash", callback_data=f"rest:cart:clear:{unit_id}"),
        ])
    else:
        buttons.append([
            InlineKeyboardButton(text="❌ Bekor", callback_data=f"rest:orders:{unit_id}")
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def report_keyboard(unit_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Bugun", callback_data=f"rest:report:today:{unit_id}")],
        [InlineKeyboardButton(text="📆 Oylik", callback_data=f"rest:report:monthly:{unit_id}")],
        [InlineKeyboardButton(text="🍽 Rentabellik", callback_data=f"rest:report:profit:{unit_id}")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{unit_id}")],
    ])
