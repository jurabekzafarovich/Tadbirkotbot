from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.car_menu import CAR_STATUS_LABELS, car_dashboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.car_states import AddCarDetailStates
from app.db.repositories.business import get_business_repo
from app.services.car_service import CarService, CreateCarDetailDTO
from app.utils.formatters import format_date, format_money

router = Router()


async def car_dashboard_handler(callback: CallbackQuery, session: AsyncSession) -> None:
    """Dashboard ko'rsatish — boshqa handlerlar tomonidan chaqiriladi."""
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(unit_id)

    unit_repo = get_business_repo(session)
    unit = await unit_repo.get_by_id(unit_id)
    if not unit:
        await callback.answer("Mashina topilmadi", show_alert=True)
        return

    if detail is None:
        from app.bot.keyboards.owner_menu import back_keyboard
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"🚗 <b>{unit.name}</b>\n\nMa'lumotlar kiritilmagan.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="➕ Ma'lumot qo'shish", callback_data=f"car:setup:{unit_id}")],
                [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
            ]),
        )
        await callback.answer()
        return

    ins_str = format_date(detail.insurance_until) if detail.insurance_until else "—"
    tech_str = format_date(detail.tech_inspection_until) if detail.tech_inspection_until else "—"
    status_label = CAR_STATUS_LABELS.get(detail.status, detail.status)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🚗 <b>{detail.make} {detail.model} ({detail.year})</b>\n"
        f"🔢 {detail.plate_number} | {detail.color}\n\n"
        f"💰 Kunlik ijara: {format_money(detail.daily_rate)}\n"
        f"💳 Depozit: {format_money(detail.deposit_amount)}\n"
        f"🛣 Kilometraj: {detail.current_mileage:,} km\n"
        f"🔘 Holat: {status_label}\n\n"
        f"📋 Sug'urta: {ins_str}\n"
        f"🔍 Texnik ko'rik: {tech_str}",
        reply_markup=car_dashboard(unit_id, detail.status),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("car:setup:"))
async def setup_car(callback: CallbackQuery, state: FSMContext) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(unit_id=unit_id)
    await state.set_state(AddCarDetailStates.waiting_make)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🚗 <b>Mashina ma'lumotlari</b>\n\nRusumini kiriting (masalan: Chevrolet, Hyundai):",
        reply_markup=back_keyboard("menu:main"),
    )
    await callback.answer()


@router.message(AddCarDetailStates.waiting_make, F.text)
async def got_make(message: Message, state: FSMContext) -> None:
    await state.update_data(make=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddCarDetailStates.waiting_model)
    await message.answer("🚗 Modelini kiriting (masalan: Cobalt, Nexia):")


@router.message(AddCarDetailStates.waiting_model, F.text)
async def got_model(message: Message, state: FSMContext) -> None:
    await state.update_data(model=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddCarDetailStates.waiting_year)
    await message.answer("📅 Ishlab chiqarilgan yili (masalan: 2022):")


@router.message(AddCarDetailStates.waiting_year, F.text)
async def got_year(message: Message, state: FSMContext) -> None:
    txt = message.text.strip()  # type: ignore[union-attr]
    if not txt.isdigit() or not (1990 <= int(txt) <= 2030):
        await message.answer("❌ To'g'ri yil kiriting (1990–2030).")
        return
    await state.update_data(year=int(txt))
    await state.set_state(AddCarDetailStates.waiting_plate)
    await message.answer("🔢 Davlat raqamini kiriting (masalan: 01 A 123 BA):")


@router.message(AddCarDetailStates.waiting_plate, F.text)
async def got_plate(message: Message, state: FSMContext) -> None:
    await state.update_data(plate_number=message.text.strip().upper())  # type: ignore[union-attr]
    await state.set_state(AddCarDetailStates.waiting_color)
    await message.answer("🎨 Rangini kiriting (masalan: Oq, Qora):")


@router.message(AddCarDetailStates.waiting_color, F.text)
async def got_color(message: Message, state: FSMContext) -> None:
    await state.update_data(color=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddCarDetailStates.waiting_daily_rate)
    await message.answer("💰 Kunlik ijara narxini kiriting (so'mda):")


