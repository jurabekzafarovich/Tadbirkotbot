from datetime import date
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.property_menu import (
    contract_menu, payment_method_keyboard, tenants_list_keyboard,
    PAYMENT_METHOD_LABELS,
)
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.property_states import (
    AddContractStates, AddPaymentStates, AddTenantStates, ExtendContractStates,
)
from app.db.models.user import User
from app.services.property_service import (
    CreateContractDTO, CreatePaymentDTO, CreateTenantDTO, PropertyService,
)
from app.utils.formatters import format_date, format_money

router = Router()


# ─── SHARTNOMA PANELI ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("prop:contract:"))
async def contract_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    contract = await svc.get_active_contract(prop_id)

    if contract:
        from app.db.repositories.property import get_payment_repo
        payment_repo = get_payment_repo(session)
        payments = await payment_repo.get_by_contract(contract.id)
        paid_count = len(payments)
        text = (
            f"📄 <b>Faol shartnoma #{contract.id}</b>\n\n"
            f"👤 Ijarachi: {contract.tenant.full_name}\n"
            f"📅 {format_date(contract.start_date)} → {format_date(contract.end_date)}\n"
            f"💰 Oylik: {format_money(contract.monthly_rent)}\n"
            f"💳 Depozit: {format_money(contract.deposit)}\n"
            f"📆 To'lov kuni: har oyning {contract.payment_day}-si\n"
            f"📊 To'lovlar: {paid_count} ta"
        )
    else:
        text = "📄 <b>Shartnoma</b>\n\nFaol shartnoma yo'q."

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=contract_menu(prop_id, has_active=contract is not None),
    )
    await callback.answer()


# ─── IJARACHI QO'SHISH ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("prop:tenants:"))
async def list_tenants(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    tenants, _ = await svc.get_tenants_paginated(0)

    if not tenants:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "👥 Ijarachilar yo'q.\n\nYangi ijarachi qo'shing:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="➕ Yangi ijarachi", callback_data=f"prop:tenant_add:{prop_id}")],
                [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"prop:contract:{prop_id}")],
            ]),
        )
        await callback.answer()
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        "👥 <b>Ijarachilar ro'yxati</b>\n\nTanlang yoki yangi qo'shing:",
        reply_markup=tenants_list_keyboard(tenants, prop_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("prop:tenant_add:"))
async def start_add_tenant(callback: CallbackQuery, state: FSMContext) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(prop_id=prop_id)
    await state.set_state(AddTenantStates.waiting_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👤 <b>Yangi ijarachi</b>\n\nTo'liq ismini kiriting:",
        reply_markup=back_keyboard(f"prop:tenants:{prop_id}"),
    )
    await callback.answer()


@router.message(AddTenantStates.waiting_name, F.text)
async def got_tenant_name(message: Message, state: FSMContext) -> None:
    await state.update_data(full_name=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddTenantStates.waiting_phone)
    await message.answer("📱 Telefon raqamini kiriting (+998...):")


@router.message(AddTenantStates.waiting_phone, F.text)
async def got_tenant_phone(message: Message, state: FSMContext) -> None:
    await state.update_data(phone=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddTenantStates.waiting_passport)
    await message.answer(
        "🪪 Passport seriyasini kiriting (masalan: AA1234567):",
        reply_markup=skip_keyboard("skip_passport"),
    )


@router.callback_query(F.data == "skip_passport", AddTenantStates.waiting_passport)
async def skip_passport(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(passport=None)
    await state.set_state(AddTenantStates.waiting_notes)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📝 Izoh kiriting (ixtiyoriy):",
        reply_markup=skip_keyboard("skip_tenant_notes"),
    )
    await callback.answer()


@router.message(AddTenantStates.waiting_passport, F.text)
async def got_passport(message: Message, state: FSMContext) -> None:
    await state.update_data(passport=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddTenantStates.waiting_notes)
    await message.answer("📝 Izoh kiriting (ixtiyoriy):", reply_markup=skip_keyboard("skip_tenant_notes"))


