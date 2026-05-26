from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.shop_menu import inventory_menu, product_actions, unit_keyboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.shop_states import AddProductStates, SearchProductStates, StockInStates, StockOutStates
from app.db.models.user import User
from app.db.repositories.shop import get_product_repo
from app.services.shop_service import CreateProductDTO, ShopService
from app.services.notification_service import NotificationService
from app.core.config import settings
from app.core.constants import PAGE_SIZE
from app.utils.formatters import format_money
from app.utils.pagination import build_pagination, get_offset
from app.core.logger import logger

router = Router()


@router.callback_query(F.data.startswith("shop:inventory:"))
async def inventory_panel(callback: CallbackQuery) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📦 <b>Inventar boshqaruvi</b>",
        reply_markup=inventory_menu(shop_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:products:"))
async def list_products(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    shop_id, page = int(parts[2]), int(parts[3])

    repo = get_product_repo(session)
    total = await repo.count_by_shop(shop_id)
    products = await repo.get_paginated_by_shop(shop_id, get_offset(page), PAGE_SIZE)

    if not products:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "📦 Mahsulotlar yo'q.\n\n➕ Yangi mahsulot qo'shing.",
            reply_markup=inventory_menu(shop_id),
        )
        await callback.answer()
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for p in products:
        stock_icon = "⚠️" if p.stock <= p.min_stock else "✅"
        buttons.append([
            InlineKeyboardButton(
                text=f"{stock_icon} {p.name} — {p.stock} {p.unit}",
                callback_data=f"shop:product_view:{p.id}:{shop_id}",
            )
        ])

    pagination = build_pagination(page, total, f"shop:products:{shop_id}:")
    if pagination:
        buttons.append(pagination)
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"shop:inventory:{shop_id}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📦 <b>Mahsulotlar</b> ({total} ta)\n⚠️ = minimal zaxiraga yetgan",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:product_view:"))
async def view_product(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    product_id, shop_id = int(parts[2]), int(parts[3])

    repo = get_product_repo(session)
    p = await repo.get_by_id(product_id)
    if not p:
        await callback.answer("Mahsulot topilmadi", show_alert=True)
        return

    stock_status = "⚠️ Kam!" if p.stock <= p.min_stock else "✅ Normal"
    text = (
        f"📦 <b>{p.name}</b>\n\n"
        f"🏷️ Kategoriya: {p.category}\n"
        f"📏 O'lchov: {p.unit}\n"
        f"SKU: {p.sku or '—'}\n\n"
        f"💰 Sotish narxi: {format_money(p.price_sell)}\n"
        f"💵 Sotib olish: {format_money(p.price_buy)}\n"
        f"📈 Foyda: {format_money(p.price_sell - p.price_buy)}\n\n"
        f"📊 Zaxira: {p.stock} {p.unit} {stock_status}\n"
        f"⚠️ Minimal: {p.min_stock} {p.unit}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=product_actions(product_id, shop_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:low_stock:"))
async def low_stock_list(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    repo = get_product_repo(session)
    products = await repo.get_low_stock(shop_id)

    if not products:
        await callback.answer("Barcha mahsulotlar yetarli!", show_alert=True)
        return

    lines = ["⚠️ <b>Kam zaxira mahsulotlar:</b>\n"]
    for p in products:
        lines.append(f"• {p.name}: {p.stock}/{p.min_stock} {p.unit}")
    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"shop:inventory:{shop_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:search:"))
async def search_start(callback: CallbackQuery, state: FSMContext) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(shop_id=shop_id)
    await state.set_state(SearchProductStates.waiting_query)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🔍 Mahsulot nomini, SKU yoki kategoriyasini kiriting:",
        reply_markup=back_keyboard(f"shop:inventory:{shop_id}"),
    )
    await callback.answer()


@router.message(SearchProductStates.waiting_query, F.text)
async def search_products(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    shop_id = data["shop_id"]
    query = message.text.strip()  # type: ignore[union-attr]
    await state.clear()

    repo = get_product_repo(session)
    products = await repo.search(shop_id, query)

    if not products:
        await message.answer(
            f"🔍 <b>'{query}'</b> bo'yicha hech narsa topilmadi.",
            reply_markup=back_keyboard(f"shop:inventory:{shop_id}"),
        )
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for p in products[:20]:
        stock_icon = "⚠️" if p.stock <= p.min_stock else "✅"
        buttons.append([InlineKeyboardButton(
            text=f"{stock_icon} {p.name} — {p.stock} {p.unit}",
            callback_data=f"shop:product_view:{p.id}:{shop_id}",
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"shop:inventory:{shop_id}")])

    await message.answer(
        f"🔍 <b>'{query}'</b> — {len(products)} ta natija:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


# ─── MAHSULOT QO'SHISH ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("shop:product_add:"))
async def start_add_product(callback: CallbackQuery, state: FSMContext) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(shop_id=shop_id)
    await state.set_state(AddProductStates.waiting_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "➕ <b>Yangi mahsulot qo'shish</b>\n\nMahsulot nomini kiriting:",
        reply_markup=back_keyboard(f"shop:inventory:{shop_id}"),
    )
    await callback.answer()


@router.message(AddProductStates.waiting_name, F.text)
async def got_product_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddProductStates.waiting_category)
    await message.answer("🏷️ Kategoriyasini kiriting (masalan: Oziq-ovqat, Elektronika):")


@router.message(AddProductStates.waiting_category, F.text)
async def got_category(message: Message, state: FSMContext) -> None:
    await state.update_data(category=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddProductStates.waiting_unit)
    await message.answer("📏 O'lchov birligini tanlang:", reply_markup=unit_keyboard())


@router.callback_query(F.data.startswith("unit_type:"), AddProductStates.waiting_unit)
async def got_unit(callback: CallbackQuery, state: FSMContext) -> None:
    unit = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(unit=unit)
    await state.set_state(AddProductStates.waiting_price_sell)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ O'lchov: {unit}\n\n💰 Sotish narxini kiriting (so'mda):"
    )
    await callback.answer()


