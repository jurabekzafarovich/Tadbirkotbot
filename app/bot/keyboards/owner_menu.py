from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


# ─── SUPER ADMIN MENYULARI ───────────────────────────────────────────────────

def super_admin_main_menu(pending_count: int = 0) -> InlineKeyboardMarkup:
    pending_label = f"👥 Tadbirkorlar" + (f" 🔴{pending_count}" if pending_count else "")
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=pending_label, callback_data="sa:tadbirkorlar")],
        [InlineKeyboardButton(text="📊 Umumiy statistika", callback_data="sa:stats")],
        [InlineKeyboardButton(text="⚙️ Tizim sozlamalari", callback_data="admin:settings")],
    ])


def owner_main_menu() -> InlineKeyboardMarkup:
    return super_admin_main_menu()


# ─── TADBIRKOR MENYULARI ─────────────────────────────────────────────────────

def tadbirkor_main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🏪 Do'konlarim", callback_data="my:shops"),
            InlineKeyboardButton(text="🍽️ Restoranlarim", callback_data="my:restaurants"),
        ],
        [
            InlineKeyboardButton(text="🏠 Ijara uylarim", callback_data="my:properties"),
            InlineKeyboardButton(text="🚗 Mashinalarim", callback_data="my:cars"),
        ],
        [InlineKeyboardButton(text="📊 Statistika", callback_data="finance:stats")],
        [InlineKeyboardButton(text="➕ Yangi biznes qo'shish", callback_data="unit:add")],
        [InlineKeyboardButton(text="⚙️ Xodimlar va sozlamalar", callback_data="tadbirkor:settings")],
    ])


# ─── ADMIN SETTINGS ──────────────────────────────────────────────────────────

def admin_settings_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin:users")],
        [InlineKeyboardButton(text="🏢 Biznes nuqtalar", callback_data="admin:units")],
        [InlineKeyboardButton(text="🔔 Bildirishnomalar", callback_data="admin:notifications")],
        [InlineKeyboardButton(text="💾 Backup", callback_data="admin:backup")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


def tadbirkorlar_menu(pending_count: int = 0) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"⏳ Kutayotganlar ({pending_count})" if pending_count else "⏳ Kutayotganlar (0)",
            callback_data="sa:pending",
        )],
        [InlineKeyboardButton(text="✅ Faol tadbirkorlar", callback_data="sa:active_list")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


# ─── UMUMIY KEYBOARD LARI ────────────────────────────────────────────────────

def users_menu(page: int = 0, role_filter: str | None = None) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="➕ Yangi foydalanuvchi", callback_data="user:add")],
        [
            InlineKeyboardButton(text="🔘 Barchasi", callback_data="user:list:0:all"),
            InlineKeyboardButton(text="👔 Menejerlar", callback_data="user:list:0:manager"),
        ],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="admin:settings")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def units_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Yangi nuqta qo'shish", callback_data="unit:add")],
        [
            InlineKeyboardButton(text="🏪 Do'konlar", callback_data="unit:list:0:shop"),
            InlineKeyboardButton(text="🍽️ Restoranlar", callback_data="unit:list:0:restaurant"),
        ],
        [
            InlineKeyboardButton(text="🏠 Ijara uylar", callback_data="unit:list:0:property"),
            InlineKeyboardButton(text="🚗 Mashinalar", callback_data="unit:list:0:car"),
        ],
        [InlineKeyboardButton(text="🔘 Barchasi", callback_data="unit:list:0:all")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="admin:settings")],
    ])


def role_select_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👔 Menejer", callback_data="role:manager")],
        [InlineKeyboardButton(text="📊 Buxgalter", callback_data="role:accountant")],
        [InlineKeyboardButton(text="👷 Xodim", callback_data="role:staff")],
        [InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")],
    ])


def unit_type_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🏪 Do'kon", callback_data="utype:shop"),
            InlineKeyboardButton(text="🍽️ Restoran", callback_data="utype:restaurant"),
        ],
        [
            InlineKeyboardButton(text="🏠 Ijara uy", callback_data="utype:property"),
            InlineKeyboardButton(text="🚗 Mashina", callback_data="utype:car"),
        ],
        [InlineKeyboardButton(text="❌ Bekor", callback_data="cancel")],
    ])


def confirm_keyboard(confirm_data: str, cancel_data: str = "cancel") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=confirm_data),
            InlineKeyboardButton(text="❌ Bekor", callback_data=cancel_data),
        ]
    ])


def back_keyboard(callback: str = "menu:main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data=callback)]
    ])


def user_action_keyboard(user_id: int, is_active: bool) -> InlineKeyboardMarkup:
    block_text = "🔓 Blokdan chiqarish" if not is_active else "🚫 Bloklash"
    block_data = f"user:unblock:{user_id}" if not is_active else f"user:block:{user_id}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Rolini o'zgartirish", callback_data=f"user:changerole:{user_id}")],
        [InlineKeyboardButton(text="🏢 Ruxsatlar", callback_data=f"user:access:{user_id}")],
        [InlineKeyboardButton(text=block_text, callback_data=block_data)],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="user:list:0:all")],
    ])


def unit_action_keyboard(unit_id: int, is_active: bool) -> InlineKeyboardMarkup:
    status_text = "📦 Arxivlash" if is_active else "✅ Faollashtirish"
    status_data = f"unit:archive:{unit_id}" if is_active else f"unit:activate:{unit_id}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 Menejerlar", callback_data=f"unit:managers:{unit_id}")],
        [InlineKeyboardButton(text=status_text, callback_data=status_data)],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="unit:list:0:all")],
    ])


def notifications_settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Katta xarajat limiti", callback_data="settings:expense_limit")],
        [InlineKeyboardButton(text="🕘 Kunlik xulosa vaqti", callback_data="settings:summary_hour")],
        [InlineKeyboardButton(text="🌙 Jimlik vaqti", callback_data="settings:quiet_hours")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="admin:settings")],
    ])


def skip_keyboard(callback: str = "skip") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⏭️ O'tkazib yuborish", callback_data=callback),
            InlineKeyboardButton(text="❌ Bekor", callback_data="cancel"),
        ]
    ])


def approve_reject_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"sa:approve:{user_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"sa:reject:{user_id}"),
        ]
    ])


# ─── TADBIRKOR MANAGER BOSHQARUVI ────────────────────────────────────────────

def tadbirkor_settings_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👔 Menejerlarim", callback_data="tadbirkor:managers")],
        [InlineKeyboardButton(text="➕ Yangi menejer taklif qilish", callback_data="tadbirkor:invite")],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="menu:main")],
    ])


def tadbirkor_manager_keyboard(user_id: int, is_active: bool) -> InlineKeyboardMarkup:
    block_text = "🔓 Blokdan chiqarish" if not is_active else "🚫 Bloklash"
    block_data = f"tadbirkor:mgr_unblock:{user_id}" if not is_active else f"tadbirkor:mgr_block:{user_id}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏢 Ruxsatlar", callback_data=f"tadbirkor:mgr_access:{user_id}")],
        [InlineKeyboardButton(text=block_text, callback_data=block_data)],
        [InlineKeyboardButton(text="◀️ Orqaga", callback_data="tadbirkor:managers")],
    ])


def invite_role_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👔 Menejer", callback_data="inviterole:manager")],
        [InlineKeyboardButton(text="📊 Buxgalter", callback_data="inviterole:accountant")],
        [InlineKeyboardButton(text="👷 Xodim", callback_data="inviterole:staff")],
        [InlineKeyboardButton(text="❌ Bekor", callback_data="tadbirkor:settings")],
    ])
