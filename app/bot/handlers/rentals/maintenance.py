from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.keyboards.property_menu import (
    MAINTENANCE_STATUS_LABELS, maintenance_menu, maintenance_action_keyboard,
)
from app.bot.keyboards.owner_menu import back_keyboard, confirm_keyboard, skip_keyboard
from app.bot.states.property_states import AddMaintenanceStates
from app.db.models.user import User
from app.services.property_service import PropertyService
from app.utils.formatters import format_money

router = Router()


@router.callback_query(F.data.startswith("prop:maintenance:"))
async def maintenance_panel(callback: CallbackQuery, session: AsyncSession) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🔧 <b>Ta'mirlash ishlari</b>",
        reply_markup=maintenance_menu(prop_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("maint:add:"))
async def start_add_maintenance(callback: CallbackQuery, state: FSMContext) -> None:
    prop_id = int(callback.data.split(":")[2])  # type: ignore[union-attr]
    await state.update_data(property_id=prop_id)
    await state.set_state(AddMaintenanceStates.waiting_description)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🔧 <b>Yangi ta'mirlash ishi</b>\n\nTavsifini kiriting:",
        reply_markup=back_keyboard(f"prop:maintenance:{prop_id}"),
    )
    await callback.answer()


@router.message(AddMaintenanceStates.waiting_description, F.text)
async def got_maintenance_description(message: Message, state: FSMContext) -> None:
    await state.update_data(description=message.text.strip())  # type: ignore[union-attr]
    await state.set_state(AddMaintenanceStates.waiting_cost)
    await message.answer(
        "💰 Taxminiy xarajat (so'mda, ixtiyoriy):",
        reply_markup=skip_keyboard("skip_maint_cost"),
    )


@router.callback_query(F.data == "skip_maint_cost", AddMaintenanceStates.waiting_cost)
async def skip_maint_cost(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(estimated_cost=None)
    await _confirm_maintenance(callback.message, state)  # type: ignore[arg-type]
    await callback.answer()


@router.message(AddMaintenanceStates.waiting_cost, F.text)
async def got_maintenance_cost(message: Message, state: FSMContext) -> None:
    txt = message.text.strip().replace(" ", "")  # type: ignore[union-attr]
    if not txt.isdigit():
        await message.answer("❌ Faqat raqam kiriting.")
        return
    await state.update_data(estimated_cost=int(txt))
    await _confirm_maintenance(message, state)


async def _confirm_maintenance(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(AddMaintenanceStates.confirm)
    cost = format_money(data["estimated_cost"]) if data.get("estimated_cost") else "—"
    await message.answer(
        f"✅ <b>Ta'mirlash tasdiqlash</b>\n\n"
        f"📝 Tavsif: {data['description']}\n"
        f"💰 Taxminiy xarajat: {cost}",
        reply_markup=confirm_keyboard("maint:confirm"),
    )


@router.callback_query(F.data == "maint:confirm", AddMaintenanceStates.confirm)
async def confirm_maintenance(callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User) -> None:
    data = await state.get_data()
    svc = PropertyService(session)
    await svc.create_maintenance(
        property_id=data["property_id"],
        description=data["description"],
        estimated_cost=data.get("estimated_cost"),
        created_by=user.id,
    )
    await state.clear()
    await callback.answer("✅ Ta'mirlash ishi qo'shildi", show_alert=True)
    callback.data = f"prop:maintenance:{data['property_id']}"  # type: ignore[misc]
    await maintenance_panel(callback, session)


@router.callback_query(F.data.startswith("maint:list:"))
async def list_maintenance(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    prop_id, status = int(parts[2]), parts[3]
    from app.db.repositories.property import get_maintenance_repo
    requests = await get_maintenance_repo(session).get_by_property(prop_id, status)

    status_label = MAINTENANCE_STATUS_LABELS.get(status, status)
    if not requests:
        await callback.answer(f"{status_label}: yo'q", show_alert=True)
        return

    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    lines = [f"🔧 <b>{status_label} — ishlar</b>\n"]
    buttons = []
    for r in requests[:10]:
        cost_str = f" ({format_money(r.estimated_cost)})" if r.estimated_cost else ""
        lines.append(f"• {r.description}{cost_str}")
        buttons.append([InlineKeyboardButton(
            text=f"🔧 {r.description[:30]}",
            callback_data=f"maint:view:{r.id}:{prop_id}",
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"prop:maintenance:{prop_id}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("maint:view:"))
async def view_maintenance(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    req_id, prop_id = int(parts[2]), int(parts[3])
    from app.db.repositories.property import get_maintenance_repo
    req = await get_maintenance_repo(session).get_by_id(req_id)
    if not req:
        await callback.answer("Topilmadi", show_alert=True)
        return

    status_label = MAINTENANCE_STATUS_LABELS.get(req.status, req.status)
    est_cost = format_money(req.estimated_cost) if req.estimated_cost else "—"
    act_cost = format_money(req.actual_cost) if req.actual_cost else "—"

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"🔧 <b>Ta'mirlash #{req.id}</b>\n\n"
        f"📝 Tavsif: {req.description}\n"
        f"🔘 Holat: {status_label}\n"
        f"💰 Taxminiy: {est_cost}\n"
        f"💰 Haqiqiy: {act_cost}",
        reply_markup=maintenance_action_keyboard(req.id, req.status, prop_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("maint:start:"))
async def start_maintenance(callback: CallbackQuery, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    req_id, prop_id = int(parts[2]), int(parts[3])
    svc = PropertyService(session)
    await svc.update_maintenance_status(req_id, "in_progress")
    await callback.answer("🟡 Boshlandi", show_alert=True)
    callback.data = f"maint:view:{req_id}:{prop_id}"  # type: ignore[misc]
    await view_maintenance(callback, session)


@router.callback_query(F.data.startswith("maint:done:"))
async def done_maintenance(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    parts = callback.data.split(":")  # type: ignore[union-attr]
    req_id, prop_id = int(parts[2]), int(parts[3])
    svc = PropertyService(session)
    await svc.update_maintenance_status(req_id, "done")
    await callback.answer("🟢 Bajarildi deb belgilandi", show_alert=True)
    callback.data = f"maint:view:{req_id}:{prop_id}"  # type: ignore[misc]
    await view_maintenance(callback, session)
