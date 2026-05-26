from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.car_menu import fuel_level_keyboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.car_states import AddCarConditionStates
from app.db.models.user import User
from app.services.car_service import CarService, CreateCarConditionDTO

router = Router()


@router.callback_query(F.data.startswith("car:conditions:"))
async def view_conditions(callback: CallbackQuery, session: AsyncSession) -> None:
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

    from app.db.repositories.car import get_car_condition_repo
    conditions = await get_car_condition_repo(session).get_by_contract(contract.id)

    lines = [f"📸 <b>Holat yozuvlari — #{contract.id}</b>\n"]
    for c in conditions:
        icon = "📤" if c.event_type == "handover" else "📥"
        fuel_bar = "█" * (c.fuel_level // 25) + "░" * (4 - c.fuel_level // 25)
        lines.append(
            f"{icon} {'Topshirish' if c.event_type == 'handover' else 'Qaytarish'}\n"
            f"   🛣 {c.mileage:,} km | ⛽ [{fuel_bar}] {c.fuel_level}%\n"
            f"   ⚠️ {c.damages or 'Shikast yoq'}"
        )

    text = "\n".join(lines) if len(lines) > 1 else "📸 Yozuvlar yo'q."
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=back_keyboard(f"car:contract:{car_id}"),
    )
    await callback.answer()


async def _start_condition(callback: CallbackQuery, state: FSMContext, session: AsyncSession, event_type: str) -> None:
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
    await state.update_data(car_id=car_id, car_detail_id=detail.id, contract_id=contract.id, event_type=event_type)
    await state.set_state(AddCarConditionStates.waiting_mileage)
    label = "Topshirish" if event_type == "handover" else "Qaytarish"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📸 <b>{label} yozuvi</b>\n\nHozirgi kilometrajni kiriting:",
        reply_markup=back_keyboard(f"car:contract:{car_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("car:handover:"))
async def start_handover(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await _start_condition(callback, state, session, "handover")


@router.callback_query(F.data.startswith("car:return_log:"))
async def start_return_log(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await _start_condition(callback, state, session, "return")


@router.message(AddCarConditionStates.waiting_mileage, F.text)
async def got_condition_mileage(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "").replace(",", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(mileage=int(txt))
    await state.set_state(AddCarConditionStates.waiting_fuel)
    await message.answer("⛽ Yoqilg'i darajasini tanlang:", reply_markup=fuel_level_keyboard())


@router.callback_query(F.data.startswith("fuel:"), AddCarConditionStates.waiting_fuel)
async def got_fuel_level(callback: CallbackQuery, state: FSMContext) -> None:
    fuel = int(callback.data.split(":")[1])  # type: ignore[union-attr]
    await state.update_data(fuel_level=fuel)
    await state.set_state(AddCarConditionStates.waiting_damages)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "⚠️ Shikastlar/kamchiliklar haqida yozing (ixtiyoriy):",
        reply_markup=skip_keyboard("skip_damages"),
    )
    await callback.answer()


@router.callback_query(F.data == "skip_damages", AddCarConditionStates.waiting_damages)
async def skip_damages(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(damages=None)
    await _confirm_condition(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddCarConditionStates.waiting_damages, F.text)
async def got_damages(message: Message, state: FSMContext) -> None:
    await state.update_data(damages=message.text.strip())  # type: ignore[union-attr]
    await _confirm_condition(message, state)


async def _confirm_condition(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddCarConditionStates.confirm)
    label = "Topshirish" if data["event_type"] == "handover" else "Qaytarish"
    fuel = data["fuel_level"]
    fuel_bar = "█" * (fuel // 25) + "░" * (4 - fuel // 25)
    await message.answer(
        f"✅ <b>{label} yozuvi tasdiqlash</b>\n\n"
        f"🛣 Kilometraj: {data['mileage']:,} km\n"
        f"⛽ Yoqilg'i: [{fuel_bar}] {fuel}%\n"
        f"⚠️ Shikastlar: {data.get('damages') or 'Yo\'q'}",
        reply_markup=confirm_keyboard("car:confirm_condition"),
    )


@router.callback_query(F.data == "car:confirm_condition", AddCarConditionStates.confirm)
async def confirm_condition(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = CarService(session)
    await svc.record_condition(CreateCarConditionDTO(
        contract_id=data["contract_id"],
        event_type=data["event_type"],
        mileage=data["mileage"],
        fuel_level=data["fuel_level"],
        damages=data.get("damages"),
        created_by=user.id,
    ))
    await state.clear()
    label = "Topshirish" if data["event_type"] == "handover" else "Qaytarish"
    await callback.answer(f"✅ {label} yozuvi saqlandi", show_alert=True)
    callback.data = f"car:conditions:{data['car_id']}"  # type: ignore[misc]
    await view_conditions(callback, session)
