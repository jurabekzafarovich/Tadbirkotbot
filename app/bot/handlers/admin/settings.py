from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.filters.role_filter import OwnerFilter
from app.bot.keyboards.owner_menu import (
    admin_settings_menu, back_keyboard, notifications_settings_keyboard,
)
from app.bot.states.admin_states import EditSettingsStates
from app.services.settings_service import SettingsService
from app.utils.formatters import format_money
from app.utils.datetime_helpers import now_tashkent

router = Router()
router.message.filter(OwnerFilter())
router.callback_query.filter(OwnerFilter())


@router.callback_query(F.data == "admin:settings")
async def settings_panel(callback: CallbackQuery) -> None:
    await callback.message.edit_text(  # type: ignore[union-attr]
        "⚙️ <b>Tizim sozlamalari</b>",
        reply_markup=admin_settings_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:notifications")
async def notifications_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    svc = SettingsService(session)
    s = await svc.get()
    text = (
        f"🔔 <b>Bildirishnoma sozlamalari</b>\n\n"
        f"💰 Katta xarajat limiti: {format_money(s.big_expense_limit)}\n"
        f"🕘 Kunlik xulosa: soat {s.daily_summary_hour}:00\n"
        f"🌙 Jimlik: {s.quiet_start}:00 — {s.quiet_end}:00"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=notifications_settings_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "settings:expense_limit")
async def start_expense_limit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(EditSettingsStates.waiting_expense_limit)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "💰 <b>Katta xarajat limiti</b>\n\n"
        "Yangi limitni so'mda kiriting (masalan: 5000000):",
        reply_markup=back_keyboard("admin:notifications"),
    )
    await callback.answer()


@router.message(EditSettingsStates.waiting_expense_limit, F.text)
async def set_expense_limit(message: Message, state: FSMContext, session: AsyncSession) -> None:
    text = message.text.strip().replace(" ", "").replace(",", "")  # type: ignore[union-attr]
    if not text.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    amount = int(text)
    if amount < 100_000:
        await message.answer("❌ Minimal limit 100 000 so'm.")
        return

    svc = SettingsService(session)
    await svc.update_expense_limit(amount)
    await state.clear()
    await message.answer(
        f"✅ Katta xarajat limiti yangilandi: <b>{format_money(amount)}</b>",
        reply_markup=notifications_settings_keyboard(),
    )


@router.callback_query(F.data == "settings:summary_hour")
async def start_summary_hour(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(EditSettingsStates.waiting_summary_hour)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🕘 <b>Kunlik xulosa vaqti</b>\n\n"
        "Soatni kiriting (0-23):",
        reply_markup=back_keyboard("admin:notifications"),
    )
    await callback.answer()


@router.message(EditSettingsStates.waiting_summary_hour, F.text)
async def set_summary_hour(message: Message, state: FSMContext, session: AsyncSession) -> None:
    text = message.text.strip()  # type: ignore[union-attr]
    if not text.isdigit() or not (0 <= int(text) <= 23):
        await message.answer("❌ 0 dan 23 gacha raqam kiriting.")
        return

    svc = SettingsService(session)
    await svc.update_summary_hour(int(text))
    await state.clear()
    await message.answer(
        f"✅ Kunlik xulosa vaqti: soat <b>{text}:00</b>",
        reply_markup=notifications_settings_keyboard(),
    )


@router.callback_query(F.data == "settings:quiet_hours")
async def start_quiet_hours(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(EditSettingsStates.waiting_quiet_start)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🌙 <b>Jimlik vaqti boshlanishi</b>\n\n"
        "Boshlanish soatini kiriting (0-23):",
        reply_markup=back_keyboard("admin:notifications"),
    )
    await callback.answer()


@router.message(EditSettingsStates.waiting_quiet_start, F.text)
async def set_quiet_start(message: Message, state: FSMContext) -> None:
    text = message.text.strip()  # type: ignore[union-attr]
    if not text.isdigit() or not (0 <= int(text) <= 23):
        await message.answer("❌ 0 dan 23 gacha raqam kiriting.")
        return
    await state.update_data(quiet_start=int(text))
    await state.set_state(EditSettingsStates.waiting_quiet_end)
    await message.answer("Jimlik tugash soatini kiriting (0-23):")


@router.message(EditSettingsStates.waiting_quiet_end, F.text)
async def set_quiet_end(message: Message, state: FSMContext, session: AsyncSession) -> None:
    text = message.text.strip()  # type: ignore[union-attr]
    if not text.isdigit() or not (0 <= int(text) <= 23):
        await message.answer("❌ 0 dan 23 gacha raqam kiriting.")
        return
    data = await state.get_data()
    svc = SettingsService(session)
    await svc.update_quiet_hours(data["quiet_start"], int(text))
    await state.clear()
    await message.answer(
        f"✅ Jimlik vaqti: <b>{data['quiet_start']}:00 — {text}:00</b>",
        reply_markup=notifications_settings_keyboard(),
    )


@router.callback_query(F.data == "admin:backup")
async def request_backup(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer("⏳ Backup tayyorlanmoqda...")
    now = now_tashkent()

    from app.db.repositories.business import get_business_repo, get_access_repo
    from app.db.repositories.user import get_user_repo
    from app.utils.report_builder import create_multi_sheet_excel
    from app.core.constants import ROLE_LABELS, BUSINESS_TYPE_LABELS

    user_repo = get_user_repo(session)
    unit_repo = get_business_repo(session)

    all_users = await user_repo.get_all()
    all_units = await unit_repo.get_all()

    from app.utils.formatters import format_datetime
    user_rows: list[list[str | int | float]] = []
    for u in all_users:
        user_rows.append([
            u.id,
            u.full_name,
            ROLE_LABELS.get(u.role, u.role),
            u.phone or "—",
            u.status or "active",
            "Faol" if u.is_active else "Bloklangan",
            format_datetime(u.created_at) if u.created_at else "—",
        ])

    unit_rows: list[list[str | int | float]] = []
    for un in all_units:
        unit_rows.append([
            un.id,
            un.name,
            BUSINESS_TYPE_LABELS.get(un.type, un.type),
            un.address or "—",
            un.owner_id or "—",
            "Faol" if un.is_active else "Arxiv",
        ])

    sheets = [
        (
            "Foydalanuvchilar",
            ["ID", "Ism", "Rol", "Telefon", "Status", "Holat", "Qo'shilgan"],
            user_rows,
        ),
        (
            "Biznes nuqtalar",
            ["ID", "Nomi", "Turi", "Manzil", "Egasi ID", "Holat"],
            unit_rows,
        ),
    ]

    buf = create_multi_sheet_excel(sheets)
    filename = f"backup_{now.strftime('%Y_%m_%d_%H%M')}.xlsx"

    await callback.message.answer_document(  # type: ignore[union-attr]
        document=BufferedInputFile(buf.read(), filename=filename),
        caption=(
            f"💾 <b>Tizim Backup</b>\n"
            f"📅 {now.strftime('%d.%m.%Y %H:%M')}\n"
            f"👥 Foydalanuvchilar: {len(all_users)} ta\n"
            f"🏢 Biznes nuqtalar: {len(all_units)} ta"
        ),
    )
