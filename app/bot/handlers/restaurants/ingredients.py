from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard
from app.bot.keyboards.restaurant_menu import ingredient_keyboard, ingredients_keyboard
from app.bot.states.restaurant_states import AddIngredientStates, UpdateStockStates
from app.services.restaurant_service import AddIngredientDTO, RestaurantService
from app.utils.formatters import format_money

router = Router()


@router.callback_query(F.data.regexp(r"^rest:ing:\d+$"))
async def show_ingredients(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    ings = await svc.get_ingredients(unit_id)
    low = sum(1 for i in ings if i.stock <= i.min_stock)
    text = f"🧪 <b>Ingredientlar</b> ({len(ings)} ta)"
    if low:
        text += f"\n⚠️ <b>{low} ta</b> kam zaxirada!"
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=ingredients_keyboard(unit_id, ings),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:ing:add:"))
async def start_add_ingredient(callback: CallbackQuery, state: FSMContext) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    await state.update_data(restaurant_id=unit_id)
    await state.set_state(AddIngredientStates.waiting_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🧪 <b>Yangi ingredient</b>\n\nNomini kiriting:",
        reply_markup=back_keyboard(f"rest:ing:{unit_id}"),
    )
    await callback.answer()


@router.message(AddIngredientStates.waiting_name, F.text)
async def got_ing_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddIngredientStates.waiting_unit)
    await message.answer("📏 O'lchov birligini kiriting (kg, litr, dona, metr...):")


@router.message(AddIngredientStates.waiting_unit, F.text)
async def got_ing_unit(message: Message, state: FSMContext) -> None:
    await state.update_data(unit=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddIngredientStates.waiting_stock)
    await message.answer("📦 Hozirgi zaxira miqdorini kiriting:")


@router.message(AddIngredientStates.waiting_stock, F.text)
async def got_ing_stock(message: Message, state: FSMContext) -> None:
    try:
        stock = float(message.text.strip().replace(",", "."))  # type: ignore[union-attr]
        if stock < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    await state.update_data(stock=stock)
    await state.set_state(AddIngredientStates.waiting_min_stock)
    await message.answer("⚠️ Minimal zaxira (bu miqdorga yetganda xabar yuboriladi):")


@router.message(AddIngredientStates.waiting_min_stock, F.text)
async def got_ing_min_stock(message: Message, state: FSMContext) -> None:
    try:
        min_stock = float(message.text.strip().replace(",", "."))  # type: ignore[union-attr]
        if min_stock < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    await state.update_data(min_stock=min_stock)
    await state.set_state(AddIngredientStates.waiting_price)
    await message.answer("💰 Birlik narxini kiriting (so'mda, 0 bo'lishi mumkin):")


@router.message(AddIngredientStates.waiting_price, F.text)
async def got_ing_price(message: Message, state: FSMContext) -> None:
    try:
        price = int(message.text.strip().replace(" ", "").replace(",", ""))  # type: ignore[union-attr]
        if price < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    await state.update_data(price_per_unit=price)
    data = await state.get_data()
    await state.set_state(AddIngredientStates.confirm)
    await message.answer(
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"📦 Nomi: {data['name']}\n"
        f"📏 O'lchov: {data['unit']}\n"
        f"📊 Zaxira: {data['stock']} {data['unit']}\n"
        f"⚠️ Minimal: {data['min_stock']} {data['unit']}\n"
        f"💰 Birlik narxi: {format_money(price)}",
        reply_markup=confirm_keyboard("rest:ing:confirm"),
    )


@router.callback_query(F.data == "rest:ing:confirm", AddIngredientStates.confirm)
async def confirm_add_ingredient(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    ing = await svc.add_ingredient(AddIngredientDTO(
        restaurant_id=data["restaurant_id"],
        name=data["name"],
        unit=data["unit"],
        stock=data["stock"],
        min_stock=data["min_stock"],
        price_per_unit=data["price_per_unit"],
    ))
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>{ing.name}</b> qo'shildi!",
        reply_markup=back_keyboard(f"rest:ing:{ing.restaurant_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:ing:view:"))
async def view_ingredient(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    ing_id = int(parts[3])
    unit_id = int(parts[4])
    svc = RestaurantService(session)
    ing = await svc.get_ingredient(ing_id)
    if ing is None:
        await callback.answer("Topilmadi", show_alert=True)
        return
    low = ing.stock <= ing.min_stock
    status = "⚠️ Kam!" if low else "✅ Yetarli"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🧪 <b>{ing.name}</b>\n\n"
        f"📏 O'lchov: {ing.unit}\n"
        f"📦 Zaxira: {ing.stock:.2f} {ing.unit}\n"
        f"⚠️ Minimal: {ing.min_stock:.2f} {ing.unit}\n"
        f"💰 Birlik narxi: {format_money(ing.price_per_unit)}\n"
        f"🔘 Holat: {status}",
        reply_markup=ingredient_keyboard(ing_id, unit_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:ing:stock:"))
async def start_update_stock(callback: CallbackQuery, state: FSMContext) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    ing_id = int(parts[3])
    unit_id = int(parts[4])
    await state.update_data(ing_id=ing_id, unit_id=unit_id)
    await state.set_state(UpdateStockStates.waiting_amount)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📦 Kirim miqdorini kiriting (manfiy son — chiqim):",
        reply_markup=back_keyboard(f"rest:ing:view:{ing_id}:{unit_id}"),
    )
    await callback.answer()


@router.message(UpdateStockStates.waiting_amount, F.text)
async def got_stock_update(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        delta = float(message.text.strip().replace(",", "."))  # type: ignore[union-attr]
    except ValueError:
        await message.answer("❌ To'g'ri raqam kiriting.")
        return
    data = await state.get_data()
    await state.clear()
    svc = RestaurantService(session)
    ing = await svc.update_stock(data["ing_id"], delta)
    sign = "+" if delta >= 0 else ""
    await message.answer(
        f"✅ Zaxira yangilandi!\n"
        f"📦 {ing.name}: {sign}{delta:.2f} → {ing.stock:.2f} {ing.unit}",
        reply_markup=back_keyboard(f"rest:ing:{data['unit_id']}"),
    )
