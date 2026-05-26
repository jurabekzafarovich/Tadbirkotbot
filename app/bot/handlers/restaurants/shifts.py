from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard
from app.bot.keyboards.restaurant_menu import shift_keyboard
from app.bot.states.restaurant_states import CloseShiftStates, OpenShiftStates
from app.services.restaurant_service import RestaurantService
from app.utils.formatters import format_datetime, format_money

router = Router()


@router.callback_query(F.data.regexp(r"^rest:shift:\d+$"))
async def show_shift(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    shift = await svc.get_open_shift(unit_id)
    if shift is None:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "💰 <b>Smena</b>\n\nHozir ochiq smena yo'q.",
            reply_markup=shift_keyboard(unit_id, None),
        )
    else:
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"💰 <b>Ochiq smena</b>\n\n"
            f"🕐 Boshlanish: {format_datetime(shift.opened_at)}\n"
            f"💵 Boshlang'ich naqd: {format_money(shift.opening_cash)}",
            reply_markup=shift_keyboard(unit_id, shift.id),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:shift:open:"))
async def start_open_shift(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    existing = await svc.get_open_shift(unit_id)
    if existing:
        await callback.answer("⚠️ Smena allaqachon ochiq!", show_alert=True)
        return
    await state.update_data(restaurant_id=unit_id)
    await state.set_state(OpenShiftStates.waiting_cash)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "▶️ <b>Smena ochish</b>\n\nBoshlang'ich naqd pul miqdorini kiriting (so'm):",
        reply_markup=back_keyboard(f"rest:shift:{unit_id}"),
    )
    await callback.answer()


@router.message(OpenShiftStates.waiting_cash, F.text)
async def got_opening_cash(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        cash = int(message.text.strip().replace(" ", "").replace(",", ""))  # type: ignore[union-attr]
        if cash < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    shift = await svc.open_shift(
        restaurant_id=data["restaurant_id"],
        user_id=message.from_user.id,  # type: ignore[union-attr]
        opening_cash=cash,
    )
    await message.answer(
        f"✅ <b>Smena ochildi!</b>\n\n"
        f"🕐 Boshlanish: {format_datetime(shift.opened_at)}\n"
        f"💵 Naqd: {format_money(cash)}",
        reply_markup=back_keyboard(f"rest:shift:{data['restaurant_id']}"),
    )


@router.callback_query(F.data.startswith("rest:shift:close:"))
async def start_close_shift(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    shift_id = int(parts[3])
    unit_id = int(parts[4])
    await state.update_data(shift_id=shift_id, restaurant_id=unit_id)
    await state.set_state(CloseShiftStates.waiting_cash_actual)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "⏹ <b>Smena yopish</b>\n\nKassadagi faktik naqd pul miqdorini kiriting:",
        reply_markup=back_keyboard(f"rest:shift:{unit_id}"),
    )
    await callback.answer()


@router.message(CloseShiftStates.waiting_cash_actual, F.text)
async def got_closing_cash(message: Message, state: FSMContext) -> None:
    try:
        cash = int(message.text.strip().replace(" ", "").replace(",", ""))  # type: ignore[union-attr]
        if cash < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    await state.update_data(cash_actual=cash)
    await state.set_state(CloseShiftStates.waiting_card_actual)
    await message.answer("💳 Karta orqali tushgan faktik summa:")


@router.message(CloseShiftStates.waiting_card_actual, F.text)
async def got_closing_card(message: Message, state: FSMContext) -> None:
    try:
        card = int(message.text.strip().replace(" ", "").replace(",", ""))  # type: ignore[union-attr]
        if card < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    data = await state.get_data()
    await state.update_data(card_actual=card)
    await state.set_state(CloseShiftStates.confirm)
    await message.answer(
        f"⏹ <b>Smena yopilsinmi?</b>\n\n"
        f"💵 Faktik naqd: {format_money(data['cash_actual'])}\n"
        f"💳 Faktik karta: {format_money(card)}",
        reply_markup=confirm_keyboard("rest:shift:confirm_close"),
    )


@router.callback_query(F.data == "rest:shift:confirm_close", CloseShiftStates.confirm)
async def confirm_close_shift(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    shift = await svc.close_shift(
        shift_id=data["shift_id"],
        user_id=callback.from_user.id,  # type: ignore[union-attr]
        cash_actual=data["cash_actual"],
        card_actual=data["card_actual"],
    )
    diff = shift.cash_diff or 0
    diff_txt = f"+{format_money(diff)}" if diff >= 0 else format_money(diff)
    diff_icon = "✅" if abs(diff) < 100_000 else "🔴"
    total_card = shift.closing_card_actual or 0
    total_cash = shift.closing_cash_actual or 0
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Smena yopildi!</b>\n\n"
        f"💵 Faktik naqd: {format_money(total_cash)}\n"
        f"💳 Faktik karta: {format_money(total_card)}\n"
        f"💰 Jami: {format_money(total_cash + total_card)}\n\n"
        f"{diff_icon} Kassa farqi: {diff_txt}",
        reply_markup=back_keyboard(f"rest:shift:{data['restaurant_id']}"),
    )
    await callback.answer()
