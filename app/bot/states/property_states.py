from aiogram.fsm.state import State, StatesGroup


class AddPropertyDetailStates(StatesGroup):
    waiting_rooms = State()
    waiting_area = State()
    waiting_monthly_rent = State()
    waiting_deposit = State()
    confirm = State()


class AddTenantStates(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    waiting_passport = State()
    waiting_notes = State()
    confirm = State()


class AddContractStates(StatesGroup):
    waiting_tenant = State()
    waiting_start = State()
    waiting_end = State()
    waiting_rent = State()
    waiting_deposit = State()
    waiting_payment_day = State()
    confirm = State()


class ExtendContractStates(StatesGroup):
    waiting_new_end = State()
    confirm = State()


class AddPaymentStates(StatesGroup):
    waiting_period = State()
    waiting_amount = State()
    waiting_method = State()
    waiting_notes = State()
    confirm = State()


class AddUtilityStates(StatesGroup):
    waiting_type = State()
    waiting_amount = State()
    waiting_paid_by = State()
    confirm = State()


class AddMaintenanceStates(StatesGroup):
    waiting_description = State()
    waiting_cost = State()
    confirm = State()
