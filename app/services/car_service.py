from datetime import date, datetime, timezone
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.car import CarCondition, CarDetail, CarPayment, CarRentalContract, CarServiceLog
from app.db.repositories.car import (
    get_car_repo, get_car_contract_repo, get_car_condition_repo,
    get_car_payment_repo, get_car_service_repo,
)


class CreateCarDetailDTO(BaseModel):
    business_unit_id: int
    make: str
    model: str
    year: int
    plate_number: str
    vin: str | None = None
    color: str
    daily_rate: int
    deposit_amount: int
    current_mileage: int
    insurance_until: str | None = None   # YYYY-MM-DD
    tech_inspection_until: str | None = None


class CreateCarContractDTO(BaseModel):
    car_id: int
    tenant_id: int
    start_date: str   # YYYY-MM-DD
    end_date: str
    daily_rate: int
    deposit: int
    created_by: int


class CreateCarPaymentDTO(BaseModel):
    contract_id: int
    amount: int
    method: str
    period_description: str
    created_by: int


class CreateCarConditionDTO(BaseModel):
    contract_id: int
    event_type: str   # handover|return
    mileage: int
    fuel_level: int
    damages: str | None = None
    created_by: int


class CreateServiceLogDTO(BaseModel):
    car_id: int
    type: str
    description: str
    cost: int
    mileage_at: int
    service_date: str  # YYYY-MM-DD
    created_by: int


class CarService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ─── MASHINA ─────────────────────────────────────────────────────────────

    async def create_car_detail(self, dto: CreateCarDetailDTO) -> CarDetail:
        repo = get_car_repo(self.session)
        ins_date = date.fromisoformat(dto.insurance_until) if dto.insurance_until else None
        tech_date = date.fromisoformat(dto.tech_inspection_until) if dto.tech_inspection_until else None
        return await repo.create(
            business_unit_id=dto.business_unit_id,
            make=dto.make,
            model=dto.model,
            year=dto.year,
            plate_number=dto.plate_number,
            vin=dto.vin,
            color=dto.color,
            daily_rate=dto.daily_rate,
            deposit_amount=dto.deposit_amount,
            current_mileage=dto.current_mileage,
            insurance_until=ins_date,
            tech_inspection_until=tech_date,
            status="free",
        )

    async def get_car_detail(self, unit_id: int) -> CarDetail | None:
        return await get_car_repo(self.session).get_by_unit(unit_id)

    async def update_car_status(self, unit_id: int, status: str) -> CarDetail | None:
        repo = get_car_repo(self.session)
        detail = await repo.get_by_unit(unit_id)
        if detail:
            await repo.update(detail.id, status=status)
            return await repo.get_by_unit(unit_id)
        return None

    async def update_car_mileage(self, car_detail_id: int, mileage: int) -> None:
        await get_car_repo(self.session).update(car_detail_id, current_mileage=mileage)

    # ─── SHARTNOMA ───────────────────────────────────────────────────────────

    async def create_contract(self, dto: CreateCarContractDTO) -> CarRentalContract:
        start = date.fromisoformat(dto.start_date)
        end = date.fromisoformat(dto.end_date)
        days = (end - start).days or 1
        total_expected = days * dto.daily_rate

        contract = await get_car_contract_repo(self.session).create(
            car_id=dto.car_id,
            tenant_id=dto.tenant_id,
            start_date=start,
            end_date=end,
            daily_rate=dto.daily_rate,
            deposit=dto.deposit,
            total_expected=total_expected,
            created_by=dto.created_by,
        )
        await get_car_repo(self.session).update(dto.car_id, status="rented")
        return contract

    async def close_contract(self, contract_id: int, car_detail_id: int, status: str = "completed") -> CarRentalContract:
        updated = await get_car_contract_repo(self.session).update(contract_id, status=status)
        await get_car_repo(self.session).update(car_detail_id, status="free")
        return updated  # type: ignore[return-value]

    async def extend_contract(self, contract_id: int, new_end: str) -> CarRentalContract:
        start_stmt = await get_car_contract_repo(self.session).get_by_id(contract_id)
        if start_stmt:
            start = start_stmt.start_date
            end = date.fromisoformat(new_end)
            days = (end - start).days or 1
            total = days * start_stmt.daily_rate
            updated = await get_car_contract_repo(self.session).update(
                contract_id,
                end_date=end,
                total_expected=total,
            )
            return updated  # type: ignore[return-value]
        raise ValueError(f"Contract {contract_id} not found")

    async def get_active_contract(self, car_detail_id: int) -> CarRentalContract | None:
        return await get_car_contract_repo(self.session).get_active_by_car(car_detail_id)

    # ─── TO'LOV ──────────────────────────────────────────────────────────────

    async def record_payment(self, dto: CreateCarPaymentDTO) -> CarPayment:
        return await get_car_payment_repo(self.session).create(
            contract_id=dto.contract_id,
            amount=dto.amount,
            method=dto.method,
            period_description=dto.period_description,
            created_by=dto.created_by,
        )

    # ─── HOLAT YOZUVI ────────────────────────────────────────────────────────

    async def record_condition(self, dto: CreateCarConditionDTO) -> CarCondition:
        condition = await get_car_condition_repo(self.session).create(
            contract_id=dto.contract_id,
            event_type=dto.event_type,
            mileage=dto.mileage,
            fuel_level=dto.fuel_level,
            damages=dto.damages,
            created_by=dto.created_by,
        )
        # Qaytarishda km yangilash
        if dto.event_type == "return":
            contract = await get_car_contract_repo(self.session).get_by_id(dto.contract_id)
            if contract:
                await get_car_repo(self.session).update(contract.car_id, current_mileage=dto.mileage)
        return condition

    # ─── TEXNIK XIZMAT ───────────────────────────────────────────────────────

    async def add_service_log(self, dto: CreateServiceLogDTO) -> CarServiceLog:
        return await get_car_service_repo(self.session).create(
            car_id=dto.car_id,
            type=dto.type,
            description=dto.description,
            cost=dto.cost,
            mileage_at=dto.mileage_at,
            service_date=date.fromisoformat(dto.service_date),
            created_by=dto.created_by,
        )

    async def get_service_logs(self, car_detail_id: int) -> list[CarServiceLog]:
        return await get_car_service_repo(self.session).get_by_car(car_detail_id)

    # ─── MUDDATLAR ───────────────────────────────────────────────────────────

    async def get_overdue_contracts(self) -> list[CarRentalContract]:
        return await get_car_contract_repo(self.session).get_overdue()

    async def get_returning_today(self) -> list[CarRentalContract]:
        return await get_car_contract_repo(self.session).get_returning_today()

    async def get_expiring_insurance(self, days: int) -> list[CarDetail]:
        return await get_car_repo(self.session).get_expiring_insurance(days)

    async def get_expiring_tech(self, days: int) -> list[CarDetail]:
        return await get_car_repo(self.session).get_expiring_tech(days)
