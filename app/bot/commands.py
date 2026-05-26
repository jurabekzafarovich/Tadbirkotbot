from aiogram import Bot
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault
from app.core.constants import Role
from app.core.logger import logger

SUPER_ADMIN_COMMANDS = [
    BotCommand(command="start",   description="🏠 Bosh menyu"),
    BotCommand(command="stats",   description="📊 Umumiy statistika"),
    BotCommand(command="users",   description="👥 Foydalanuvchilar"),
    BotCommand(command="units",   description="🏢 Biznes nuqtalar"),
    BotCommand(command="pending", description="⏳ Kutayotgan tadbirkorlar"),
    BotCommand(command="backup",  description="💾 Backup"),
    BotCommand(command="profile", description="👤 Profilim"),
]

TADBIRKOR_COMMANDS = [
    BotCommand(command="start",       description="🏠 Bosh menyu"),
    BotCommand(command="shops",       description="🏪 Do'konlarim"),
    BotCommand(command="restaurants", description="🍽️ Restoranlarim"),
    BotCommand(command="properties",  description="🏠 Ijara uylarim"),
    BotCommand(command="cars",        description="🚗 Mashinalarim"),
    BotCommand(command="stats",       description="📊 Statistika"),
    BotCommand(command="managers",    description="👔 Menejerlarim"),
    BotCommand(command="invite",      description="➕ Menejer taklif qilish"),
    BotCommand(command="profile",     description="👤 Profilim"),
]

MANAGER_COMMANDS = [
    BotCommand(command="start",   description="🏠 Bosh menyu"),
    BotCommand(command="profile", description="👤 Profilim"),
]

DEFAULT_COMMANDS = [
    BotCommand(command="start", description="🚀 Botni boshlash / Ro'yxatdan o'tish"),
]

COMMANDS_BY_ROLE: dict[str, list[BotCommand]] = {
    Role.SUPER_ADMIN: SUPER_ADMIN_COMMANDS,
    Role.TADBIRKOR:   TADBIRKOR_COMMANDS,
    Role.MANAGER:     MANAGER_COMMANDS,
    Role.ACCOUNTANT:  MANAGER_COMMANDS,
    Role.STAFF:       MANAGER_COMMANDS,
}


async def set_user_commands(bot: Bot, telegram_id: int, role: str) -> None:
    commands = COMMANDS_BY_ROLE.get(role, DEFAULT_COMMANDS)
    try:
        await bot.set_my_commands(commands, scope=BotCommandScopeChat(chat_id=telegram_id))
    except Exception as exc:
        logger.warning("set_commands_failed", telegram_id=telegram_id, error=str(exc))


async def set_default_commands(bot: Bot) -> None:
    try:
        await bot.set_my_commands(DEFAULT_COMMANDS, scope=BotCommandScopeDefault())
        logger.info("default_commands_set")
    except Exception as exc:
        logger.warning("set_default_commands_failed", error=str(exc))
