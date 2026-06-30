from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
import json
import logging
from uuid import uuid4

from redis.asyncio import Redis, from_url

from app.core.errors import APIError
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class JobQueues:
    ANALYZE_REPORT_SESSION = "analyze-report-session"
    VIDEO_ANALYSIS = "video-analysis"
    DUPLICATE_DETECTION = "duplicate-detection"
    PRIORITY_RECALCULATION = "priority-recalculation"
    NOTIFICATION_PROCESSING = "notification-processing"
    ANALYTICS_REFRESH = "analytics-refresh"


def _queue_key(queue_name: str) -> str:
    return f"citysetu:jobs:{queue_name}"


_fallback_mode_logged = False
_redis_available_logged = False


class RedisUnavailableError(RuntimeError):
    """Raised when Redis-backed job execution is requested but Redis is unreachable."""


@lru_cache
def get_redis_client() -> Redis:
    settings = get_settings()
    if not settings.redis_url:
        raise APIError(
            status_code=500,
            code="redis_not_configured",
            message="Redis connection is not configured.",
        )
    return from_url(settings.redis_url, decode_responses=True)


def _build_job_record(queue_name: str, payload: dict[str, object], execution_mode: str) -> dict[str, object]:
    return {
        "jobId": str(uuid4()),
        "queue": queue_name,
        "payload": payload,
        "enqueuedAt": datetime.now(tz=UTC).isoformat(),
        "executionMode": execution_mode,
    }


def _log_fallback_mode(reason: str) -> None:
    global _fallback_mode_logged
    if _fallback_mode_logged:
        return
    logger.warning("Redis fallback mode is active. Background jobs will run synchronously in-process. Reason: %s", reason)
    _fallback_mode_logged = True


def _log_redis_available() -> None:
    global _redis_available_logged
    if _redis_available_logged:
        return
    logger.info("Redis is available. Background jobs will use the Redis queue.")
    _redis_available_logged = True


def _raise_redis_required(reason: str) -> None:
    raise RedisUnavailableError(reason)


async def can_use_redis() -> bool:
    settings = get_settings()
    redis_mode = settings.resolved_redis_job_mode

    if redis_mode == "sync":
        _log_fallback_mode("CITYSETU_REDIS_JOB_MODE=sync")
        return False

    if not settings.redis_url:
        if settings.redis_fallback_enabled:
            _log_fallback_mode("CITYSETU_REDIS_URL is not configured")
            return False
        _raise_redis_required("Redis is required, but CITYSETU_REDIS_URL is not configured.")

    try:
        await get_redis_client().ping()
        _log_redis_available()
        return True
    except Exception as exc:
        if settings.redis_fallback_enabled:
            _log_fallback_mode(str(exc))
            return False
        _raise_redis_required(f"Redis is required, but the connection check failed: {exc}")


async def log_redis_runtime_mode() -> None:
    settings = get_settings()
    redis_mode = settings.resolved_redis_job_mode

    if redis_mode == "sync":
        _log_fallback_mode("CITYSETU_REDIS_JOB_MODE=sync")
        return

    if not settings.redis_url:
        if settings.redis_fallback_enabled:
            _log_fallback_mode("CITYSETU_REDIS_URL is not configured")
        else:
            logger.error("Redis required mode is configured, but CITYSETU_REDIS_URL is missing.")
        return

    try:
        await get_redis_client().ping()
        _log_redis_available()
    except Exception as exc:
        if settings.redis_fallback_enabled:
            _log_fallback_mode(str(exc))
        else:
            logger.error("Redis required mode is configured, but Redis is unreachable: %s", exc)


async def enqueue_job(queue_name: str, payload: dict[str, object]) -> dict[str, object]:
    job = _build_job_record(queue_name, payload, "redis")
    await get_redis_client().rpush(_queue_key(queue_name), json.dumps(job))
    return job


async def dequeue_job(queue_name: str) -> dict[str, object] | None:
    raw_job = await get_redis_client().lpop(_queue_key(queue_name))
    if raw_job is None:
        return None
    return json.loads(raw_job)


async def queue_length(queue_name: str) -> int:
    return await get_redis_client().llen(_queue_key(queue_name))
