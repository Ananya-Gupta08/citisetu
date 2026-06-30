import logging

from fastapi import APIRouter, Request

from app.api.dependencies import CurrentPrincipal, DBSession
from app.core.config import get_settings
from app.core.errors import APIError
from app.db.repositories.auth import get_auth_context
from app.schemas.auth import AuthMeData
from app.schemas.common import SuccessEnvelope, envelope
from app.services.dev_seed_data import build_fallback_auth_me

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)


@router.get("/me", response_model=SuccessEnvelope[AuthMeData])
async def get_me(request: Request, principal: CurrentPrincipal, session: DBSession):
    try:
        context = await get_auth_context(session, principal.user_id)
    except Exception as exc:
        if not _can_use_database_fallback(exc):
            raise
        logger.warning(
            "Using development auth profile fallback for /auth/me because the database query failed with %s.",
            type(exc).__name__,
        )
        context = build_fallback_auth_me(principal)
    return envelope(context, request)


def _can_use_database_fallback(exc: Exception) -> bool:
    if get_settings().app_env.strip().lower() == "production":
        return False
    if isinstance(exc, APIError):
        return exc.code in {"database_not_configured", "database_query_failed", "profile_not_found"}
    module_name = exc.__class__.__module__
    return module_name.startswith("sqlalchemy") or module_name.startswith("asyncpg")
