from uuid import UUID

from pydantic import BaseModel


class CityRef(BaseModel):
    id: UUID
    name: str


class SocietyRef(BaseModel):
    id: UUID
    name: str


class AuthRoleAssignment(BaseModel):
    role: str
    scopeType: str
    scopeId: UUID | None = None


class AuthDepartmentMembership(BaseModel):
    departmentId: UUID
    departmentName: str
    membershipRole: str
    designation: str | None = None


class AuthMeData(BaseModel):
    id: UUID
    fullName: str
    email: str
    phone: str | None = None
    city: CityRef
    society: SocietyRef | None = None
    primaryRole: str
    roles: list[AuthRoleAssignment]
    departmentMemberships: list[AuthDepartmentMembership]

