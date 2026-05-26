from aiogram.fsm.state import State, StatesGroup


class AddCarDetailStates(StatesGroup):
    waiting_make = State()
    waiting_model = State()
    waiting_year = State()
    waiting_plate = State()
    waiting_color = State()
    waiting_daily_rate = State()
    waiting_deposit = State()
    waiting_mileage = State()
    waiting_insurance = State()
    waiting_tech = State()
    confirm = State()


class AddCarContractStates(StatesGroup):
    waiting_tenant = State()
    waiting_start = State()
    waiting_end = State()
    waiting_rate = State()
    waiting_deposit = State()
    confirm = State()


class ExtendCarContractStates(StatesGroup):
    waiting_new_end = State()
    confirm = State()


class AddCarPaymentStates(StatesGroup):
    waiting_amount = State()
    waiting_method = State()
    waiting_description = State()
    confirm = State()


class AddCarConditionStates(StatesGroup):
    waiting_mileage = State()
    waiting_fuel = State()
    waiting_damages = State()
    confirm = State()


class AddServiceLogStates(StatesGroup):
    waiting_type = State()
    waiting_description = State()
    waiting_cost = State()
    waiting_mileage = State()
    waiting_date = State()
    confirm = State()
