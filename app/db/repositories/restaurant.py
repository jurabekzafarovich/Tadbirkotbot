from datetime import datetime, UTC, timedelta
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.db.models.restaurant import (
    Ingredient, MenuItem, Order, OrderItem, RestaurantDetail, RestaurantShift,
)


class RestaurantDetailRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get_by_unit(self, unit_id: int) -> RestaurantDetail | None:
        result = await self._s.execute(
            select(RestaurantDetail).where(RestaurantDetail.business_unit_id == unit_id)
        )
        return result.scalar_one_or_none()

    async def upsert(self, unit_id: int, cuisine_type: str | None) -> RestaurantDetail:
        detail = await self.get_by_unit(unit_id)
        if detail is None:
            detail = RestaurantDetail(business_unit_id=unit_id, cuisine_type=cuisine_type)
            self._s.add(detail)
        else:
            detail.cuisine_type = cuisine_type
        await self._s.flush()
        return detail


class MenuItemRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get_all(self, restaurant_id: int, available_only: bool = False) -> list[MenuItem]:
        q = select(MenuItem).where(MenuItem.restaurant_id == restaurant_id)
        if available_only:
            q = q.where(MenuItem.is_available.is_(True))
        q = q.order_by(MenuItem.category, MenuItem.name)
        result = await self._s.execute(q)
        return list(result.scalars().all())

    async def get_by_id(self, item_id: int) -> MenuItem | None:
        result = await self._s.execute(select(MenuItem).where(MenuItem.id == item_id))
        return result.scalar_one_or_none()

    async def create(
        self, restaurant_id: int, name: str, category: str, price: int, cost_estimate: int
    ) -> MenuItem:
        item = MenuItem(
            restaurant_id=restaurant_id,
            name=name,
            category=category,
            price=price,
            cost_estimate=cost_estimate,
        )
        self._s.add(item)
        await self._s.flush()
        return item

    async def toggle_available(self, item_id: int) -> MenuItem:
        item = await self.get_by_id(item_id)
        if item is not None:
            item.is_available = not item.is_available
            await self._s.flush()
        return item  # type: ignore[return-value]


class IngredientRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get_all(self, restaurant_id: int) -> list[Ingredient]:
        result = await self._s.execute(
            select(Ingredient).where(Ingredient.restaurant_id == restaurant_id).order_by(Ingredient.name)
        )
        return list(result.scalars().all())

    async def get_by_id(self, ing_id: int) -> Ingredient | None:
        result = await self._s.execute(select(Ingredient).where(Ingredient.id == ing_id))
        return result.scalar_one_or_none()

    async def get_low_stock(self, restaurant_id: int) -> list[Ingredient]:
        result = await self._s.execute(
            select(Ingredient).where(
                and_(
                    Ingredient.restaurant_id == restaurant_id,
                    Ingredient.stock <= Ingredient.min_stock,
                )
            )
        )
        return list(result.scalars().all())

    async def create(
        self,
        restaurant_id: int,
        name: str,
        unit: str,
        stock: float,
        min_stock: float,
        price_per_unit: int,
    ) -> Ingredient:
        ing = Ingredient(
            restaurant_id=restaurant_id,
            name=name,
            unit=unit,
            stock=stock,
            min_stock=min_stock,
            price_per_unit=price_per_unit,
        )
        self._s.add(ing)
        await self._s.flush()
        return ing

    async def update_stock(self, ing_id: int, delta: float) -> Ingredient:
        ing = await self.get_by_id(ing_id)
        if ing is not None:
            ing.stock = max(0.0, ing.stock + delta)
            await self._s.flush()
        return ing  # type: ignore[return-value]


class RestaurantShiftRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get_open(self, restaurant_id: int) -> RestaurantShift | None:
        result = await self._s.execute(
            select(RestaurantShift).where(
                and_(
                    RestaurantShift.restaurant_id == restaurant_id,
                    RestaurantShift.closed_at.is_(None),
                )
            )
        )
        return result.scalar_one_or_none()

    async def open_shift(self, restaurant_id: int, user_id: int, opening_cash: int) -> RestaurantShift:
        shift = RestaurantShift(
            restaurant_id=restaurant_id,
            opened_by=user_id,
            opening_cash=opening_cash,
        )
        self._s.add(shift)
        await self._s.flush()
        return shift

    async def close_shift(
        self, shift_id: int, user_id: int, cash_actual: int, card_actual: int
    ) -> RestaurantShift:
        result = await self._s.execute(
            select(RestaurantShift).where(RestaurantShift.id == shift_id)
        )
        shift = result.scalar_one()
        shift.closed_by = user_id
        shift.closed_at = datetime.now(UTC)
        shift.closing_cash_actual = cash_actual
        shift.closing_card_actual = card_actual
        await self._s.flush()
        return shift

    async def get_all_open(self) -> list[RestaurantShift]:
        result = await self._s.execute(
            select(RestaurantShift).where(RestaurantShift.closed_at.is_(None))
        )
        return list(result.scalars().all())


class OrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get_active(self, restaurant_id: int) -> list[Order]:
        result = await self._s.execute(
            select(Order)
            .where(
                and_(
                    Order.restaurant_id == restaurant_id,
                    Order.status.in_(["new", "cooking", "ready"]),
                )
            )
            .options(selectinload(Order.items).selectinload(OrderItem.menu_item))
            .order_by(Order.created_at)
        )
        return list(result.scalars().all())

    async def get_by_shift(self, shift_id: int) -> list[Order]:
        result = await self._s.execute(
            select(Order)
            .where(Order.shift_id == shift_id)
            .options(selectinload(Order.items).selectinload(OrderItem.menu_item))
            .order_by(Order.created_at)
        )
        return list(result.scalars().all())

    async def get_by_id(self, order_id: int) -> Order | None:
        result = await self._s.execute(
            select(Order)
            .where(Order.id == order_id)
            .options(selectinload(Order.items).selectinload(OrderItem.menu_item))
        )
        return result.scalar_one_or_none()

    async def create(
        self, restaurant_id: int, shift_id: int, table_number: int | None, created_by: int
    ) -> Order:
        order = Order(
            restaurant_id=restaurant_id,
            shift_id=shift_id,
            table_number=table_number,
            created_by=created_by,
        )
        self._s.add(order)
        await self._s.flush()
        return order

    async def update_status(
        self,
        order_id: int,
        status: str,
        payment_method: str | None = None,
        cancel_reason: str | None = None,
    ) -> Order:
        order = await self.get_by_id(order_id)
        if order is not None:
            order.status = status
            if payment_method is not None:
                order.payment_method = payment_method
            if cancel_reason is not None:
                order.cancel_reason = cancel_reason
            await self._s.flush()
        return order  # type: ignore[return-value]

    async def update_total(self, order_id: int, total: int) -> None:
        result = await self._s.execute(select(Order).where(Order.id == order_id))
        order = result.scalar_one_or_none()
        if order is not None:
            order.total = total
            await self._s.flush()

    async def get_cooking_long(self, restaurant_id: int, minutes: int = 20) -> list[Order]:
        cutoff = datetime.now(UTC) - timedelta(minutes=minutes)
        result = await self._s.execute(
            select(Order).where(
                and_(
                    Order.restaurant_id == restaurant_id,
                    Order.status == "cooking",
                    Order.created_at <= cutoff,
                )
            )
        )
        return list(result.scalars().all())

    async def get_all_active(self) -> list[Order]:
        result = await self._s.execute(
            select(Order).where(Order.status.in_(["new", "cooking", "ready"]))
        )
        return list(result.scalars().all())


class OrderItemRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def add(self, order_id: int, menu_item_id: int, qty: int, price_at_order: int) -> OrderItem:
        oi = OrderItem(
            order_id=order_id,
            menu_item_id=menu_item_id,
            qty=qty,
            price_at_order=price_at_order,
        )
        self._s.add(oi)
        await self._s.flush()
        return oi

    async def get_by_order(self, order_id: int) -> list[OrderItem]:
        result = await self._s.execute(
            select(OrderItem)
            .where(OrderItem.order_id == order_id)
            .options(selectinload(OrderItem.menu_item))
        )
        return list(result.scalars().all())


def get_restaurant_repo(session: AsyncSession) -> RestaurantDetailRepository:
    return RestaurantDetailRepository(session)


def get_menu_repo(session: AsyncSession) -> MenuItemRepository:
    return MenuItemRepository(session)


def get_ingredient_repo(session: AsyncSession) -> IngredientRepository:
    return IngredientRepository(session)


def get_shift_repo(session: AsyncSession) -> RestaurantShiftRepository:
    return RestaurantShiftRepository(session)


def get_order_repo(session: AsyncSession) -> OrderRepository:
    return OrderRepository(session)


def get_order_item_repo(session: AsyncSession) -> OrderItemRepository:
    return OrderItemRepository(session)
