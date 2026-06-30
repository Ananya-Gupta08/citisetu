from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.emergency import EmergencyContactItem


async def get_city_emergency_contacts(session: AsyncSession, city_id: UUID) -> list[EmergencyContactItem]:
    result = await session.execute(
        text(
            """
            select
                display_name,
                phone_number,
                emergency_type,
                description
            from public.city_emergency_contacts
            where city_id = :city_id
              and is_active
            order by is_primary desc, display_name asc
            """
        ),
        {"city_id": str(city_id)},
    )
    return [
        EmergencyContactItem(
            displayName=row["display_name"],
            phoneNumber=row["phone_number"],
            emergencyType=row["emergency_type"],
            description=row["description"],
        )
        for row in result.mappings().all()
    ]

