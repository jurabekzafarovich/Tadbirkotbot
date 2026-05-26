from datetime import date
from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.constants import Role
from app.db.models.user import User
from app.services.finance_service import FinanceService
from app.utils.formatters import format_money
from app.utils.report_builder import create_multi_sheet_excel
from app.utils.datetime_helpers import now_tashkent

router = Router()


def _build_stats_text(stats: dict) -> str:
    d = stats["date"]
    date_str = d.strftime("%d.%m.%Y")
    lines = [f"📊 <b>Umumiy statistika — {date_str}</b>\n"]

    s = stats["shops"]
    if s["count"]:
        lines.append(f"🏪 <b>Do'konlar:</b> {s['count']} ta")
        lines.append(f"  💰 Bugungi tushum: {format_money(s['revenue'])}")
        lines.append(f"  💸 Xarajatlar: {format_money(s['expenses'])}")
        lines.append(f"  📈 Foyda: {format_money(s['profit'])}")
        lines.append("")

    r = stats["restaurants"]
    if r["count"]:
        lines.append(f"🍽️ <b>Restoranlar:</b> {r['count']} ta")
        lines.append(f"  💰 Bugungi tushum: {format_money(r['revenue'])}")
        if r["active_orders"]:
            lines.append(f"  📋 Faol buyurtmalar: {r['active_orders']} ta")
        lines.append("")

    p = stats["properties"]
    if p["count"]:
        lines.append(f"🏠 <b>Ijara uylar:</b> {p['count']} ta")
        lines.append(f"  📋 Faol shartnomalar: {p['active_contracts']} ta")
        if p["overdue_contracts"]:
            lines.append(f"  ⚠️ Kechikkan to'lovlar: {p['overdue_contracts']} ta")
        lines.append(f"  💰 Oylik ijara jami: {format_money(p['monthly_rent'])}")
        lines.append("")

    c = stats["cars"]
    if c["count"]:
        lines.append(f"🚗 <b>Mashinalar:</b> {c['count']} ta")
        lines.append(f"  📋 Ijarada: {c['active_rentals']} ta  |  Bo'sh: {c['free']} ta")
        if c["overdue_rentals"]:
            lines.append(f"  🔴 Muddati o'tgan: {c['overdue_rentals']} ta")
        lines.append("")

    lines.append("━━━━━━━━━━━━━━━")
    lines.append(f"💰 Jami bugungi tushum: <b>{format_money(stats['total_revenue'])}</b>")
    lines.append(f"💸 Jami xarajatlar: <b>{format_money(stats['total_expenses'])}</b>")
    lines.append(f"📈 Kun foydasi: <b>{format_money(stats['total_profit'])}</b>")
    return "\n".join(lines)


def _stats_keyboard(is_admin: bool) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="🔄 Yangilash", callback_data="sa:stats" if is_admin else "finance:stats")],
        [InlineKeyboardButton(text="📆 Oylik hisobot", callback_data="finance:monthly")],
        [InlineKeyboardButton(text="📥 Excel export", callback_data="finance:excel")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data == "sa:stats")
async def admin_stats(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    owner_id = None if user.role == Role.SUPER_ADMIN else user.id
    svc = FinanceService(session)
    stats = await svc.get_today_summary(owner_id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        _build_stats_text(stats),
        reply_markup=_stats_keyboard(user.role == Role.SUPER_ADMIN),
    )
    await callback.answer()


@router.callback_query(F.data == "finance:stats")
async def tadbirkor_stats(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    svc = FinanceService(session)
    stats = await svc.get_today_summary(owner_id=user.id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        _build_stats_text(stats),
        reply_markup=_stats_keyboard(False),
    )
    await callback.answer()


@router.callback_query(F.data == "finance:monthly")
async def monthly_stats(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    today = date.today()
    owner_id = None if user.role == Role.SUPER_ADMIN else user.id
    svc = FinanceService(session)
    stats = await svc.get_monthly_summary(today.year, today.month, owner_id)

    month_names = {
        1: "Yanvar", 2: "Fevral", 3: "Mart", 4: "Aprel",
        5: "May", 6: "Iyun", 7: "Iyul", 8: "Avgust",
        9: "Sentabr", 10: "Oktabr", 11: "Noyabr", 12: "Dekabr",
    }
    month_name = month_names.get(today.month, str(today.month))
    back_cb = "sa:stats" if user.role == Role.SUPER_ADMIN else "finance:stats"

    lines = [f"📆 <b>Oylik hisobot — {month_name} {today.year}</b>\n"]
    if stats["shop_revenue"]:
        lines.append(f"🏪 Do'konlar tushumi: {format_money(stats['shop_revenue'])}")
    if stats["rest_revenue"]:
        lines.append(f"🍽️ Restoranlar tushumi: {format_money(stats['rest_revenue'])}")
    if stats["rent_received"]:
        lines.append(f"🏠 Ijara to'lovlari: {format_money(stats['rent_received'])}")
    if stats["car_income"]:
        lines.append(f"🚗 Mashina ijarasi: {format_money(stats['car_income'])}")
    lines.append("\n━━━━━━━━━━━━━━━")
    lines.append(f"💰 Jami: <b>{format_money(stats['total'])}</b>")

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data=back_cb)]
        ]),
    )
    await callback.answer()


