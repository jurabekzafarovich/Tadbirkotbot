from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from app.core.logger import logger
from app.db.session import async_session_factory
from app.services.property_service import PropertyService
from app.utils.formatters import format_money, format_date
from app.schedulers.utils import get_grouped_targets


def setup_property_scheduler(scheduler: AsyncIOScheduler, bot: Bot) -> None:
    scheduler.add_job(send_payment_reminders, "cron", hour=9, minute=0, args=[bot])
    scheduler.add_job(send_overdue_alerts, "cron", hour=10, minute=0, args=[bot])
    scheduler.add_job(check_expiring_contracts, "cron", hour=8, minute=0, args=[bot])


async def send_payment_reminders(bot: Bot) -> None:
    async with async_session_factory() as session:
        try:
            svc = PropertyService(session)
            debts = await svc.get_debts()
            today_debts = [d for d in debts if d["days_late"] == 0]
            if not today_debts:
                return

            grouped = await get_grouped_targets(
                today_debts,
                lambda d: d["contract"].property_id,
                session,
            )
            for tg_id, items in grouped.items():
                if not items:
                    continue
                lines = ["📅 <b>Bugungi to'lov eslatmasi</b>\n"]
                for d in items:
                    lines.append(f"⏰ {d['tenant'].full_name}: {format_money(d['amount'])} — bugun to'lov kuni")
                try:
                    await bot.send_message(tg_id, "\n".join(lines), parse_mode="HTML")
                except Exception:
                    logger.exception("property_payment_reminder_send_failed", tg_id=tg_id)
        except Exception:
            logger.exception("property_payment_reminder_failed")


async def send_overdue_alerts(bot: Bot) -> None:
    async with async_session_factory() as session:
        try:
            svc = PropertyService(session)
            debts = await svc.get_debts()
            overdue = [d for d in debts if d["days_late"] > 0]
            if not overdue:
                return

            grouped = await get_grouped_targets(
                overdue,
                lambda d: d["contract"].property_id,
                session,
            )
            for tg_id, items in grouped.items():
                if not items:
                    continue
                lines = ["💸 <b>Kechiktirilgan to'lovlar</b>\n"]
                for d in items:
                    icon = "🔴" if d["days_late"] >= 7 else "🟡"
                    lines.append(f"{icon} {d['tenant'].full_name}: {format_money(d['amount'])} — {d['days_late']} kun kechikdi")
                try:
                    await bot.send_message(tg_id, "\n".join(lines), parse_mode="HTML")
                except Exception:
                    logger.exception("property_overdue_alert_send_failed", tg_id=tg_id)
        except Exception:
            logger.exception("property_overdue_alert_failed")


async def check_expiring_contracts(bot: Bot) -> None:
    async with async_session_factory() as session:
        try:
            from app.db.repositories.property import get_contract_repo
            repo = get_contract_repo(session)
            expiring = await repo.get_expiring_soon(days=30)
            if not expiring:
                return

            grouped = await get_grouped_targets(
                expiring,
                lambda c: c.property_id,
                session,
            )
            from datetime import date
            today = date.today()
            for tg_id, items in grouped.items():
                if not items:
                    continue
                lines = ["📋 <b>Muddati tugayotgan shartnomalar</b>\n"]
                for c in items:
                    days_left = (c.end_date - today).days
                    icon = "🔴" if days_left <= 7 else "🟡" if days_left <= 14 else "⚠️"
                    lines.append(f"{icon} {c.tenant.full_name}: {format_date(c.end_date)} ({days_left} kun qoldi)")
                try:
                    await bot.send_message(tg_id, "\n".join(lines), parse_mode="HTML")
                except Exception:
                    logger.exception("property_expiry_send_failed", tg_id=tg_id)
        except Exception:
            logger.exception("property_expiry_check_failed")
