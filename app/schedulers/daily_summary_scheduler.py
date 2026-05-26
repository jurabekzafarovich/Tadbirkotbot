from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from app.core.config import settings
from app.core.logger import logger
from app.db.session import async_session_factory
from app.services.finance_service import FinanceService
from app.services.notification_service import NotificationService
from app.db.repositories.user import get_user_repo
from app.utils.formatters import format_money


async def _send_owner_daily_summary(bot: Bot) -> None:
    notif = NotificationService(bot)
    async with async_session_factory() as session:
        svc = FinanceService(session)

        # Super Admin — barcha bizneslar bo'yicha
        stats = await svc.get_today_summary(owner_id=None)
        d = stats["date"]
        lines = [f"📊 <b>Kunlik xulosa — {d.strftime('%d.%m.%Y')}</b>\n"]

        s = stats["shops"]
        if s["count"]:
            lines.append(f"🏪 Do'konlar:")
            lines.append(f"  💰 Tushum: {format_money(s['revenue'])}  |  Xarajat: {format_money(s['expenses'])}")

        r = stats["restaurants"]
        if r["count"]:
            lines.append(f"🍽️ Restoranlar:")
            lines.append(f"  💰 Tushum: {format_money(r['revenue'])}")

        p = stats["properties"]
        if p["count"]:
            ovrd = f"  ⚠️ Kechikkan: {p['overdue_contracts']} ta" if p["overdue_contracts"] else ""
            lines.append(f"🏠 Ijara uylar: {p['active_contracts']} ta faol shartnoma{ovrd}")

        c = stats["cars"]
        if c["count"]:
            ovrd = f"  🔴 Muddati o'tgan: {c['overdue_rentals']} ta" if c["overdue_rentals"] else ""
            lines.append(f"🚗 Mashinalar: {c['active_rentals']} ta ijarada / {c['free']} ta bo'sh{ovrd}")

        lines.append("\n━━━━━━━━━━━━━━━")
        lines.append(f"💰 Jami tushum: <b>{format_money(stats['total_revenue'])}</b>")
        lines.append(f"💸 Jami xarajat: <b>{format_money(stats['total_expenses'])}</b>")
        lines.append(f"📈 Kun foydasi: <b>{format_money(stats['total_profit'])}</b>")

        try:
            await notif.send(settings.owner_telegram_id, "\n".join(lines))
        except Exception as exc:
            logger.error("daily_summary_send_error", error=str(exc))

        # Har bir tadbirkorga o'z bizneslarini xulosasi
        user_repo = get_user_repo(session)
        tadbirkorlar = await user_repo.get_tadbirkorlar()
        for tadbirkor in tadbirkorlar:
            if tadbirkor.telegram_id is None:
                continue
            try:
                t_stats = await svc.get_today_summary(owner_id=tadbirkor.id)
                if t_stats["total_revenue"] == 0 and t_stats["properties"]["active_contracts"] == 0:
                    continue
                t_lines = [f"📊 <b>Sizning bizneslaringiz — {d.strftime('%d.%m.%Y')}</b>\n"]
                if t_stats["shops"]["count"]:
                    t_lines.append(f"🏪 Do'konlar tushumi: {format_money(t_stats['shops']['revenue'])}")
                if t_stats["restaurants"]["count"]:
                    t_lines.append(f"🍽️ Restoranlar tushumi: {format_money(t_stats['restaurants']['revenue'])}")
                if t_stats["properties"]["active_contracts"]:
                    t_lines.append(f"🏠 Faol ijara: {t_stats['properties']['active_contracts']} ta")
                if t_stats["cars"]["active_rentals"]:
                    t_lines.append(f"🚗 Ijaradagi mashinalar: {t_stats['cars']['active_rentals']} ta")
                t_lines.append(f"\n💰 Jami tushum: <b>{format_money(t_stats['total_revenue'])}</b>")
                await notif.send(tadbirkor.telegram_id, "\n".join(t_lines))
            except Exception as exc:
                logger.error("tadbirkor_summary_error", user_id=tadbirkor.id, error=str(exc))


def setup_daily_summary_scheduler(scheduler: AsyncIOScheduler, bot: Bot) -> None:
    scheduler.add_job(
        _send_owner_daily_summary,
        "cron",
        hour=21,
        minute=0,
        args=[bot],
        id="daily_owner_summary",
        replace_existing=True,
    )
    logger.info("daily_summary_scheduler_setup")
