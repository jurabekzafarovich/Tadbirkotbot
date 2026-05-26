from io import BytesIO
from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.shop_menu import report_menu
from app.bot.keyboards.owner_menu import back_keyboard
from app.db.repositories.business import get_business_repo
from app.services.shop_service import ShopService
from app.utils.formatters import format_money
from app.utils.datetime_helpers import now_tashkent
from app.utils.report_builder import create_excel

router = Router()


@router.callback_query(F.data.startswith("shop:report:"))
async def report_panel(callback: CallbackQuery) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📊 <b>Hisobotlar</b>",
        reply_markup=report_menu(shop_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:report_today:"))
async def today_report(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    svc = ShopService(session)
    report = await svc.today_report(shop_id)

    unit_repo = get_business_repo(session)
    unit = await unit_repo.get_by_id(shop_id)
    shop_name = unit.name if unit else "Do'kon"
    today = now_tashkent().strftime("%d.%m.%Y")

    text = (
        f"📊 <b>{shop_name} — {today}</b>\n\n"
        f"💰 Tushum: {format_money(report['revenue'])}\n"
        f"💸 Xarajat: {format_money(report['expense'])}\n"
        f"📈 Foyda: {format_money(report['profit'])}\n"
        f"🛒 Savdolar: {report['sale_count']} ta"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=back_keyboard(f"shop:report:{shop_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:report_month:"))
async def month_report(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    now = now_tashkent()
    svc = ShopService(session)
    report = await svc.month_report(shop_id, now.year, now.month)

    unit_repo = get_business_repo(session)
    unit = await unit_repo.get_by_id(shop_id)
    shop_name = unit.name if unit else "Do'kon"

    top_lines = ""
    if report["top_products"]:
        top_lines = "\n\n🏆 <b>Top mahsulotlar:</b>\n" + "\n".join(
            f"{i+1}. {name} — {qty} ta" for i, (name, qty) in enumerate(report["top_products"])
        )

    exp_lines = ""
    if report["expense_by_cat"]:
        from app.bot.keyboards.shop_menu import EXPENSE_CATEGORIES
        exp_lines = "\n\n💸 <b>Xarajatlar:</b>\n" + "\n".join(
            f"• {EXPENSE_CATEGORIES.get(cat, cat)}: {format_money(amt)}"
            for cat, amt in report["expense_by_cat"].items()
        )

    text = (
        f"📆 <b>{shop_name} — {now.strftime('%B %Y')}</b>\n\n"
        f"💰 Tushum: {format_money(report['revenue'])}\n"
        f"💸 Xarajat: {format_money(report['expense'])}\n"
        f"📈 Foyda: {format_money(report['profit'])}\n"
        f"🛒 Savdolar: {report['sale_count']} ta"
        f"{top_lines}{exp_lines}"
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=back_keyboard(f"shop:report:{shop_id}"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:report_excel:"))
async def export_excel(callback: CallbackQuery, session: AsyncSession) -> None:
    shop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    now = now_tashkent()

    from app.db.repositories.shop import get_sale_repo, get_expense_repo
    sale_repo = get_sale_repo(session)
    expense_repo = get_expense_repo(session)

    sales = await sale_repo.get_month_sales(shop_id, now.year, now.month)
    expenses = await expense_repo.get_month_expenses(shop_id, now.year, now.month)

    from app.utils.formatters import format_datetime
    sale_rows = []
    for s in sales:
        pm = {"cash": "Naqd", "card": "Karta", "credit": "Muddatli"}.get(s.payment_method, s.payment_method)
        status = "Bekor" if s.is_cancelled else "Faol"
        sale_rows.append([s.id, format_datetime(s.created_at), s.total, pm, status])

    expense_rows = [
        [e.id, str(e.expense_date), e.category, e.amount, e.description or ""]
        for e in expenses
    ]

    buf = create_excel(
        title=f"Savdo {now.strftime('%m.%Y')}",
        headers=["#", "Vaqt", "Summa", "To'lov", "Holat"],
        rows=sale_rows,
    )

    unit_repo = get_business_repo(session)
    unit = await unit_repo.get_by_id(shop_id)
    shop_name = (unit.name if unit else "dokon").replace(" ", "_")
    filename = f"{shop_name}_{now.strftime('%Y_%m')}.xlsx"

    await callback.message.answer_document(  # type: ignore[union-attr]
        document=BufferedInputFile(buf.read(), filename=filename),
        caption=f"📥 {shop_name} — {now.strftime('%B %Y')} hisoboti",
    )
    await callback.answer()