@router.callback_query(F.data == "finance:excel")
async def export_finance_excel(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    await callback.answer("⏳ Tayyorlanmoqda...")
    now = now_tashkent()
    owner_id = None if user.role == Role.SUPER_ADMIN else user.id
    svc = FinanceService(session)

    today_stats = await svc.get_today_summary(owner_id)
    monthly = await svc.get_monthly_summary(now.year, now.month, owner_id)

    month_names = {
        1: "Yanvar", 2: "Fevral", 3: "Mart", 4: "Aprel",
        5: "May", 6: "Iyun", 7: "Iyul", 8: "Avgust",
        9: "Sentabr", 10: "Oktabr", 11: "Noyabr", 12: "Dekabr",
    }
    month_name = month_names.get(now.month, str(now.month))

    def m(val: int) -> str:
        return f"{val:,}".replace(",", " ")

    # Umumiy xulosa varag'i
    summary_rows: list[list[str | int | float]] = [
        ["Bugungi tushum", m(today_stats["total_revenue"]) + " so'm"],
        ["Bugungi xarajat", m(today_stats["total_expenses"]) + " so'm"],
        ["Bugungi foyda", m(today_stats["total_profit"]) + " so'm"],
        ["", ""],
        [f"{month_name} {now.year} oy tushumi", ""],
        ["Do'konlar", m(monthly["shop_revenue"]) + " so'm"],
        ["Restoranlar", m(monthly["rest_revenue"]) + " so'm"],
        ["Ijara uylar", m(monthly["rent_received"]) + " so'm"],
        ["Mashinalar", m(monthly["car_income"]) + " so'm"],
        ["Jami", m(monthly["total"]) + " so'm"],
    ]

    # Har bir modul varag'i
    shops = today_stats["shops"]
    rest = today_stats["restaurants"]
    props = today_stats["properties"]
    cars = today_stats["cars"]

    shop_rows: list[list[str | int | float]] = [
        ["Do'konlar soni", shops["count"]],
        ["Bugungi tushum", m(shops["revenue"]) + " so'm"],
        ["Bugungi xarajat", m(shops["expenses"]) + " so'm"],
        ["Foyda", m(shops["profit"]) + " so'm"],
    ]
    rest_rows: list[list[str | int | float]] = [
        ["Restoranlar soni", rest["count"]],
        ["Bugungi tushum", m(rest["revenue"]) + " so'm"],
        ["Faol buyurtmalar", rest["active_orders"]],
    ]
    prop_rows: list[list[str | int | float]] = [
        ["Ijara uylar soni", props["count"]],
        ["Faol shartnomalar", props["active_contracts"]],
        ["Kechikkan to'lovlar", props["overdue_contracts"]],
        ["Oylik ijara jami", m(props["monthly_rent"]) + " so'm"],
    ]
    car_rows: list[list[str | int | float]] = [
        ["Mashinalar soni", cars["count"]],
        ["Ijarada", cars["active_rentals"]],
        ["Bo'sh", cars["free"]],
        ["Muddati o'tgan", cars["overdue_rentals"]],
    ]

    sheets = [
        ("Umumiy", ["Ko'rsatkich", "Qiymat"], summary_rows),
        ("Do'konlar", ["Ko'rsatkich", "Qiymat"], shop_rows),
        ("Restoranlar", ["Ko'rsatkich", "Qiymat"], rest_rows),
        ("Ijara uylar", ["Ko'rsatkich", "Qiymat"], prop_rows),
        ("Mashinalar", ["Ko'rsatkich", "Qiymat"], car_rows),
    ]

    buf = create_multi_sheet_excel(sheets)
    filename = f"moliya_{now.strftime('%Y_%m_%d')}.xlsx"

    await callback.message.answer_document(  # type: ignore[union-attr]
        document=BufferedInputFile(buf.read(), filename=filename),
        caption=f"📥 <b>Moliyaviy hisobot</b> — {now.strftime('%d.%m.%Y')}",
    )
