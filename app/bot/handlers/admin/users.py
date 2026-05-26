from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.filters.role_filter import OwnerFilter
from app.bot.keyboards.owner_menu import (
    back_keyboard, confirm_keyboard, role_select_keyboard,
    skip_keyboard, user_action_keyboard, users_menu,
)
from app.bot.states.admin_states import AddUserStates
from app.core.constants import PAGE_SIZE, ROLE_LABELS
from app.core.exceptions import UserNotFoundError
from app.db.models.user import User
from app.db.repositories.user import get_user_repo
from app.services.notification_service import NotificationService
from app.services.user_service import CreateUserDTO, UserService
from app.utils.formatters import format_datetime, format_phone
from app.utils.pagination import build_pagination, get_offset
from app.core.logger import logger

router = Router()
router.message.filter(OwnerFilter())
router.callback_query.filter(OwnerFilter())


@router.callback_query(F.data == "admin:users")
async def users_panel(callback: CallbackQuery) -> None:
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👥 <b>Foydalanuvchilar boshqaruvi</b>",
        reply_markup=users_menu(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("user:list:"))
async def list_users(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    page = int(parts[2])
    role_filter = parts[3] if parts[3] != "all" else None

    svc = UserService(session)
    users, total = await svc.get_users_paginated(page, role=role_filter)

    if not users:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "👥 Foydalanuvchilar topilmadi.",
            reply_markup=users_menu(),
        )
        await callback.answer()
        return

    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    buttons: list[list[InlineKeyboardButton]] = []
    for u in users:
        icon = "🚫" if not u.is_active else ROLE_LABELS.get(u.role, "👤")[0]
        buttons.append([
            InlineKeyboardButton(
                text=f"{icon} {u.full_name} — {ROLE_LABELS.get(u.role, u.role)}",
                callback_data=f"user:view:{u.id}",
            )
        ])

    pagination = build_pagination(page, total, f"user:list:_:{role_filter or 'all'}")
    if pagination:
        buttons.append(pagination)
    buttons.append([InlineKeyboardButton(text="➕ Yangi qo'shish", callback_data="user:add")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="admin:users")])

    role_label = ROLE_LABELS.get(role_filter, "Barchasi") if role_filter else "Barchasi"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"👥 <b>Foydalanuvchilar</b> ({role_label})\n"
        f"Jami: {total} ta",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("user:view:"))
