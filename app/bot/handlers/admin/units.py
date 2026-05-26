from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.filters.role_filter import TadbirkorOrSuperAdminFilter
from app.bot.keyboards.owner_menu import (
    back_keyboard, confirm_keyboard, skip_keyboard,
    unit_action_keyboard, unit_type_keyboard, units_menu,
)
from app.bot.states.admin_states import AddUnitStates
from app.core.constants import BUSINESS_TYPE_ICONS, BUSINESS_TYPE_LABELS, ROLE_LABELS, Role
from app.core.exceptions import BusinessUnitNotFoundError
from app.db.models.user import User
from app.db.repositories.business import get_business_repo
from app.services.business_service import BusinessService, CreateUnitDTO
from app.utils.pagination import build_pagination
from app.core.logger import logger

router = Router()
router.message.filter(TadbirkorOrSuperAdminFilter())
router.callback_query.filter(TadbirkorOrSuperAdminFilter())


@router.callback_query(F.data == "admin:units")
async def units_panel(callback: CallbackQuery) -> None:
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🏢 <b>Biznes nuqtalar boshqaruvi</b>",
        reply_markup=units_menu(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("unit:list:"))
async def list_units(callback: CallbackQuery, session: AsyncSession, user: User) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    page = int(parts[2])
    type_filter = parts[3] if parts[3] != "all" else None

    svc = BusinessService(session)
    owner_id = user.id if user.role == Role.TADBIRKOR else None
    units, total = await svc.get_units_paginated(page, type_=type_filter, owner_id=owner_id)

    if not units:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "🏢 Biznes nuqtalar topilmadi.",
            reply_markup=units_menu(),
        )
        await callback.answer()
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for u in units:
        icon = BUSINESS_TYPE_ICONS.get(u.type, "🏢")
        status = "✅" if u.is_active else "📦"
        buttons.append([
            InlineKeyboardButton(
                text=f"{status} {icon} {u.name}",
                callback_data=f"unit:view:{u.id}",
            )
        ])

    pagination = build_pagination(page, total, f"unit:list:_:{type_filter or 'all'}")
    if pagination:
        buttons.append(pagination)
    buttons.append([InlineKeyboardButton(text="➕ Yangi qo'shish", callback_data="unit:add")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="admin:units")])

    type_label = BUSINESS_TYPE_LABELS.get(type_filter, "Barchasi") if type_filter else "Barchasi"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🏢 <b>Biznes nuqtalar</b> ({type_label})\nJami: {total} ta",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("unit:view:"))
async def view_unit(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    repo = get_business_repo(session)
    unit = await repo.get_by_id(unit_id)

    if unit is None:
        await callback.answer("Biznes nuqta topilmadi", show_alert=True)
        return

    icon = BUSINESS_TYPE_ICONS.get(unit.type, "🏢")
    type_label = BUSINESS_TYPE_LABELS.get(unit.type, unit.type)
    status = "✅ Faol" if unit.is_active else "📦 Arxivlangan"
    address_txt = unit.address or "—"

    text = (
        f"{icon} <b>{unit.name}</b>\n\n"
        f"🏷️ Tur: {type_label}\n"
        f"📍 Manzil: {address_txt}\n"
        f"🔘 Holat: {status}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=unit_action_keyboard(unit_id, unit.is_active),
    )
    await callback.answer()


@router.callback_query(F.data == "unit:add")
async def start_add_unit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddUnitStates.waiting_type)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🏢 <b>Yangi biznes nuqta qo'shish</b>\n\nTurini tanlang:",
        reply_markup=unit_type_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("utype:"), AddUnitStates.waiting_type)
async def got_unit_type(callback: CallbackQuery, state: FSMContext) -> None:
    utype = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(type=utype)
    await state.set_state(AddUnitStates.waiting_name)
    type_label = BUSINESS_TYPE_LABELS.get(utype, utype)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ Tur: {type_label}\n\n📝 Nuqtaning nomini kiriting:",
        reply_markup=back_keyboard("unit:add"),
    )
    await callback.answer()


