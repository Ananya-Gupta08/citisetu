from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class CityItem(BaseModel):
    id: UUID
    name: str
    stateName: str | None = None
    countryCode: str


class LocalityItem(BaseModel):
    id: UUID
    cityId: UUID
    name: str


class SocietyItem(BaseModel):
    id: UUID
    cityId: UUID
    localityId: UUID | None = None
    name: str
    address: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None


class DepartmentItem(BaseModel):
    id: UUID
    cityId: UUID
    code: str
    name: str
    description: str | None = None


class CategoryItem(BaseModel):
    id: UUID
    slug: str
    name: str
    description: str | None = None
    displayOrder: int



class IssueTypeItem(BaseModel):
    id: UUID
    categoryId: UUID
    slug: str
    name: str
    description: str | None = None
    isActive: bool
