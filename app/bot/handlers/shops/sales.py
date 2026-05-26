from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.shop_menu import payment_keyboard, shift_menu
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard
from app.bot.states.shop_states import CancelSaleStates, CloseShiftStates, NewSaleStates, OpenShiftStates
from app.db.models.user import User
from app.db.repositories.shop import get_product_repo, get_sale_repo, get_shift_repo
from app.services.notification_service import NotificationService
from app.services.shop_service import CreateSaleDTO, SaleItemDTO, ShopService
from app.core.config import settings
from app.utils.formatters import format_datetime, format_money
from app.core.logger import logger

router = Router()

# Savdo sessiyasi: user_id → tanlangan mahsulotlar
_sale_cart: dict[int, dict[int, int]] = {}  # user_id → {product_id: qty}


# ─── SMENA ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("shop:shift:"))
async def shift_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    shift_repo = get_shift_repo(session)
    open_shift = await shift_repo.get_open_shift(shop_id)

    if open_shift:
        sale_repo = get_sale_repo(session)
        sales = await sale_repo.get_by_shift(open_shift.id)
        revenue = sum(s.total for s in sales)
        text = (
            f"📋 <b>Ochiq smena</b>\n\n"
            f"🕐 Boshlangan: {format_datetime(open_shift.opened_at)}\n"
            f"💰 Boshlang'ich naqd: {format_money(open_shift.opening_cash)}\n"
            f"📊 Savdolar: {len(sales)} ta\n"
            f"💵 Tushum: {format_money(revenue)}"
        )
    else:
        text = "📋 <b>Smena</b>\n\nHozirda ochiq smena yo'q."

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=shift_menu(shop_id, has_open_shift=open_shift is not None),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:shift_open:"))
async def start_open_shift(callback: CallbackQuery, state: FSMContext) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(shop_id=shop_id)
    await state.set_state(OpenShiftStates.waiting_cash)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🔓 <b>Smena ochish</b>\n\nBoshlang'ich naqd pul miqdorini kiriting:",
        reply_markup=back_keyboard(f"shop:shift:{shop_id}"),
    )
    await callback.answer()


