from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.restaurant_menu import report_keyboard
from app.services.restaurant_service import RestaurantService
from app.utils.formatters import format_money

router = Router()


@router.callback_query(F.data.regexp(r"^rest:report:\d+$"))
async def show_reports(callback: CallbackQuery) -> None:
    unit_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📈 <b>Hisobotlar</b>",
        reply_markup=report_keyboard(unit_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:report:today:"))
async def today_report(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    summary = await svc.get_today_summary(unit_id)

    if not summary.get("has_shift"):
        await callback.message.edit_text(  # type: ignore[union-attr]
            "📅 <b>Bugungi hisobot</b>\n\nBugun smena ochilmagan.",
            reply_markup=report_keyboard(unit_id),
        )
        await callback.answer()
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📅 <b>Bugungi hisobot</b>\n\n"
        f"📋 Jami buyurtmalar: {summary['orders_total']} ta\n"
        f"✅ To'langan: {summary['orders_paid']} ta\n"
        f"💰 Tushum: {format_money(summary['revenue'])}\n"
        f"🧾 O'rtacha chek: {format_money(summary['avg_check'])}",
        reply_markup=report_keyboard(unit_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:report:profit:"))
async def profitability_report(callback: CallbackQuery, session: AsyncSession) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    svc = RestaurantService(session)
    items = await svc.get_menu(unit_id)
    if not items:
        await callback.answer("Menyuda taomlar yo'q", show_alert=True)
        return
    lines = ["📊 <b>Menyu rentabellik</b>\n"]
    for item in sorted(items, key=lambda x: x.price - x.cost_estimate, reverse=True):
        margin = item.price - item.cost_estimate
        pct = round(margin / item.price * 100) if item.price else 0
        avail = "✅" if item.is_available else "🔴"
        lines.append(f"{avail} {item.name}: {format_money(margin)} ({pct}%)")
    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines[:30]),  # max 30 ta taom
        reply_markup=report_keyboard(unit_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rest:report:monthly:"))
async def monthly_report(callback: CallbackQuery) -> None:
    unit_id = int(callback.data.split(":")[3])  # type: ignore[union-attr]
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📆 <b>Oylik hisobot</b>\n\nℹ️ Tez orada qo'shiladi.",
        reply_markup=report_keyboard(unit_id),
    )
    await callback.answer()
