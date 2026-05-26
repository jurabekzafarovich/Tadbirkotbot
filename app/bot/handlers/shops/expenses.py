from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.shop_menu import EXPENSE_CATEGORIES, expense_category_keyboard
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.shop_states import AddExpenseStates
from app.db.models.user import User
from app.db.repositories.shop import get_expense_repo
from app.services.notification_service import NotificationService
from app.services.shop_service import CreateExpenseDTO, ShopService
from app.services.settings_service import SettingsService
from app.core.config import settings
from app.utils.formatters import format_money
from app.utils.datetime_helpers import now_tashkent
from app.core.logger import logger

router = Router()


@router.callback_query(F.data.startswith("shop:expense:"))
async def expense_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    today = now_tashkent().date()
    repo = get_expense_repo(session)
    expenses = await repo.get_today_expenses(shop_id)
    total_today = sum(e.amount for e in expenses)

    text = (
        f"💸 <b>Xarajatlar</b>\n\n"
        f"Bugun: {len(expenses)} ta xarajat | {format_money(total_today)}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Yangi xarajat", callback_data=f"expense:add:{shop_id}")],
            [InlineKeyboardButton(text="📋 Bugungi xarajatlar", callback_data=f"expense:list_today:{shop_id}")],
            [InlineKeyboardButton(text="📆 Oylik xarajatlar", callback_data=f"expense:list_month:{shop_id}")],
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"unit:dashboard:{shop_id}")],
        ]),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("expense:add:"))
async def start_add_expense(callback: CallbackQuery, state: FSMContext) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(shop_id=shop_id)
    await state.set_state(AddExpenseStates.waiting_category)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "💸 <b>Yangi xarajat</b>\n\nKategoriyani tanlang:",
        reply_markup=expense_category_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("expense:cat:"), AddExpenseStates.waiting_category)
async def got_expense_category(callback: CallbackQuery, state: FSMContext) -> None:
    category = callback.data.split(":")[2]  # type: ignore[union-attr]
    await state.update_data(category=category)
    await state.set_state(AddExpenseStates.waiting_amount)
    label = EXPENSE_CATEGORIES.get(category, category)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ Kategoriya: {label}\n\n💰 Miqdorni kiriting (so'mda):"
    )
    await callback.answer()


@router.message(AddExpenseStates.waiting_amount, F.text)
async def got_expense_amount(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ Musbat raqam kiriting.")
        return
    await state.update_data(amount=int(txt))
    await state.set_state(AddExpenseStates.waiting_description)
    await message.answer("📝 Izoh kiriting (ixtiyoriy):", reply_markup=skip_keyboard("skip_expense_desc"))


@router.callback_query(F.data == "skip_expense_desc", AddExpenseStates.waiting_description)
async def skip_expense_desc(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(description=None)
    await _show_expense_confirm(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddExpenseStates.waiting_description, F.text)
async def got_expense_desc(message: Message, state: FSMContext) -> None:
    await state.update_data(description=message.text.strip())  # type: ignore[union-attr]
    await _show_expense_confirm(message, state)


async def _show_expense_confirm(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddExpenseStates.confirm)
    category_label = EXPENSE_CATEGORIES.get(data["category"], data["category"])
    text = (
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"🏷️ Kategoriya: {category_label}\n"
        f"💰 Miqdor: {format_money(data['amount'])}\n"
        f"📝 Izoh: {data.get('description') or '—'}"
    )
    await message.answer(text, reply_markup=confirm_keyboard("expense:confirm_add"))


@router.callback_query(F.data == "expense:confirm_add", AddExpenseStates.confirm)
async def confirm_add_expense(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    shop_id = data["shop_id"]
    today = now_tashkent().date().isoformat()

    svc = ShopService(session)
    expense = await svc.create_expense(CreateExpenseDTO(
        shop_id=shop_id,
        category=data["category"],
        amount=data["amount"],
        description=data.get("description"),
        expense_date=today,
        created_by=user.id,
    ))
    await state.clear()
    logger.info("expense_created", expense_id=expense.id, amount=expense.amount)

    # Katta xarajat tekshirish
    settings_svc = SettingsService(session)
    sys_settings = await settings_svc.get()
    if expense.amount >= sys_settings.big_expense_limit:
        notif = NotificationService(callback.bot)  # type: ignore[arg-type]
        category_label = EXPENSE_CATEGORIES.get(expense.category, expense.category)
        from app.db.repositories.business import get_business_repo
        from app.db.repositories.user import get_user_repo
        unit = await get_business_repo(session).get_by_id(shop_id)
        alert_text = (
            f"🔴 <b>Katta xarajat!</b>\n\n"
            f"🏪 {unit.name if unit else '—'}\n"
            f"💰 {format_money(expense.amount)}\n"
            f"🏷️ {category_label}\n"
            f"📝 {expense.description or '—'}"
        )
        await notif.send(settings.owner_telegram_id, alert_text)
        # Agar unit bir tadbirkorga tegishli bo'lsa, unga ham xabar yuborish
        if unit and unit.owner_id:
            owner = await get_user_repo(session).get_by_id(unit.owner_id)
            if owner and owner.telegram_id and owner.telegram_id != settings.owner_telegram_id:
                await notif.send(owner.telegram_id, alert_text)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ Xarajat kiritildi: {format_money(expense.amount)}",
        reply_markup=back_keyboard(f"shop:expense:{shop_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("expense:list_today:"))
async def list_today_expenses(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    repo = get_expense_repo(session)
    expenses = await repo.get_today_expenses(shop_id)

    if not expenses:
        await callback.answer("Bugun xarajat yo'q", show_alert=True)
        return

    by_cat: dict[str, int] = {}
    for e in expenses:
        by_cat[e.category] = by_cat.get(e.category, 0) + e.amount

    lines = ["💸 <b>Bugungi xarajatlar:</b>\n"]
    for cat, total in by_cat.items():
        label = EXPENSE_CATEGORIES.get(cat, cat)
        lines.append(f"• {label}: {format_money(total)}")
    lines.append(f"\n💰 Jami: {format_money(sum(e.amount for e in expenses))}")

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"shop:expense:{shop_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("expense:list_month:"))
async def list_month_expenses(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    now = now_tashkent()
    repo = get_expense_repo(session)
    expenses = await repo.get_month_expenses(shop_id, now.year, now.month)

    if not expenses:
        await callback.answer("Bu oy xarajat yo'q", show_alert=True)
        return

    by_cat: dict[str, int] = {}
    for e in expenses:
        by_cat[e.category] = by_cat.get(e.category, 0) + e.amount

    lines = [f"💸 <b>{now.strftime('%B %Y')} xarajatlari:</b>\n"]
    for cat, total in sorted(by_cat.items(), key=lambda x: -x[1]):
        label = EXPENSE_CATEGORIES.get(cat, cat)
        lines.append(f"• {label}: {format_money(total)}")
    lines.append(f"\n💰 Jami: {format_money(sum(e.amount for e in expenses))}")

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=back_keyboard(f"shop:expense:{shop_id}"),
    )
    await callback.answer()
