import logging
from uuid import UUID

from fastapi import APIRouter, Request

from app.api.dependencies import DBSession
from app.core.config import get_settings
from app.core.errors import APIError
from app.db.repositories.emergency import get_city_emergency_contacts
from app.schemas.common import SuccessEnvelope, envelope
from app.schemas.emergency import EmergencyContactItem
from app.services.dev_seed_data import get_fallback_emergency_contacts

router = APIRouter(prefix="/cities", tags=["cities"])
logger = logging.getLogger(__name__)


@router.get("/{city_id}/emergency-contacts", response_model=SuccessEnvelope[list[EmergencyContactItem]])
async def list_city_emergency_contacts(request: Request, city_id: UUID, session: DBSession):
    try:
        data = await get_city_emergency_contacts(session, city_id)
    except Exception as exc:
        if not _can_use_database_fallback(exc):
            raise
        logger.warning(
            "Using development seed fallback for cities.emergency_contacts because the database query failed with %s.",
            type(exc).__name__,
        )
        data = get_fallback_emergency_contacts(city_id)
    return envelope(data, request)


def _can_use_database_fallback(exc: Exception) -> bool:
    if get_settings().app_env.strip().lower() == "production":
        return False
    if isinstance(exc, APIError):
        return exc.code in {"database_not_configured", "database_query_failed", "profile_not_found"}
    module_name = exc.__class__.__module__
    return module_name.startswith("sqlalchemy") or module_name.startswith("asyncpg")
