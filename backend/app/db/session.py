from collections.abc import AsyncIterator
from functools import lru_cache
import logging

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.errors import APIError

logger = logging.getLogger(__name__)


def _normalize_async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    drivername = url.drivername.strip().lower()

    if drivername == "postgresql":
        return str(url.set(drivername="postgresql+asyncpg"))
    if drivername == "postgres":
        return str(url.set(drivername="postgresql+asyncpg"))
    if drivername == "postgresql+psycopg2":
        return str(url.set(drivername="postgresql+asyncpg"))

    return raw_url


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("CITYSETU_DATABASE_URL is not configured.")
    normalized_url = _normalize_async_database_url(settings.database_url)
    return create_async_engine(
        normalized_url,
        echo=settings.debug,
        pool_pre_ping=True,
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    try:
        session_factory = get_session_factory()
    except RuntimeError as exc:
        logger.exception("Database session factory initialization failed.")
        raise APIError(
            status_code=500,
            code="database_not_configured",
            message="Database connection is not configured.",
        ) from exc

    try:
        async with session_factory() as session:
            yield session
    except APIError:
        raise
    except Exception as exc:
        logger.exception("Database session usage failed.")
        raise APIError(
            status_code=500,
            code="database_query_failed",
            message="Database query execution failed.",
            details={"exceptionType": type(exc).__name__},
        ) from exc
