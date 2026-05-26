from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.property_menu import (
    UTILITY_TYPE_LABELS, utility_menu, utility_type_keyboard, paid_by_keyboard,
)
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard
from app.bot.states.property_states import AddUtilityStates
from app.db.models.user import User
from app.services.property_service import CreateUtilityDTO, PropertyService
from app.utils.datetime_helpers import now_tashkent
from app.utils.formatters import format_money

router = Router()


@router.callback_query(F.data.startswith("prop:utility:"))
async def utility_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await callback.message.edit_text(  # type: ignore[union-attr]
        "💡 <b>Kommunal to'lovlar</b>",
        reply_markup=utility_menu(prop_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("utility:add:"))
async def start_add_utility(callback: CallbackQuery, state: FSMContext) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(property_id=prop_id)
    await state.set_state(AddUtilityStates.waiting_type)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "💡 <b>Kommunal turi</b>\n\nQaysi kommunal?",
        reply_markup=utility_type_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("uttype:"), AddUtilityStates.waiting_type)
async def got_utility_type(callback: CallbackQuery, state: FSMContext) -> None:
    utype = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(type=utype)
    await state.set_state(AddUtilityStates.waiting_amount)
    label = UTILITY_TYPE_LABELS.get(utype, utype)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"💡 {label}\n\nSummasini kiriting (so'mda):"
    )
    await callback.answer()


@router.message(AddUtilityStates.waiting_amount, F.text)
async def got_utility_amount(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat raqam kiriting.")
        return
    await state.update_data(amount=int(txt))
    await state.set_state(AddUtilityStates.waiting_paid_by)
    await message.answer("👤 Kim to'laydi?", reply_markup=paid_by_keyboard())


@router.callback_query(F.data.startswith("paid_by:"), AddUtilityStates.waiting_paid_by)
async def got_paid_by(callback: CallbackQuery, state: FSMContext) -> None:
    paid_by = callback.data.split(":")[1]  # type: ignore[union-attr]
    current_month = now_tashkent().date().replace(day=1).isoformat()
    await state.update_data(paid_by=paid_by, period_month=current_month)
    data = await state.get_data()
    await state.set_state(AddUtilityStates.confirm)

    type_label = UTILITY_TYPE_LABELS.get(data["type"], data["type"])
    paid_label = "👤 Ijarachi" if paid_by == "tenant" else "🏠 Egasi"

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Kommunal tasdiqlash</b>\n\n"
        f"💡 Turi: {type_label}\n"
        f"💰 Summa: {format_money(data['amount'])}\n"
        f"📅 Oy: {current_month}\n"
        f"👤 To'lovchi: {paid_label}",
        reply_markup=confirm_keyboard("utility:confirm"),
    )
    await callback.answer()


@router.callback_query(F.data == "utility:confirm", AddUtilityStates.confirm)
async def confirm_utility(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = PropertyService(session)
    await svc.add_utility(CreateUtilityDTO(
        property_id=data["property_id"],
        type=data["type"],
        amount=data["amount"],
        period_month=data["period_month"],
        paid_by=data["paid_by"],
        created_by=user.id,
    ))
    await state.clear()
    await callback.answer("✅ Kommunal kiritildi", show_alert=True)
    callback.data = f"prop:utility:{data['property_id']}"  # type: ignore[misc]
    await utility_panel(callback, session)


@router.callback_query(F.data.startswith("utility:list:"))
async def list_utilities(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    from app.db.repositories.property import get_utility_repo
    current_month = now_tashkent().date().replace(day=1)
    bills = await get_utility_repo(session).get_by_property_month(prop_id, current_month.year, current_month.month)

    if not bills:
        await callback.answer("Bu oy kommunal yo'q", show_alert=True)
        return

    lines = [f"💡 <b>{current_month.strftime('%m.%Y')} kommunal to'lovlar</b>\n"]
    total = 0
    for b in bills:
        type_label = UTILITY_TYPE_LABELS.get(b.type, b.type)
        paid_label = "✅" if b.paid else "❌"
        payer = "👤" if b.paid_by == "tenant" else "🏠"
        lines.append(f"{paid_label} {type_label} — {format_money(b.amount)} {payer}")
        total += b.amount
    lines.append(f"\n💰 Jami: {format_money(total)}")

    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    buttons = []
    for b in bills:
        if not b.paid:
            type_label = UTILITY_TYPE_LABELS.get(b.type, b.type)
            buttons.append([InlineKeyboardButton(
                text=f"✅ {type_label} to'landi",
                callback_data=f"utility:paid:{b.id}:{prop_id}",
            )])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"prop:utility:{prop_id}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("utility:paid:"))
async def mark_utility_paid(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    bill_id, prop_id = int(parts[2]), int(parts[3])
    svc = PropertyService(session)
    await svc.mark_utility_paid(bill_id)
    await callback.answer("✅ To'landi deb belgilandi", show_alert=True)
    callback.data = f"utility:list:{prop_id}"  # type: ignore[misc]
    await list_utilities(callback, session)
