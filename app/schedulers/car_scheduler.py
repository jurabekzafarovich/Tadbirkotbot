from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from app.core.logger import logger
from app.db.session import async_session_factory
from app.services.car_service import CarService
from app.utils.formatters import format_date
from app.schedulers.utils import get_grouped_targets


def setup_car_scheduler(scheduler: AsyncIOScheduler, bot: Bot) -> None:
    scheduler.add_job(send_return_reminders, "cron", hour=9, minute=0, args=[bot])
    scheduler.add_job(check_overdue_returns, "cron", hour=9, minute=30, args=[bot])
    scheduler.add_job(check_overdue_returns, "cron", hour=15, minute=30, args=[bot])
    scheduler.add_job(check_overdue_returns, "cron", hour=21, minute=30, args=[bot])
    scheduler.add_job(check_insurance_expiry, "cron", hour=8, minute=30, args=[bot])
    scheduler.add_job(check_tech_expiry, "cron", hour=8, minute=45, args=[bot])


async def send_return_reminders(bot: Bot) -> None:
    async with async_session_factory() as session:
        try:
            svc = CarService(session)
            returning = await svc.get_returning_today()
            if not returning:
                return

            grouped = await get_grouped_targets(
                returning,
                lambda c: c.car.business_unit_id,
                session,
            )
            for tg_id, items in grouped.items():
                if not items:
                    continue
                lines = ["🚗 <b>Bugun qaytarilishi kerak</b>\n"]
                for c in items:
                    lines.append(
                        f"⏰ {c.tenant.full_name} — {c.car.make} {c.car.model}\n"
                        f"   Raqam: {c.car.plate_number}"
                    )
                try:
                    await bot.send_message(tg_id, "\n".join(lines), parse_mode="HTML")
                except Exception:
                    logger.exception("car_return_reminder_send_failed", tg_id=tg_id)
        except Exception:
            logger.exception("car_return_reminder_failed")


async def check_overdue_returns(bot: Bot) -> None:
    async with async_session_factory() as session:
        try:
            svc = CarService(session)
            overdue = await svc.get_overdue_contracts()
            if not overdue:
                return

            grouped = await get_grouped_targets(
                overdue,
                lambda c: c.car.business_unit_id,
                session,
            )
            from datetime import date
            today = date.today()
            for tg_id, items in grouped.items():
                if not items:
                    continue
                lines = ["🔴 <b>Qaytarilmagan mashinalar</b>\n"]
                for c in items:
                    days = (today - c.end_date).days
                    lines.append(
                        f"🔴 {c.tenant.full_name} — {c.car.make} {c.car.model}\n"
                        f"   Raqam: {c.car.plate_number} | {days} kun kechikdi"
                    )
                try:
                    await bot.send_message(tg_id, "\n".join(lines), parse_mode="HTML")
                except Exception:
                    logger.exception("car_overdue_send_failed", tg_id=tg_id)
        except Exception:
            logger.exception("car_overdue_check_failed")


async def check_insurance_expiry(bot: Bot) -> None:
    async with async_session_factory() as session:
        try:
            svc = CarService(session)
            expiring_14 = await svc.get_expiring_insurance(14)
            if not expiring_14:
                return

            grouped = await get_grouped_targets(
                expiring_14,
                lambda car: car.business_unit_id,
                session,
            )
            from datetime import date
            today = date.today()
            for tg_id, items in grouped.items():
                if not items:
                    continue
                lines = ["📋 <b>Sug'urta muddati tugayotgan mashinalar</b>\n"]
                for car in items:
                    days_left = (car.insurance_until - today).days  # type: ignore[operator]
                    icon = "🔴" if days_left <= 7 else "🟡"
                    lines.append(
                        f"{icon} {car.make} {car.model} ({car.plate_number})\n"
                        f"   Sug'urta: {format_date(car.insurance_until)} ({days_left} kun qoldi)"
                    )
                try:
                    await bot.send_message(tg_id, "\n".join(lines), parse_mode="HTML")
                except Exception:
                    logger.exception("car_insurance_send_failed", tg_id=tg_id)
        except Exception:
            logger.exception("car_insurance_check_failed")


async def check_tech_expiry(bot: Bot) -> None:
    async with async_session_factory() as session:
        try:
            svc = CarService(session)
            expiring_14 = await svc.get_expiring_tech(14)
            if not expiring_14:
                return

            grouped = await get_grouped_targets(
                expiring_14,
                lambda car: car.business_unit_id,
                session,
            )
            from datetime import date
            today = date.today()
            for tg_id, items in grouped.items():
                if not items:
                    continue
                lines = ["🔍 <b>Texnik ko'rik muddati tugayotgan mashinalar</b>\n"]
                for car in items:
                    days_left = (car.tech_inspection_until - today).days  # type: ignore[operator]
                    icon = "🔴" if days_left <= 7 else "🟡"
                    lines.append(
                        f"{icon} {car.make} {car.model} ({car.plate_number})\n"
                        f"   Texnik ko'rik: {format_date(car.tech_inspection_until)} ({days_left} kun qoldi)"
                    )
                try:
                    await bot.send_message(tg_id, "\n".join(lines), parse_mode="HTML")
                except Exception:
                    logger.exception("car_tech_send_failed", tg_id=tg_id)
        except Exception:
            logger.exception("car_tech_check_failed")
