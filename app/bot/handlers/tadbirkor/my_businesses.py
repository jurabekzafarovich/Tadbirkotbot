from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.filters.role_filter import TadbirkorFilter
from app.db.models.user import User
from app.db.repositories.business import get_business_repo
from app.utils.formatters import format_money

router = Router()
router.callback_query.filter(TadbirkorFilter())


async def _build_unit_list(
    callback: CallbackQuery,
    user: User,
    session: AsyncSession,
    biz_type: str,
    icon: str,
    title: str,
    type_label: str,
) -> None:
    repo = get_business_repo(session)
    units = await repo.get_by_type(biz_type, owner_id=user.id)

    active = [u for u in units if u.is_active]
    archived = [u for u in units if not u.is_active]

    buttons: list[list[InlineKeyboardButton]] = []

    if not units:
        text = f"{icon} <b>{title}</b>\n\nHali hech qanday {type_label} qo'shilmagan."
    else:
        lines = [f"{icon} <b>{title}</b>"]

        if biz_type == "shop":
            from app.services.shop_service import ShopService
            svc = ShopService(session)
            for unit in active:
                try:
                    report = await svc.today_report(unit.id)
                    rev = format_money(report["revenue"])
                except Exception:
                    rev = "—"
                lines.append(f"✅ {unit.name}  💰 {rev}")
                buttons.append([InlineKeyboardButton(
                    text=f"🏪 {unit.name}", callback_data=f"unit:dashboard:{unit.id}"
                )])

        elif biz_type == "restaurant":
            from app.services.restaurant_service import RestaurantService
            svc = RestaurantService(session)
            for unit in active:
                try:
                    summ = await svc.get_today_summary(unit.id)
                    rev = format_money(summ.get("revenue", 0))
                    orders = summ.get("active_orders", 0)
                    detail = f"💰 {rev}" + (f"  📋 {orders} ta aktiv" if orders else "")
                except Exception:
                    detail = "—"
                lines.append(f"✅ {unit.name}  {detail}")
                buttons.append([InlineKeyboardButton(
                    text=f"🍽️ {unit.name}", callback_data=f"unit:dashboard:{unit.id}"
                )])

        elif biz_type == "property":
            from app.db.repositories.property import get_contract_repo
            for unit in active:
                try:
                    contract = await get_contract_repo(session).get_active_by_property(unit.id)
                    detail = "📋 Faol shartnoma" if contract else "🆓 Bo'sh"
                except Exception:
                    detail = "—"
                lines.append(f"✅ {unit.name}  {detail}")
                buttons.append([InlineKeyboardButton(
                    text=f"🏠 {unit.name}", callback_data=f"unit:dashboard:{unit.id}"
                )])

        elif biz_type == "car":
            from app.db.repositories.car import get_car_contract_repo
            for unit in active:
                try:
                    contract = await get_car_contract_repo(session).get_active_by_car(unit.id)
                    status = "🚘 Ijarada" if contract else "🆓 Bo'sh"
                except Exception:
                    status = "—"
                lines.append(f"✅ {unit.name}  {status}")
                buttons.append([InlineKeyboardButton(
                    text=f"🚗 {unit.name}", callback_data=f"unit:dashboard:{unit.id}"
                )])

        if archived:
            lines.append(f"\n📦 Arxivlangan: {len(archived)} ta")

        text = "\n".join(lines)

    buttons.append([InlineKeyboardButton(
        text=f"➕ Yangi {type_label} qo'shish", callback_data="unit:add"
    )])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data == "my:shops")
async def my_shops(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    await _build_unit_list(callback, user, session, "shop", "🏪", "Do'konlarim", "do'kon")


@router.callback_query(F.data == "my:restaurants")
async def my_restaurants(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    await _build_unit_list(callback, user, session, "restaurant", "🍽️", "Restoranlarim", "restoran")


@router.callback_query(F.data == "my:properties")
async def my_properties(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    await _build_unit_list(callback, user, session, "property", "🏠", "Ijara uylarim", "ijara uy")


@router.callback_query(F.data == "my:cars")
async def my_cars(callback: CallbackQuery, user: User, session: AsyncSession) -> None:
    await _build_unit_list(callback, user, session, "car", "🚗", "Mashinalarim", "mashina")
