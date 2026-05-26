from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.owner_menu import approve_reject_keyboard, back_keyboard, confirm_keyboard
from app.bot.states.admin_states import RegisterTadbirkorStates
from app.core.config import settings
from app.core.logger import logger
from app.services.user_service import RegisterTadbirkorDTO, UserService

router = Router()


@router.callback_query(F.data == "reg:start")
async def start_registration(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(RegisterTadbirkorStates.waiting_full_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📝 <b>Ro'yxatdan o'tish</b>\n\n"
        "To'liq ismingizni kiriting (ism va familiya):",
        reply_markup=back_keyboard("reg:cancel"),
    )
    await callback.answer()


@router.callback_query(F.data == "reg:cancel")
async def cancel_registration(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(  # type: ignore[union-attr]
        "👋 Salom!\n\nRo'yxatdan o'tish bekor qilindi.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📝 Ro'yxatdan o'tish", callback_data="reg:start")]
        ]),
    )
    await callback.answer()


@router.message(RegisterTadbirkorStates.waiting_full_name, F.text)
async def got_reg_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()  # type: ignore[union-attr]
    if len(name) < 3:
        await message.answer("❌ Ism kamida 3 ta belgi bo'lishi kerak.")
        return
    await state.update_data(full_name=name)
    await state.set_state(RegisterTadbirkorStates.waiting_phone)
    await message.answer("📱 Telefon raqamingizni kiriting (+998XXXXXXXXX):")


@router.message(RegisterTadbirkorStates.waiting_phone, F.text)
async def got_reg_phone(message: Message, state: FSMContext) -> None:
    phone = message.text.strip()  # type: ignore[union-attr]
    if len(phone) < 9:
        await message.answer("❌ To'g'ri telefon raqam kiriting.")
        return
    await state.update_data(phone=phone)
    data = await state.get_data()
    await state.set_state(RegisterTadbirkorStates.confirm)
    await message.answer(
        f"✅ <b>Tasdiqlash</b>\n\n"
        f"👤 Ism: {data['full_name']}\n"
        f"📱 Telefon: {phone}\n\n"
        "Ma'lumotlar to'g'rimi?",
        reply_markup=confirm_keyboard("reg:confirm"),
    )


@router.callback_query(F.data == "reg:confirm", RegisterTadbirkorStates.confirm)
async def confirm_registration(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    svc = UserService(session)

    # Allaqachon ro'yxatdan o'tgan bo'lsa tekshir
    from app.db.repositories.user import get_user_repo
    existing = await get_user_repo(session).get_by_telegram_id(callback.from_user.id)  # type: ignore[union-attr]
    if existing:
        await state.clear()
        await callback.answer("Siz allaqachon ro'yxatdan o'tgansiz.", show_alert=True)
        return

    new_user = await svc.register_tadbirkor(RegisterTadbirkorDTO(
        telegram_id=callback.from_user.id,  # type: ignore[union-attr]
        full_name=data["full_name"],
        phone=data["phone"],
    ))
    await state.clear()

    # Admin ga xabar yuborish
    from app.services.notification_service import NotificationService
    notif = NotificationService(callback.bot)  # type: ignore[arg-type]
    await notif.send(
        settings.owner_telegram_id,
        f"🆕 <b>Yangi tadbirkor ro'yxatdan o'tdi!</b>\n\n"
        f"👤 Ism: {new_user.full_name}\n"
        f"📱 Telefon: {data['phone']}\n"
        f"🆔 Telegram ID: {new_user.telegram_id}\n\n"
        "Tasdiqlash yoki rad etish:",
        reply_markup=approve_reject_keyboard(new_user.id),
    )
    logger.info("tadbirkor_registered", user_id=new_user.id)

    await callback.message.edit_text(  # type: ignore[union-attr]
        "✅ <b>Arizangiz qabul qilindi!</b>\n\n"
        "⏳ Admin ko'rib chiqgach, sizga xabar yuboriladi.\n"
        "Odatda 24 soat ichida javob beriladi.",
    )
    await callback.answer()
