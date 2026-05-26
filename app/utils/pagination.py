from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from app.core.constants import PAGE_SIZE


def build_pagination(
    current_page: int,
    total: int,
    callback_prefix: str,
) -> list[InlineKeyboardButton]:
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    if total_pages <= 1:
        return []

    buttons: list[InlineKeyboardButton] = []
    if current_page > 0:
        buttons.append(InlineKeyboardButton(text="◀️", callback_data=f"{callback_prefix}:{current_page - 1}"))
    buttons.append(
        InlineKeyboardButton(
            text=f"📄 {current_page + 1}/{total_pages}",
            callback_data=f"{callback_prefix}_page:{current_page}",
        )
    )
    if current_page < total_pages - 1:
        buttons.append(InlineKeyboardButton(text="▶️", callback_data=f"{callback_prefix}:{current_page + 1}"))
    return buttons


def get_offset(page: int) -> int:
    return page * PAGE_SIZE