@router.message(OpenShiftStates.waiting_cash, F.text)
async def open_shift(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return

    data = await state.get_data()
    shop_id = data["shop_id"]
    svc = ShopService(session)

    try:
        shift = await svc.open_shift(shop_id, user.id, int(txt))
        await state.clear()
        logger.info("shift_opened", shift_id=shift.id, shop_id=shop_id)
        await message.answer(
            f"✅ <b>Smena ochildi!</b>\n\n"
            f"🕐 {format_datetime(shift.opened_at)}\n"
            f"💰 Boshlang'ich naqd: {format_money(shift.opening_cash)}",
            reply_markup=back_keyboard(f"shop:shift:{shop_id}"),
        )
    except ValueError as e:
        await message.answer(f"❌ {e}")


@router.callback_query(F.data.startswith("shop:shift_close:"))
async def start_close_shift(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    shift_repo = get_shift_repo(session)
    open_shift = await shift_repo.get_open_shift(shop_id)
    if not open_shift:
        await callback.answer("Ochiq smena topilmadi", show_alert=True)
        return

    await state.update_data(shop_id=shop_id, shift_id=open_shift.id)
    await state.set_state(CloseShiftStates.waiting_cash)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🔒 <b>Smenani yopish</b>\n\nKassadagi faktik naqd pul miqdorini kiriting:",
        reply_markup=back_keyboard(f"shop:shift:{shop_id}"),
    )
    await callback.answer()


@router.message(CloseShiftStates.waiting_cash, F.text)
async def close_shift(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return

    data = await state.get_data()
    shop_id, shift_id = data["shop_id"], data["shift_id"]
    closing_cash = int(txt)
    await state.update_data(closing_cash=closing_cash)
    await state.set_state(CloseShiftStates.confirm)

    sale_repo = get_sale_repo(session)
    shift_repo = get_shift_repo(session)
    shift = await shift_repo.get_by_id(shift_id)
    sales = await sale_repo.get_by_shift(shift_id)
    revenue = sum(s.total for s in sales)
    cash_sales = sum(s.total for s in sales if s.payment_method == "cash")
    expected = (shift.opening_cash if shift else 0) + cash_sales
    diff = closing_cash - expected

    diff_icon = "✅" if abs(diff) <= 50_000 else "⚠️" if abs(diff) <= 200_000 else "🔴"
    text = (
        f"🔒 <b>Smenani yopish — tasdiqlash</b>\n\n"
        f"📊 Savdolar: {len(sales)} ta\n"
        f"💵 Jami tushum: {format_money(revenue)}\n"
        f"💰 Kutilgan naqd: {format_money(expected)}\n"
        f"💰 Faktik naqd: {format_money(closing_cash)}\n"
        f"{diff_icon} Farq: {format_money(abs(diff))} {'kam' if diff < 0 else 'ko\'p'}"
    )
    await message.answer(text, reply_markup=confirm_keyboard("shift:confirm_close"))


@router.callback_query(F.data == "shift:confirm_close", CloseShiftStates.confirm)
async def confirm_close_shift(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    shop_id, shift_id, closing_cash = data["shop_id"], data["shift_id"], data["closing_cash"]

    svc = ShopService(session)
    shift = await svc.close_shift(shift_id, user.id, closing_cash)
    await state.clear()
    logger.info("shift_closed", shift_id=shift_id)

    # Kassa farqi katta bo'lsa OWNER + MANAGER ga xabar
    if shift.cash_diff and abs(shift.cash_diff) > 50_000:
        notif = NotificationService(callback.bot)  # type: ignore[arg-type]
        from app.db.repositories.business import get_access_repo
        access_repo = get_access_repo(session)
        managers = await access_repo.get_unit_users(shop_id)
        manager_ids = [m.user.telegram_id for m in managers if m.user.telegram_id]

        alert = (
            f"🔴 <b>Kassa farqi katta!</b>\n\n"
            f"💰 Farq: {format_money(abs(shift.cash_diff))} so'm\n"
            f"Smena #{shift_id} yopildi."
        )
        await notif.send(settings.owner_telegram_id, alert)
        for mid in manager_ids:
            await notif.send(mid, alert)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Smena yopildi!</b>\n\n"
        f"💰 Kassa farqi: {format_money(abs(shift.cash_diff or 0))}",
        reply_markup=back_keyboard(f"shop:shift:{shop_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:shift_sales:"))
async def shift_sales_list(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    shift_repo = get_shift_repo(session)
    open_shift = await shift_repo.get_open_shift(shop_id)
    if not open_shift:
        await callback.answer("Ochiq smena topilmadi", show_alert=True)
        return

    sale_repo = get_sale_repo(session)
    sales = await sale_repo.get_by_shift(open_shift.id)

    if not sales:
        await callback.answer("Hali savdo yo'q", show_alert=True)
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for s in sales[:15]:
        pm = {"cash": "💵", "card": "💳", "credit": "📅"}.get(s.payment_method, "💰")
        buttons.append([
            InlineKeyboardButton(
                text=f"{pm} {format_money(s.total)} — {format_datetime(s.created_at)[-5:]}",
                callback_data=f"shop:sale_view:{s.id}:{shop_id}",
            )
        ])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"shop:shift:{shop_id}")])

    revenue = sum(s.total for s in sales)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📋 <b>Bugungi savdolar</b>\n\nJami: {len(sales)} ta | {format_money(revenue)}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


# ─── YANGI SAVDO ─────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("shop:sale_new:"))
async def start_new_sale(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]

    shift_repo = get_shift_repo(session)
    open_shift = await shift_repo.get_open_shift(shop_id)
    if not open_shift:
        await callback.answer("❌ Avval smenani oching!", show_alert=True)
        return

    _sale_cart[user.id] = {}
    await state.update_data(shop_id=shop_id, shift_id=open_shift.id)
    await state.set_state(NewSaleStates.selecting_products)
    await _show_sale_products(callback, session, shop_id, user.id)


