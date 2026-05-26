from dataclasses import dataclass
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.restaurant import (
    Ingredient, MenuItem, Order, OrderItem, RestaurantDetail, RestaurantShift,
)
from app.db.repositories.restaurant import (
    get_ingredient_repo, get_menu_repo, get_order_item_repo,
    get_order_repo, get_restaurant_repo, get_shift_repo,
)


@dataclass
class AddMenuItemDTO:
    restaurant_id: int
    name: str
    category: str
    price: int
    cost_estimate: int


@dataclass
class AddIngredientDTO:
    restaurant_id: int
    name: str
    unit: str
    stock: float
    min_stock: float
    price_per_unit: int


class RestaurantService:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    # ── Setup ──────────────────────────────────────────────────────────────────

    async def setup(self, unit_id: int, cuisine_type: str | None) -> RestaurantDetail:
        return await get_restaurant_repo(self._s).upsert(unit_id, cuisine_type)

    async def get_detail(self, unit_id: int) -> RestaurantDetail | None:
        return await get_restaurant_repo(self._s).get_by_unit(unit_id)

    # ── Menu ───────────────────────────────────────────────────────────────────

    async def add_menu_item(self, dto: AddMenuItemDTO) -> MenuItem:
        return await get_menu_repo(self._s).create(
            dto.restaurant_id, dto.name, dto.category, dto.price, dto.cost_estimate
        )

    async def toggle_availability(self, item_id: int) -> MenuItem:
        return await get_menu_repo(self._s).toggle_available(item_id)

    async def get_menu(self, restaurant_id: int, available_only: bool = False) -> list[MenuItem]:
        return await get_menu_repo(self._s).get_all(restaurant_id, available_only)

    async def get_menu_item(self, item_id: int) -> MenuItem | None:
        return await get_menu_repo(self._s).get_by_id(item_id)

    # ── Ingredients ────────────────────────────────────────────────────────────

    async def add_ingredient(self, dto: AddIngredientDTO) -> Ingredient:
        return await get_ingredient_repo(self._s).create(
            dto.restaurant_id, dto.name, dto.unit, dto.stock, dto.min_stock, dto.price_per_unit
        )

    async def update_stock(self, ing_id: int, delta: float) -> Ingredient:
        return await get_ingredient_repo(self._s).update_stock(ing_id, delta)

    async def get_ingredients(self, restaurant_id: int) -> list[Ingredient]:
        return await get_ingredient_repo(self._s).get_all(restaurant_id)

    async def get_ingredient(self, ing_id: int) -> Ingredient | None:
        return await get_ingredient_repo(self._s).get_by_id(ing_id)

    async def get_low_stock(self, restaurant_id: int) -> list[Ingredient]:
        return await get_ingredient_repo(self._s).get_low_stock(restaurant_id)

    # ── Shifts ─────────────────────────────────────────────────────────────────

    async def open_shift(self, restaurant_id: int, user_id: int, opening_cash: int) -> RestaurantShift:
        return await get_shift_repo(self._s).open_shift(restaurant_id, user_id, opening_cash)

    async def close_shift(
        self, shift_id: int, user_id: int, cash_actual: int, card_actual: int
    ) -> RestaurantShift:
        shift = await get_shift_repo(self._s).close_shift(shift_id, user_id, cash_actual, card_actual)
        # kassa farqini hisoblash
        orders = await get_order_repo(self._s).get_by_shift(shift_id)
        cash_orders = sum(o.total for o in orders if o.payment_method == "cash" and o.status == "paid")
        card_orders = sum(o.total for o in orders if o.payment_method == "card" and o.status == "paid")
        expected_cash = shift.opening_cash + cash_orders
        shift.cash_diff = cash_actual - expected_cash
        await self._s.flush()
        return shift

    async def get_open_shift(self, restaurant_id: int) -> RestaurantShift | None:
        return await get_shift_repo(self._s).get_open(restaurant_id)

    # ── Orders ─────────────────────────────────────────────────────────────────

    async def create_order(
        self, restaurant_id: int, shift_id: int, table_number: int | None, created_by: int
    ) -> Order:
        return await get_order_repo(self._s).create(restaurant_id, shift_id, table_number, created_by)

    async def add_order_item(
        self, order_id: int, menu_item_id: int, qty: int, price_at_order: int
    ) -> OrderItem:
        oi = await get_order_item_repo(self._s).add(order_id, menu_item_id, qty, price_at_order)
        items = await get_order_item_repo(self._s).get_by_order(order_id)
        total = sum(i.qty * i.price_at_order for i in items)
        await get_order_repo(self._s).update_total(order_id, total)
        return oi

    async def update_order_status(
        self,
        order_id: int,
        status: str,
        payment_method: str | None = None,
        cancel_reason: str | None = None,
    ) -> Order:
        return await get_order_repo(self._s).update_status(
            order_id, status, payment_method, cancel_reason
        )

    async def get_order(self, order_id: int) -> Order | None:
        return await get_order_repo(self._s).get_by_id(order_id)

    async def get_active_orders(self, restaurant_id: int) -> list[Order]:
        return await get_order_repo(self._s).get_active(restaurant_id)

    async def get_shift_orders(self, shift_id: int) -> list[Order]:
        return await get_order_repo(self._s).get_by_shift(shift_id)

    async def finalize_order_items(self, order_id: int, items: list[dict]) -> Order:
        """items = [{"menu_item_id": X, "qty": Y, "price": Z}]"""
        repo = get_order_item_repo(self._s)
        for it in items:
            await repo.add(order_id, it["menu_item_id"], it["qty"], it["price"])
        total = sum(it["qty"] * it["price"] for it in items)
        await get_order_repo(self._s).update_total(order_id, total)
        return await get_order_repo(self._s).get_by_id(order_id)  # type: ignore[return-value]

    # ── Reports ────────────────────────────────────────────────────────────────

    async def get_today_summary(self, restaurant_id: int) -> dict:
        shift = await self.get_open_shift(restaurant_id)
        if shift is None:
            return {"has_shift": False}
        orders = await get_order_repo(self._s).get_by_shift(shift.id)
        paid = [o for o in orders if o.status == "paid"]
        total_revenue = sum(o.total for o in paid)
        return {
            "has_shift": True,
            "orders_total": len(orders),
            "orders_paid": len(paid),
            "revenue": total_revenue,
            "avg_check": total_revenue // len(paid) if paid else 0,
        }
