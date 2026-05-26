from datetime import date
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.car_menu import car_contract_menu, car_tenants_list_keyboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.car_states import AddCarContractStates, ExtendCarContractStates
from app.db.models.user import User
from app.services.car_service import CarService, CreateCarContractDTO
from app.services.property_service import CreateTenantDTO, PropertyService
from app.utils.formatters import format_date, format_money

router = Router()


@router.callback_query(F.data.startswith("car:contract:"))
async def car_contract_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Mashina topilmadi", show_alert=True)
        return

    contract = await svc.get_active_contract(detail.id)

    if contract:
        days_total = (contract.end_date - contract.start_date).days
        days_left = (contract.end_date - date.today()).days
        text = (
            f"📄 <b>Faol shartnoma #{contract.id}</b>\n\n"
            f"👤 Ijarachi: {contract.tenant.full_name}\n"
            f"📅 {format_date(contract.start_date)} → {format_date(contract.end_date)}\n"
            f"💰 Kunlik: {format_money(contract.daily_rate)}\n"
            f"💳 Depozit: {format_money(contract.deposit)}\n"
            f"📊 Kutilgan jami: {format_money(contract.total_expected)}\n"
            f"⏳ {days_left} kun qoldi ({days_total} kundan)"
        )
    else:
        text = "📄 <b>Shartnoma</b>\n\nFaol shartnoma yo'q."

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=car_contract_menu(car_id, has_active=contract is not None),
    )
    await callback.answer()


# ─── IJARACHI ────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("car:tenants:"))
async def list_car_tenants(callback: CallbackQuery, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    prop_svc = PropertyService(session)
    tenants, _ = await prop_svc.get_tenants_paginated(0)

    if not tenants:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "👥 Ijarachilar yo'q.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="➕ Yangi ijarachi", callback_data=f"car:tenant_add:{car_id}")],
                [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"car:contract:{car_id}")],
            ]),
        )
        await callback.answer()
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        "👥 <b>Ijarachilar ro'yxati</b>",
        reply_markup=car_tenants_list_keyboard(tenants, car_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("car:tenant_add:"))
async def start_add_car_tenant(callback: CallbackQuery, state: FSMContext) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(car_id=car_id, _tenant_source="car")
    from app.bot.states.property_states import AddTenantStates
    await state.set_state(AddTenantStates.waiting_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👤 <b>Yangi ijarachi</b>\n\nTo'liq ismini kiriting:",
        reply_markup=back_keyboard(f"car:tenants:{car_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("car:tenant_view:"))
async def view_car_tenant(callback: CallbackQuery, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    contract = await svc.get_active_contract(detail.id)
    if not contract:
        await callback.answer("Ijarachi topilmadi", show_alert=True)
        return

    prop_svc = PropertyService(session)
    tenant = contract.tenant
    phone = prop_svc.decrypt_phone(tenant)
    passport = prop_svc.decrypt_passport(tenant) or "—"

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"👤 <b>{tenant.full_name}</b>\n\n"
        f"📱 Telefon: {phone}\n"
        f"🪪 Passport: {passport}\n"
        f"📝 Izoh: {tenant.notes or '—'}",
        reply_markup=back_keyboard(f"car:contract:{car_id}"),
    )
    await callback.answer()


# ─── YANGI SHARTNOMA ─────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("car:select_tenant:"))
async def select_tenant_for_car(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    car_id, tenant_id = int(parts[2]), int(parts[3])
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    await state.update_data(car_id=detail.id, car_unit_id=car_id, tenant_id=tenant_id)
    await state.set_state(AddCarContractStates.waiting_start)
    await callback.message.edit_text("📅 Shartnoma boshlanish sanasi (YYYY-MM-DD):")  # type: ignore[union-attr]
    await callback.answer()


@router.callback_query(F.data.startswith("car:contract_new:"))
async def new_car_contract(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    prop_svc = PropertyService(session)
    tenants, _ = await prop_svc.get_tenants_paginated(0)
    await state.update_data(car_unit_id=car_id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👥 Ijarachini tanlang:",
        reply_markup=car_tenants_list_keyboard(tenants, car_id) if tenants else InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Yangi ijarachi", callback_data=f"car:tenant_add:{car_id}")],
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"car:contract:{car_id}")],
        ]),
    )
    await callback.answer()


@router.message(AddCarContractStates.waiting_start, F.text)
async def got_car_start(message: Message, state: FSMContext) -> None:
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    await state.update_data(start_date=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddCarContractStates.waiting_end)
    await message.answer("📅 Tugash sanasi (YYYY-MM-DD):")


