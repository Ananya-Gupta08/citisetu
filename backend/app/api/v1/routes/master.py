import logging
from collections.abc import Awaitable, Callable
from typing import TypeVar
from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.api.dependencies import DBSession
from app.core.config import get_settings
from app.core.errors import APIError
from app.db.repositories.master import (
    get_categories,
    get_cities,
    get_departments,
    get_issue_types,
    get_localities,
    get_societies,
)
from app.schemas.common import SuccessEnvelope, envelope
from app.schemas.master import (
    CategoryItem,
    CityItem,
    DepartmentItem,
    IssueTypeItem,
    LocalityItem,
    SocietyItem,
)
from app.services.dev_seed_data import (
    get_fallback_categories,
    get_fallback_cities,
    get_fallback_departments,
    get_fallback_issue_types,
    get_fallback_localities,
    get_fallback_societies,
)

router = APIRouter(prefix="/master", tags=["master-data"])
logger = logging.getLogger(__name__)
T = TypeVar("T")


async def _resolve_with_fallback(
    context: str,
    loader: Callable[[], Awaitable[T]],
    fallback_loader: Callable[[], T],
) -> T:
    try:
        return await loader()
    except Exception as exc:
        if not _can_use_database_fallback(exc):
            raise
        logger.warning(
            "Using development seed fallback for %s because the database query failed with %s.",
            context,
            type(exc).__name__,
        )
        return fallback_loader()


def _can_use_database_fallback(exc: Exception) -> bool:
    if get_settings().app_env.strip().lower() == "production":
        return False
    if isinstance(exc, APIError):
        return exc.code in {"database_not_configured", "database_query_failed", "profile_not_found"}
    module_name = exc.__class__.__module__
    return module_name.startswith("sqlalchemy") or module_name.startswith("asyncpg")


@router.get("/cities", response_model=SuccessEnvelope[list[CityItem]])
async def list_cities(request: Request, session: DBSession):
    data = await _resolve_with_fallback("master.cities", lambda: get_cities(session), get_fallback_cities)
    return envelope(data, request)


@router.get("/localities", response_model=SuccessEnvelope[list[LocalityItem]])
async def list_localities(
    request: Request,
    session: DBSession,
    city_id: UUID = Query(alias="cityId"),
):
    data = await _resolve_with_fallback(
        "master.localities",
        lambda: get_localities(session, city_id),
        lambda: get_fallback_localities(city_id),
    )
    return envelope(data, request)


@router.get("/societies", response_model=SuccessEnvelope[list[SocietyItem]])
async def list_societies(
    request: Request,
    session: DBSession,
    city_id: UUID = Query(alias="cityId"),
    locality_id: UUID | None = Query(default=None, alias="localityId"),
):
    data = await _resolve_with_fallback(
        "master.societies",
        lambda: get_societies(session, city_id, locality_id),
        lambda: get_fallback_societies(city_id, locality_id),
    )
    return envelope(data, request)


@router.get("/departments", response_model=SuccessEnvelope[list[DepartmentItem]])
async def list_departments(
    request: Request,
    session: DBSession,
    city_id: UUID = Query(alias="cityId"),
):
    data = await _resolve_with_fallback(
        "master.departments",
        lambda: get_departments(session, city_id),
        lambda: get_fallback_departments(city_id),
    )
    return envelope(data, request)


@router.get("/categories", response_model=SuccessEnvelope[list[CategoryItem]])
async def list_categories(request: Request, session: DBSession):
    data = await _resolve_with_fallback("master.categories", lambda: get_categories(session), get_fallback_categories)
    return envelope(data, request)


@router.get("/issue-types", response_model=SuccessEnvelope[list[IssueTypeItem]])
async def list_issue_types(
    request: Request,
    session: DBSession,
    category_id: UUID | None = Query(default=None, alias="categoryId"),
):
    data = await _resolve_with_fallback(
        "master.issue_types",
        lambda: get_issue_types(session, category_id),
        lambda: get_fallback_issue_types(category_id),
    )
    return envelope(data, request)
