from datetime import datetime, timezone
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.shop import Product, Sale, SaleItem, Shift, ShopExpense, StockMovement
from app.db.repositories.shop import (
    get_expense_repo, get_movement_repo, get_product_repo,
    get_sale_repo, get_shift_repo,
)
from app.core.logger import logger

EXPENSE_CATEGORIES = ["ijara", "kommunal", "ish_haqi", "ta'mirlash", "reklama", "boshqa"]


class CreateProductDTO(BaseModel):
    shop_id: int
    name: str
    sku: str | None = None
    category: str
    unit: str
    price_sell: int
    price_buy: int
    min_stock: int = 0


class SaleItemDTO(BaseModel):
    product_id: int
    qty: int


class CreateSaleDTO(BaseModel):
    shop_id: int
    shift_id: int
    payment_method: str
    created_by: int
    items: list[SaleItemDTO]


class CreateExpenseDTO(BaseModel):
    shop_id: int
    category: str
    amount: int
    description: str | None = None
    expense_date: str  # YYYY-MM-DD
    created_by: int


class ShopService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.product_repo = get_product_repo(session)
        self.shift_repo = get_shift_repo(session)
        self.sale_repo = get_sale_repo(session)
        self.expense_repo = get_expense_repo(session)
        self.movement_repo = get_movement_repo(session)

    # ─── INVENTAR ────────────────────────────────────────────────────────────

    async def create_product(self, dto: CreateProductDTO) -> Product:
        return await self.product_repo.create(
            shop_id=dto.shop_id,
            name=dto.name,
            sku=dto.sku,
            category=dto.category,
            unit=dto.unit,
            price_sell=dto.price_sell,
            price_buy=dto.price_buy,
            min_stock=dto.min_stock,
            stock=0,
        )

    async def add_stock(self, product_id: int, qty: int, reason: str, created_by: int) -> Product:
        product = await self.product_repo.update_stock(product_id, qty)
        if product is None:
            raise ValueError(f"Mahsulot {product_id} topilmadi")
        await self.movement_repo.create(
            product_id=product_id,
            type="in",
            qty=qty,
            reason=reason,
            created_by=created_by,
        )
        return product

    async def remove_stock(self, product_id: int, qty: int, reason: str, created_by: int) -> Product:
        product = await self.product_repo.update_stock(product_id, -qty)
        if product is None:
            raise ValueError(f"Mahsulot {product_id} topilmadi")
        await self.movement_repo.create(
            product_id=product_id,
            type="out",
            qty=qty,
            reason=reason,
            created_by=created_by,
        )
        return product

    # ─── SMENA ───────────────────────────────────────────────────────────────

    async def open_shift(self, shop_id: int, opened_by: int, opening_cash: int) -> Shift:
        existing = await self.shift_repo.get_open_shift(shop_id)
        if existing:
            raise ValueError("Ochiq smena allaqachon mavjud")
        return await self.shift_repo.create(
            shop_id=shop_id,
            opened_by=opened_by,
            opening_cash=opening_cash,
        )

    async def close_shift(self, shift_id: int, closed_by: int, closing_cash: int) -> Shift:
        shift = await self.shift_repo.get_by_id(shift_id)
        if shift is None:
            raise ValueError("Smena topilmadi")

        sales = await self.sale_repo.get_by_shift(shift_id)
        cash_sales = sum(s.total for s in sales if s.payment_method == "cash")
        expected_cash = shift.opening_cash + cash_sales
        diff = closing_cash - expected_cash

        updated = await self.shift_repo.update(
            shift_id,
            closed_by=closed_by,
            closed_at=datetime.now(timezone.utc),
            closing_cash=closing_cash,
            cash_diff=diff,
        )
        return updated  # type: ignore[return-value]

    # ─── SAVDO ────────────────────────────────────────────────────────────────

    async def create_sale(self, dto: CreateSaleDTO) -> Sale:
        total = 0
        items_data: list[dict] = []

        for item in dto.items:
            product = await self.product_repo.get_by_id(item.product_id)
            if not product:
                raise ValueError(f"Mahsulot {item.product_id} topilmadi")
            if product.stock < item.qty:
                raise ValueError(f"Yetarli zaxira yo'q: {product.name} ({product.stock} {product.unit})")

            line_total = product.price_sell * item.qty
            total += line_total
            items_data.append({
                "product": product,
                "qty": item.qty,
                "price_at_sale": product.price_sell,
                "cost_at_sale": product.price_buy,
            })

        sale = await self.sale_repo.create(
            shop_id=dto.shop_id,
            total=total,
            payment_method=dto.payment_method,
            shift_id=dto.shift_id,
            created_by=dto.created_by,
        )

        for item_data in items_data:
            self.session.add(SaleItem(
                sale_id=sale.id,
                product_id=item_data["product"].id,
                qty=item_data["qty"],
                price_at_sale=item_data["price_at_sale"],
                cost_at_sale=item_data["cost_at_sale"],
            ))
            await self.product_repo.update_stock(item_data["product"].id, -item_data["qty"])
            await self.movement_repo.create(
                product_id=item_data["product"].id,
                type="out",
                qty=item_data["qty"],
                reason=f"Savdo #{sale.id}",
                created_by=dto.created_by,
            )

        await self.session.flush()
        return sale

    async def cancel_sale(self, sale_id: int, reason: str, cancelled_by: int) -> Sale:
        sale = await self.sale_repo.get_by_id(sale_id)
        if not sale or sale.is_cancelled:
            raise ValueError("Savdo topilmadi yoki allaqachon bekor qilingan")

        await self.sale_repo.update(sale_id, is_cancelled=True, cancel_reason=reason)

        # Zaxirani qaytarish
        from sqlalchemy import select
        from app.db.models.shop import SaleItem as SI
        stmt = select(SI).where(SI.sale_id == sale_id)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())
        for item in items:
            await self.product_repo.update_stock(item.product_id, item.qty)
            await self.movement_repo.create(
                product_id=item.product_id,
                type="return",
                qty=item.qty,
                reason=f"Savdo #{sale_id} bekor — {reason}",
                created_by=cancelled_by,
            )

        updated = await self.sale_repo.get_by_id(sale_id)
        return updated  # type: ignore[return-value]

    # ─── XARAJATLAR ──────────────────────────────────────────────────────────

    async def create_expense(self, dto: CreateExpenseDTO) -> ShopExpense:
        from datetime import date
        exp_date = date.fromisoformat(dto.expense_date)
        return await self.expense_repo.create(
            shop_id=dto.shop_id,
            category=dto.category,
            amount=dto.amount,
            description=dto.description,
            expense_date=exp_date,
            created_by=dto.created_by,
        )

    # ─── HISOBOT ─────────────────────────────────────────────────────────────

    async def today_report(self, shop_id: int) -> dict:
        sales = await self.sale_repo.get_today_sales(shop_id)
        expenses = await self.expense_repo.get_today_expenses(shop_id)

        revenue = sum(s.total for s in sales)
        expense_total = sum(e.amount for e in expenses)
        profit = revenue - expense_total
        sale_count = len(sales)

        return {
            "revenue": revenue,
            "expense": expense_total,
            "profit": profit,
            "sale_count": sale_count,
            "sales": sales,
        }

    async def month_report(self, shop_id: int, year: int, month: int) -> dict:
        sales = await self.sale_repo.get_month_sales(shop_id, year, month)
        expenses = await self.expense_repo.get_month_expenses(shop_id, year, month)

        revenue = sum(s.total for s in sales)
        expense_total = sum(e.amount for e in expenses)

        # Top mahsulotlar
        product_totals: dict[str, int] = {}
        for sale in sales:
            for item in sale.items:
                pname = item.product.name if item.product else f"#{item.product_id}"
                product_totals[pname] = product_totals.get(pname, 0) + item.qty

        top_products = sorted(product_totals.items(), key=lambda x: x[1], reverse=True)[:5]

        # Kategoriyalar bo'yicha xarajat
        expense_by_cat: dict[str, int] = {}
        for exp in expenses:
            expense_by_cat[exp.category] = expense_by_cat.get(exp.category, 0) + exp.amount

        return {
            "revenue": revenue,
            "expense": expense_total,
            "profit": revenue - expense_total,
            "sale_count": len(sales),
            "top_products": top_products,
            "expense_by_cat": expense_by_cat,
        }
