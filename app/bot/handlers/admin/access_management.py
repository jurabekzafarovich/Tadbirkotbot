from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.filters.role_filter import OwnerFilter
from app.core.constants import BUSINESS_TYPE_ICONS, ROLE_LABELS, Role
from app.core.exceptions import DuplicateAccessError
from app.db.models.user import User
from app.db.repositories.business import get_access_repo, get_business_repo
from app.db.repositories.user import get_user_repo
from app.services.business_service import BusinessService
from app.services.notification_service import NotificationService
from app.core.logger import logger

router = Router()
router.callback_query.filter(OwnerFilter())


async def _render_assign_list(callback: CallbackQuery, unit_id: int, session: AsyncSession) -> None:
    user_repo = get_user_repo(session)
    all_users = await user_repo.get_all(is_active=True)
    managers = [u for u in all_users if u.role != Role.SUPER_ADMIN]

    if not managers:
        await callback.answer("Hech qanday foydalanuvchi yo'q", show_alert=True)
        return

    access_repo = get_access_repo(session)
    buttons: list[list[InlineKeyboardButton]] = []
    for u in managers:
        has = await access_repo.has_access(u.id, unit_id)
        prefix = "✅ " if has else ""
        action = (
            f"unit:revoke_user:{unit_id}:{u.id}" if has
            else f"unit:grant_user:{unit_id}:{u.id}"
        )
        buttons.append([
            InlineKeyboardButton(
                text=f"{prefix}{u.full_name} — {ROLE_LABELS.get(u.role, u.role)}",
                callback_data=action,
            )
        ])

    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:managers:{unit_id}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "👥 <b>Menejer biriktirish</b>\n\n"
        "✅ — allaqachon biriktirilgan (bosish → o'chiradi)\n"
        "Boshqalar — bosish → biriktiradi:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


async def _render_user_access_list(callback: CallbackQuery, target_user_id: int, session: AsyncSession) -> None:
    user_repo = get_user_repo(session)
    target = await user_repo.get_by_id(target_user_id)
    if not target:
        await callback.answer("Foydalanuvchi topilmadi", show_alert=True)
        return

    unit_repo = get_business_repo(session)
    all_units = await unit_repo.get_active()
    access_repo = get_access_repo(session)

    buttons: list[list[InlineKeyboardButton]] = []
    for unit in all_units:
        has = await access_repo.has_access(target_user_id, unit.id)
        prefix = "✅ " if has else ""
        icon = BUSINESS_TYPE_ICONS.get(unit.type, "🏢")
        action = (
            f"user:revoke_unit:{target_user_id}:{unit.id}" if has
            else f"user:grant_unit:{target_user_id}:{unit.id}"
        )
        buttons.append([
            InlineKeyboardButton(text=f"{prefix}{icon} {unit.name}", callback_data=action)
        ])

    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"user:view:{target_user_id}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🏢 <b>{target.full_name}</b> — ruxsatlar\n\n"
        "✅ — biriktirilgan (bosish → o'chiradi)",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


@router.callback_query(F.data.startswith("unit:assign:"))
async def start_assign_manager(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await _render_assign_list(callback, unit_id, session)
    await callback.answer()


@router.callback_query(F.data.startswith("unit:grant_user:"))
async def grant_user_access(callback: CallbackQuery, session: AsyncSession, user: User) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    unit_id, target_user_id = int(parts[2]), int(parts[3])

    svc = BusinessService(session)
    try:
        await svc.grant_access(user_id=target_user_id, unit_id=unit_id, granted_by=user.id)
        target = await get_user_repo(session).get_by_id(target_user_id)
        unit = await get_business_repo(session).get_by_id(unit_id)
        if target and target.telegram_id and unit:
            await NotificationService(callback.bot).send(  # type: ignore[arg-type]
                target.telegram_id,
                f"✅ <b>Yangi ruxsat berildi!</b>\n\n🏢 {unit.name} nuqtasiga kirish huquqi qo'shildi.",
            )
        logger.info("access_granted", user_id=target_user_id, unit_id=unit_id)
        await callback.answer("✅ Ruxsat berildi", show_alert=True)
    except DuplicateAccessError:
        await callback.answer("Allaqachon biriktirilgan", show_alert=True)

    await _render_assign_list(callback, unit_id, session)


@router.callback_query(F.data.startswith("unit:revoke_user:"))
async def revoke_user_access(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    unit_id, target_user_id = int(parts[2]), int(parts[3])

    svc = BusinessService(session)
    await svc.revoke_access(user_id=target_user_id, unit_id=unit_id)

    target = await get_user_repo(session).get_by_id(target_user_id)
    unit = await get_business_repo(session).get_by_id(unit_id)
    if target and target.telegram_id and unit:
        await NotificationService(callback.bot).send(  # type: ignore[arg-type]
            target.telegram_id,
            f"⚠️ <b>Ruxsat bekor qilindi!</b>\n\n🏢 {unit.name} nuqtasiga kirish huquqingiz olib qolindi.",
        )
    logger.info("access_revoked", user_id=target_user_id, unit_id=unit_id)
    await callback.answer("🔕 Ruxsat olib qolindi", show_alert=True)
    await _render_assign_list(callback, unit_id, session)


@router.callback_query(F.data.startswith("user:access:"))
async def user_access_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    target_user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await _render_user_access_list(callback, target_user_id, session)
    await callback.answer()


@router.callback_query(F.data.startswith("user:grant_unit:"))
async def grant_unit_to_user(callback: CallbackQuery, session: AsyncSession, user: User) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    target_user_id, unit_id = int(parts[2]), int(parts[3])

    svc = BusinessService(session)
    try:
        await svc.grant_access(user_id=target_user_id, unit_id=unit_id, granted_by=user.id)
        target = await get_user_repo(session).get_by_id(target_user_id)
        unit = await get_business_repo(session).get_by_id(unit_id)
        if target and target.telegram_id and unit:
            await NotificationService(callback.bot).send(  # type: ignore[arg-type]
                target.telegram_id,
                f"✅ <b>Yangi ruxsat!</b>\n\n🏢 {unit.name} nuqtasiga kirish huquqi berildi.",
            )
        await callback.answer("✅ Ruxsat berildi", show_alert=True)
    except DuplicateAccessError:
        await callback.answer("Allaqachon biriktirilgan", show_alert=True)

    await _render_user_access_list(callback, target_user_id, session)


@router.callback_query(F.data.startswith("user:revoke_unit:"))
async def revoke_unit_from_user(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    target_user_id, unit_id = int(parts[2]), int(parts[3])

    svc = BusinessService(session)
    await svc.revoke_access(user_id=target_user_id, unit_id=unit_id)

    target = await get_user_repo(session).get_by_id(target_user_id)
    unit = await get_business_repo(session).get_by_id(unit_id)
    if target and target.telegram_id and unit:
        await NotificationService(callback.bot).send(  # type: ignore[arg-type]
            target.telegram_id,
            f"⚠️ <b>Ruxsat bekor!</b>\n\n🏢 {unit.name} nuqtasiga kirishingiz bekor qilindi.",
        )
    await callback.answer("🔕 Ruxsat olib qolindi", show_alert=True)
    await _render_user_access_list(callback, target_user_id, session)
