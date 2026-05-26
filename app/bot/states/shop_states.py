from aiogram.fsm.state import State, StatesGroup


class AddProductStates(StatesGroup):
    waiting_name = State()
    waiting_category = State()
    waiting_unit = State()
    waiting_price_sell = State()
    waiting_price_buy = State()
    waiting_min_stock = State()
    waiting_sku = State()
    confirm = State()


class StockInStates(StatesGroup):
    waiting_product = State()
    waiting_qty = State()
    waiting_reason = State()
    confirm = State()


class StockOutStates(StatesGroup):
    waiting_product = State()
    waiting_qty = State()
    waiting_reason = State()
    confirm = State()


class OpenShiftStates(StatesGroup):
    waiting_cash = State()


class CloseShiftStates(StatesGroup):
    waiting_cash = State()
    confirm = State()


class NewSaleStates(StatesGroup):
    selecting_products = State()
    waiting_qty = State()
    selecting_payment = State()
    confirm = State()


class CancelSaleStates(StatesGroup):
    waiting_reason = State()
    confirm = State()


class AddExpenseStates(StatesGroup):
    waiting_category = State()
    waiting_amount = State()
    waiting_description = State()
    confirm = State()


class SearchProductStates(StatesGroup):
    waiting_query = State()
