from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.filters.role_filter import TadbirkorFilter
from app.bot.keyboards.owner_menu import (
    back_keyboard, confirm_keyboard, invite_role_keyboard,
    skip_keyboard, tadbirkor_manager_keyboard, tadbirkor_settings_menu,
)
from app.bot.states.admin_states import InviteManagerStates
from app.core.constants import BUSINESS_TYPE_ICONS, ROLE_LABELS
from app.core.exceptions import DuplicateAccessError, UserNotFoundError
from app.db.models.user import User
from app.db.repositories.business import get_access_repo, get_business_repo
from app.db.repositories.user import get_user_repo
from app.services.business_service import BusinessService
from app.services.notification_service import NotificationService
from app.services.user_service import CreateUserDTO, UserService
from app.utils.formatters import format_datetime, format_phone
from app.core.logger import logger

router = Router()
router.message.filter(TadbirkorFilter())
router.callback_query.filter(TadbirkorFilter())


# ─── SETTINGS PANEL ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "tadbirkor:settings")
async def tadbirkor_settings(callback: CallbackQuery) -> None:
    await callback.message.edit_text(  # type: ignore[union-attr]
        "⚙️ <b>Sozlamalar</b>",
        reply_markup=tadbirkor_settings_menu(),
    )
    await callback.answer()


