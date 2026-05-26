from datetime import date, datetime, UTC
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.business import BusinessUnit
from app.db.models.car import CarPayment, CarRentalContract
from app.db.models.property import RentalContract, RentPayment
from app.db.models.restaurant import Order, RestaurantShift
from app.db.models.shop import Sale, ShopExpense


class FinanceService:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def _get_unit_ids(self, owner_id: int | None) -> dict[str, list[int]]:
        q = select(BusinessUnit.id, BusinessUnit.type).where(BusinessUnit.is_active.is_(True))
        if owner_id is not None:
            q = q.where(BusinessUnit.owner_id == owner_id)
        rows = (await self._s.execute(q)).all()
        result: dict[str, list[int]] = {"shop": [], "restaurant": [], "property": [], "car": []}
        for row in rows:
            if row.type in result:
                result[row.type].append(row.id)
        return result

    async def get_today_summary(self, owner_id: int | None = None) -> dict:
        today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        ids = await self._get_unit_ids(owner_id)

        # ── Do'konlar ──────────────────────────────────────────────────────────
        shop_revenue = 0
        shop_expenses = 0
        if ids["shop"]:
            r = await self._s.execute(
                select(func.coalesce(func.sum(Sale.total), 0)).where(
                    and_(Sale.shop_id.in_(ids["shop"]), Sale.is_cancelled.is_(False), Sale.created_at >= today_start)
                )
            )
            shop_revenue = int(r.scalar() or 0)
            r2 = await self._s.execute(
                select(func.coalesce(func.sum(ShopExpense.amount), 0)).where(
                    and_(ShopExpense.shop_id.in_(ids["shop"]), ShopExpense.expense_date == date.today())
                )
            )
            shop_expenses = int(r2.scalar() or 0)

        # ── Restoranlar ────────────────────────────────────────────────────────
        rest_revenue = 0
        rest_active_orders = 0
        if ids["restaurant"]:
            r = await self._s.execute(
                select(func.coalesce(func.sum(Order.total), 0)).where(
                    and_(Order.restaurant_id.in_(ids["restaurant"]), Order.status == "paid", Order.created_at >= today_start)
                )
            )
            rest_revenue = int(r.scalar() or 0)
            r2 = await self._s.execute(
                select(func.count(Order.id)).where(
                    and_(Order.restaurant_id.in_(ids["restaurant"]), Order.status.in_(["new", "cooking", "ready"]))
                )
            )
            rest_active_orders = int(r2.scalar() or 0)

        # ── Ijara uylar ────────────────────────────────────────────────────────
        active_contracts = 0
        overdue_contracts = 0
        monthly_rent_total = 0
        if ids["property"]:
            r = await self._s.execute(
                select(func.count(RentalContract.id)).where(
                    and_(RentalContract.property_id.in_(ids["property"]), RentalContract.status == "active")
                )
            )
            active_contracts = int(r.scalar() or 0)

            today = date.today()
            r2 = await self._s.execute(
                select(func.count(RentalContract.id)).where(
                    and_(
                        RentalContract.property_id.in_(ids["property"]),
                        RentalContract.status == "active",
                        RentalContract.payment_day < today.day,
                    )
                )
            )
            overdue_contracts = int(r2.scalar() or 0)

            r3 = await self._s.execute(
                select(func.coalesce(func.sum(RentalContract.monthly_rent), 0)).where(
                    and_(RentalContract.property_id.in_(ids["property"]), RentalContract.status == "active")
                )
            )
            monthly_rent_total = int(r3.scalar() or 0)

        # ── Mashinalar ─────────────────────────────────────────────────────────
        active_car_rentals = 0
        overdue_car_rentals = 0
        if ids["car"]:
            r = await self._s.execute(
                select(func.count(CarRentalContract.id)).where(
                    and_(CarRentalContract.car_id.in_(ids["car"]), CarRentalContract.status == "active")
                )
            )
            active_car_rentals = int(r.scalar() or 0)

            r2 = await self._s.execute(
                select(func.count(CarRentalContract.id)).where(
                    and_(
                        CarRentalContract.car_id.in_(ids["car"]),
                        CarRentalContract.status == "active",
                        CarRentalContract.end_date < date.today(),
                    )
                )
            )
            overdue_car_rentals = int(r2.scalar() or 0)

        total_revenue = shop_revenue + rest_revenue
        total_expenses = shop_expenses

        return {
            "date": date.today(),
            "shops": {
                "count": len(ids["shop"]),
                "revenue": shop_revenue,
                "expenses": shop_expenses,
                "profit": shop_revenue - shop_expenses,
            },
            "restaurants": {
                "count": len(ids["restaurant"]),
                "revenue": rest_revenue,
                "active_orders": rest_active_orders,
            },
            "properties": {
                "count": len(ids["property"]),
                "active_contracts": active_contracts,
                "overdue_contracts": overdue_contracts,
                "monthly_rent": monthly_rent_total,
            },
            "cars": {
                "count": len(ids["car"]),
                "active_rentals": active_car_rentals,
                "overdue_rentals": overdue_car_rentals,
                "free": len(ids["car"]) - active_car_rentals,
            },
            "total_revenue": total_revenue,
            "total_expenses": total_expenses,
            "total_profit": total_revenue - total_expenses,
        }

    async def get_monthly_summary(self, year: int, month: int, owner_id: int | None = None) -> dict:
        from datetime import timedelta
        import calendar
        ids = await self._get_unit_ids(owner_id)
        _, last_day = calendar.monthrange(year, month)
        start = datetime(year, month, 1, tzinfo=UTC)
        end = datetime(year, month, last_day, 23, 59, 59, tzinfo=UTC)

        shop_revenue = 0
        if ids["shop"]:
            r = await self._s.execute(
                select(func.coalesce(func.sum(Sale.total), 0)).where(
                    and_(Sale.shop_id.in_(ids["shop"]), Sale.is_cancelled.is_(False),
                         Sale.created_at >= start, Sale.created_at <= end)
                )
            )
            shop_revenue = int(r.scalar() or 0)

        rest_revenue = 0
        if ids["restaurant"]:
            r = await self._s.execute(
                select(func.coalesce(func.sum(Order.total), 0)).where(
                    and_(Order.restaurant_id.in_(ids["restaurant"]), Order.status == "paid",
                         Order.created_at >= start, Order.created_at <= end)
                )
            )
            rest_revenue = int(r.scalar() or 0)

        rent_received = 0
        if ids["property"]:
            from datetime import date as date_cls
            period = date_cls(year, month, 1)
            r = await self._s.execute(
                select(func.coalesce(func.sum(RentPayment.amount), 0)).where(
                    and_(
                        RentPayment.contract_id.in_(
                            select(RentalContract.id).where(RentalContract.property_id.in_(ids["property"]))
                        ),
                        RentPayment.period_month == period,
                    )
                )
            )
            rent_received = int(r.scalar() or 0)

        car_income = 0
        if ids["car"]:
            r = await self._s.execute(
                select(func.coalesce(func.sum(CarPayment.amount), 0)).where(
                    and_(
                        CarPayment.contract_id.in_(
                            select(CarRentalContract.id).where(CarRentalContract.car_id.in_(ids["car"]))
                        ),
                        CarPayment.paid_at >= start,
                        CarPayment.paid_at <= end,
                    )
                )
            )
            car_income = int(r.scalar() or 0)

        return {
            "year": year,
            "month": month,
            "shop_revenue": shop_revenue,
            "rest_revenue": rest_revenue,
            "rent_received": rent_received,
            "car_income": car_income,
            "total": shop_revenue + rest_revenue + rent_received + car_income,
        }
