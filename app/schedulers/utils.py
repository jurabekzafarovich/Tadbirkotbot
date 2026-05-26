from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings


async def get_alert_targets(unit_id: int, session: AsyncSession) -> list[int]:
    """BusinessUnit uchun bildirishnoma yuborilishi kerak bo'lgan telegram_id'lar.
    Doim super admin ga yuboriladi. Unit egasi (tadbirkor) boshqa bo'lsa unga ham."""
    from app.db.repositories.business import get_business_repo
    from app.db.repositories.user import get_user_repo

    targets: list[int] = [settings.owner_telegram_id]
    unit = await get_business_repo(session).get_by_id(unit_id)
    if unit and unit.owner_id:
        owner = await get_user_repo(session).get_by_id(unit.owner_id)
        if owner and owner.telegram_id and owner.telegram_id != settings.owner_telegram_id:
            targets.append(owner.telegram_id)
    return targets


async def get_grouped_targets(
    items: list,
    get_unit_id,
    session: AsyncSession,
) -> dict[int, list]:
    """Alert itemlarni egasi bo'yicha guruhlaydi.
    Super admin barcha itemlarni ko'radi; tadbirkor faqat o'zinikini.
    get_unit_id: callable(item) -> unit_id
    Returns: {telegram_id: [items]}
    """
    from app.db.repositories.business import get_business_repo
    from app.db.repositories.user import get_user_repo

    result: dict[int, list] = {settings.owner_telegram_id: list(items)}

    for item in items:
        unit_id = get_unit_id(item)
        unit = await get_business_repo(session).get_by_id(unit_id)
        if unit and unit.owner_id:
            owner = await get_user_repo(session).get_by_id(unit.owner_id)
            if owner and owner.telegram_id and owner.telegram_id != settings.owner_telegram_id:
                if owner.telegram_id not in result:
                    result[owner.telegram_id] = []
                result[owner.telegram_id].append(item)

    return result
