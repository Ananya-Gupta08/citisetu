from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.schemas.auth import AuthDepartmentMembership, AuthMeData, AuthRoleAssignment, CityRef, SocietyRef


@dataclass(slots=True)
class ActorContext:
    user_id: UUID
    full_name: str
    email: str
    city_id: UUID
    city_name: str
    society_id: UUID | None
    is_admin: bool
    role_codes: tuple[str, ...]
    department_ids: tuple[UUID, ...]
    department_head_ids: tuple[UUID, ...]

    @property
    def is_department_user(self) -> bool:
        return bool(self.department_ids)

    def is_department_member(self, department_id: UUID | None) -> bool:
        return department_id is not None and department_id in self.department_ids

    def is_department_head(self, department_id: UUID | None) -> bool:
        return department_id is not None and department_id in self.department_head_ids


async def get_auth_context(session: AsyncSession, user_id: UUID) -> AuthMeData:
    profile_result = await session.execute(
        text(
            """
            select
                p.id,
                p.full_name,
                p.email,
                p.phone,
                p.city_id,
                c.name as city_name,
                p.society_id,
                s.name as society_name
            from public.profiles p
            join public.cities c on c.id = p.city_id
            left join public.societies s on s.id = p.society_id
            where p.id = :user_id
            """
        ),
        {"user_id": str(user_id)},
    )
    profile = profile_result.mappings().first()
    if profile is None:
        raise APIError(
            status_code=404,
            code="profile_not_found",
            message="No profile exists for the authenticated user.",
        )

    roles_result = await session.execute(
        text(
            """
            select
                role::text as role,
                scope_type,
                scope_id,
                is_primary
            from public.user_role_assignments
            where user_id = :user_id
              and is_active
            order by is_primary desc, created_at asc
            """
        ),
        {"user_id": str(user_id)},
    )
    roles = [
        AuthRoleAssignment(
            role=row["role"],
            scopeType=row["scope_type"],
            scopeId=row["scope_id"],
        )
        for row in roles_result.mappings().all()
    ]

    memberships_result = await session.execute(
        text(
            """
            select
                dm.department_id,
                d.name as department_name,
                dm.membership_role::text as membership_role,
                dm.designation
            from public.department_memberships dm
            join public.departments d on d.id = dm.department_id
            where dm.user_id = :user_id
              and dm.is_active
            order by d.name asc
            """
        ),
        {"user_id": str(user_id)},
    )
    memberships = [
        AuthDepartmentMembership(
            departmentId=row["department_id"],
            departmentName=row["department_name"],
            membershipRole=row["membership_role"],
            designation=row["designation"],
        )
        for row in memberships_result.mappings().all()
    ]

    primary_role = next((role.role for role in roles), "citizen")
    return AuthMeData(
        id=profile["id"],
        fullName=profile["full_name"],
        email=profile["email"],
        phone=profile["phone"],
        city=CityRef(id=profile["city_id"], name=profile["city_name"]),
        society=SocietyRef(id=profile["society_id"], name=profile["society_name"]) if profile["society_id"] else None,
        primaryRole=primary_role,
        roles=roles,
        departmentMemberships=memberships,
    )


async def get_actor_context(session: AsyncSession, user_id: UUID) -> ActorContext:
    profile_result = await session.execute(
        text(
            """
            select
                p.id,
                p.full_name,
                p.email,
                p.city_id,
                c.name as city_name,
                p.society_id
            from public.profiles p
            join public.cities c on c.id = p.city_id
            where p.id = :user_id
            """
        ),
        {"user_id": str(user_id)},
    )
    profile = profile_result.mappings().first()
    if profile is None:
        raise APIError(
            status_code=404,
            code="profile_not_found",
            message="No profile exists for the authenticated user.",
        )

    role_result = await session.execute(
        text(
            """
            select role::text as role
            from public.user_role_assignments
            where user_id = :user_id
              and is_active
            """
        ),
        {"user_id": str(user_id)},
    )
    role_codes = tuple(row["role"] for row in role_result.mappings().all())

    membership_result = await session.execute(
        text(
            """
            select
                department_id,
                membership_role::text as membership_role
            from public.department_memberships
            where user_id = :user_id
              and is_active
            """
        ),
        {"user_id": str(user_id)},
    )
    department_ids: list[UUID] = []
    department_head_ids: list[UUID] = []
    for row in membership_result.mappings().all():
        department_ids.append(row["department_id"])
        if row["membership_role"] == "department_head":
            department_head_ids.append(row["department_id"])

    return ActorContext(
        user_id=profile["id"],
        full_name=profile["full_name"],
        email=profile["email"],
        city_id=profile["city_id"],
        city_name=profile["city_name"],
        society_id=profile["society_id"],
        is_admin="admin" in role_codes,
        role_codes=role_codes,
        department_ids=tuple(department_ids),
        department_head_ids=tuple(department_head_ids),
    )