@router.message(AddProductStates.waiting_price_sell, F.text)
async def got_price_sell(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(price_sell=int(txt))
    await state.set_state(AddProductStates.waiting_price_buy)
    await message.answer("💵 Sotib olish narxini kiriting (so'mda):")


@router.message(AddProductStates.waiting_price_buy, F.text)
async def got_price_buy(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(price_buy=int(txt))
    await state.set_state(AddProductStates.waiting_min_stock)
    await message.answer(
        "⚠️ Minimal zaxira miqdorini kiriting (shundan kam bo'lsa ogohlantirish):",
        reply_markup=skip_keyboard("skip_min_stock"),
    )


@router.callback_query(F.data == "skip_min_stock", AddProductStates.waiting_min_stock)
async def skip_min_stock(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(min_stock=0)
    await state.set_state(AddProductStates.waiting_sku)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "SKU / Artikul kiriting (ixtiyoriy):",
        reply_markup=skip_keyboard("skip_sku"),
    )
    await callback.answer()


@router.message(AddProductStates.waiting_min_stock, F.text)
async def got_min_stock(message: Message, state: FSMContext) -> None:
    txt = message.text.strip()  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(min_stock=int(txt))
    await state.set_state(AddProductStates.waiting_sku)
    await message.answer("SKU / Artikul kiriting (ixtiyoriy):", reply_markup=skip_keyboard("skip_sku"))


@router.callback_query(F.data == "skip_sku", AddProductStates.waiting_sku)
async def skip_sku(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(sku=None)
    await _show_product_confirm(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddProductStates.waiting_sku, F.text)
async def got_sku(message: Message, state: FSMContext) -> None:
    await state.update_data(sku=message.text.strip())  # type: ignore[union-attr]
    await _show_product_confirm(message, state)


async def _show_product_confirm(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddProductStates.confirm)
    text = (
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"📦 Nomi: {data['name']}\n"
        f"🏷️ Kategoriya: {data['category']}\n"
        f"📏 O'lchov: {data['unit']}\n"
        f"SKU: {data.get('sku') or '—'}\n\n"
        f"💰 Sotish: {format_money(data['price_sell'])}\n"
        f"💵 Xarid: {format_money(data['price_buy'])}\n"
        f"📈 Foyda: {format_money(data['price_sell'] - data['price_buy'])}\n"
        f"⚠️ Minimal zaxira: {data['min_stock']}"
    )
    await message.answer(text, reply_markup=confirm_keyboard("product:confirm_add"))


@router.callback_query(F.data == "product:confirm_add", AddProductStates.confirm)
async def confirm_add_product(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    svc = ShopService(session)
    product = await svc.create_product(CreateProductDTO(**data))
    await state.clear()
    logger.info("product_created", product_id=product.id, shop_id=product.shop_id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>{product.name}</b> mahsulot qo'shildi!",
        reply_markup=back_keyboard(f"shop:inventory:{product.shop_id}"),
    )
    await callback.answer()


# ─── KIRIM / CHIQIM ──────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("shop:stock_in:"))
async def stock_in_start(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await _pick_product(callback, state, session, shop_id, "in")


@router.callback_query(F.data.startswith("shop:stock_out:"))
async def stock_out_start(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await _pick_product(callback, state, session, shop_id, "out")


@router.callback_query(F.data.startswith("shop:stock_in_product:"))
async def stock_in_from_product(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    shop_id, product_id = int(parts[2]), int(parts[3])
    await state.update_data(shop_id=shop_id, product_id=product_id, direction="in")
    await state.set_state(StockInStates.waiting_qty)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📥 Kirim miqdorini kiriting:",
        reply_markup=back_keyboard(f"shop:product_view:{product_id}:{shop_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:stock_out_product:"))
async def stock_out_from_product(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    shop_id, product_id = int(parts[2]), int(parts[3])
    await state.update_data(shop_id=shop_id, product_id=product_id, direction="out")
    await state.set_state(StockOutStates.waiting_qty)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📤 Chiqim miqdorini kiriting:",
        reply_markup=back_keyboard(f"shop:product_view:{product_id}:{shop_id}"),
    )
    await callback.answer()


async def _pick_product(callback: CallbackQuery, state: FSMContext, session: AsyncSession, shop_id: int, direction: str) -> None:
    repo = get_product_repo(session)
    products = await repo.get_by_shop(shop_id)
    if not products:
        await callback.answer("Mahsulotlar yo'q. Avval qo'shing.", show_alert=True)
        return

    buttons = [
        [InlineKeyboardButton(text=f"{p.name} ({p.stock} {p.unit})", callback_data=f"stock_pick:{direction}:{shop_id}:{p.id}")]
        for p in products[:20]
    ]
    buttons.append([InlineKeyboardButton(text="❌ Bekor", callback_data=f"shop:inventory:{shop_id}")])
    action = "📥 Kirim" if direction == "in" else "📤 Chiqim"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"{action} — mahsulotni tanlang:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("stock_pick:"))
async def stock_pick_product(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    direction, shop_id, product_id = parts[1], int(parts[2]), int(parts[3])
    await state.update_data(shop_id=shop_id, product_id=product_id, direction=direction)
    target_state = StockInStates.waiting_qty if direction == "in" else StockOutStates.waiting_qty
    await state.set_state(target_state)
    icon = "📥" if direction == "in" else "📤"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"{icon} Miqdorni kiriting:",
        reply_markup=back_keyboard(f"shop:inventory:{shop_id}"),
    )
    await callback.answer()


@router.message(StockInStates.waiting_qty, F.text)
@router.message(StockOutStates.waiting_qty, F.text)
async def got_stock_qty(message: Message, state: FSMContext) -> None:
    txt = message.text.strip()  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat son kiriting.")
        return
    await state.update_data(qty=int(txt))
    data = await state.get_data()
    target_state = StockInStates.waiting_reason if data["direction"] == "in" else StockOutStates.waiting_reason
    await state.set_state(target_state)
    await message.answer("📝 Sabab/izoh kiriting:")


@router.message(StockInStates.waiting_reason, F.text)
@router.message(StockOutStates.waiting_reason, F.text)
async def got_stock_reason(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    reason = message.text.strip()  # type: ignore[union-attr]
    data = await state.get_data()
    shop_id = data["shop_id"]
    product_id = data["product_id"]
    qty = data["qty"]
    direction = data["direction"]

    svc = ShopService(session)
    repo = get_product_repo(session)
    product = await repo.get_by_id(product_id)

    if direction == "out" and product and product.stock < qty:
        await message.answer(f"❌ Zaxirada yetarli emas: {product.stock} {product.unit}")
        return

    if direction == "in":
        updated = await svc.add_stock(product_id, qty, reason, user.id)
    else:
        updated = await svc.remove_stock(product_id, qty, reason, user.id)

    await state.clear()

    icon = "📥" if direction == "in" else "📤"
    await message.answer(
        f"{icon} <b>Bajarildi!</b>\n\n"
        f"📦 {updated.name}\n"
        f"Yangi zaxira: {updated.stock} {updated.unit}",
        reply_markup=back_keyboard(f"shop:inventory:{shop_id}"),
    )

    # Minimal zaxira tekshirish
    if updated.stock <= updated.min_stock:
        notif = NotificationService(message.bot)  # type: ignore[arg-type]
        from app.db.repositories.business import get_business_repo
        from app.db.repositories.business import get_access_repo
        access_repo = get_access_repo(session)
        manager_units = await access_repo.get_unit_users(shop_id)
        manager_ids = [m.user.telegram_id for m in manager_units if m.user.telegram_id]

        alert = (
            f"⚠️ <b>Kam zaxira!</b>\n\n"
            f"📦 {updated.name}: {updated.stock}/{updated.min_stock} {updated.unit}"
        )
        await notif.send(settings.owner_telegram_id, alert)
        for mid in manager_ids:
            await notif.send(mid, alert)


@router.callback_query(F.data.startswith("shop:product_archive:"))
async def archive_product(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    product_id, shop_id = int(parts[2]), int(parts[3])
    repo = get_product_repo(session)
    await repo.update(product_id, is_active=False)
    await callback.answer("📦 Mahsulot arxivlandi", show_alert=True)
    total = await repo.count_by_shop(shop_id)
    products = await repo.get_paginated_by_shop(shop_id, 0, PAGE_SIZE)
    buttons: list[InlineKeyboardButton] = []
    rows: list[list[InlineKeyboardButton]] = []
    for p in products:
        stock_icon = "⚠️" if p.stock <= p.min_stock else "✅"
        rows.append([InlineKeyboardButton(
            text=f"{stock_icon} {p.name} — {p.stock} {p.unit}",
            callback_data=f"shop:product_view:{p.id}:{shop_id}",
        )])
    from app.bot.keyboards.shop_menu import inventory_menu
    from app.utils.pagination import build_pagination
    pagination = build_pagination(0, total, f"shop:products:{shop_id}:")
    if pagination:
        rows.append(pagination)
    rows.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"shop:inventory:{shop_id}")])
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📦 <b>Mahsulotlar</b> ({total} ta)\n⚠️ = minimal zaxiraga yetgan",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
