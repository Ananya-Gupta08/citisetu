from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import logging
from typing import Any, Awaitable, Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.repositories.auth import get_actor_context
from app.db.repositories.master import get_issue_taxonomy_catalog
from app.db.repositories.notifications import create_department_notifications, create_in_app_notification
from app.db.repositories.report_sessions import (
    analyze_report_session,
    apply_ai_triage_result,
    detect_duplicate_candidates,
)
from app.services.media import build_issue_media_storage_url
from app.services.redis_queue import JobQueues, can_use_redis, dequeue_job, enqueue_job
from app.services.scoring import recalculate_issue_priority
from app.services.video_analysis import analyze_video_context

logger = logging.getLogger(__name__)


def _build_sync_job_result(
    queue_name: str,
    payload: dict[str, object],
    result: dict[str, Any],
) -> dict[str, object]:
    job = {
        "jobId": result.get("job", {}).get("jobId") if isinstance(result.get("job"), dict) else None,
        "queue": queue_name,
        "payload": payload,
        "enqueuedAt": datetime.now(tz=UTC).isoformat(),
        "executionMode": "sync-fallback",
        "processedSynchronously": True,
        "result": result,
    }
    if not job["jobId"]:
        job["jobId"] = f"sync-{queue_name}-{datetime.now(tz=UTC).strftime('%Y%m%d%H%M%S%f')}"
    return job


async def _dispatch_job(
    *,
    queue_name: str,
    payload: dict[str, object],
    session: AsyncSession | None,
    processor: Callable[[AsyncSession, dict[str, Any] | None], Awaitable[dict]],
) -> dict[str, object]:
    if await can_use_redis():
        try:
            return await enqueue_job(queue_name, payload)
        except Exception as exc:
            if not get_settings().redis_fallback_enabled:
                raise
            logger.warning(
                "Redis enqueue failed for %s. Falling back to synchronous in-process execution. Reason: %s",
                queue_name,
                exc,
            )

    if session is None:
        raise RuntimeError(f"Redis fallback mode requires a database session to process {queue_name} jobs synchronously.")

    result = await processor(session, payload)
    return _build_sync_job_result(queue_name, payload, result)


async def enqueue_report_session_analysis_job(
    report_session_id: UUID,
    reporter_user_id: UUID,
    session: AsyncSession | None = None,
) -> dict[str, object]:
    return await _dispatch_job(
        queue_name=JobQueues.ANALYZE_REPORT_SESSION,
        payload={
            "reportSessionId": str(report_session_id),
            "reporterUserId": str(reporter_user_id),
        },
        session=session,
        processor=process_analyze_report_session_job,
    )


