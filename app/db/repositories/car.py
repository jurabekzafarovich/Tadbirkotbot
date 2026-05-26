from datetime import date, datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.db.models.car import CarCondition, CarDetail, CarPayment, CarRentalContract, CarServiceLog
from app.db.repositories.base import GenericRepository


class CarDetailRepository(GenericRepository[CarDetail]):
    model = CarDetail

    async def get_by_unit(self, business_unit_id: int) -> CarDetail | None:
        stmt = select(CarDetail).where(CarDetail.business_unit_id == business_unit_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all_active(self) -> list[CarDetail]:
        stmt = select(CarDetail).where(CarDetail.status != "repair")
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_expiring_insurance(self, days: int) -> list[CarDetail]:
        today = datetime.now(timezone.utc).date()
        target = today + timedelta(days=days)
        stmt = (
            select(CarDetail)
            .where(CarDetail.insurance_until != None)  # noqa: E711
            .where(CarDetail.insurance_until <= target)
            .where(CarDetail.insurance_until >= today)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_expiring_tech(self, days: int) -> list[CarDetail]:
        today = datetime.now(timezone.utc).date()
        target = today + timedelta(days=days)
        stmt = (
            select(CarDetail)
            .where(CarDetail.tech_inspection_until != None)  # noqa: E711
            .where(CarDetail.tech_inspection_until <= target)
            .where(CarDetail.tech_inspection_until >= today)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class CarContractRepository(GenericRepository[CarRentalContract]):
    model = CarRentalContract

    async def get_active_by_car(self, car_id: int) -> CarRentalContract | None:
        stmt = (
            select(CarRentalContract)
            .where(CarRentalContract.car_id == car_id)
            .where(CarRentalContract.status == "active")
            .options(
                selectinload(CarRentalContract.tenant),
                selectinload(CarRentalContract.conditions),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_car(self, car_id: int) -> list[CarRentalContract]:
        stmt = (
            select(CarRentalContract)
            .where(CarRentalContract.car_id == car_id)
            .options(selectinload(CarRentalContract.tenant))
            .order_by(CarRentalContract.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_active(self) -> list[CarRentalContract]:
        stmt = (
            select(CarRentalContract)
            .where(CarRentalContract.status == "active")
            .options(
                selectinload(CarRentalContract.tenant),
                selectinload(CarRentalContract.car),
            )
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_overdue(self) -> list[CarRentalContract]:
        today = datetime.now(timezone.utc).date()
        stmt = (
            select(CarRentalContract)
            .where(CarRentalContract.status == "active")
            .where(CarRentalContract.end_date < today)
            .options(
                selectinload(CarRentalContract.tenant),
                selectinload(CarRentalContract.car),
            )
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_returning_today(self) -> list[CarRentalContract]:
        today = datetime.now(timezone.utc).date()
        stmt = (
            select(CarRentalContract)
            .where(CarRentalContract.status == "active")
            .where(CarRentalContract.end_date == today)
            .options(
                selectinload(CarRentalContract.tenant),
                selectinload(CarRentalContract.car),
            )
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class CarPaymentRepository(GenericRepository[CarPayment]):
    model = CarPayment

    async def get_by_contract(self, contract_id: int) -> list[CarPayment]:
        stmt = (
            select(CarPayment)
            .where(CarPayment.contract_id == contract_id)
            .order_by(CarPayment.paid_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class CarConditionRepository(GenericRepository[CarCondition]):
    model = CarCondition

    async def get_by_contract(self, contract_id: int) -> list[CarCondition]:
        stmt = (
            select(CarCondition)
            .where(CarCondition.contract_id == contract_id)
            .order_by(CarCondition.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class CarServiceLogRepository(GenericRepository[CarServiceLog]):
    model = CarServiceLog

    async def get_by_car(self, car_id: int) -> list[CarServiceLog]:
        stmt = (
            select(CarServiceLog)
            .where(CarServiceLog.car_id == car_id)
            .order_by(CarServiceLog.service_date.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


def get_car_repo(s: AsyncSession) -> CarDetailRepository:
    return CarDetailRepository(s)

def get_car_contract_repo(s: AsyncSession) -> CarContractRepository:
    return CarContractRepository(s)

def get_car_payment_repo(s: AsyncSession) -> CarPaymentRepository:
    return CarPaymentRepository(s)

def get_car_condition_repo(s: AsyncSession) -> CarConditionRepository:
    return CarConditionRepository(s)

def get_car_service_repo(s: AsyncSession) -> CarServiceLogRepository:
    return CarServiceLogRepository(s)
