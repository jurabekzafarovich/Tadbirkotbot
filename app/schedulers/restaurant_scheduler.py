from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from app.core.logger import logger
from app.db.session import async_session_factory
from app.db.repositories.restaurant import get_ingredient_repo, get_order_repo, get_shift_repo
from app.services.notification_service import NotificationService
from app.core.config import settings


async def _check_long_cooking(bot: Bot) -> None:
    async with async_session_factory() as session:
        order_repo = get_order_repo(session)
        shift_repo = get_shift_repo(session)
        notif = NotificationService(bot)

        open_shifts = await shift_repo.get_all_open()
        for shift in open_shifts:
            long_orders = await order_repo.get_cooking_long(shift.restaurant_id, minutes=20)
            for order in long_orders:
                table = f"Stol {order.table_number}" if order.table_number else "Yetkazib berish"
                try:
                    await notif.send(
                        settings.owner_telegram_id,
                        f"⏱ <b>Buyurtma uzoq tayyorlanmoqda!</b>\n\n"
                        f"📋 #{order.id} — {table}\n"
                        f"💰 {order.total:,} so'm\n"
                        f"Buyurtma 20+ daqiqa tayyorlanmoqda.",
                    )
                except Exception as exc:
                    logger.error("notify_long_cooking_error", error=str(exc), order_id=order.id)


async def _send_daily_summary(bot: Bot) -> None:
    from datetime import date
    notif = NotificationService(bot)
    async with async_session_factory() as session:
        shift_repo = get_shift_repo(session)
        order_repo = get_order_repo(session)
        open_shifts = await shift_repo.get_all_open()

        for shift in open_shifts:
            orders = await order_repo.get_by_shift(shift.id)
            paid = [o for o in orders if o.status == "paid"]
            total = sum(o.total for o in paid)
            try:
                await notif.send(
                    settings.owner_telegram_id,
                    f"📊 <b>Kunlik restoran xulosasi</b>\n\n"
                    f"📋 Jami buyurtmalar: {len(orders)} ta\n"
                    f"✅ To'langan: {len(paid)} ta\n"
                    f"💰 Tushum: {total:,} so'm",
                )
            except Exception as exc:
                logger.error("daily_summary_error", error=str(exc), shift_id=shift.id)


def setup_restaurant_scheduler(scheduler: AsyncIOScheduler, bot: Bot) -> None:
    scheduler.add_job(
        _check_long_cooking,
        "interval",
        minutes=10,
        args=[bot],
        id="rest_long_cooking",
        replace_existing=True,
    )
    scheduler.add_job(
        _send_daily_summary,
        "cron",
        hour=21,
        minute=0,
        args=[bot],
        id="rest_daily_summary",
        replace_existing=True,
    )
    logger.info("restaurant_scheduler_setup")
