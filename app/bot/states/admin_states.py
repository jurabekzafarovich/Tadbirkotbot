from aiogram.fsm.state import State, StatesGroup


class AddUserStates(StatesGroup):
    waiting_full_name = State()
    waiting_phone = State()
    waiting_role = State()
    waiting_units = State()
    confirm = State()


class AddUnitStates(StatesGroup):
    waiting_type = State()
    waiting_name = State()
    waiting_address = State()
    confirm = State()


class RegisterTadbirkorStates(StatesGroup):
    waiting_full_name = State()
    waiting_phone = State()
    confirm = State()


class EditSettingsStates(StatesGroup):
    waiting_expense_limit = State()
    waiting_summary_hour = State()
    waiting_quiet_start = State()
    waiting_quiet_end = State()


class InviteManagerStates(StatesGroup):
    waiting_full_name = State()
    waiting_phone = State()
    waiting_role = State()
    confirm = State()


class ProfileEditStates(StatesGroup):
    waiting_phone = State()
    waiting_name = State()
