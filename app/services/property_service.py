from datetime import date, datetime, timezone
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.property import (
    MaintenanceRequest, PropertyDetail, RentalContract, RentPayment, Tenant, UtilityBill
)
from app.db.repositories.property import (
    get_contract_repo, get_maintenance_repo, get_payment_repo,
    get_property_detail_repo, get_tenant_repo, get_utility_repo,
)
from app.utils.crypto import decrypt, encrypt

UTILITY_TYPES = {
    "gas": "🔥 Gaz",
    "electricity": "💡 Elektr",
    "water": "💧 Suv",
    "internet": "🌐 Internet",
    "other": "📦 Boshqa",
}


class CreatePropertyDTO(BaseModel):
    business_unit_id: int
    rooms: int
    area_m2: float
    monthly_rent: int
    deposit_amount: int


class CreateTenantDTO(BaseModel):
    full_name: str
    phone: str
    passport: str | None = None
    notes: str | None = None


class CreateContractDTO(BaseModel):
    property_id: int
    tenant_id: int
    start_date: str   # YYYY-MM-DD
    end_date: str
    monthly_rent: int
    deposit: int
    payment_day: int
    created_by: int


class CreatePaymentDTO(BaseModel):
    contract_id: int
    period_month: str  # YYYY-MM-DD (oyning 1-kuni)
    amount: int
    method: str
    notes: str | None = None
    created_by: int


class CreateUtilityDTO(BaseModel):
    property_id: int
    type: str
    amount: int
    period_month: str
    paid_by: str
    created_by: int