async def _show_sale_products(callback: CallbackQuery, session: AsyncSession, shop_id: int, user_id: int) -> None:
    repo = get_product_repo(session)
    products = await repo.get_by_shop(shop_id)
    cart = _sale_cart.get(user_id, {})

    buttons: list[list[InlineKeyboardButton]] = []
    for p in products[:20]:
        in_cart = cart.get(p.id, 0)
        prefix = f"[{in_cart}] " if in_cart else ""
        buttons.append([
            InlineKeyboardButton(
                text=f"{prefix}{p.name} — {format_money(p.price_sell)} ({p.stock} {p.unit})",
                callback_data=f"sale:add:{p.id}",
            )
        ])

    total = sum(
        next((p.price_sell for p in products if p.id == pid), 0) * qty
        for pid, qty in cart.items()
    )
    cart_txt = f"🛒 Savat: {len(cart)} mahsulot | {format_money(total)}" if cart else "🛒 Savat bo'sh"

    buttons.append([
        InlineKeyboardButton(text=cart_txt, callback_data="sale:view_cart"),
    ])
    if cart:
        buttons.append([InlineKeyboardButton(text="✅ To'lovga o'tish", callback_data="sale:checkout")])
    buttons.append([InlineKeyboardButton(text="❌ Bekor", callback_data=f"unit:dashboard:{shop_id}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "💰 <b>Yangi savdo</b>\n\nMahsulotlarni tanlang:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sale:add:"), NewSaleStates.selecting_products)
async def sale_add_product(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    product_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(adding_product_id=product_id)
    await state.set_state(NewSaleStates.waiting_qty)

    repo = get_product_repo(session)
    product = await repo.get_by_id(product_id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📦 <b>{product.name if product else '?'}</b>\nMiqdorni kiriting:"
    )
    await callback.answer()


@router.message(NewSaleStates.waiting_qty, F.text)
async def sale_got_qty(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    txt = message.text.strip()  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat son kiriting.")
        return

    data = await state.get_data()
    product_id = data["adding_product_id"]
    shop_id = data["shop_id"]
    qty = int(txt)

    repo = get_product_repo(session)
    product = await repo.get_by_id(product_id)
    if product and product.stock < qty:
        await message.answer(f"❌ Zaxirada faqat {product.stock} {product.unit} bor.")
        return

    cart = _sale_cart.setdefault(user.id, {})
    cart[product_id] = cart.get(product_id, 0) + qty
    await state.set_state(NewSaleStates.selecting_products)

    # Inline keyboard yangilash uchun yolg'on callback
    from aiogram.types import Update
    await message.answer(
        f"✅ {product.name if product else '?'} — {qty} {product.unit if product else ''} qo'shildi.\n"
        "Davom etish uchun mahsulot tanlang:",
    )


@router.callback_query(F.data == "sale:checkout", NewSaleStates.selecting_products)
async def sale_checkout(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    shop_id = data["shop_id"]
    cart = _sale_cart.get(user.id, {})
    if not cart:
        await callback.answer("Savat bo'sh!", show_alert=True)
        return

    await state.set_state(NewSaleStates.selecting_payment)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "💳 <b>To'lov usulini tanlang:</b>",
        reply_markup=payment_keyboard(shop_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sale:pay:"), NewSaleStates.selecting_payment)
async def sale_payment(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    payment_method = callback.data.split(":")[2]  # type: ignore[union-attr]
    data = await state.get_data()
    shop_id, shift_id = data["shop_id"], data["shift_id"]
    cart = _sale_cart.get(user.id, {})

    svc = ShopService(session)
    repo = get_product_repo(session)

    lines = []
    total = 0
    for product_id, qty in cart.items():
        p = await repo.get_by_id(product_id)
        if p:
            subtotal = p.price_sell * qty
            total += subtotal
            lines.append(f"• {p.name} × {qty} = {format_money(subtotal)}")

    pm_labels = {"cash": "💵 Naqd", "card": "💳 Karta", "credit": "📅 Muddatli"}
    text = (
        f"✅ <b>Savdo tasdiqlash</b>\n\n"
        + "\n".join(lines)
        + f"\n\n💰 Jami: {format_money(total)}\n"
        f"💳 To'lov: {pm_labels.get(payment_method, payment_method)}"
    )
    await state.update_data(payment_method=payment_method)
    await state.set_state(NewSaleStates.confirm)
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=confirm_keyboard("sale:confirm")
    )
    await callback.answer()


@router.callback_query(F.data == "sale:confirm", NewSaleStates.confirm)
async def confirm_sale(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    shop_id, shift_id = data["shop_id"], data["shift_id"]
    cart = _sale_cart.pop(user.id, {})

    svc = ShopService(session)
    try:
        sale = await svc.create_sale(CreateSaleDTO(
            shop_id=shop_id,
            shift_id=shift_id,
            payment_method=data["payment_method"],
            created_by=user.id,
            items=[SaleItemDTO(product_id=pid, qty=qty) for pid, qty in cart.items()],
        ))
        await state.clear()
        logger.info("sale_created", sale_id=sale.id, total=sale.total)

        await callback.message.edit_text(  # type: ignore[union-attr]
            f"✅ <b>Savdo #{sale.id} yaratildi!</b>\n\n"
            f"💰 Jami: {format_money(sale.total)}",
            reply_markup=back_keyboard(f"unit:dashboard:{shop_id}"),
        )

        # Kam zaxira tekshirish
        repo = get_product_repo(session)
        for pid in cart:
            p = await repo.get_by_id(pid)
            if p and p.stock <= p.min_stock:
                notif = NotificationService(callback.bot)  # type: ignore[arg-type]
                alert = f"⚠️ Kam zaxira: {p.name} — {p.stock}/{p.min_stock} {p.unit}"
                await notif.send(settings.owner_telegram_id, alert)

        await callback.answer()

    except ValueError as e:
        await callback.answer(f"❌ {e}", show_alert=True)


@router.callback_query(F.data.startswith("shop:sale_view:"))
async def view_sale(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    sale_id, shop_id = int(parts[2]), int(parts[3])

    repo = get_sale_repo(session)
    sale = await repo.get_by_id(sale_id)
    if not sale:
        await callback.answer("Savdo topilmadi", show_alert=True)
        return

    from sqlalchemy import select
    from app.db.models.shop import SaleItem
    stmt = select(SaleItem).where(SaleItem.sale_id == sale_id)
    result = await session.execute(stmt)
    items = list(result.scalars().all())

    lines = []
    for item in items:
        repo2 = get_product_repo(session)
        p = await repo2.get_by_id(item.product_id)
        pname = p.name if p else f"#{item.product_id}"
        lines.append(f"• {pname} × {item.qty} = {format_money(item.price_at_sale * item.qty)}")

    status = "🚫 Bekor" if sale.is_cancelled else "✅ Faol"
    pm = {"cash": "💵 Naqd", "card": "💳 Karta", "credit": "📅 Muddatli"}.get(sale.payment_method, "")
    text = (
        f"🧾 <b>Savdo #{sale.id}</b>\n\n"
        + "\n".join(lines)
        + f"\n\n💰 Jami: {format_money(sale.total)}\n"
        f"💳 To'lov: {pm}\n"
        f"📅 Vaqt: {format_datetime(sale.created_at)}\n"
        f"Holat: {status}"
    )

    buttons: list[list[InlineKeyboardButton]] = []
    if not sale.is_cancelled:
        buttons.append([InlineKeyboardButton(text="🚫 Bekor qilish", callback_data=f"sale:cancel_start:{sale_id}:{shop_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"shop:shift_sales:{shop_id}")])

    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))  # type: ignore[union-attr]
    await callback.answer()


@router.callback_query(F.data.startswith("sale:cancel_start:"))
async def start_cancel_sale(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    sale_id, shop_id = int(parts[2]), int(parts[3])
    await state.update_data(sale_id=sale_id, shop_id=shop_id)
    await state.set_state(CancelSaleStates.waiting_reason)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🚫 <b>Savdoni bekor qilish</b>\n\nSababini kiriting:",
        reply_markup=back_keyboard(f"shop:sale_view:{sale_id}:{shop_id}"),
    )
    await callback.answer()


@router.message(CancelSaleStates.waiting_reason, F.text)
async def cancel_sale_reason(message: Message, state: FSMContext, session: AsyncSession, user: User) -> None:
    reason = message.text.strip()  # type: ignore[union-attr]
    data = await state.get_data()
    sale_id, shop_id = data["sale_id"], data["shop_id"]

    svc = ShopService(session)
    await svc.cancel_sale(sale_id, reason, user.id)
    await state.clear()
    logger.info("sale_cancelled", sale_id=sale_id, reason=reason)

    notif = NotificationService(message.bot)  # type: ignore[arg-type]
    await notif.send(
        settings.owner_telegram_id,
        f"🚫 <b>Savdo #{sale_id} bekor qilindi!</b>\n\n"
        f"👤 {user.full_name}\n"
        f"📝 Sabab: {reason}",
    )

    await message.answer(
        f"✅ Savdo #{sale_id} bekor qilindi. Zaxira qaytarildi.",
        reply_markup=back_keyboard(f"unit:dashboard:{shop_id}"),
    )
