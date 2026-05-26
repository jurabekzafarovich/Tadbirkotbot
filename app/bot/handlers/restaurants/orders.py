from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.owner_menu import back_keyboard
from app.bot.keyboards.restaurant_menu import (
    ORDER_STATUS_LABELS, active_orders_keyboard, menu_select_keyboard, order_detail_keyboard,
)
from app.bot.states.restaurant_states import CancelOrderStates, NewOrderStates
from app.services.restaurant_service import RestaurantService
from app.utils.formatters import format_money

router = Router()


def _cart_summary(cart: dict, items_map: dict) -> str:
    if not cart:
        return "Savat bo'sh"
    lines = []
    total = 0
    for item_id, qty in cart.items():
        item = items_map.get(item_id)
        if item:
            subtotal = qty * item.price
            total += subtotal
            lines.append(f"  • {item.name} × {qty} = {format_money(subtotal)}")
    lines.append(f"\n💰 Jami: {format_money(total)}")
    return "\n".join(lines)


@router.callback_query(F.data.startswith("rest:orders:"))
async def show_orders(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    orders = await svc.get_active_orders(unit_id)
    text = f"📋 <b>Faol buyurtmalar</b> ({len(orders)} ta)"
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=active_orders_keyboard(unit_id, orders),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:order:new:"))
async def start_new_order(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    shift = await svc.get_open_shift(unit_id)
    if shift is None:
        await callback.answer("⚠️ Avval smena oching!", show_alert=True)
        return
    await state.update_data(restaurant_id=unit_id, shift_id=shift.id, cart={})
    await state.set_state(NewOrderStates.selecting_table)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📋 <b>Yangi buyurtma</b>\n\nStol raqamini kiriting (yoki 0 — yetkazib berish):",
        reply_markup=back_keyboard(f"rest:orders:{unit_id}"),
    )
    await callback.answer()


@router.message(NewOrderStates.selecting_table, F.text)
async def got_table_number(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        table = int(message.text.strip())  # type: ignore[union-attr]
        if table < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Stol raqamini kiriting (0 — yetkazib berish).")
        return
    data = await state.get_data()
    await state.update_data(table_number=table if table > 0 else None)
    await state.set_state(NewOrderStates.selecting_items)
    svc = RestaurantService(session)
    items = await svc.get_menu(data["restaurant_id"], available_only=True)
    if not items:
        await message.answer("❌ Menyuda taomlar yo'q. Avval menyu to'ldiring.")
        await state.clear()
        return
    items_map = {it.id: it for it in items}
    await state.update_data(items_map_ids=[it.id for it in items])
    cart = {}
    table_txt = f"Stol {table}" if table > 0 else "Yetkazib berish"
    await message.answer(
        f"🍽 <b>Taom tanlang</b> ({table_txt})\n\n{_cart_summary(cart, items_map)}",
        reply_markup=menu_select_keyboard(data["restaurant_id"], items, cart),
    )


@router.callback_query(F.data.startswith("rest:cart:add:"), NewOrderStates.selecting_items)
async def add_to_cart(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    item_id = int(parts[3])
    unit_id = int(parts[4])
    data = await state.get_data()
    cart: dict = dict(data.get("cart", {}))
    cart[item_id] = cart.get(item_id, 0) + 1
    await state.update_data(cart=cart)
    svc = RestaurantService(session)
    items = await svc.get_menu(unit_id, available_only=True)
    items_map = {it.id: it for it in items}
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🍽 <b>Taom tanlang</b>\n\n{_cart_summary(cart, items_map)}",
        reply_markup=menu_select_keyboard(unit_id, items, cart),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:cart:clear:"), NewOrderStates.selecting_items)
async def clear_cart(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    await state.update_data(cart={})
    svc = RestaurantService(session)
    items = await svc.get_menu(unit_id, available_only=True)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🍽 <b>Taom tanlang</b>\n\nSavat tozalandi.",
        reply_markup=menu_select_keyboard(unit_id, items, {}),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:cart:done:"), NewOrderStates.selecting_items)
async def confirm_order(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    data = await state.get_data()
    cart: dict = data.get("cart", {})
    if not cart:
        await callback.answer("⚠️ Savat bo'sh!", show_alert=True)
        return
    svc = RestaurantService(session)
    items_objs = await svc.get_menu(unit_id, available_only=True)
    items_map = {it.id: it for it in items_objs}

    order = await svc.create_order(
        restaurant_id=unit_id,
        shift_id=data["shift_id"],
        table_number=data.get("table_number"),
        created_by=callback.from_user.id,  # type: ignore[union-attr]
    )
    items_payload = [
        {"menu_item_id": iid, "qty": qty, "price": items_map[iid].price}
        for iid, qty in cart.items()
        if iid in items_map
    ]
    await svc.finalize_order_items(order.id, items_payload)
    await state.clear()

    total = sum(it["qty"] * it["price"] for it in items_payload)
    table_txt = f"Stol {data['table_number']}" if data.get("table_number") else "Yetkazib berish"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Buyurtma #{order.id} qabul qilindi!</b>\n\n"
        f"📍 {table_txt}\n"
        f"💰 Jami: {format_money(total)}\n\n"
        f"{_cart_summary(cart, items_map)}",
        reply_markup=back_keyboard(f"rest:orders:{unit_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:order:view:"))
async def view_order(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    order_id = int(parts[3])
    unit_id = int(parts[4])
    svc = RestaurantService(session)
    order = await svc.get_order(order_id)
    if order is None:
        await callback.answer("Topilmadi", show_alert=True)
        return
    status_label = ORDER_STATUS_LABELS.get(order.status, order.status)
    table_txt = f"Stol {order.table_number}" if order.table_number else "Yetkazib berish"
    lines = [f"📋 <b>Buyurtma #{order.id}</b>", f"📍 {table_txt}", f"🔘 {status_label}", ""]
    for it in order.items:
        lines.append(f"  • {it.menu_item.name} × {it.qty} = {format_money(it.qty * it.price_at_order)}")
    lines.append(f"\n💰 Jami: {format_money(order.total)}")
    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=order_detail_keyboard(order_id, unit_id, order.status),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:order:next:"))
async def advance_order_status(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    order_id = int(parts[3])
    unit_id = int(parts[4])
    svc = RestaurantService(session)
    order = await svc.get_order(order_id)
    if order is None:
        await callback.answer("Topilmadi", show_alert=True)
        return
    next_map = {"new": "cooking", "cooking": "ready"}
    next_status = next_map.get(order.status)
    if not next_status:
        await callback.answer("Holat o'zgartirib bo'lmaydi", show_alert=True)
        return
    await svc.update_order_status(order_id, next_status)
    label = ORDER_STATUS_LABELS[next_status]
    await callback.answer(f"✅ {label}", show_alert=True)
    await view_order(callback, session)


@router.callback_query(F.data.startswith("rest:order:paid:"))
async def mark_order_paid(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    order_id = int(parts[3])
    method = parts[4]
    unit_id = int(parts[5])
    svc = RestaurantService(session)
    await svc.update_order_status(order_id, "paid", payment_method=method)
    method_label = "💵 Naqd" if method == "cash" else "💳 Karta"
    await callback.answer(f"✅ To'landi ({method_label})", show_alert=True)
    orders = await svc.get_active_orders(unit_id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📋 <b>Faol buyurtmalar</b> ({len(orders)} ta)",
        reply_markup=active_orders_keyboard(unit_id, orders),
    )


@router.callback_query(F.data.startswith("rest:order:cancel:"))
async def start_cancel_order(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    order_id = int(parts[3])
    unit_id = int(parts[4])
    await state.update_data(order_id=order_id, unit_id=unit_id)
    await state.set_state(CancelOrderStates.waiting_reason)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "❌ <b>Buyurtmani bekor qilish</b>\n\nSababini kiriting:",
        reply_markup=back_keyboard(f"rest:order:view:{order_id}:{unit_id}"),
    )
    await callback.answer()


@router.message(CancelOrderStates.waiting_reason, F.text)
async def got_cancel_reason(message: Message, state: FSMContext, session: AsyncSession) -> None:
    reason = message.text.strip()  # type: ignore[union-attr]
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    await svc.update_order_status(data["order_id"], "cancelled", cancel_reason=reason)
    await message.answer(
        "✅ Buyurtma bekor qilindi.",
        reply_markup=back_keyboard(f"rest:orders:{data['unit_id']}"),
    )