@router.message(AddUnitStates.waiting_name, F.text)
async def got_unit_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()  # type: ignore[union-attr]
    if len(name) < 2:
        await message.answer("❌ Nom kamida 2 ta belgi bo'lishi kerak.")
        return
    await state.update_data(name=name)
    await state.set_state(AddUnitStates.waiting_address)
    await message.answer(
        "📍 Manzilni kiriting (yoki o'tkazib yuborish):",
        reply_markup=skip_keyboard("skip_address"),
    )


@router.callback_query(F.data == "skip_address", AddUnitStates.waiting_address)
async def skip_address(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(address=None)
    await state.set_state(AddUnitStates.confirm)
    data = await state.get_data()
    type_label = BUSINESS_TYPE_LABELS.get(data["type"], data["type"])
    icon = BUSINESS_TYPE_ICONS.get(data["type"], "🏢")
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"{icon} Nomi: {data['name']}\n"
        f"🏷️ Tur: {type_label}\n"
        f"📍 Manzil: —",
        reply_markup=confirm_keyboard("unit:confirm_add"),
    )
    await callback.answer()


@router.message(AddUnitStates.waiting_address, F.text)
async def got_unit_address(message: Message, state: FSMContext) -> None:
    address = message.text.strip()  # type: ignore[union-attr]
    await state.update_data(address=address)
    await state.set_state(AddUnitStates.confirm)
    data = await state.get_data()
    type_label = BUSINESS_TYPE_LABELS.get(data["type"], data["type"])
    icon = BUSINESS_TYPE_ICONS.get(data["type"], "🏢")
    await message.answer(
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"{icon} Nomi: {data['name']}\n"
        f"🏷️ Tur: {type_label}\n"
        f"📍 Manzil: {address}",
        reply_markup=confirm_keyboard("unit:confirm_add"),
    )


@router.callback_query(F.data == "unit:confirm_add", AddUnitStates.confirm)
async def confirm_add_unit(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = BusinessService(session)
    owner_id = user.id if user.role == Role.TADBIRKOR else None
    unit = await svc.create_unit(CreateUnitDTO(**data, owner_id=owner_id))
    await state.clear()

    icon = BUSINESS_TYPE_ICONS.get(unit.type, "🏢")
    type_label = BUSINESS_TYPE_LABELS.get(unit.type, unit.type)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Biznes nuqta qo'shildi!</b>\n\n"
        f"{icon} {unit.name}\n"
        f"🏷️ {type_label}",
        reply_markup=back_keyboard("admin:units"),
    )
    logger.info("unit_created", unit_id=unit.id, type=unit.type)
    await callback.answer()


@router.callback_query(F.data.startswith("unit:archive:"))
async def archive_unit(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = BusinessService(session)
    try:
        await svc.archive_unit(unit_id)
        await callback.answer("📦 Arxivlandi", show_alert=True)
        await view_unit(callback, session)
    except BusinessUnitNotFoundError:
        await callback.answer("❌ Topilmadi", show_alert=True)


@router.callback_query(F.data.startswith("unit:activate:"))
async def activate_unit(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = BusinessService(session)
    try:
        await svc.activate_unit(unit_id)
        await callback.answer("✅ Faollashtirildi", show_alert=True)
        await view_unit(callback, session)
    except BusinessUnitNotFoundError:
        await callback.answer("❌ Topilmadi", show_alert=True)


@router.callback_query(F.data.startswith("unit:managers:"))
async def view_unit_managers(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = BusinessService(session)
    managers = await svc.get_unit_managers(unit_id)

    if not managers:
        text = "👥 Bu nuqtaga hech qanday menejer biriktirilmagan."
    else:
        lines = [f"👥 <b>Menejerlar:</b>"]
        for m in managers:
            lines.append(f"• {m.user.full_name} — {ROLE_LABELS.get(m.user.role, m.user.role)}")
        text = "\n".join(lines)

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Menejer qo'shish", callback_data=f"unit:assign:{unit_id}")],
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:view:{unit_id}")],
        ]),
    )
    await callback.answer()