@router.callback_query(F.data == "skip_tenant_notes", AddTenantStates.waiting_notes)
async def skip_tenant_notes(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await state.update_data(notes=None)
    await _confirm_tenant(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddTenantStates.waiting_notes, F.text)
async def got_tenant_notes(message: Message, state: FSMContext) -> None:
    await state.update_data(notes=message.text.strip())  # type: ignore[union-attr]
    await _confirm_tenant(message, state)


async def _confirm_tenant(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddTenantStates.confirm)
    await message.answer(
        f"✅ <b>Ijarachi tasdiqlash</b>\n\n"
        f"👤 Ism: {data['full_name']}\n"
        f"📱 Telefon: {data['phone']}\n"
        f"🪪 Passport: {data.get('passport') or '—'}\n"
        f"📝 Izoh: {data.get('notes') or '—'}",
        reply_markup=confirm_keyboard("tenant:confirm_add"),
    )


@router.callback_query(F.data == "tenant:confirm_add", AddTenantStates.confirm)
async def confirm_add_tenant(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    svc = PropertyService(session)
    tenant = await svc.create_tenant(CreateTenantDTO(**{k: v for k, v in data.items() if k != "prop_id"}))
    await state.clear()
    await callback.answer(f"✅ {tenant.full_name} qo'shildi", show_alert=True)
    # Ro'yxatga qaytish
    callback.data = f"prop:tenants:{data.get('prop_id', 0)}"  # type: ignore[misc]
    await list_tenants(callback, session)


# ─── YANGI SHARTNOMA ─────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("prop:select_tenant:"))
async def select_tenant_for_contract(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    prop_id, tenant_id = int(parts[2]), int(parts[3])
    await state.update_data(property_id=prop_id, tenant_id=tenant_id)
    await state.set_state(AddContractStates.waiting_start)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📅 Shartnoma boshlanish sanasini kiriting (YYYY-MM-DD):"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("prop:contract_new:"))
async def new_contract_start(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    tenants, _ = await svc.get_tenants_paginated(0)
    await state.update_data(property_id=prop_id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👥 Ijarachini tanlang:",
        reply_markup=tenants_list_keyboard(tenants, prop_id) if tenants else InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Yangi ijarachi", callback_data=f"prop:tenant_add:{prop_id}")],
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"prop:contract:{prop_id}")],
        ]),
    )
    await callback.answer()


@router.message(AddContractStates.waiting_start, F.text)
async def got_contract_start(message: Message, state: FSMContext) -> None:
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD (masalan: 2026-06-01)")
        return
    await state.update_data(start_date=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddContractStates.waiting_end)
    await message.answer("📅 Tugash sanasini kiriting (YYYY-MM-DD):")


@router.message(AddContractStates.waiting_end, F.text)
async def got_contract_end(message: Message, state: FSMContext) -> None:
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    await state.update_data(end_date=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddContractStates.waiting_rent)
    await message.answer("💰 Oylik ijara summasini kiriting (so'mda):")