class PropertyService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ─── UY ──────────────────────────────────────────────────────────────────

    async def create_property_detail(self, dto: CreatePropertyDTO) -> PropertyDetail:
        repo = get_property_detail_repo(self.session)
        return await repo.create(
            business_unit_id=dto.business_unit_id,
            rooms=dto.rooms,
            area_m2=dto.area_m2,
            monthly_rent=dto.monthly_rent,
            deposit_amount=dto.deposit_amount,
            status="free",
        )

    async def get_property_detail(self, unit_id: int) -> PropertyDetail | None:
        return await get_property_detail_repo(self.session).get_by_unit(unit_id)

    async def update_property_status(self, unit_id: int, status: str) -> PropertyDetail | None:
        repo = get_property_detail_repo(self.session)
        detail = await repo.get_by_unit(unit_id)
        if detail:
            await repo.update(detail.id, status=status)
            return await repo.get_by_unit(unit_id)
        return None

    # ─── IJARACHILAR ─────────────────────────────────────────────────────────

    async def create_tenant(self, dto: CreateTenantDTO) -> Tenant:
        repo = get_tenant_repo(self.session)
        phone_enc = encrypt(dto.phone)
        passport_enc = encrypt(dto.passport) if dto.passport else None
        return await repo.create(
            full_name=dto.full_name,
            phone_encrypted=phone_enc,
            passport_encrypted=passport_enc,
            notes=dto.notes,
        )

    def decrypt_phone(self, tenant: Tenant) -> str:
        return decrypt(tenant.phone_encrypted)

    def decrypt_passport(self, tenant: Tenant) -> str | None:
        if tenant.passport_encrypted:
            return decrypt(tenant.passport_encrypted)
        return None

    async def search_tenants(self, query: str) -> list[Tenant]:
        return await get_tenant_repo(self.session).search(query)

    async def get_tenants_paginated(self, page: int) -> tuple[list[Tenant], int]:
        from app.core.constants import PAGE_SIZE
        from app.utils.pagination import get_offset
        repo = get_tenant_repo(self.session)
        tenants = await repo.get_paginated(get_offset(page), PAGE_SIZE)
        total = await repo.count()
        return tenants, total

    # ─── SHARTNOMALAR ────────────────────────────────────────────────────────

    async def create_contract(self, dto: CreateContractDTO) -> RentalContract:
        contract_repo = get_contract_repo(self.session)
        detail_repo = get_property_detail_repo(self.session)

        contract = await contract_repo.create(
            property_id=dto.property_id,
            tenant_id=dto.tenant_id,
            start_date=date.fromisoformat(dto.start_date),
            end_date=date.fromisoformat(dto.end_date),
            monthly_rent=dto.monthly_rent,
            deposit=dto.deposit,
            payment_day=dto.payment_day,
            created_by=dto.created_by,
        )
        detail = await detail_repo.get_by_unit(dto.property_id)
        if detail:
            await detail_repo.update(detail.id, status="rented")
        return contract

    async def close_contract(self, contract_id: int, reason: str = "cancelled") -> RentalContract:
        contract_repo = get_contract_repo(self.session)
        detail_repo = get_property_detail_repo(self.session)

        updated = await contract_repo.update(contract_id, status=reason)
        if updated:
            detail = await detail_repo.get_by_unit(updated.property_id)
            if detail:
                await detail_repo.update(detail.id, status="free")
        return updated  # type: ignore[return-value]

    async def extend_contract(self, contract_id: int, new_end_date: str) -> RentalContract:
        updated = await get_contract_repo(self.session).update(
            contract_id, end_date=date.fromisoformat(new_end_date)
        )
        return updated  # type: ignore[return-value]

    async def get_active_contract(self, property_id: int) -> RentalContract | None:
        return await get_contract_repo(self.session).get_active_by_property(property_id)

    # ─── TO'LOVLAR ───────────────────────────────────────────────────────────

    async def record_payment(self, dto: CreatePaymentDTO) -> RentPayment:
        return await get_payment_repo(self.session).create(
            contract_id=dto.contract_id,
            period_month=date.fromisoformat(dto.period_month),
            amount=dto.amount,
            method=dto.method,
            notes=dto.notes,
            created_by=dto.created_by,
        )

    async def get_debts(self) -> list[dict]:
        """Barcha faol shartnomalar bo'yicha qarzdorlik."""
        today = datetime.now(timezone.utc).date()
        contracts = await get_contract_repo(self.session).get_all_active()
        payment_repo = get_payment_repo(self.session)

        debts = []
        for c in contracts:
            current_month = today.replace(day=1)
            is_paid = await payment_repo.is_paid(c.id, current_month)
            if not is_paid:
                payment_date = today.replace(day=min(c.payment_day, 28))
                days_late = (today - payment_date).days if today > payment_date else 0
                if days_late >= 0:
                    debts.append({
                        "contract": c,
                        "tenant": c.tenant,
                        "days_late": days_late,
                        "amount": c.monthly_rent,
                    })
        return sorted(debts, key=lambda x: -x["days_late"])

    # ─── KOMMUNAL ────────────────────────────────────────────────────────────

    async def add_utility(self, dto: CreateUtilityDTO) -> UtilityBill:
        return await get_utility_repo(self.session).create(
            property_id=dto.property_id,
            type=dto.type,
            amount=dto.amount,
            period_month=date.fromisoformat(dto.period_month),
            paid_by=dto.paid_by,
            created_by=dto.created_by,
        )

    async def mark_utility_paid(self, bill_id: int) -> UtilityBill | None:
        return await get_utility_repo(self.session).update(  # type: ignore[return-value]
            bill_id,
            paid=True,
            paid_at=datetime.now(timezone.utc),
        )

    # ─── TA'MIRLASH ──────────────────────────────────────────────────────────

    async def create_maintenance(
        self, property_id: int, description: str, estimated_cost: int | None, created_by: int
    ) -> MaintenanceRequest:
        return await get_maintenance_repo(self.session).create(
            property_id=property_id,
            description=description,
            estimated_cost=estimated_cost,
            created_by=created_by,
        )

    async def update_maintenance_status(
        self, req_id: int, status: str, actual_cost: int | None = None
    ) -> MaintenanceRequest | None:
        kwargs: dict = {"status": status}
        if status == "done":
            kwargs["resolved_at"] = datetime.now(timezone.utc)
        if actual_cost is not None:
            kwargs["actual_cost"] = actual_cost
        return await get_maintenance_repo(self.session).update(req_id, **kwargs)  # type: ignore[return-value]
