from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import async_session_factory
from app.db.repositories.business import get_business_repo, get_access_repo
from app.db.repositories.shop import get_sale_repo, get_expense_repo
from app.db.repositories.settings import get_settings_repo
from app.services.notification_service import NotificationService
from app.core.config import settings
from app.utils.formatters import format_money
from app.utils.datetime_helpers import now_tashkent
from app.core.logger import logger


async def send_daily_shop_summary(bot: Bot) -> None:
    notif = NotificationService(bot)
    async with async_session_factory() as session:
        unit_repo = get_business_repo(session)
        shops = await unit_repo.get_active(type_="shop")

        for shop in shops:
            sale_repo = get_sale_repo(session)
            expense_repo = get_expense_repo(session)
            now = now_tashkent()
            sales = await sale_repo.get_today_sales(shop.id)
            expenses = await expense_repo.get_today_expenses(shop.id)
            revenue = sum(s.total for s in sales)
            expense_total = sum(e.amount for e in expenses)

            text = (
                f"📊 <b>{shop.name} — Kunlik xulosa</b>\n"
                f"📅 {now.strftime('%d.%m.%Y')}\n\n"
                f"🛒 Savdolar: {len(sales)} ta\n"
                f"💰 Tushum: {format_money(revenue)}\n"
                f"💸 Xarajat: {format_money(expense_total)}\n"
                f"📈 Foyda: {format_money(revenue - expense_total)}"
            )

            # Menejerlar ga yuborish
            access_repo = get_access_repo(session)
            accesses = await access_repo.get_unit_users(shop.id)
            notified: set[int] = set()
            for acc in accesses:
                if acc.user.telegram_id:
                    await notif.send(acc.user.telegram_id, text)
                    notified.add(acc.user.telegram_id)

            # Do'kon egasi (tadbirkor) ga ham yuborish
            if shop.owner_id:
                from app.db.repositories.user import get_user_repo
                owner = await get_user_repo(session).get_by_id(shop.owner_id)
                if owner and owner.telegram_id and owner.telegram_id not in notified:
                    await notif.send(owner.telegram_id, text)

        logger.info("daily_shop_summary_sent", shop_count=len(shops))


async def check_zero_sales(bot: Bot) -> None:
    notif = NotificationService(bot)
    async with async_session_factory() as session:
        unit_repo = get_business_repo(session)
        shops = await unit_repo.get_active(type_="shop")

        for shop in shops:
            sale_repo = get_sale_repo(session)
            count = await sale_repo.get_today_count(shop.id)
            if count == 0:
                msg = f"⚠️ <b>{shop.name}</b> — bugun hali birorta savdo yo'q!"
                await notif.send(settings.owner_telegram_id, msg)
                if shop.owner_id:
                    from app.db.repositories.user import get_user_repo
                    owner = await get_user_repo(session).get_by_id(shop.owner_id)
                    if owner and owner.telegram_id and owner.telegram_id != settings.owner_telegram_id:
                        await notif.send(owner.telegram_id, msg)
        logger.info("zero_sales_check_done")


def setup_shop_scheduler(scheduler: AsyncIOScheduler, bot: Bot) -> None:
    sys_settings_hour = 21  # default, runtime da settings dan olish mumkin

    scheduler.add_job(
        send_daily_shop_summary,
        trigger="cron",
        hour=sys_settings_hour,
        minute=0,
        args=[bot],
        id="daily_shop_summary",
        replace_existing=True,
    )

    scheduler.add_job(
        check_zero_sales,
        trigger="cron",
        hour=22,
        minute=0,
        args=[bot],
        id="check_zero_sales",
        replace_existing=True,
    )
