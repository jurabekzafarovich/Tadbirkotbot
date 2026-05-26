from aiogram.fsm.state import State, StatesGroup


class SetupRestaurantStates(StatesGroup):
    waiting_cuisine = State()


class AddMenuItemStates(StatesGroup):
    waiting_name = State()
    waiting_category = State()
    waiting_price = State()
    waiting_cost = State()
    confirm = State()


class AddIngredientStates(StatesGroup):
    waiting_name = State()
    waiting_unit = State()
    waiting_stock = State()
    waiting_min_stock = State()
    waiting_price = State()
    confirm = State()


class UpdateStockStates(StatesGroup):
    waiting_amount = State()


class NewOrderStates(StatesGroup):
    selecting_table = State()
    selecting_items = State()
    confirm = State()


class CancelOrderStates(StatesGroup):
    waiting_reason = State()


class OpenShiftStates(StatesGroup):
    waiting_cash = State()


class CloseShiftStates(StatesGroup):
    waiting_cash_actual = State()
    waiting_card_actual = State()
    confirm = State()
