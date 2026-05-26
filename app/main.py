import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from redis.asyncio import Redis
from app.bot.handlers.common import router as common_router
from app.bot.handlers.admin import router as admin_router
from app.bot.handlers.manager import router as manager_router
from app.bot.handlers.shops import router as shops_router
from app.bot.handlers.rentals import router as rentals_router
from app.bot.handlers.cars import router as cars_router
from app.bot.handlers.restaurants import router as restaurants_router
from app.bot.handlers.finance import router as finance_router
from app.bot.handlers.tadbirkor import router as tadbirkor_router
from app.bot.middlewares.auth import AuthMiddleware
from app.bot.middlewares.access import AccessMiddleware
from app.bot.middlewares.db_session import DbSessionMiddleware
from app.bot.middlewares.throttling import ThrottlingMiddleware
from app.schedulers.shop_scheduler import setup_shop_scheduler
from app.schedulers.property_scheduler import setup_property_scheduler
from app.schedulers.car_scheduler import setup_car_scheduler
from app.schedulers.restaurant_scheduler import setup_restaurant_scheduler
from app.schedulers.daily_summary_scheduler import setup_daily_summary_scheduler
from app.core.config import settings
from app.core.logger import logger, setup_logging
from app.db.models import Base
from app.db.session import engine
from sqlalchemy import text

scheduler = AsyncIOScheduler(timezone="Asia/Tashkent")


async def on_startup(bot: Bot) -> None:
    logger.info("bot_starting", username=(await bot.get_me()).username)
    from app.bot.commands import set_default_commands
    await set_default_commands(bot)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'active'"
        ))
        await conn.execute(text(
            "ALTER TABLE business_units ADD COLUMN IF NOT EXISTS owner_id INTEGER REFERENCES users(id)"
        ))
    logger.info("database_tables_created")

    setup_shop_scheduler(scheduler, bot)
    setup_property_scheduler(scheduler, bot)
    setup_car_scheduler(scheduler, bot)
    setup_restaurant_scheduler(scheduler, bot)
    setup_daily_summary_scheduler(scheduler, bot)
    scheduler.start()
    logger.info("scheduler_started")


async def on_shutdown(bot: Bot) -> None:
    scheduler.shutdown(wait=False)
    await engine.dispose()
    logger.info("bot_stopped")


async def main() -> None:
    setup_logging()

    redis = Redis.from_url(settings.redis_url)
    storage = RedisStorage(redis=redis)

    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    dp = Dispatcher(storage=storage)
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    dp.update.middleware(DbSessionMiddleware())
    dp.update.middleware(AuthMiddleware())
    dp.update.middleware(AccessMiddleware())
    dp.message.middleware(ThrottlingMiddleware())

    dp.include_router(common_router)
    dp.include_router(admin_router)
    dp.include_router(manager_router)
    dp.include_router(shops_router)
    dp.include_router(rentals_router)
    dp.include_router(cars_router)
    dp.include_router(restaurants_router)
    dp.include_router(finance_router)
    dp.include_router(tadbirkor_router)

    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
