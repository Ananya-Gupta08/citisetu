from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.master import CategoryItem, CityItem, DepartmentItem, IssueTypeItem, LocalityItem, SocietyItem


async def get_cities(session: AsyncSession) -> list[CityItem]:
    result = await session.execute(
        text(
            """
            select id, name, state_name, country_code
            from public.cities
            where is_active
            order by name asc
            """
        )
    )
    return [
        CityItem(
            id=row["id"],
            name=row["name"],
            stateName=row["state_name"],
            countryCode=row["country_code"],
        )
        for row in result.mappings().all()
    ]


async def get_localities(session: AsyncSession, city_id: UUID) -> list[LocalityItem]:
    result = await session.execute(
        text(
            """
            select id, city_id, name
            from public.localities
            where city_id = :city_id
            order by name asc
            """
        ),
        {"city_id": str(city_id)},
    )
    return [LocalityItem(id=row["id"], cityId=row["city_id"], name=row["name"]) for row in result.mappings().all()]


async def get_societies(session: AsyncSession, city_id: UUID, locality_id: UUID | None) -> list[SocietyItem]:
    clause = "and locality_id = :locality_id" if locality_id else ""
    result = await session.execute(
        text(
            f"""
            select id, city_id, locality_id, name, address, latitude, longitude
            from public.societies
            where city_id = :city_id
            {clause}
            order by name asc
            """
        ),
        {
            "city_id": str(city_id),
            "locality_id": str(locality_id) if locality_id else None,
        },
    )
    return [
        SocietyItem(
            id=row["id"],
            cityId=row["city_id"],
            localityId=row["locality_id"],
            name=row["name"],
            address=row["address"],
            latitude=row["latitude"],
            longitude=row["longitude"],
        )
        for row in result.mappings().all()
    ]


async def get_departments(session: AsyncSession, city_id: UUID) -> list[DepartmentItem]:
    result = await session.execute(
        text(
            """
            select id, city_id, code, name, description
            from public.departments
            where city_id = :city_id
              and is_active
            order by name asc
            """
        ),
        {"city_id": str(city_id)},
    )
    return [
        DepartmentItem(
            id=row["id"],
            cityId=row["city_id"],
            code=row["code"],
            name=row["name"],
            description=row["description"],
        )
        for row in result.mappings().all()
    ]


async def get_categories(session: AsyncSession) -> list[CategoryItem]:
    result = await session.execute(
        text(
            """
            select id, slug, name, description, display_order
            from public.issue_categories
            order by display_order asc, name asc
            """
        )
    )
    return [
        CategoryItem(
            id=row["id"],
            slug=row["slug"],
            name=row["name"],
            description=row["description"],
            displayOrder=row["display_order"],
        )
        for row in result.mappings().all()
    ]


async def get_issue_types(session: AsyncSession, category_id: UUID | None) -> list[IssueTypeItem]:
    clause = "where category_id = :category_id" if category_id else ""
    result = await session.execute(
        text(
            f"""
            select id, category_id, slug, name, description, is_active
            from public.issue_types
            {clause}
            order by name asc
            """
        ),
        {"category_id": str(category_id) if category_id else None},
    )
    return [
        IssueTypeItem(
            id=row["id"],
            categoryId=row["category_id"],
            slug=row["slug"],
            name=row["name"],
            description=row["description"],
            isActive=row["is_active"],
        )
        for row in result.mappings().all()
    ]


async def get_issue_taxonomy_catalog(session: AsyncSession) -> dict[str, list[dict[str, object]]]:
    category_result = await session.execute(
        text(
            """
            select id, slug, name, description
            from public.issue_categories
            order by display_order asc, name asc
            """
        )
    )
    issue_type_result = await session.execute(
        text(
            """
            select
                it.id,
                it.category_id,
                ic.slug as category_slug,
                it.slug,
                it.name,
                it.description
            from public.issue_types it
            join public.issue_categories ic on ic.id = it.category_id
            where it.is_active
            order by ic.display_order asc, it.name asc
            """
        )
    )
    return {
        "categories": [
            {
                "id": str(row["id"]),
                "slug": row["slug"],
                "name": row["name"],
                "description": row["description"],
            }
            for row in category_result.mappings().all()
        ],
        "issueTypes": [
            {
                "id": str(row["id"]),
                "categoryId": str(row["category_id"]),
                "categorySlug": row["category_slug"],
                "slug": row["slug"],
                "name": row["name"],
                "description": row["description"],
            }
            for row in issue_type_result.mappings().all()
        ],
    }