# ─── MANAGERS LIST ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "tadbirkor:managers")
async def list_managers(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    user_repo = get_user_repo(session)
    managers = await user_repo.get_invited_by(user.id)

    if not managers:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "👔 <b>Menejerlarim</b>\n\nHali menejer taklif qilmadingiz.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="➕ Taklif qilish", callback_data="tadbirkor:invite")],
                [InlineKeyboardButton(text="◀️ Orqaga", callback_data="tadbirkor:settings")],
            ]),
        )
        await callback.answer()
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for m in managers:
        status_icon = "🚫 " if not m.is_active else ""
        role_label = ROLE_LABELS.get(m.role, m.role)
        buttons.append([
            InlineKeyboardButton(
                text=f"{status_icon}{m.full_name} — {role_label}",
                callback_data=f"tadbirkor:mgr_view:{m.id}",
            )
        ])

    buttons.append([InlineKeyboardButton(text="➕ Yangi taklif", callback_data="tadbirkor:invite")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="tadbirkor:settings")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"👔 <b>Menejerlarim</b>\nJami: {len(managers)} ta",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


# ─── MANAGER VIEW ─────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("tadbirkor:mgr_view:"))
async def view_manager(callback: CallbackQuery, session: AsyncSession) -> None:
    mgr_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    user_repo = get_user_repo(session)
    m = await user_repo.get_by_id(mgr_id)

    if m is None:
        await callback.answer("Foydalanuvchi topilmadi", show_alert=True)
        return

    status = "✅ Faol" if m.is_active else "🚫 Bloklangan"
    phone_txt = format_phone(m.phone) if m.phone else "—"
    tg_txt = f"@{m.telegram_id}" if m.telegram_id else "Hali kirmagan"

    text = (
        f"👤 <b>{m.full_name}</b>\n\n"
        f"🎭 Rol: {ROLE_LABELS.get(m.role, m.role)}\n"
        f"📱 Telefon: {phone_txt}\n"
        f"🆔 Telegram: {tg_txt}\n"
        f"📅 Qo'shilgan: {format_datetime(m.created_at)}\n"
        f"🔘 Holat: {status}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=tadbirkor_manager_keyboard(mgr_id, m.is_active),
    )
    await callback.answer()


# ─── BLOCK / UNBLOCK ──────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("tadbirkor:mgr_block:"))
async def block_manager(callback: CallbackQuery, session: AsyncSession) -> None:
    mgr_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    try:
        m = await svc.block_user(mgr_id)
        if m.telegram_id:
            await NotificationService(callback.bot).send(  # type: ignore[arg-type]
                m.telegram_id,
                "🚫 Sizning hisobingiz bloklandi. Tadbirkorga murojaat qiling.",
            )
        await callback.answer("✅ Bloklandi", show_alert=True)
    except UserNotFoundError:
        await callback.answer("❌ Topilmadi", show_alert=True)
        return
    await view_manager(callback, session)


@router.callback_query(F.data.startswith("tadbirkor:mgr_unblock:"))
async def unblock_manager(callback: CallbackQuery, session: AsyncSession) -> None:
    mgr_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    try:
        m = await svc.unblock_user(mgr_id)
        if m.telegram_id:
            await NotificationService(callback.bot).send(  # type: ignore[arg-type]
                m.telegram_id,
                "✅ Sizning hisobingiz blokdan chiqarildi.",
            )
        await callback.answer("✅ Blokdan chiqarildi", show_alert=True)
    except UserNotFoundError:
        await callback.answer("❌ Topilmadi", show_alert=True)
        return
    await view_manager(callback, session)


# ─── ACCESS MANAGEMENT ────────────────────────────────────────────────────────

async def _render_manager_access(
    callback: CallbackQuery, mgr_id: int, owner: User, session: AsyncSession
) -> None:
    user_repo = get_user_repo(session)
    target = await user_repo.get_by_id(mgr_id)
    if not target:
        await callback.answer("Foydalanuvchi topilmadi", show_alert=True)
        return

    unit_repo = get_business_repo(session)
    my_units = await unit_repo.get_owner_units(owner.id)
    access_repo = get_access_repo(session)

    if not my_units:
        await callback.answer("Sizda hech qanday faol biznes yo'q", show_alert=True)
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for unit in my_units:
        has = await access_repo.has_access(mgr_id, unit.id)
        prefix = "✅ " if has else ""
        icon = BUSINESS_TYPE_ICONS.get(unit.type, "🏢")
        action = (
            f"tadbirkor:revoke:{mgr_id}:{unit.id}" if has
            else f"tadbirkor:grant:{mgr_id}:{unit.id}"
        )
        buttons.append([InlineKeyboardButton(text=f"{prefix}{icon} {unit.name}", callback_data=action)])

    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"tadbirkor:mgr_view:{mgr_id}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🏢 <b>{target.full_name}</b> — ruxsatlar\n\n"
        "✅ — biriktirilgan (bosish → o'chiradi)\n"
        "Boshqalar — bosish → biriktiradi:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


@router.callback_query(F.data.startswith("tadbirkor:mgr_access:"))
async def manager_access_panel(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    mgr_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await _render_manager_access(callback, mgr_id, user, session)
    await callback.answer()


@router.callback_query(F.data.startswith("tadbirkor:grant:"))
async def grant_access(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    mgr_id, unit_id = int(parts[2]), int(parts[3])

    svc = BusinessService(session)
    unit_repo = get_business_repo(session)
    unit = await unit_repo.get_by_id(unit_id)

    # Ensure unit belongs to this tadbirkor
    if unit is None or unit.owner_id != user.id:
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    try:
        await svc.grant_access(user_id=mgr_id, unit_id=unit_id, granted_by=user.id)
        target = await get_user_repo(session).get_by_id(mgr_id)
        if target and target.telegram_id and unit:
            await NotificationService(callback.bot).send(  # type: ignore[arg-type]
                target.telegram_id,
                f"✅ <b>Yangi ruxsat!</b>\n\n🏢 {unit.name} nuqtasiga kirish huquqi berildi.",
            )
        logger.info("tadbirkor_access_granted", mgr_id=mgr_id, unit_id=unit_id, by=user.id)
        await callback.answer("✅ Ruxsat berildi", show_alert=True)
    except DuplicateAccessError:
        await callback.answer("Allaqachon biriktirilgan", show_alert=True)

    await _render_manager_access(callback, mgr_id, user, session)


@router.callback_query(F.data.startswith("tadbirkor:revoke:"))
async def revoke_access(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    mgr_id, unit_id = int(parts[2]), int(parts[3])

    unit_repo = get_business_repo(session)
    unit = await unit_repo.get_by_id(unit_id)

    if unit is None or unit.owner_id != user.id:
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    svc = BusinessService(session)
    await svc.revoke_access(user_id=mgr_id, unit_id=unit_id)

    target = await get_user_repo(session).get_by_id(mgr_id)
    if target and target.telegram_id and unit:
        await NotificationService(callback.bot).send(  # type: ignore[arg-type]
            target.telegram_id,
            f"⚠️ <b>Ruxsat bekor qilindi!</b>\n\n🏢 {unit.name} nuqtasiga kirish huquqingiz olib qolindi.",
        )
    logger.info("tadbirkor_access_revoked", mgr_id=mgr_id, unit_id=unit_id, by=user.id)
    await callback.answer("🔕 Ruxsat olib qolindi", show_alert=True)
    await _render_manager_access(callback, mgr_id, user, session)


# ─── INVITE FLOW ──────────────────────────────────────────────────────────────

@router.callback_query(F.data == "tadbirkor:invite")
async def start_invite(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(InviteManagerStates.waiting_full_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "➕ <b>Yangi menejer taklif qilish</b>\n\n"
        "Menejerning to'liq ismini kiriting:",
        reply_markup=back_keyboard("tadbirkor:settings"),
    )
    await callback.answer()


@router.message(InviteManagerStates.waiting_full_name, F.text)
async def invite_got_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()  # type: ignore[union-attr]
    if len(name) < 2:
        await message.answer("❌ Ism kamida 2 ta belgi bo'lishi kerak.")
        return
    await state.update_data(full_name=name)
    await state.set_state(InviteManagerStates.waiting_phone)
    await message.answer(
        "📱 Telefon raqamini kiriting (masalan: +998901234567)\n"
        "Yoki o'tkazib yuborish uchun tugmani bosing:",
        reply_markup=skip_keyboard("tadbirkor:skip_phone"),
    )


@router.callback_query(F.data == "tadbirkor:skip_phone", InviteManagerStates.waiting_phone)
async def invite_skip_phone(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(phone=None)
    await state.set_state(InviteManagerStates.waiting_role)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🎭 Menejer rolini tanlang:",
        reply_markup=invite_role_keyboard(),
    )
    await callback.answer()


@router.message(InviteManagerStates.waiting_phone, F.text)
async def invite_got_phone(message: Message, state: FSMContext) -> None:
    await state.update_data(phone=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(InviteManagerStates.waiting_role)
    await message.answer(
        "🎭 Menejer rolini tanlang:",
        reply_markup=invite_role_keyboard(),
    )


@router.callback_query(F.data.startswith("inviterole:"), InviteManagerStates.waiting_role)
async def invite_got_role(callback: CallbackQuery, state: FSMContext) -> None:
    role = callback.data.split(":")[1]  # type: ignore[union-attr]
    await state.update_data(role=role)
    data = await state.get_data()
    await state.set_state(InviteManagerStates.confirm)
    text = (
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"👤 Ism: {data['full_name']}\n"
        f"📱 Telefon: {data.get('phone') or '—'}\n"
        f"🎭 Rol: {ROLE_LABELS.get(role, role)}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=confirm_keyboard("tadbirkor:confirm_invite"),
    )
    await callback.answer()


@router.callback_query(F.data == "tadbirkor:confirm_invite", InviteManagerStates.confirm)
async def confirm_invite(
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

    bot_info = await callback.bot.get_me()  # type: ignore[union-attr]
    invite_link = f"https://t.me/{bot_info.username}?start={invite.token}"

    logger.info("invite_created", new_user_id=new_user.id, by=user.id)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Menejer qo'shildi!</b>\n\n"
        f"👤 {new_user.full_name}\n"
        f"🎭 {ROLE_LABELS.get(new_user.role, new_user.role)}\n\n"
        f"🔗 <b>Invite havola (24 soat):</b>\n"
        f"<code>{invite_link}</code>\n\n"
        "Bu havolani menejerga yuboring. U havolaga bosib botga kiradi.",
        reply_markup=back_keyboard("tadbirkor:managers"),
    )
    await callback.answer()
