from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.property_menu import PROPERTY_STATUS_LABELS, property_dashboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.property_states import AddPropertyDetailStates
from app.db.models.user import User
from app.db.repositories.business import get_business_repo
from app.services.property_service import CreatePropertyDTO, PropertyService
from app.utils.formatters import format_money

router = Router()


async def property_dashboard_handler(callback: CallbackQuery, session: AsyncSession, user: User) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    unit_repo = get_business_repo(session)
    unit = await unit_repo.get_by_id(unit_id)
    if not unit or unit.type != "property":
        return  # Boshqa handler tutadi

    svc = PropertyService(session)
    detail = await svc.get_property_detail(unit_id)

    if detail is None:
        # Detail hali qo'shilmagan — qo'shishni so'raymiz
        await state_request_detail(callback, session, user, unit_id)
        return

    status_label = PROPERTY_STATUS_LABELS.get(detail.status, detail.status)
    text = (
        f"🏠 <b>{unit.name}</b>\n"
        f"📍 {unit.address or '—'}\n\n"
        f"🛏 Xonalar: {detail.rooms} ta\n"
        f"📐 Maydon: {detail.area_m2} m²\n"
        f"💰 Oylik ijara: {format_money(detail.monthly_rent)}\n"
        f"💳 Depozit: {format_money(detail.deposit_amount)}\n"
        f"🔘 Holat: {status_label}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=property_dashboard(unit_id, detail.status)
    )
    await callback.answer()


async def state_request_detail(callback: CallbackQuery, session: AsyncSession, user: User, unit_id: int) -> None:
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🏠 <b>Uy ma'lumotlari</b>\n\nBu uy uchun qo'shimcha ma'lumotlar kiritilmagan.\n\n"
        "Xonalar sonini kiriting:",
        reply_markup=back_keyboard("menu:main"),
    )


@router.callback_query(F.data.startswith("prop:setup:"))
async def setup_property(callback: CallbackQuery, state: FSMContext) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(unit_id=unit_id)
    await state.set_state(AddPropertyDetailStates.waiting_rooms)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🏠 Xonalar sonini kiriting:",
        reply_markup=back_keyboard("menu:main"),
    )
    await callback.answer()


@router.message(AddPropertyDetailStates.waiting_rooms, F.text)
async def got_rooms(message: Message, state: FSMContext) -> None:
    txt = message.text.strip()  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat son kiriting.")
        return
    await state.update_data(rooms=int(txt))
    await state.set_state(AddPropertyDetailStates.waiting_area)
    await message.answer("📐 Maydoni (m²) kiriting (masalan: 45.5):")


@router.message(AddPropertyDetailStates.waiting_area, F.text)
async def got_area(message: Message, state: FSMContext) -> None:
    try:
        area = float(message.text.strip().replace(",", "."))  # type: ignore[union-attr]
        if area <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri maydon kiriting (masalan: 45.5).")
        return
    await state.update_data(area_m2=area)
    await state.set_state(AddPropertyDetailStates.waiting_monthly_rent)
    await message.answer("💰 Oylik ijara narxini kiriting (so'mda):")


@router.message(AddPropertyDetailStates.waiting_monthly_rent, F.text)
async def got_monthly_rent(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(monthly_rent=int(txt))
    await state.set_state(AddPropertyDetailStates.waiting_deposit)
    await message.answer(
        "💳 Depozit miqdorini kiriting:",
        reply_markup=skip_keyboard("skip_deposit"),
    )


@router.callback_query(F.data == "skip_deposit", AddPropertyDetailStates.waiting_deposit)
async def skip_deposit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(deposit_amount=0)
    await _show_property_confirm(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddPropertyDetailStates.waiting_deposit, F.text)
async def got_deposit(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(deposit_amount=int(txt))
    await _show_property_confirm(message, state)


async def _show_property_confirm(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddPropertyDetailStates.confirm)
    await message.answer(
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"🛏 Xonalar: {data['rooms']} ta\n"
        f"📐 Maydon: {data['area_m2']} m²\n"
        f"💰 Oylik: {format_money(data['monthly_rent'])}\n"
        f"💳 Depozit: {format_money(data['deposit_amount'])}",
        reply_markup=confirm_keyboard("prop:confirm_setup"),
    )


@router.callback_query(F.data == "prop:confirm_setup", AddPropertyDetailStates.confirm)
async def confirm_property_setup(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    svc = PropertyService(session)
    await svc.create_property_detail(CreatePropertyDTO(**data))
    await state.clear()
    # Dashboard ga qaytish
    callback.data = f"unit:dashboard:{data['unit_id']}"  # type: ignore[misc]
    await property_dashboard_handler(callback, session, callback.from_user)  # type: ignore[arg-type]


@router.callback_query(F.data.startswith("prop:status:"))
async def change_status(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    detail = await svc.get_property_detail(prop_id)
    if not detail:
        await callback.answer("Ma'lumot topilmadi", show_alert=True)
        return

    statuses = ["free", "rented", "maintenance"]
    cur_idx = statuses.index(detail.status) if detail.status in statuses else 0
    next_status = statuses[(cur_idx + 1) % len(statuses)]
    await svc.update_property_status(prop_id, next_status)
    next_label = PROPERTY_STATUS_LABELS.get(next_status, next_status)
    await callback.answer(f"Holat: {next_label}", show_alert=True)
    callback.data = f"unit:dashboard:{prop_id}"  # type: ignore[misc]
    await property_dashboard_handler(callback, session, callback.from_user)  # type: ignore[arg-type]


@router.callback_query(F.data.startswith("prop:debts:"))
async def show_debts(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    debts = await svc.get_debts()
    # Faqat bu uy uchun
    prop_debts = [d for d in debts if d["contract"].property_id == prop_id]

    if not prop_debts:
        await callback.answer("Qarzdorlik yo'q!", show_alert=True)
        return

    lines = ["💸 <b>Qarzdorlik:</b>\n"]
    for d in prop_debts:
        icon = "🔴" if d["days_late"] >= 7 else "🟡" if d["days_late"] >= 3 else "⚠️"
        lines.append(
            f"{icon} {d['tenant'].full_name}\n"
            f"   {format_money(d['amount'])} | {d['days_late']} kun kechikdi"
        )

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"unit:dashboard:{prop_id}"),
    )
    await callback.answer()