async def enqueue_video_analysis_job(
    report_session_id: UUID,
    media_id: UUID | None = None,
    session: AsyncSession | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {"reportSessionId": str(report_session_id)}
    if media_id is not None:
        payload["mediaId"] = str(media_id)
    return await _dispatch_job(
        queue_name=JobQueues.VIDEO_ANALYSIS,
        payload=payload,
        session=session,
        processor=process_video_analysis_job,
    )


async def enqueue_duplicate_detection_job(
    report_session_id: UUID,
    session: AsyncSession | None = None,
) -> dict[str, object]:
    return await _dispatch_job(
        queue_name=JobQueues.DUPLICATE_DETECTION,
        payload={"reportSessionId": str(report_session_id)},
        session=session,
        processor=process_duplicate_detection_job,
    )


async def enqueue_priority_recalculation_job(
    issue_id: UUID,
    override_reason: str | None = None,
    session: AsyncSession | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {"issueId": str(issue_id)}
    if override_reason:
        payload["overrideReason"] = override_reason
    return await _dispatch_job(
        queue_name=JobQueues.PRIORITY_RECALCULATION,
        payload=payload,
        session=session,
        processor=process_priority_recalculation_job,
    )


async def enqueue_notification_processing_job(limit: int = 50, session: AsyncSession | None = None) -> dict[str, object]:
    return await _dispatch_job(
        queue_name=JobQueues.NOTIFICATION_PROCESSING,
        payload={"limit": limit},
        session=session,
        processor=process_notification_processing_job,
    )


async def enqueue_analytics_refresh_job(force: bool = False, session: AsyncSession | None = None) -> dict[str, object]:
    return await _dispatch_job(
        queue_name=JobQueues.ANALYTICS_REFRESH,
        payload={"force": force},
        session=session,
        processor=process_analytics_refresh_job,
    )


async def _fetch_report_session_reporter_id(session: AsyncSession, report_session_id: UUID) -> UUID:
    result = await session.execute(
        text(
            """
            select reporter_id
            from public.issue_report_sessions
            where id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    return result.scalar_one()


async def _fetch_job(queue_name: str, payload: dict[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if payload is not None:
        return None, payload
    job = await dequeue_job(queue_name)
    if job is None:
        return None, None
    job_payload = job.get("payload")
    if not isinstance(job_payload, dict):
        return job, {}
    return job, job_payload


async def process_analyze_report_session_job(
    session: AsyncSession,
    payload: dict[str, Any] | None = None,
) -> dict:
    job, resolved_payload = await _fetch_job(JobQueues.ANALYZE_REPORT_SESSION, payload)
    if resolved_payload is None:
        return {"processed": False, "queue": JobQueues.ANALYZE_REPORT_SESSION, "reason": "no_job_available"}

    report_session_id = UUID(str(resolved_payload["reportSessionId"]))
    reporter_user_id = resolved_payload.get("reporterUserId")
    if reporter_user_id is None:
        reporter_user_id = await _fetch_report_session_reporter_id(session, report_session_id)
    actor = await get_actor_context(session, UUID(str(reporter_user_id)))
    result = await analyze_report_session(session, actor, report_session_id)
    return {
        "processed": True,
        "queue": JobQueues.ANALYZE_REPORT_SESSION,
        "job": job,
        "result": result,
    }


async def process_video_analysis_job(
    session: AsyncSession,
    payload: dict[str, Any] | None = None,
) -> dict:
    job, resolved_payload = await _fetch_job(JobQueues.VIDEO_ANALYSIS, payload)
    if resolved_payload is None:
        return {"processed": False, "queue": JobQueues.VIDEO_ANALYSIS, "reason": "no_job_available"}

    report_session_id = UUID(str(resolved_payload["reportSessionId"]))
    media_id = UUID(str(resolved_payload["mediaId"])) if resolved_payload.get("mediaId") else None

    params: dict[str, Any] = {"report_session_id": str(report_session_id)}
    media_filter = ""
    if media_id is not None:
        params["media_id"] = str(media_id)
        media_filter = "and rsm.id = :media_id"

    media_result = await session.execute(
        text(
            f"""
            select
                rsm.id,
                rsm.storage_bucket,
                rsm.storage_path,
                rsm.mime_type,
                rsm.size_bytes,
                rsm.metadata,
                rs.title,
                rs.description,
                rs.address_text
            from public.report_session_media rsm
            join public.issue_report_sessions rs on rs.id = rsm.report_session_id
            where rsm.report_session_id = :report_session_id
              and rsm.media_type = 'video'
              {media_filter}
            order by rsm.created_at asc
            """
        ),
        params,
    )
    media_rows = media_result.mappings().all()
    taxonomy = await get_issue_taxonomy_catalog(session)
    processed_media: list[dict[str, Any]] = []
    for row in media_rows:
        analysis = await analyze_video_context(
            title=row["title"],
            description=row["description"],
            address_text=row["address_text"],
            media_id=row["id"],
            storage_bucket=row["storage_bucket"],
            storage_path=row["storage_path"],
            mime_type=row["mime_type"],
            size_bytes=int(row["size_bytes"] or 0),
            public_url=build_issue_media_storage_url(row["storage_bucket"], row["storage_path"]),
            allowed_categories=taxonomy["categories"],
            allowed_issue_types=taxonomy["issueTypes"],
        )
        metadata = dict(row["metadata"] or {})
        metadata["videoAnalysis"] = {
            "summary": analysis.summary,
            "framesSampled": analysis.frames_sampled,
            "confidence": analysis.confidence,
            "isEmergencyCandidate": analysis.is_emergency_candidate,
            "detectedCategorySlug": analysis.detected_category_slug,
            "detectedIssueTypeSlug": analysis.detected_issue_type_slug,
            "visualSignals": list(analysis.visual_signals),
            "provider": analysis.provider,
            "model": analysis.model,
            "inputMode": analysis.input_mode,
            "processedAt": datetime.now(tz=UTC).isoformat(),
        }
        await session.execute(
            text(
                """
                update public.report_session_media
                set metadata = cast(:metadata as jsonb)
                where id = :media_id
                """
            ),
            {"media_id": str(row["id"]), "metadata": json.dumps(metadata)},
        )
        processed_media.append({"mediaId": row["id"], "summary": analysis.summary})

    await session.commit()

    queued_jobs: list[dict[str, object]] = []
    if processed_media:
        queued_jobs.append(await enqueue_duplicate_detection_job(report_session_id, session=session))

    return {
        "processed": True,
        "queue": JobQueues.VIDEO_ANALYSIS,
        "job": job,
        "reportSessionId": report_session_id,
        "processedMedia": processed_media,
        "queuedJobs": queued_jobs,
    }


async def process_duplicate_detection_job(
    session: AsyncSession,
    payload: dict[str, Any] | None = None,
) -> dict:
    job, resolved_payload = await _fetch_job(JobQueues.DUPLICATE_DETECTION, payload)
    if resolved_payload is None:
        return {"processed": False, "queue": JobQueues.DUPLICATE_DETECTION, "reason": "no_job_available"}

    report_session_id = UUID(str(resolved_payload["reportSessionId"]))
    result = await detect_duplicate_candidates(session, report_session_id)
    return {
        "processed": True,
        "queue": JobQueues.DUPLICATE_DETECTION,
        "job": job,
        "result": result,
    }


async def process_priority_recalculation_job(
    session: AsyncSession,
    payload: dict[str, Any] | None = None,
) -> dict:
    job, resolved_payload = await _fetch_job(JobQueues.PRIORITY_RECALCULATION, payload)
    if resolved_payload is None:
        return {"processed": False, "queue": JobQueues.PRIORITY_RECALCULATION, "reason": "no_job_available"}

    issue_id = UUID(str(resolved_payload["issueId"]))
    override_reason = str(resolved_payload["overrideReason"]) if resolved_payload.get("overrideReason") else None
    score = await recalculate_issue_priority(session, issue_id, override_reason=override_reason)
    await session.commit()
    return {
        "processed": True,
        "queue": JobQueues.PRIORITY_RECALCULATION,
        "job": job,
        "issueId": issue_id,
        "priorityScore": score,
    }


async def process_notification_processing_job(
    session: AsyncSession,
    payload: dict[str, Any] | None = None,
) -> dict:
    job, resolved_payload = await _fetch_job(JobQueues.NOTIFICATION_PROCESSING, payload)
    if resolved_payload is None:
        resolved_payload = {"limit": 50}

    limit = int(resolved_payload.get("limit", 50))
    outbox_result = await session.execute(
        text(
            """
            with next_batch as (
                select id
                from public.notification_outbox
                where status = 'pending'
                  and (next_attempt_at is null or next_attempt_at <= now())
                order by created_at asc
                limit :limit
                for update skip locked
            )
            select
                no.id,
                no.aggregate_type,
                no.aggregate_id,
                no.event_type,
                no.payload,
                no.attempt_count
            from public.notification_outbox no
            join next_batch nb on nb.id = no.id
            order by no.created_at asc
            """
        ),
        {"limit": max(1, min(limit, 500))},
    )
    outbox_rows = outbox_result.mappings().all()
    processed_ids: list[UUID] = []
    failed_ids: list[UUID] = []

    for row in outbox_rows:
        payload_data = dict(row["payload"] or {})
        try:
            if row["event_type"] == "emergency_detected":
                issue_id = UUID(str(payload_data["issueId"]))
                reporter_id = UUID(str(payload_data["reporterId"]))
                department_id = UUID(str(payload_data["departmentId"])) if payload_data.get("departmentId") else None
                title = str(payload_data.get("title") or "Emergency issue detected")
                message = str(payload_data.get("message") or "An emergency issue requires immediate attention.")
                await create_in_app_notification(
                    session,
                    reporter_id,
                    "emergency_detected",
                    title,
                    message,
                    deep_link=f"/issues/{issue_id}",
                    payload={"issueId": str(issue_id)},
                )
                if department_id is not None:
                    await create_department_notifications(
                        session,
                        department_id,
                        "emergency_detected",
                        title,
                        message,
                        deep_link=f"/departments/{department_id}/emergency-queue",
                        payload={"issueId": str(issue_id), "departmentId": str(department_id)},
                    )
            else:
                raise ValueError(f"Unsupported notification outbox event type: {row['event_type']}")

            await session.execute(
                text(
                    """
                    update public.notification_outbox
                    set
                        status = 'sent',
                        attempt_count = attempt_count + 1,
                        next_attempt_at = null
                    where id = :outbox_id
                    """
                ),
                {"outbox_id": str(row["id"])},
            )
            processed_ids.append(row["id"])
        except Exception:
            next_attempt_at = datetime.now(tz=UTC) + timedelta(minutes=5)
            new_attempt_count = int(row["attempt_count"] or 0) + 1
            await session.execute(
                text(
                    """
                    update public.notification_outbox
                    set
                        status = :status,
                        attempt_count = :attempt_count,
                        next_attempt_at = :next_attempt_at
                    where id = :outbox_id
                    """
                ),
                {
                    "outbox_id": str(row["id"]),
                    "status": "failed" if new_attempt_count >= 5 else "pending",
                    "attempt_count": new_attempt_count,
                    "next_attempt_at": next_attempt_at,
                },
            )
            failed_ids.append(row["id"])

    await session.commit()
    return {
        "processed": True,
        "queue": JobQueues.NOTIFICATION_PROCESSING,
        "job": job,
        "processedOutboxIds": processed_ids,
        "failedOutboxIds": failed_ids,
    }


async def process_analytics_refresh_job(
    session: AsyncSession,
    payload: dict[str, Any] | None = None,
) -> dict:
    job, resolved_payload = await _fetch_job(JobQueues.ANALYTICS_REFRESH, payload)
    if resolved_payload is None:
        resolved_payload = {"force": False}

    await session.execute(text("select backend_private.refresh_dashboard_materialized_views()"))
    await session.commit()
    return {
        "processed": True,
        "queue": JobQueues.ANALYTICS_REFRESH,
        "job": job,
        "refreshedAt": datetime.now(tz=UTC),
    }


async def process_ai_issue_triage_callback(
    session: AsyncSession,
    *,
    report_session_id: UUID,
    provider: str,
    model: str,
    input_mode: str,
    category_slug: str | None,
    issue_type_slug: str | None,
    severity: str | None,
    confidence: float,
    is_emergency_candidate: bool,
    emergency_type: str | None,
    emergency_confidence: float | None,
    summary: str | None,
    raw_response: dict[str, object],
    enqueue_duplicate_detection: bool,
) -> dict:
    result = await apply_ai_triage_result(
        session,
        report_session_id=report_session_id,
        provider=provider,
        model=model,
        input_mode=input_mode,
        category_slug=category_slug,
        issue_type_slug=issue_type_slug,
        severity=severity,
        confidence=confidence,
        is_emergency_candidate=is_emergency_candidate,
        emergency_type=emergency_type,
        emergency_confidence=emergency_confidence,
        summary=summary,
        raw_response=raw_response,
    )
    queued_job = None
    if enqueue_duplicate_detection:
        queued_job = await enqueue_duplicate_detection_job(report_session_id, session=session)
    return {
        "processed": True,
        "result": result,
        "queuedJob": queued_job,
    }