@router.message(AddCarContractStates.waiting_end, F.text)
async def got_car_end(message: Message, state: FSMContext) -> None:
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    await state.update_data(end_date=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddCarContractStates.waiting_rate)
    data = await state.get_data()
    start = date.fromisoformat(data["start_date"])
    end = date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    days = (end - start).days
    await message.answer(f"💰 Kunlik ijara narxi ({days} kun uchun):")


@router.message(AddCarContractStates.waiting_rate, F.text)
async def got_car_rate(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat raqam kiriting.")
        return
    await state.update_data(daily_rate=int(txt))
    await state.set_state(AddCarContractStates.waiting_deposit)
    await message.answer("💳 Depozit miqdori:", reply_markup=skip_keyboard("skip_car_contract_deposit"))


@router.callback_query(F.data == "skip_car_contract_deposit", AddCarContractStates.waiting_deposit)
async def skip_car_contract_deposit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(deposit=0)
    await _confirm_car_contract(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddCarContractStates.waiting_deposit, F.text)
async def got_car_contract_deposit(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam.")
        return
    await state.update_data(deposit=int(txt))
    await _confirm_car_contract(message, state)


async def _confirm_car_contract(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddCarContractStates.confirm)
    start = date.fromisoformat(data["start_date"])
    end = date.fromisoformat(data["end_date"])
    days = (end - start).days
    total = days * data["daily_rate"]
    await message.answer(
        f"✅ <b>Shartnoma tasdiqlash</b>\n\n"
        f"📅 Muddat: {data['start_date']} → {data['end_date']} ({days} kun)\n"
        f"💰 Kunlik: {format_money(data['daily_rate'])}\n"
        f"💳 Depozit: {format_money(data['deposit'])}\n"
        f"📊 Jami kutilgan: {format_money(total)}",
        reply_markup=confirm_keyboard("car:confirm_contract"),
    )


@router.callback_query(F.data == "car:confirm_contract", AddCarContractStates.confirm)
async def confirm_car_contract(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = CarService(session)
    await svc.create_contract(CreateCarContractDTO(
        car_id=data["car_id"],
        tenant_id=data["tenant_id"],
        start_date=data["start_date"],
        end_date=data["end_date"],
        daily_rate=data["daily_rate"],
        deposit=data["deposit"],
        created_by=user.id,
    ))
    await state.clear()
    await callback.answer("✅ Shartnoma tuzildi", show_alert=True)
    callback.data = f"car:contract:{data['car_unit_id']}"  # type: ignore[misc]
    await car_contract_panel(callback, session)


# ─── UZAYTIRISH / YOPISH ─────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("car:contract_extend:"))
async def extend_car_start(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    contract = await svc.get_active_contract(detail.id)
    if not contract:
        await callback.answer("Faol shartnoma yo'q", show_alert=True)
        return
    await state.update_data(car_id=car_id, contract_id=contract.id)
    await state.set_state(ExtendCarContractStates.waiting_new_end)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📅 Hozirgi tugash: {format_date(contract.end_date)}\n\nYangi tugash sanasini kiriting (YYYY-MM-DD):",
        reply_markup=back_keyboard(f"car:contract:{car_id}"),
    )
    await callback.answer()


@router.message(ExtendCarContractStates.waiting_new_end, F.text)
async def got_car_new_end(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    data = await state.get_data()
    svc = CarService(session)
    await svc.extend_contract(data["contract_id"], message.text.strip())  # type: ignore[union-attr]
    await state.clear()
    await message.answer(
        f"✅ Shartnoma uzaytirildi: {message.text.strip()}",  # type: ignore[union-attr]
        reply_markup=back_keyboard(f"car:contract:{data['car_id']}"),
    )


@router.callback_query(F.data.startswith("car:contract_close:"))
async def close_car_contract(callback: CallbackQuery, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    contract = await svc.get_active_contract(detail.id)
    if not contract:
        await callback.answer("Faol shartnoma yo'q", show_alert=True)
        return
    await svc.close_contract(contract.id, detail.id, "completed")
    await callback.answer("✅ Shartnoma yopildi", show_alert=True)
    callback.data = f"car:contract:{car_id}"  # type: ignore[misc]
    await car_contract_panel(callback, session)


@router.callback_query(F.data.startswith("car:contract_history:"))
async def car_contract_history(callback: CallbackQuery, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    from app.db.repositories.car import get_car_contract_repo
    contracts = await get_car_contract_repo(session).get_by_car(detail.id)
    if not contracts:
        await callback.answer("Shartnomalar yo'q", show_alert=True)
        return

    lines = ["📜 <b>Shartnomalar tarixi</b>\n"]
    for c in contracts[:10]:
        icon = "🟢" if c.status == "active" else "⚫"
        lines.append(
            f"{icon} #{c.id} {c.tenant.full_name}\n"
            f"   {format_date(c.start_date)} → {format_date(c.end_date)}"
        )
    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"car:contract:{car_id}"),
    )
    await callback.answer()
