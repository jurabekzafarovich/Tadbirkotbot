from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard
from app.bot.keyboards.restaurant_menu import menu_item_keyboard, menu_list_keyboard
from app.bot.states.restaurant_states import AddMenuItemStates
from app.services.restaurant_service import AddMenuItemDTO, RestaurantService
from app.utils.formatters import format_money

router = Router()


@router.callback_query(F.data.regexp(r"^rest:menu:\d+$"))
async def show_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    items = await svc.get_menu(unit_id)
    text = f"🍽 <b>Menyu</b> ({len(items)} ta taom)"
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=menu_list_keyboard(unit_id, items),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:menu:add:"))
async def start_add_menu_item(callback: CallbackQuery, state: FSMContext) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    await state.update_data(restaurant_id=unit_id)
    await state.set_state(AddMenuItemStates.waiting_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🍽 <b>Yangi taom qo'shish</b>\n\nTaom nomini kiriting:",
        reply_markup=back_keyboard(f"rest:menu:{unit_id}"),
    )
    await callback.answer()


@router.message(AddMenuItemStates.waiting_name, F.text)
async def got_item_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()  # type: ignore[union-attr]
    if len(name) < 2:
        await message.answer("❌ Nom kamida 2 ta belgi.")
        return
    await state.update_data(name=name)
    await state.set_state(AddMenuItemStates.waiting_category)
    await message.answer("📂 Kategoriyasini kiriting (masalan: Asosiy taomlar, Ichimliklar):")


@router.message(AddMenuItemStates.waiting_category, F.text)
async def got_item_category(message: Message, state: FSMContext) -> None:
    await state.update_data(category=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddMenuItemStates.waiting_price)
    await message.answer("💰 Sotish narxini kiriting (so'mda):")


@router.message(AddMenuItemStates.waiting_price, F.text)
async def got_item_price(message: Message, state: FSMContext) -> None:
    try:
        price = int(message.text.strip().replace(" ", "").replace(",", ""))  # type: ignore[union-attr]
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    await state.update_data(price=price)
    await state.set_state(AddMenuItemStates.waiting_cost)
    await message.answer("💸 Taxminiy tannarxini kiriting (so'mda, 0 bo'lishi mumkin):")


@router.message(AddMenuItemStates.waiting_cost, F.text)
async def got_item_cost(message: Message, state: FSMContext) -> None:
    try:
        cost = int(message.text.strip().replace(" ", "").replace(",", ""))  # type: ignore[union-attr]
        if cost < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    await state.update_data(cost_estimate=cost)
    data = await state.get_data()
    await state.set_state(AddMenuItemStates.confirm)
    margin = data["price"] - cost
    margin_pct = round(margin / data["price"] * 100) if data["price"] else 0
    await message.answer(
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"🍽 Nomi: {data['name']}\n"
        f"📂 Kategoriya: {data['category']}\n"
        f"💰 Narx: {format_money(data['price'])}\n"
        f"💸 Tannarx: {format_money(cost)}\n"
        f"📈 Marja: {format_money(margin)} ({margin_pct}%)",
        reply_markup=confirm_keyboard("rest:menu:item:confirm"),
    )


@router.callback_query(F.data == "rest:menu:item:confirm", AddMenuItemStates.confirm)
async def confirm_add_item(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    item = await svc.add_menu_item(AddMenuItemDTO(
        restaurant_id=data["restaurant_id"],
        name=data["name"],
        category=data["category"],
        price=data["price"],
        cost_estimate=data["cost_estimate"],
    ))
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>{item.name}</b> menyuga qo'shildi!",
        reply_markup=back_keyboard(f"rest:menu:{item.restaurant_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:item:view:"))
async def view_menu_item(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    item_id = int(parts[3])
    unit_id = int(parts[4])
    svc = RestaurantService(session)
    item = await svc.get_menu_item(item_id)
    if item is None:
        await callback.answer("Topilmadi", show_alert=True)
        return
    margin = item.price - item.cost_estimate
    margin_pct = round(margin / item.price * 100) if item.price else 0
    avail = "✅ Mavjud" if item.is_available else "🔴 Mavjud emas"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🍽 <b>{item.name}</b>\n\n"
        f"📂 Kategoriya: {item.category}\n"
        f"💰 Narx: {format_money(item.price)}\n"
        f"💸 Tannarx: {format_money(item.cost_estimate)}\n"
        f"📈 Marja: {format_money(margin)} ({margin_pct}%)\n"
        f"🔘 Holat: {avail}",
        reply_markup=menu_item_keyboard(item_id, unit_id, item.is_available),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:item:toggle:"))
async def toggle_menu_item(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    item_id = int(parts[3])
    unit_id = int(parts[4])
    svc = RestaurantService(session)
    item = await svc.toggle_availability(item_id)
    avail = "✅ yoqildi" if item.is_available else "🔴 o'chirildi"
    await callback.answer(f"{item.name} {avail}", show_alert=True)
    await view_menu_item(callback, session)
