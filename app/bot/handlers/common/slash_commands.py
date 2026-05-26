from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import Role
from app.db.models.user import User

router = Router()


@router.message(Command("stats"))
async def cmd_stats(message: Message, user: User, session: AsyncSession) -> None:
    from app.services.finance_service import FinanceService
    from app.bot.handlers.finance.stats import _build_stats_text, _stats_keyboard
    owner_id = None if user.role == Role.SUPER_ADMIN else user.id
    svc = FinanceService(session)
    stats = await svc.get_today_summary(owner_id)
    await message.answer(
        _build_stats_text(stats),
        reply_markup=_stats_keyboard(user.role == Role.SUPER_ADMIN),
    )


@router.message(Command("profile"))
async def cmd_profile(message: Message, user: User, session: AsyncSession) -> None:
    from app.core.constants import BUSINESS_TYPE_ICONS, ROLE_LABELS
    from app.services.business_service import BusinessService
    from app.utils.formatters import format_datetime, format_phone
    from app.bot.handlers.common.profile import _profile_keyboard

    svc = BusinessService(session)
    units = await svc.get_user_units(user.id)
    phone_txt = format_phone(user.phone) if user.phone else "—"
    status = "✅ Faol" if user.is_active else "🚫 Bloklangan"

    units_lines = ""
    if units:
        lines = ["\n\n🏢 <b>Biriktirilgan nuqtalar:</b>"]
        for u in units:
            icon = BUSINESS_TYPE_ICONS.get(u.type, "🏢")
            lines.append(f"  {icon} {u.name}")
        units_lines = "\n".join(lines)

    text = (
        f"👤 <b>{user.full_name}</b>\n\n"
        f"🎭 Rol: {ROLE_LABELS.get(user.role, user.role)}\n"
        f"📱 Telefon: {phone_txt}\n"
        f"📅 Qo'shilgan: {format_datetime(user.created_at)}\n"
        f"🔘 Holat: {status}"
        f"{units_lines}"
    )
    await message.answer(text, reply_markup=_profile_keyboard())


# ─── SUPER ADMIN KOMANDALAR ───────────────────────────────────────────────────

@router.message(Command("users"))
async def cmd_users(message: Message, user: User) -> None:
    if user.role != Role.SUPER_ADMIN:
        return
    from app.bot.keyboards.owner_menu import users_menu
    await message.answer("👥 <b>Foydalanuvchilar boshqaruvi</b>", reply_markup=users_menu())


@router.message(Command("units"))
async def cmd_units(message: Message, user: User) -> None:
    if user.role != Role.SUPER_ADMIN:
        return
    from app.bot.keyboards.owner_menu import units_menu
    await message.answer("🏢 <b>Biznes nuqtalar</b>", reply_markup=units_menu())


@router.message(Command("pending"))
async def cmd_pending(message: Message, user: User, session: AsyncSession) -> None:
    if user.role != Role.SUPER_ADMIN:
        return
    from app.db.repositories.user import get_user_repo
    from app.bot.keyboards.owner_menu import tadbirkorlar_menu
    repo = get_user_repo(session)
    pending = await repo.get_pending()
    await message.answer(
        "⏳ <b>Kutayotgan tadbirkorlar</b>",
        reply_markup=tadbirkorlar_menu(len(pending)),
    )


@router.message(Command("backup"))
async def cmd_backup(message: Message, user: User, session: AsyncSession) -> None:
    if user.role != Role.SUPER_ADMIN:
        return
    from aiogram.types import BufferedInputFile
    from app.db.repositories.business import get_business_repo
    from app.db.repositories.user import get_user_repo
    from app.utils.report_builder import create_multi_sheet_excel
    from app.utils.datetime_helpers import now_tashkent
    from app.utils.formatters import format_datetime
    from app.core.constants import ROLE_LABELS, BUSINESS_TYPE_LABELS

    now = now_tashkent()
    user_repo = get_user_repo(session)
    unit_repo = get_business_repo(session)
    all_users = await user_repo.get_all()
    all_units = await unit_repo.get_all()

    user_rows: list[list[str | int | float]] = [
        [u.id, u.full_name, ROLE_LABELS.get(u.role, u.role),
         u.phone or "—", u.status or "active",
         "Faol" if u.is_active else "Bloklangan",
         format_datetime(u.created_at) if u.created_at else "—"]
        for u in all_users
    ]
    unit_rows: list[list[str | int | float]] = [
        [un.id, un.name, BUSINESS_TYPE_LABELS.get(un.type, un.type),
         un.address or "—", un.owner_id or "—",
         "Faol" if un.is_active else "Arxiv"]
        for un in all_units
    ]

    sheets = [
        ("Foydalanuvchilar", ["ID", "Ism", "Rol", "Telefon", "Status", "Holat", "Qo'shilgan"], user_rows),
        ("Biznes nuqtalar", ["ID", "Nomi", "Turi", "Manzil", "Egasi ID", "Holat"], unit_rows),
    ]
    buf = create_multi_sheet_excel(sheets)
    filename = f"backup_{now.strftime('%Y_%m_%d_%H%M')}.xlsx"
    await message.answer_document(
        document=BufferedInputFile(buf.read(), filename=filename),
        caption=f"💾 <b>Backup</b> — {now.strftime('%d.%m.%Y %H:%M')}",
    )