@router.message(AddContractStates.waiting_rent, F.text)
async def got_contract_rent(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam.")
        return
    await state.update_data(monthly_rent=int(txt))
    await state.set_state(AddContractStates.waiting_deposit)
    await message.answer("💳 Depozit miqdorini kiriting:", reply_markup=skip_keyboard("skip_contract_deposit"))


@router.callback_query(F.data == "skip_contract_deposit", AddContractStates.waiting_deposit)
async def skip_contract_deposit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(deposit=0)
    await state.set_state(AddContractStates.waiting_payment_day)
    await callback.message.edit_text("📆 To'lov kuni (1-28):")  # type: ignore[union-attr]
    await callback.answer()


@router.message(AddContractStates.waiting_deposit, F.text)
async def got_contract_deposit(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam.")
        return
    await state.update_data(deposit=int(txt))
    await state.set_state(AddContractStates.waiting_payment_day)
    await message.answer("📆 To'lov kuni (1-28, har oyning nechanchi kuni):")


@router.message(AddContractStates.waiting_payment_day, F.text)
async def got_payment_day(message: Message, state: FSMContext) -> None:
    txt = message.text.strip()  # type: ignore[union-attr]
    if not txt.isdigit() or not (1 <= int(txt) <= 28):
        await message.answer("❌ 1 dan 28 gacha raqam kiriting.")
        return
    await state.update_data(payment_day=int(txt))
    data = await state.get_data()
    await state.set_state(AddContractStates.confirm)

    await message.answer(
        f"✅ <b>Shartnoma tasdiqlash</b>\n\n"
        f"📅 Muddat: {data['start_date']} → {data['end_date']}\n"
        f"💰 Oylik: {format_money(data['monthly_rent'])}\n"
        f"💳 Depozit: {format_money(data['deposit'])}\n"
        f"📆 To'lov kuni: har oyning {data['payment_day']}-si",
        reply_markup=confirm_keyboard("contract:confirm_new"),
    )


@router.callback_query(F.data == "contract:confirm_new", AddContractStates.confirm)
async def confirm_new_contract(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = PropertyService(session)
    contract = await svc.create_contract(CreateContractDTO(
        property_id=data["property_id"],
        tenant_id=data["tenant_id"],
        start_date=data["start_date"],
        end_date=data["end_date"],
        monthly_rent=data["monthly_rent"],
        deposit=data["deposit"],
        payment_day=data["payment_day"],
        created_by=user.id,
    ))
    await state.clear()
    await callback.answer(f"✅ Shartnoma #{contract.id} tuzildi", show_alert=True)
    callback.data = f"prop:contract:{data['property_id']}"  # type: ignore[misc]
    await contract_panel(callback, session)


# ─── TO'LOV KIRITISH ─────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("prop:pay_add:"))
async def start_payment(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    contract = await svc.get_active_contract(prop_id)
    if not contract:
        await callback.answer("Faol shartnoma topilmadi", show_alert=True)
        return
    await state.update_data(prop_id=prop_id, contract_id=contract.id, monthly_rent=contract.monthly_rent)
    await state.set_state(AddPaymentStates.waiting_period)
    from app.utils.datetime_helpers import now_tashkent
    current = now_tashkent().date().replace(day=1).isoformat()
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"💰 <b>To'lov kiritish</b>\n\nOy (YYYY-MM-DD, oyning 1-kuni):\nMasalan: {current}",
        reply_markup=back_keyboard(f"prop:contract:{prop_id}"),
    )
    await callback.answer()


@router.message(AddPaymentStates.waiting_period, F.text)
async def got_payment_period(message: Message, state: FSMContext) -> None:
    try:
        d = date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
        if d.day != 1:
            raise ValueError
    except ValueError:
        await message.answer("❌ Oyning 1-kunini kiriting (masalan: 2026-05-01)")
        return
    await state.update_data(period_month=message.text.strip())  # type: ignore[union-attr]
    data = await state.get_data()
    await state.set_state(AddPaymentStates.waiting_amount)
    await message.answer(f"💰 Summani kiriting (standart: {format_money(data['monthly_rent'])}):")


@router.message(AddPaymentStates.waiting_amount, F.text)
async def got_payment_amount(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam.")
        return
    await state.update_data(amount=int(txt))
    await state.set_state(AddPaymentStates.waiting_method)
    await message.answer("💳 To'lov usuli:", reply_markup=payment_method_keyboard())


@router.callback_query(F.data.startswith("paymethod:"), AddPaymentStates.waiting_method)
async def got_payment_method(callback: CallbackQuery, state: FSMContext) -> None:
    method = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(method=method)
    await state.set_state(AddPaymentStates.waiting_notes)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📝 Izoh kiriting (ixtiyoriy):",
        reply_markup=skip_keyboard("skip_payment_notes"),
    )
    await callback.answer()


@router.callback_query(F.data == "skip_payment_notes", AddPaymentStates.waiting_notes)
async def skip_payment_notes(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(notes=None)
    await _confirm_payment(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddPaymentStates.waiting_notes, F.text)
async def got_payment_notes(message: Message, state: FSMContext) -> None:
    await state.update_data(notes=message.text.strip())  # type: ignore[union-attr]
    await _confirm_payment(message, state)


async def _confirm_payment(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddPaymentStates.confirm)
    method_label = PAYMENT_METHOD_LABELS.get(data["method"], data["method"])
    await message.answer(
        f"✅ <b>To'lov tasdiqlash</b>\n\n"
        f"📅 Oy: {data['period_month']}\n"
        f"💰 Summa: {format_money(data['amount'])}\n"
        f"💳 Usul: {method_label}\n"
        f"📝 Izoh: {data.get('notes') or '—'}",
        reply_markup=confirm_keyboard("payment:confirm"),
    )


@router.callback_query(F.data == "payment:confirm", AddPaymentStates.confirm)
async def confirm_payment(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = PropertyService(session)
    await svc.record_payment(CreatePaymentDTO(
        contract_id=data["contract_id"],
        period_month=data["period_month"],
        amount=data["amount"],
        method=data["method"],
        notes=data.get("notes"),
        created_by=user.id,
    ))
    await state.clear()
    await callback.answer("✅ To'lov kiritildi", show_alert=True)
    callback.data = f"prop:contract:{data['prop_id']}"  # type: ignore[misc]
    await contract_panel(callback, session)


# ─── TO'LOVLAR TARIXI ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("prop:payments:"))
async def payments_history(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    contract = await svc.get_active_contract(prop_id)
    if not contract:
        await callback.answer("Faol shartnoma yo'q", show_alert=True)
        return

    from app.db.repositories.property import get_payment_repo
    payments = await get_payment_repo(session).get_by_contract(contract.id)

    if not payments:
        await callback.answer("To'lovlar yo'q", show_alert=True)
        return

    lines = [f"💰 <b>{contract.tenant.full_name} — To'lovlar</b>\n"]
    total = 0
    for p in payments[:15]:
        method = PAYMENT_METHOD_LABELS.get(p.method, p.method)
        lines.append(f"📅 {p.period_month.strftime('%m.%Y')}: {format_money(p.amount)} {method}")
        total += p.amount
    lines.append(f"\n💰 Jami: {format_money(total)}")

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"prop:contract:{prop_id}"),
    )
    await callback.answer()


# ─── SHARTNOMANI UZAYTIRISH / YOPISH ────────────────────────────────────────

@router.callback_query(F.data.startswith("prop:contract_extend:"))
async def extend_start(callback: CallbackQuery, state: FSMContext) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(prop_id=prop_id)
    await state.set_state(ExtendContractStates.waiting_new_end)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📅 Yangi tugash sanasini kiriting (YYYY-MM-DD):",
        reply_markup=back_keyboard(f"prop:contract:{prop_id}"),
    )
    await callback.answer()


@router.message(ExtendContractStates.waiting_new_end, F.text)
async def got_new_end(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    await state.update_data(new_end=message.text.strip())  # type: ignore[union-attr]
    data = await state.get_data()
    svc = PropertyService(session)
    contract = await svc.get_active_contract(data["prop_id"])
    if not contract:
        await message.answer("Faol shartnoma topilmadi")
        await state.clear()
        return
    await svc.extend_contract(contract.id, data["new_end"])
    await state.clear()
    await message.answer(
        f"✅ Shartnoma uzaytirildi: {data['new_end']}",
        reply_markup=back_keyboard(f"prop:contract:{data['prop_id']}"),
    )


@router.callback_query(F.data.startswith("prop:contract_close:"))
async def close_contract(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    contract = await svc.get_active_contract(prop_id)
    if not contract:
        await callback.answer("Faol shartnoma yo'q", show_alert=True)
        return
    await svc.close_contract(contract.id, "completed")
    await callback.answer("✅ Shartnoma yopildi", show_alert=True)
    callback.data = f"prop:contract:{prop_id}"  # type: ignore[misc]
    await contract_panel(callback, session)


@router.callback_query(F.data.startswith("prop:tenant_view:"))
async def view_tenant(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = PropertyService(session)
    contract = await svc.get_active_contract(prop_id)
    if not contract:
        await callback.answer("Ijarachi topilmadi", show_alert=True)
        return

    tenant = contract.tenant
    phone = svc.decrypt_phone(tenant)
    passport = svc.decrypt_passport(tenant) or "—"

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"👤 <b>{tenant.full_name}</b>\n\n"
        f"📱 Telefon: {phone}\n"
        f"🪪 Passport: {passport}\n"
        f"📝 Izoh: {tenant.notes or '—'}",
        reply_markup=back_keyboard(f"prop:contract:{prop_id}"),
    )
    await callback.answer()