@router.message(AddCarDetailStates.waiting_daily_rate, F.text)
async def got_daily_rate(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat raqam kiriting.")
        return
    await state.update_data(daily_rate=int(txt))
    await state.set_state(AddCarDetailStates.waiting_deposit)
    await message.answer("💳 Depozit miqdorini kiriting:", reply_markup=skip_keyboard("skip_car_deposit"))


@router.callback_query(F.data == "skip_car_deposit", AddCarDetailStates.waiting_deposit)
async def skip_car_deposit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(deposit_amount=0)
    await state.set_state(AddCarDetailStates.waiting_mileage)
    await callback.message.edit_text("🛣 Hozirgi kilometrajni kiriting:")  # type: ignore[union-attr]
    await callback.answer()


@router.message(AddCarDetailStates.waiting_deposit, F.text)
async def got_car_deposit(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(deposit_amount=int(txt))
    await state.set_state(AddCarDetailStates.waiting_mileage)
    await message.answer("🛣 Hozirgi kilometrajni kiriting:")


@router.message(AddCarDetailStates.waiting_mileage, F.text)
async def got_mileage(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "").replace(",", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(current_mileage=int(txt))
    await state.set_state(AddCarDetailStates.waiting_insurance)
    await message.answer(
        "📋 Sug'urta tugash sanasi (YYYY-MM-DD):",
        reply_markup=skip_keyboard("skip_insurance"),
    )


@router.callback_query(F.data == "skip_insurance", AddCarDetailStates.waiting_insurance)
async def skip_insurance(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(insurance_until=None)
    await state.set_state(AddCarDetailStates.waiting_tech)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🔍 Texnik ko'rik tugash sanasi (YYYY-MM-DD):",
        reply_markup=skip_keyboard("skip_tech"),
    )
    await callback.answer()


@router.message(AddCarDetailStates.waiting_insurance, F.text)
async def got_insurance(message: Message, state: FSMContext) -> None:
    from datetime import date
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    await state.update_data(insurance_until=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddCarDetailStates.waiting_tech)
    await message.answer("🔍 Texnik ko'rik tugash sanasi (YYYY-MM-DD):", reply_markup=skip_keyboard("skip_tech"))


@router.callback_query(F.data == "skip_tech", AddCarDetailStates.waiting_tech)
async def skip_tech(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(tech_inspection_until=None)
    await _show_car_confirm(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddCarDetailStates.waiting_tech, F.text)
async def got_tech(message: Message, state: FSMContext) -> None:
    from datetime import date
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    await state.update_data(tech_inspection_until=message.text.strip())  # type: ignore[union-attr]
    await _show_car_confirm(message, state)


async def _show_car_confirm(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddCarDetailStates.confirm)
    await message.answer(
        f"✅ <b>Mashina tasdiqlash</b>\n\n"
        f"🚗 {data['make']} {data['model']} ({data['year']})\n"
        f"🔢 Raqam: {data['plate_number']}\n"
        f"🎨 Rang: {data['color']}\n"
        f"💰 Kunlik: {format_money(data['daily_rate'])}\n"
        f"💳 Depozit: {format_money(data.get('deposit_amount', 0))}\n"
        f"🛣 Kilometraj: {data.get('current_mileage', 0):,} km",
        reply_markup=confirm_keyboard("car:confirm_setup"),
    )


@router.callback_query(F.data == "car:confirm_setup", AddCarDetailStates.confirm)
async def confirm_car_setup(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    svc = CarService(session)
    await svc.create_car_detail(CreateCarDetailDTO(**{k: v for k, v in data.items() if k != "unit_id"}))
    await state.clear()
    callback.data = f"unit:dashboard:{data['unit_id']}"  # type: ignore[misc]
    await car_dashboard_handler(callback, session)


@router.callback_query(F.data.startswith("car:status:"))
async def change_car_status(callback: CallbackQuery, session: AsyncSession) -> None:
    car_unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_unit_id)
    if not detail:
        await callback.answer("Ma'lumot topilmadi", show_alert=True)
        return

    statuses = ["free", "rented", "service", "repair"]
    cur_idx = statuses.index(detail.status) if detail.status in statuses else 0
    next_status = statuses[(cur_idx + 1) % len(statuses)]
    await svc.update_car_status(car_unit_id, next_status)
    next_label = CAR_STATUS_LABELS.get(next_status, next_status)
    await callback.answer(f"Holat: {next_label}", show_alert=True)
    callback.data = f"unit:dashboard:{car_unit_id}"  # type: ignore[misc]
    await car_dashboard_handler(callback, session)
