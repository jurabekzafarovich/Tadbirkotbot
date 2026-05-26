from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.user import User
from app.db.repositories.business import get_business_repo
from app.core.constants import BUSINESS_TYPE_ICONS, BUSINESS_TYPE_LABELS

router = Router()


@router.callback_query(F.data.startswith("unit:dashboard:"))
async def unit_dashboard(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    repo = get_business_repo(session)
    unit = await repo.get_by_id(unit_id)

    if unit is None:
        await callback.answer("Nuqta topilmadi", show_alert=True)
        return

    icon = BUSINESS_TYPE_ICONS.get(unit.type, "🏢")
    type_label = BUSINESS_TYPE_LABELS.get(unit.type, unit.type)
    address_txt = unit.address or "—"
    back_data = "menu:main"

    if unit.type == "shop":
        from app.bot.keyboards.shop_menu import shop_dashboard
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"{icon} <b>{unit.name}</b>\n📍 {address_txt}",
            reply_markup=shop_dashboard(unit_id),
        )
    elif unit.type == "restaurant":
        from app.services.restaurant_service import RestaurantService
        from app.bot.keyboards.restaurant_menu import restaurant_dashboard
        svc = RestaurantService(session)
        detail = await svc.get_detail(unit_id)
        if detail is None:
            await callback.message.edit_text(  # type: ignore[union-attr]
                f"🍽️ <b>{unit.name}</b>\n📍 {address_txt}\n\nMa'lumotlar kiritilmagan.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="➕ Sozlash", callback_data=f"rest:setup:{unit_id}")],
                    [InlineKeyboardButton(text="◀️ Orqaga", callback_data=back_data)],
                ]),
            )
        else:
            shift = await svc.get_open_shift(unit_id)
            cuisine = detail.cuisine_type or "—"
            await callback.message.edit_text(  # type: ignore[union-attr]
                f"🍽️ <b>{unit.name}</b>\n📍 {address_txt}\n🍴 Oshxona turi: {cuisine}",
                reply_markup=restaurant_dashboard(unit_id, shift is not None),
            )
    elif unit.type == "property":
        from app.services.property_service import PropertyService
        from app.bot.keyboards.property_menu import PROPERTY_STATUS_LABELS, property_dashboard
        from app.utils.formatters import format_money
        svc = PropertyService(session)
        detail = await svc.get_property_detail(unit_id)
        if detail is None:
            await callback.message.edit_text(  # type: ignore[union-attr]
                f"🏠 <b>{unit.name}</b>\n📍 {address_txt}\n\n"
                "Ma'lumotlar kiritilmagan.\nQuyidagi tugmani bosing:",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="➕ Ma'lumot qo'shish", callback_data=f"prop:setup:{unit_id}")],
                    [InlineKeyboardButton(text="◀️ Orqaga", callback_data=back_data)],
                ]),
            )
        else:
            status_label = PROPERTY_STATUS_LABELS.get(detail.status, detail.status)
            await callback.message.edit_text(  # type: ignore[union-attr]
                f"🏠 <b>{unit.name}</b>\n📍 {address_txt}\n\n"
                f"🛏 Xonalar: {detail.rooms} ta\n"
                f"📐 Maydon: {detail.area_m2} m²\n"
                f"💰 Oylik ijara: {format_money(detail.monthly_rent)}\n"
                f"💳 Depozit: {format_money(detail.deposit_amount)}\n"
                f"🔘 Holat: {status_label}",
                reply_markup=property_dashboard(unit_id, detail.status),
            )
    elif unit.type == "car":
        from app.services.car_service import CarService
        from app.bot.keyboards.car_menu import CAR_STATUS_LABELS, car_dashboard
        from app.utils.formatters import format_date, format_money
        svc = CarService(session)
        detail = await svc.get_car_detail(unit_id)
        if detail is None:
            await callback.message.edit_text(  # type: ignore[union-attr]
                f"🚗 <b>{unit.name}</b>\n📍 {address_txt}\n\nMa'lumotlar kiritilmagan.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="➕ Ma'lumot qo'shish", callback_data=f"car:setup:{unit_id}")],
                    [InlineKeyboardButton(text="◀️ Orqaga", callback_data=back_data)],
                ]),
            )
        else:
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
