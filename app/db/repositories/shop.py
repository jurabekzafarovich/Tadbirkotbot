from datetime import date, datetime, timezone
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.db.models.shop import Product, Sale, SaleItem, Shift, ShopExpense, StockMovement
from app.db.repositories.base import GenericRepository


class ProductRepository(GenericRepository[Product]):
    model = Product

    async def get_by_shop(self, shop_id: int, active_only: bool = True) -> list[Product]:
        stmt = select(Product).where(Product.shop_id == shop_id)
        if active_only:
            stmt = stmt.where(Product.is_active == True)
        stmt = stmt.order_by(Product.category, Product.name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def search(self, shop_id: int, query: str) -> list[Product]:
        q = f"%{query}%"
        stmt = (
            select(Product)
            .where(Product.shop_id == shop_id)
            .where(Product.is_active == True)
            .where(
                (Product.name.ilike(q)) | (Product.sku.ilike(q)) | (Product.category.ilike(q))
            )
            .order_by(Product.name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_low_stock(self, shop_id: int) -> list[Product]:
        stmt = (
            select(Product)
            .where(Product.shop_id == shop_id)
            .where(Product.is_active == True)
            .where(Product.stock <= Product.min_stock)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_stock(self, product_id: int, delta: int) -> Product | None:
        product = await self.get_by_id(product_id)
        if product is None:
            return None
        product.stock = max(0, product.stock + delta)
        await self.session.flush()
        return product

    async def get_paginated_by_shop(self, shop_id: int, offset: int, limit: int, category: str | None = None) -> list[Product]:
        stmt = (
            select(Product)
            .where(Product.shop_id == shop_id)
            .where(Product.is_active == True)
            .order_by(Product.category, Product.name)
            .offset(offset).limit(limit)
        )
        if category:
            stmt = stmt.where(Product.category == category)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_shop(self, shop_id: int) -> int:
        stmt = select(func.count()).select_from(Product).where(Product.shop_id == shop_id).where(Product.is_active == True)
        result = await self.session.execute(stmt)
        return result.scalar_one()


class ShiftRepository(GenericRepository[Shift]):
    model = Shift

    async def get_open_shift(self, shop_id: int) -> Shift | None:
        stmt = (
            select(Shift)
            .where(Shift.shop_id == shop_id)
            .where(Shift.closed_at.is_(None))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_recent(self, shop_id: int, limit: int = 10) -> list[Shift]:
        stmt = (
            select(Shift)
            .where(Shift.shop_id == shop_id)
            .order_by(Shift.opened_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class SaleRepository(GenericRepository[Sale]):
    model = Sale

    async def get_by_shift(self, shift_id: int) -> list[Sale]:
        stmt = (
            select(Sale)
            .where(Sale.shift_id == shift_id)
            .where(Sale.is_cancelled == False)
            .options(selectinload(Sale.items).selectinload(SaleItem.product))
            .order_by(Sale.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_today_sales(self, shop_id: int) -> list[Sale]:
        today = datetime.now(timezone.utc).date()
        stmt = (
            select(Sale)
            .where(Sale.shop_id == shop_id)
            .where(Sale.is_cancelled == False)
            .where(func.date(Sale.created_at) == today)
            .options(selectinload(Sale.items))
            .order_by(Sale.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_month_sales(self, shop_id: int, year: int, month: int) -> list[Sale]:
        stmt = (
            select(Sale)
            .where(Sale.shop_id == shop_id)
            .where(Sale.is_cancelled == False)
            .where(func.extract("year", Sale.created_at) == year)
            .where(func.extract("month", Sale.created_at) == month)
            .options(selectinload(Sale.items).selectinload(SaleItem.product))
            .order_by(Sale.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_today_count(self, shop_id: int) -> int:
        today = datetime.now(timezone.utc).date()
        stmt = (
            select(func.count())
            .select_from(Sale)
            .where(Sale.shop_id == shop_id)
            .where(Sale.is_cancelled == False)
            .where(func.date(Sale.created_at) == today)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()


class ExpenseRepository(GenericRepository[ShopExpense]):
    model = ShopExpense

    async def get_month_expenses(self, shop_id: int, year: int, month: int) -> list[ShopExpense]:
        stmt = (
            select(ShopExpense)
            .where(ShopExpense.shop_id == shop_id)
            .where(func.extract("year", ShopExpense.expense_date) == year)
            .where(func.extract("month", ShopExpense.expense_date) == month)
            .order_by(ShopExpense.expense_date.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_today_expenses(self, shop_id: int) -> list[ShopExpense]:
        today = datetime.now(timezone.utc).date()
        stmt = (
            select(ShopExpense)
            .where(ShopExpense.shop_id == shop_id)
            .where(ShopExpense.expense_date == today)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class StockMovementRepository(GenericRepository[StockMovement]):
    model = StockMovement

    async def get_by_product(self, product_id: int, limit: int = 20) -> list[StockMovement]:
        stmt = (
            select(StockMovement)
            .where(StockMovement.product_id == product_id)
            .order_by(StockMovement.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


def get_product_repo(session: AsyncSession) -> ProductRepository:
    return ProductRepository(session)

def get_shift_repo(session: AsyncSession) -> ShiftRepository:
    return ShiftRepository(session)

def get_sale_repo(session: AsyncSession) -> SaleRepository:
    return SaleRepository(session)

def get_expense_repo(session: AsyncSession) -> ExpenseRepository:
    return ExpenseRepository(session)

def get_movement_repo(session: AsyncSession) -> StockMovementRepository:
    return StockMovementRepository(session)
