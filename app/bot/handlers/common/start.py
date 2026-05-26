from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.owner_menu import (
    super_admin_main_menu, tadbirkor_main_menu,
)
from app.bot.commands import set_user_commands
from app.core.constants import Role
from app.core.exceptions import InviteTokenExpiredError, InviteTokenUsedError
from app.db.models.user import User
from app.db.repositories.user import get_user_repo
from app.services.user_service import UserService
from app.core.config import settings
from app.core.logger import logger

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, session: AsyncSession, user: User | None = None) -> None:
    await state.clear()

    # SUPER_ADMIN
    if user is not None and user.role == Role.SUPER_ADMIN:
        repo = get_user_repo(session)
        pending = await repo.get_pending()
        await set_user_commands(message.bot, message.from_user.id, user.role)  # type: ignore[union-attr]
        await message.answer(
            f"🛡 <b>Xush kelibsiz, {user.full_name}!</b>\n\n"
            f"Super Admin paneli.",
            reply_markup=super_admin_main_menu(len(pending)),
        )
        return

    # TADBIRKOR
    if user is not None and user.role == Role.TADBIRKOR:
        await set_user_commands(message.bot, message.from_user.id, user.role)  # type: ignore[union-attr]
        await message.answer(
            f"🏠 <b>Xush kelibsiz, {user.full_name}!</b>\n\n"
            "Biznesingizni boshqarish paneliga xush kelibsiz.",
            reply_markup=tadbirkor_main_menu(),
        )
        return

    # MANAGER / boshqa rollar
    if user is not None:
        await set_user_commands(message.bot, message.from_user.id, user.role)  # type: ignore[union-attr]
        from app.bot.keyboards.manager_menu import build_manager_menu
        markup = await build_manager_menu(user, session)
        await message.answer(
            f"👋 Xush kelibsiz, <b>{user.full_name}</b>!",
            reply_markup=markup,
        )
        return

    # Invite token bilan kelgan (MANAGER uchun)
    token_data = message.text.split(" ", 1) if message.text else []
    if len(token_data) == 2:
        token = token_data[1].strip()
        svc = UserService(session)
        try:
            new_user = await svc.use_invite(
                token=token,
                telegram_id=message.from_user.id,  # type: ignore[union-attr]
                full_name=message.from_user.full_name,  # type: ignore[union-attr]
            )
            logger.info("manager_registered_via_invite", user_id=new_user.id, role=new_user.role)
            from app.services.notification_service import NotificationService
            notif = NotificationService(message.bot)  # type: ignore[arg-type]
            await notif.send(
                settings.owner_telegram_id,
                f"✅ <b>Yangi menejer qo'shildi!</b>\n👤 {new_user.full_name}",
            )
            await set_user_commands(message.bot, message.from_user.id, new_user.role)  # type: ignore[union-attr]
            from app.bot.keyboards.manager_menu import build_manager_menu
            markup = await build_manager_menu(new_user, session)
            await message.answer(
                f"✅ <b>Muvaffaqiyatli kirildi!</b>\nSalom, <b>{new_user.full_name}</b>!",
                reply_markup=markup,
            )
        except InviteTokenExpiredError:
            await message.answer("❌ Token muddati o'tib ketgan. Yangi havola so'rang.")
        except InviteTokenUsedError:
            await message.answer("❌ Bu havola allaqachon ishlatilgan.")
        except Exception as exc:
            logger.error("invite_flow_error", error=str(exc))
            await message.answer("❌ Xatolik yuz berdi. Qaytadan urinib ko'ring.")
        return

    # Ro'yxatdan o'tmagan — registration taklifi
    await message.answer(
        "👋 <b>Salom!</b>\n\n"
        "Bu bot tadbirkorlar uchun biznes boshqaruv tizimi.\n\n"
        "Foydalanish uchun ro'yxatdan o'ting:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📝 Ro'yxatdan o'tish", callback_data="reg:start")]
        ]),
    )


@router.callback_query(F.data == "menu:main")
async def back_to_main(callback: CallbackQuery, user: User, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()

    if user.role == Role.SUPER_ADMIN:
        repo = get_user_repo(session)
        pending = await repo.get_pending()
        await callback.message.edit_text(  # type: ignore[union-attr]
            "🛡 <b>Bosh menyu</b>",
            reply_markup=super_admin_main_menu(len(pending)),
        )
    elif user.role == Role.TADBIRKOR:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "🏠 <b>Bosh menyu</b>",
            reply_markup=tadbirkor_main_menu(),
        )
    else:
        from app.bot.keyboards.manager_menu import build_manager_menu
        markup = await build_manager_menu(user, session)
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"👋 <b>{user.full_name}</b>",
            reply_markup=markup,
        )

    await callback.answer()
