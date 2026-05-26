from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.owner_menu import back_keyboard, skip_keyboard
from app.bot.keyboards.restaurant_menu import restaurant_dashboard
from app.bot.states.restaurant_states import SetupRestaurantStates
from app.services.restaurant_service import RestaurantService

router = Router()


@router.callback_query(F.data.startswith("rest:setup:"))
async def start_setup(callback: CallbackQuery, state: FSMContext) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(unit_id=unit_id)
    await state.set_state(SetupRestaurantStates.waiting_cuisine)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🍽 <b>Restoran sozlamasi</b>\n\nOshxona turini kiriting (masalan: O'zbek, Italyan, Fast food):",
        reply_markup=skip_keyboard("rest:setup:skip"),
    )
    await callback.answer()


@router.callback_query(F.data == "rest:setup:skip", SetupRestaurantStates.waiting_cuisine)
async def skip_cuisine(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    await svc.setup(data["unit_id"], None)
    shift = await svc.get_open_shift(data["unit_id"])
    await callback.message.edit_text(  # type: ignore[union-attr]
        "✅ Restoran sozlandi!",
        reply_markup=restaurant_dashboard(data["unit_id"], shift is not None),
    )
    await callback.answer()


@router.message(SetupRestaurantStates.waiting_cuisine, F.text)
async def got_cuisine(message: Message, state: FSMContext, session: AsyncSession) -> None:
    cuisine = message.text.strip()  # type: ignore[union-attr]
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    await svc.setup(data["unit_id"], cuisine)
    shift = await svc.get_open_shift(data["unit_id"])
    await message.answer(
        f"✅ Restoran sozlandi!\n🍽 Oshxona turi: {cuisine}",
        reply_markup=restaurant_dashboard(data["unit_id"], shift is not None),
    )