# ─── TADBIRKOR KOMANDALAR ─────────────────────────────────────────────────────

@router.message(Command("shops"))
async def cmd_shops(message: Message, user: User, session: AsyncSession) -> None:
    if user.role != Role.TADBIRKOR:
        return
    await _send_my_businesses(message, user, session, "shop", "🏪", "Do'konlarim", "do'kon")


@router.message(Command("restaurants"))
async def cmd_restaurants(message: Message, user: User, session: AsyncSession) -> None:
    if user.role != Role.TADBIRKOR:
        return
    await _send_my_businesses(message, user, session, "restaurant", "🍽️", "Restoranlarim", "restoran")


@router.message(Command("properties"))
async def cmd_properties(message: Message, user: User, session: AsyncSession) -> None:
    if user.role != Role.TADBIRKOR:
        return
    await _send_my_businesses(message, user, session, "property", "🏠", "Ijara uylarim", "ijara uy")


@router.message(Command("cars"))
async def cmd_cars(message: Message, user: User, session: AsyncSession) -> None:
    if user.role != Role.TADBIRKOR:
        return
    await _send_my_businesses(message, user, session, "car", "🚗", "Mashinalarim", "mashina")


async def _send_my_businesses(
    message: Message, user: User, session: AsyncSession,
    biz_type: str, icon: str, title: str, type_label: str
) -> None:
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    from app.db.repositories.business import get_business_repo

    units = await get_business_repo(session).get_by_type(biz_type, owner_id=user.id)
    active = [u for u in units if u.is_active]

    buttons: list[list[InlineKeyboardButton]] = []
    for u in active:
        buttons.append([InlineKeyboardButton(text=f"{icon} {u.name}", callback_data=f"unit:dashboard:{u.id}")])
    buttons.append([InlineKeyboardButton(text=f"➕ Yangi {type_label}", callback_data="unit:add")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")])

    text = f"{icon} <b>{title}</b> ({len(active)} ta)" if active else f"{icon} <b>{title}</b>\n\nHali qo'shilmagan."
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@router.message(Command("managers"))
async def cmd_managers(message: Message, user: User, session: AsyncSession) -> None:
    if user.role != Role.TADBIRKOR:
        return
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    from app.core.constants import ROLE_LABELS
    from app.db.repositories.user import get_user_repo

    managers = await get_user_repo(session).get_invited_by(user.id)
    buttons: list[list[InlineKeyboardButton]] = []
    for m in managers:
        status_icon = "🚫 " if not m.is_active else ""
        buttons.append([InlineKeyboardButton(
            text=f"{status_icon}{m.full_name} — {ROLE_LABELS.get(m.role, m.role)}",
            callback_data=f"tadbirkor:mgr_view:{m.id}",
        )])
    buttons.append([InlineKeyboardButton(text="➕ Yangi taklif", callback_data="tadbirkor:invite")])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")])

    text = f"👔 <b>Menejerlarim</b> ({len(managers)} ta)" if managers else "👔 <b>Menejerlarim</b>\n\nHali taklif qilmadingiz."
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@router.message(Command("invite"))
async def cmd_invite(message: Message, user: User) -> None:
    if user.role != Role.TADBIRKOR:
        return
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    await message.answer(
        "➕ <b>Menejer taklif qilish</b>\n\nQuyidagi tugmani bosing:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Taklif qilish", callback_data="tadbirkor:invite")]
        ]),
    )
