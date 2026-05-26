from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.car_menu import CAR_PAYMENT_METHOD_LABELS, car_payment_method_keyboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.car_states import AddCarPaymentStates
from app.db.models.user import User
from app.services.car_service import CarService, CreateCarPaymentDTO
from app.utils.formatters import format_money

router = Router()


@router.callback_query(F.data.startswith("car:pay_add:"))
async def start_car_payment(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    contract = await svc.get_active_contract(detail.id)
    if not contract:
        await callback.answer("Faol shartnoma topilmadi", show_alert=True)
        return
    await state.update_data(car_id=car_id, contract_id=contract.id, daily_rate=contract.daily_rate)
    await state.set_state(AddCarPaymentStates.waiting_amount)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"💰 <b>To'lov kiritish</b>\n\nKunlik: {format_money(contract.daily_rate)}\n\nSummani kiriting:",
        reply_markup=back_keyboard(f"car:contract:{car_id}"),
    )
    await callback.answer()


@router.message(AddCarPaymentStates.waiting_amount, F.text)
async def got_car_payment_amount(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat raqam kiriting.")
        return
    await state.update_data(amount=int(txt))
    await state.set_state(AddCarPaymentStates.waiting_method)
    await message.answer("💳 To'lov usuli:", reply_markup=car_payment_method_keyboard())


@router.callback_query(F.data.startswith("carpay:"), AddCarPaymentStates.waiting_method)
async def got_car_payment_method(callback: CallbackQuery, state: FSMContext) -> None:
    method = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(method=method)
    await state.set_state(AddCarPaymentStates.waiting_description)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📝 To'lov tavsifi (masalan: 01.05–10.05.2026):",
        reply_markup=skip_keyboard("skip_car_pay_desc"),
    )
    await callback.answer()


@router.callback_query(F.data == "skip_car_pay_desc", AddCarPaymentStates.waiting_description)
async def skip_car_pay_desc(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(period_description="")
    await _confirm_car_payment(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddCarPaymentStates.waiting_description, F.text)
async def got_car_pay_desc(message: Message, state: FSMContext) -> None:
    await state.update_data(period_description=message.text.strip())  # type: ignore[union-attr]
    await _confirm_car_payment(message, state)


async def _confirm_car_payment(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddCarPaymentStates.confirm)
    method_label = CAR_PAYMENT_METHOD_LABELS.get(data["method"], data["method"])
    desc = data.get("period_description") or "—"
    await message.answer(
        f"✅ <b>To'lov tasdiqlash</b>\n\n"
        f"💰 Summa: {format_money(data['amount'])}\n"
        f"💳 Usul: {method_label}\n"
        f"📝 Tavsif: {desc}",
        reply_markup=confirm_keyboard("car:confirm_payment"),
    )


@router.callback_query(F.data == "car:confirm_payment", AddCarPaymentStates.confirm)
async def confirm_car_payment(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = CarService(session)
    await svc.record_payment(CreateCarPaymentDTO(
        contract_id=data["contract_id"],
        amount=data["amount"],
        method=data["method"],
        period_description=data.get("period_description", ""),
        created_by=user.id,
    ))
    await state.clear()
    await callback.answer("✅ To'lov kiritildi", show_alert=True)
    callback.data = f"car:contract:{data['car_id']}"  # type: ignore[misc]
    from app.bot.handlers.cars.contracts import car_contract_panel
    await car_contract_panel(callback, session)


@router.callback_query(F.data.startswith("car:payments:"))
async def car_payments_history(callback: CallbackQuery, session: AsyncSession) -> None:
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

    from app.db.repositories.car import get_car_payment_repo
    payments = await get_car_payment_repo(session).get_by_contract(contract.id)
    if not payments:
        await callback.answer("To'lovlar yo'q", show_alert=True)
        return

    lines = [f"💰 <b>{contract.tenant.full_name} — To'lovlar</b>\n"]
    total = 0
    for p in payments[:15]:
        method = CAR_PAYMENT_METHOD_LABELS.get(p.method, p.method)
        desc = f" ({p.period_description})" if p.period_description else ""
        lines.append(f"💰 {format_money(p.amount)} {method}{desc}")
        total += p.amount
    lines.append(f"\n💰 Jami: {format_money(total)}")

    from app.bot.keyboards.owner_menu import back_keyboard
    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"car:contract:{car_id}"),
    )
    await callback.answer()
