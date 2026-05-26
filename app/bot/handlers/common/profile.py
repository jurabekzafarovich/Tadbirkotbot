from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.states.admin_states import ProfileEditStates
from app.core.constants import BUSINESS_TYPE_ICONS, ROLE_LABELS
from app.db.models.user import User
from app.db.repositories.user import get_user_repo
from app.services.business_service import BusinessService
from app.utils.formatters import format_datetime, format_phone

router = Router()


def _profile_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📱 Telefonni o'zgartirish", callback_data="profile:edit_phone"),
            InlineKeyboardButton(text="✏️ Ismni o'zgartirish", callback_data="profile:edit_name"),
        ],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


@router.callback_query(F.data == "profile:view")
async def view_profile(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    svc = BusinessService(session)
    units = await svc.get_user_units(user.id)

    phone_txt = format_phone(user.phone) if user.phone else "—"
    status = "✅ Faol" if user.is_active else "🚫 Bloklangan"

    units_lines = ""
    if units:
        lines = ["\n\n🏢 <b>Biriktirilgan nuqtalar:</b>"]
        for u in units:
            icon = BUSINESS_TYPE_ICONS.get(u.type, "🏢")
            lines.append(f"  {icon} {u.name}")
        units_lines = "\n".join(lines)
    else:
        units_lines = "\n\n🏢 Hech qanday nuqta biriktirilmagan."

    text = (
        f"👤 <b>{user.full_name}</b>\n\n"
        f"🎭 Rol: {ROLE_LABELS.get(user.role, user.role)}\n"
        f"📱 Telefon: {phone_txt}\n"
        f"📅 Qo'shilgan: {format_datetime(user.created_at)}\n"
        f"🔘 Holat: {status}"
        f"{units_lines}"
    )

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=_profile_keyboard(),
    )
    await callback.answer()


# ─── TELEFON TAHRIRLASH ───────────────────────────────────────────────────────

@router.callback_query(F.data == "profile:edit_phone")
async def start_edit_phone(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditStates.waiting_phone)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📱 <b>Telefon raqamini yangilash</b>\n\n"
        "Yangi raqamni kiriting (masalan: +998901234567):\n"
        "Yoki /cancel buyrug'ini yuboring.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Bekor", callback_data="profile:view")]
        ]),
    )
    await callback.answer()


@router.message(ProfileEditStates.waiting_phone, F.text)
async def got_new_phone(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    phone = message.text.strip()  # type: ignore[union-attr]
    if len(phone) < 7:
        await message.answer("❌ Noto'g'ri raqam. Qayta kiriting:")
        return

    repo = get_user_repo(session)
    await repo.update(user.id, phone=phone)
    await state.clear()
    await message.answer(
        f"✅ Telefon raqami yangilandi: <b>{phone}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👤 Profilim", callback_data="profile:view")]
        ]),
    )


# ─── ISM TAHRIRLASH ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "profile:edit_name")
async def start_edit_name(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditStates.waiting_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "✏️ <b>Ismni yangilash</b>\n\n"
        "Yangi to'liq ismingizni kiriting:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ Bekor", callback_data="profile:view")]
        ]),
    )
    await callback.answer()


@router.message(ProfileEditStates.waiting_name, F.text)
async def got_new_name(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    name = message.text.strip()  # type: ignore[union-attr]
    if len(name) < 2:
        await message.answer("❌ Ism kamida 2 ta belgi bo'lishi kerak.")
        return

    repo = get_user_repo(session)
    await repo.update(user.id, full_name=name)
    await state.clear()
    await message.answer(
        f"✅ Ism yangilandi: <b>{name}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👤 Profilim", callback_data="profile:view")]
        ]),
    )
