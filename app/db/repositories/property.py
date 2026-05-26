from datetime import date, datetime, timezone, timedelta
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.db.models.property import (
    MaintenanceRequest, PropertyDetail, RentalContract,
    RentPayment, Tenant, UtilityBill,
)
from app.db.repositories.base import GenericRepository


class PropertyDetailRepository(GenericRepository[PropertyDetail]):
    model = PropertyDetail

    async def get_by_unit(self, business_unit_id: int) -> PropertyDetail | None:
        stmt = select(PropertyDetail).where(PropertyDetail.business_unit_id == business_unit_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class TenantRepository(GenericRepository[Tenant]):
    model = Tenant

    async def search(self, query: str) -> list[Tenant]:
        # Faqat ism bo'yicha qidirish (telefon shifrlangan)
        q = f"%{query}%"
        stmt = select(Tenant).where(Tenant.full_name.ilike(q)).order_by(Tenant.full_name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_paginated(self, offset: int, limit: int) -> list[Tenant]:
        stmt = select(Tenant).order_by(Tenant.created_at.desc()).offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class RentalContractRepository(GenericRepository[RentalContract]):
    model = RentalContract

    async def get_active_by_property(self, property_id: int) -> RentalContract | None:
        stmt = (
            select(RentalContract)
            .where(RentalContract.property_id == property_id)
            .where(RentalContract.status == "active")
            .options(selectinload(RentalContract.tenant))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_property(self, property_id: int) -> list[RentalContract]:
        stmt = (
            select(RentalContract)
            .where(RentalContract.property_id == property_id)
            .options(selectinload(RentalContract.tenant))
            .order_by(RentalContract.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_active(self) -> list[RentalContract]:
        stmt = (
            select(RentalContract)
            .where(RentalContract.status == "active")
            .options(selectinload(RentalContract.tenant))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_expiring_soon(self, days: int) -> list[RentalContract]:
        today = datetime.now(timezone.utc).date()
        target = today + timedelta(days=days)
        stmt = (
            select(RentalContract)
            .where(RentalContract.status == "active")
            .where(RentalContract.end_date <= target)
            .where(RentalContract.end_date >= today)
            .options(selectinload(RentalContract.tenant))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_overdue_payments(self, days_overdue: int) -> list[RentalContract]:
        """To'lovi kechikkan shartnomalar."""
        today = datetime.now(timezone.utc).date()
        stmt = (
            select(RentalContract)
            .where(RentalContract.status == "active")
            .options(selectinload(RentalContract.tenant), selectinload(RentalContract.payments))
        )
        result = await self.session.execute(stmt)
        contracts = list(result.scalars().all())

        overdue = []
        for c in contracts:
            # Bu oyning to'lov sanasi
            payment_date = today.replace(day=min(c.payment_day, 28))
            if today.day > payment_date.day + days_overdue:
                # Bu oy to'lov bo'lganmi?
                current_month = today.replace(day=1)
                paid_this_month = any(
                    p.period_month == current_month for p in c.payments
                )
                if not paid_this_month:
                    overdue.append(c)
        return overdue


class RentPaymentRepository(GenericRepository[RentPayment]):
    model = RentPayment

    async def get_by_contract(self, contract_id: int) -> list[RentPayment]:
        stmt = (
            select(RentPayment)
            .where(RentPayment.contract_id == contract_id)
            .order_by(RentPayment.period_month.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_month_payments(self, year: int, month: int) -> list[RentPayment]:
        period = date(year, month, 1)
        stmt = select(RentPayment).where(RentPayment.period_month == period)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def is_paid(self, contract_id: int, period_month: date) -> bool:
        stmt = (
            select(RentPayment)
            .where(RentPayment.contract_id == contract_id)
            .where(RentPayment.period_month == period_month)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None


class UtilityBillRepository(GenericRepository[UtilityBill]):
    model = UtilityBill

    async def get_by_property_month(self, property_id: int, year: int, month: int) -> list[UtilityBill]:
        period = date(year, month, 1)
        stmt = (
            select(UtilityBill)
            .where(UtilityBill.property_id == property_id)
            .where(UtilityBill.period_month == period)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class MaintenanceRepository(GenericRepository[MaintenanceRequest]):
    model = MaintenanceRequest

    async def get_by_property(self, property_id: int, status: str | None = None) -> list[MaintenanceRequest]:
        stmt = (
            select(MaintenanceRequest)
            .where(MaintenanceRequest.property_id == property_id)
            .order_by(MaintenanceRequest.created_at.desc())
        )
        if status:
            stmt = stmt.where(MaintenanceRequest.status == status)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


def get_property_detail_repo(s: AsyncSession) -> PropertyDetailRepository:
    return PropertyDetailRepository(s)

def get_tenant_repo(s: AsyncSession) -> TenantRepository:
    return TenantRepository(s)

def get_contract_repo(s: AsyncSession) -> RentalContractRepository:
    return RentalContractRepository(s)

def get_payment_repo(s: AsyncSession) -> RentPaymentRepository:
    return RentPaymentRepository(s)

def get_utility_repo(s: AsyncSession) -> UtilityBillRepository:
    return UtilityBillRepository(s)

def get_maintenance_repo(s: AsyncSession) -> MaintenanceRepository:
    return MaintenanceRepository(s)