async def view_user(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    repo = get_user_repo(session)
    u = await repo.get_by_id(user_id)

    if u is None:
        await callback.answer("Foydalanuvchi topilmadi", show_alert=True)
        return

    status = "✅ Faol" if u.is_active else "🚫 Bloklangan"
    phone_txt = format_phone(u.phone) if u.phone else "—"
    tg_txt = f"@{u.telegram_id}" if u.telegram_id else "Hali kirmagan"

    text = (
        f"👤 <b>{u.full_name}</b>\n\n"
        f"🎭 Rol: {ROLE_LABELS.get(u.role, u.role)}\n"
        f"📱 Telefon: {phone_txt}\n"
        f"🆔 Telegram: {tg_txt}\n"
        f"📅 Qo'shilgan: {format_datetime(u.created_at)}\n"
        f"🔘 Holat: {status}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=user_action_keyboard(user_id, u.is_active),
    )
    await callback.answer()


@router.callback_query(F.data == "user:add")
async def start_add_user(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddUserStates.waiting_full_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👤 <b>Yangi foydalanuvchi qo'shish</b>\n\n"
        "Foydalanuvchining to'liq ismini kiriting:",
        reply_markup=back_keyboard("admin:users"),
    )
    await callback.answer()


@router.message(AddUserStates.waiting_full_name, F.text)
async def got_full_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()  # type: ignore[union-attr]
    if len(name) < 2:
        await message.answer("❌ Ism kamida 2 ta belgi bo'lishi kerak.")
        return
    await state.update_data(full_name=name)
    await state.set_state(AddUserStates.waiting_phone)
    await message.answer(
        "📱 Telefon raqamini kiriting (masalan: +998901234567)\n"
        "Yoki o'tkazib yuborish uchun tugmani bosing:",
        reply_markup=skip_keyboard("skip_phone"),
    )


@router.callback_query(F.data == "skip_phone", AddUserStates.waiting_phone)
async def skip_phone(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(phone=None)
    await state.set_state(AddUserStates.waiting_role)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🎭 Foydalanuvchi rolini tanlang:",
        reply_markup=role_select_keyboard(),
    )
    await callback.answer()


@router.message(AddUserStates.waiting_phone, F.text)
async def got_phone(message: Message, state: FSMContext) -> None:
    phone = message.text.strip()  # type: ignore[union-attr]
    await state.update_data(phone=phone)
    await state.set_state(AddUserStates.waiting_role)
    await message.answer(
        "🎭 Foydalanuvchi rolini tanlang:",
        reply_markup=role_select_keyboard(),
    )


@router.callback_query(F.data.startswith("role:"), AddUserStates.waiting_role)
async def got_role(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    role = callback.data.split(":")[1]  # type: ignore[union-attr]
    data = await state.get_data()

    # Role change flow: target_user_id mavjud bo'lsa, rolni to'g'ridan-to'g'ri o'zgartir
    if "target_user_id" in data:
        svc = UserService(session)
        await svc.change_role(data["target_user_id"], role)
        await state.clear()
        await callback.answer(f"✅ Rol o'zgartirildi: {ROLE_LABELS.get(role, role)}", show_alert=True)
        return

    # Add user flow: tasdiqlash ekranini ko'rsat
    await state.update_data(role=role)
    data = await state.get_data()
    text = (
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"👤 Ism: {data['full_name']}\n"
        f"📱 Telefon: {data.get('phone') or '—'}\n"
        f"🎭 Rol: {ROLE_LABELS.get(role, role)}"
    )
    await state.set_state(AddUserStates.confirm)
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=confirm_keyboard("user:confirm_add"),
    )
    await callback.answer()


@router.callback_query(F.data == "user:confirm_add", AddUserStates.confirm)
async def confirm_add_user(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User
) -> None:
    data = await state.get_data()
    svc = UserService(session)

    new_user = await svc.create_user(
        CreateUserDTO(
            full_name=data["full_name"],
            phone=data.get("phone"),
            role=data["role"],
            invited_by=user.id,
        )
    )
    invite = await svc.generate_invite(created_by=user.id, role=data["role"])
    await state.clear()

    bot = callback.bot  # type: ignore[union-attr]
    bot_info = await bot.get_me()
    invite_link = f"https://t.me/{bot_info.username}?start={invite.token}"

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Foydalanuvchi qo'shildi!</b>\n\n"
        f"👤 {new_user.full_name}\n"
        f"🎭 {ROLE_LABELS.get(new_user.role, new_user.role)}\n\n"
        f"🔗 <b>Invite havola (24 soat):</b>\n"
        f"<code>{invite_link}</code>",
        reply_markup=back_keyboard("admin:users"),
    )
    logger.info("user_created", user_id=new_user.id, role=new_user.role)
    await callback.answer()


@router.callback_query(F.data.startswith("user:block:"))
async def block_user(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    try:
        u = await svc.block_user(user_id)
        if u.telegram_id:
            notif = NotificationService(callback.bot)  # type: ignore[arg-type]
            await notif.send(u.telegram_id, "🚫 Sizning hisobingiz bloklandi. Egaga murojaat qiling.")
        await callback.answer("✅ Foydalanuvchi bloklandi", show_alert=True)
        await view_user(callback, session)
    except UserNotFoundError:
        await callback.answer("❌ Foydalanuvchi topilmadi", show_alert=True)


@router.callback_query(F.data.startswith("user:unblock:"))
async def unblock_user(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    try:
        u = await svc.unblock_user(user_id)
        if u.telegram_id:
            notif = NotificationService(callback.bot)  # type: ignore[arg-type]
            await notif.send(u.telegram_id, "✅ Sizning hisobingiz blokdan chiqarildi.")
        await callback.answer("✅ Blokdan chiqarildi", show_alert=True)
        await view_user(callback, session)
    except UserNotFoundError:
        await callback.answer("❌ Foydalanuvchi topilmadi", show_alert=True)


@router.callback_query(F.data.startswith("user:changerole:"))
async def change_role_start(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(target_user_id=user_id)
    await state.set_state(AddUserStates.waiting_role)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🎭 Yangi rolni tanlang:",
        reply_markup=role_select_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "cancel")
async def cancel_action(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    from app.bot.keyboards.owner_menu import admin_settings_menu
    await callback.message.edit_text(  # type: ignore[union-attr]
        "⚙️ <b>Sozlamalar</b>",
        reply_markup=admin_settings_menu(),
    )
    await callback.answer("Bekor qilindi")
