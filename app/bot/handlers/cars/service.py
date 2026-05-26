from datetime import date
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.car_menu import CAR_SERVICE_TYPE_LABELS, car_service_menu, service_type_keyboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.car_states import AddServiceLogStates
from app.db.models.user import User
from app.services.car_service import CarService, CreateServiceLogDTO
from app.utils.datetime_helpers import now_tashkent
from app.utils.formatters import format_money

router = Router()


@router.callback_query(F.data.startswith("car:service:"))
async def service_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🔧 <b>Texnik xizmat</b>\n{detail.make} {detail.model} | {detail.plate_number}",
        reply_markup=car_service_menu(car_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("car:svc_add:"))
async def start_add_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return
    await state.update_data(car_id=car_id, car_detail_id=detail.id)
    await state.set_state(AddServiceLogStates.waiting_type)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🔧 <b>Xizmat turi</b>",
        reply_markup=service_type_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("svctype:"), AddServiceLogStates.waiting_type)
async def got_service_type(callback: CallbackQuery, state: FSMContext) -> None:
    stype = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(type=stype)
    await state.set_state(AddServiceLogStates.waiting_description)
    label = CAR_SERVICE_TYPE_LABELS.get(stype, stype)
    await callback.message.edit_text(f"🔧 {label}\n\nTavsifini kiriting:")  # type: ignore[union-attr]
    await callback.answer()


@router.message(AddServiceLogStates.waiting_description, F.text)
async def got_service_description(message: Message, state: FSMContext) -> None:
    await state.update_data(description=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddServiceLogStates.waiting_cost)
    await message.answer("💰 Xarajat miqdori (so'mda):", reply_markup=skip_keyboard("skip_svc_cost"))


@router.callback_query(F.data == "skip_svc_cost", AddServiceLogStates.waiting_cost)
async def skip_svc_cost(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(cost=0)
    await state.set_state(AddServiceLogStates.waiting_mileage)
    await callback.message.edit_text("🛣 Xizmat vaqtidagi kilometrajni kiriting:")  # type: ignore[union-attr]
    await callback.answer()


@router.message(AddServiceLogStates.waiting_cost, F.text)
async def got_service_cost(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(cost=int(txt))
    await state.set_state(AddServiceLogStates.waiting_mileage)
    await message.answer("🛣 Xizmat vaqtidagi kilometrajni kiriting:")


@router.message(AddServiceLogStates.waiting_mileage, F.text)
async def got_service_mileage(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "").replace(",", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(mileage_at=int(txt))
    await state.set_state(AddServiceLogStates.waiting_date)
    today = now_tashkent().date().isoformat()
    await message.answer(
        f"📅 Xizmat sanasi (YYYY-MM-DD):\nMasalan: {today}",
        reply_markup=skip_keyboard("skip_svc_date"),
    )


@router.callback_query(F.data == "skip_svc_date", AddServiceLogStates.waiting_date)
async def skip_svc_date(callback: CallbackQuery, state: FSMContext) -> None:
    today = now_tashkent().date().isoformat()
    await state.update_data(service_date=today)
    await _confirm_service(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddServiceLogStates.waiting_date, F.text)
async def got_service_date(message: Message, state: FSMContext) -> None:
    try:
        date.fromisoformat(message.text.strip())  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ Format: YYYY-MM-DD")
        return
    await state.update_data(service_date=message.text.strip())  # type: ignore[union-attr]
    await _confirm_service(message, state)


async def _confirm_service(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddServiceLogStates.confirm)
    type_label = CAR_SERVICE_TYPE_LABELS.get(data["type"], data["type"])
    await message.answer(
        f"✅ <b>Xizmat tasdiqlash</b>\n\n"
        f"🔧 Tur: {type_label}\n"
        f"📝 Tavsif: {data['description']}\n"
        f"💰 Xarajat: {format_money(data['cost'])}\n"
        f"🛣 Kilometraj: {data['mileage_at']:,} km\n"
        f"📅 Sana: {data['service_date']}",
        reply_markup=confirm_keyboard("car:confirm_service"),
    )


@router.callback_query(F.data == "car:confirm_service", AddServiceLogStates.confirm)
async def confirm_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = CarService(session)
    await svc.add_service_log(CreateServiceLogDTO(
        car_id=data["car_detail_id"],
        type=data["type"],
        description=data["description"],
        cost=data["cost"],
        mileage_at=data["mileage_at"],
        service_date=data["service_date"],
        created_by=user.id,
    ))
    await state.clear()
    await callback.answer("✅ Xizmat yozuvi saqlandi", show_alert=True)
    callback.data = f"car:service:{data['car_id']}"  # type: ignore[misc]
    await service_panel(callback, session)


@router.callback_query(F.data.startswith("car:svc_list:"))
async def list_service_logs(callback: CallbackQuery, session: AsyncSession) -> None:
    car_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = CarService(session)
    detail = await svc.get_car_detail(car_id)
    if not detail:
        await callback.answer("Topilmadi", show_alert=True)
        return

    logs = await svc.get_service_logs(detail.id)
    if not logs:
        await callback.answer("Xizmat tarixi yo'q", show_alert=True)
        return

    lines = ["🔧 <b>Texnik xizmat tarixi</b>\n"]
    total = 0
    for log in logs[:15]:
        type_label = CAR_SERVICE_TYPE_LABELS.get(log.type, log.type)
        lines.append(
            f"📅 {log.service_date} | {type_label}\n"
            f"   {log.description[:50]}\n"
            f"   💰 {format_money(log.cost)} | 🛣 {log.mileage_at:,} km"
        )
        total += log.cost
    lines.append(f"\n💰 Jami xarajat: {format_money(total)}")

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"car:service:{car_id}"),
    )
    await callback.answer()
