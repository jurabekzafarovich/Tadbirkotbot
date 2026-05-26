from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.filters.role_filter import SuperAdminFilter
from app.bot.keyboards.owner_menu import (
    approve_reject_keyboard, back_keyboard, tadbirkorlar_menu,
)
from app.core.constants import ROLE_LABELS
from app.db.repositories.user import get_user_repo
from app.services.notification_service import NotificationService
from app.services.user_service import UserService
from app.utils.formatters import format_datetime

router = Router()
router.callback_query.filter(SuperAdminFilter())


@router.callback_query(F.data == "sa:tadbirkorlar")
async def tadbirkorlar_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    repo = get_user_repo(session)
    pending = await repo.get_pending()
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👥 <b>Tadbirkorlar boshqaruvi</b>",
        reply_markup=tadbirkorlar_menu(len(pending)),
    )
    await callback.answer()


@router.callback_query(F.data == "sa:pending")
async def show_pending(callback: CallbackQuery, session: AsyncSession) -> None:
    repo = get_user_repo(session)
    pending = await repo.get_pending()

    if not pending:
        await callback.answer("Kutayotgan arizalar yo'q", show_alert=True)
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for u in pending:
        buttons.append([InlineKeyboardButton(
            text=f"👤 {u.full_name} | {u.phone or '—'}",
            callback_data=f"sa:view:{u.id}",
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="sa:tadbirkorlar")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"⏳ <b>Tasdiqlash kutilayotgan arizalar: {len(pending)} ta</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data == "sa:active_list")
async def show_active_tadbirkorlar(callback: CallbackQuery, session: AsyncSession) -> None:
    repo = get_user_repo(session)
    tadbirkorlar = await repo.get_tadbirkorlar()

    if not tadbirkorlar:
        await callback.answer("Faol tadbirkorlar yo'q", show_alert=True)
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for u in tadbirkorlar:
        buttons.append([InlineKeyboardButton(
            text=f"✅ {u.full_name}",
            callback_data=f"sa:view:{u.id}",
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="sa:tadbirkorlar")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Faol tadbirkorlar: {len(tadbirkorlar)} ta</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sa:view:"))
async def view_tadbirkor(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    repo = get_user_repo(session)
    u = await repo.get_by_id(user_id)
    if not u:
        await callback.answer("Topilmadi", show_alert=True)
        return

    from app.db.repositories.business import get_business_repo
    units = await get_business_repo(session).get_owner_units(u.id)
    status_map = {"pending": "⏳ Kutilmoqda", "active": "✅ Faol", "blocked": "🚫 Bloklangan", "rejected": "❌ Rad etilgan"}
    status_label = status_map.get(u.status, u.status)

    units_txt = "\n".join(f"  • {un.name} ({un.type})" for un in units) or "  —"

    buttons: list[list[InlineKeyboardButton]] = []
    if u.status == "pending":
        buttons.append([
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"sa:approve:{u.id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"sa:reject:{u.id}"),
        ])
    elif u.status == "active":
        buttons.append([InlineKeyboardButton(text="🚫 Bloklash", callback_data=f"sa:block:{u.id}")])
    elif u.status in ("blocked", "rejected"):
        buttons.append([InlineKeyboardButton(text="✅ Faollashtirish", callback_data=f"sa:restore:{u.id}")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="sa:tadbirkorlar")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"👤 <b>{u.full_name}</b>\n\n"
        f"📱 Telefon: {u.phone or '—'}\n"
        f"🆔 TG ID: {u.telegram_id or '—'}\n"
        f"📅 Ro'yxat: {format_datetime(u.created_at)}\n"
        f"🔘 Holat: {status_label}\n\n"
        f"🏢 Bizneslari:\n{units_txt}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sa:approve:"))
async def approve_tadbirkor(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    u = await svc.approve_tadbirkor(user_id)

    notif = NotificationService(callback.bot)  # type: ignore[arg-type]
    if u.telegram_id:
        await notif.send(
            u.telegram_id,
            "✅ <b>Arizangiz tasdiqlandi!</b>\n\n"
            "Botdan foydalanishni boshlashingiz mumkin.\n"
            "/start buyrug'ini yuboring.",
        )

    await callback.answer(f"✅ {u.full_name} tasdiqlandi", show_alert=True)
    await tadbirkorlar_panel(callback, session)


@router.callback_query(F.data.startswith("sa:reject:"))
async def reject_tadbirkor(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    u = await svc.reject_tadbirkor(user_id)

    notif = NotificationService(callback.bot)  # type: ignore[arg-type]
    if u.telegram_id:
        await notif.send(
            u.telegram_id,
            "❌ <b>Arizangiz rad etildi.</b>\n\n"
            "Qo'shimcha ma'lumot uchun administratorga murojaat qiling.",
        )

    await callback.answer(f"❌ {u.full_name} rad etildi", show_alert=True)
    await tadbirkorlar_panel(callback, session)


@router.callback_query(F.data.startswith("sa:block:"))
async def block_tadbirkor(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    u = await svc.block_user(user_id)
    await get_user_repo(session).update(user_id, status="blocked")

    notif = NotificationService(callback.bot)  # type: ignore[arg-type]
    if u.telegram_id:
        await notif.send(u.telegram_id, "🚫 Hisobingiz vaqtincha bloklandi.")

    await callback.answer("🚫 Bloklandi", show_alert=True)
    await view_tadbirkor(callback, session)


@router.callback_query(F.data.startswith("sa:restore:"))
async def restore_tadbirkor(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = UserService(session)
    u = await svc.approve_tadbirkor(user_id)

    notif = NotificationService(callback.bot)  # type: ignore[arg-type]
    if u.telegram_id:
        await notif.send(u.telegram_id, "✅ Hisobingiz faollashtirildi!")

    await callback.answer("✅ Faollashtirildi", show_alert=True)
    await view_tadbirkor(callback, session)
