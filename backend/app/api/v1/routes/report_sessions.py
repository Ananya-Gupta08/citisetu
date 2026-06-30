from uuid import UUID

from fastapi import APIRouter, Request

from app.api.dependencies import CurrentPrincipal, DBSession
from app.db.repositories.auth import get_actor_context
from app.db.repositories.report_sessions import (
    analyze_report_session as analyze_report_session_workflow,
    apply_merge_action as apply_merge_action_workflow,
    complete_report_session_media as complete_report_session_media_workflow,
    create_report_session as create_report_session_workflow,
    create_report_session_upload_url as create_report_session_upload_url_workflow,
    finalize_report_session as finalize_report_session_workflow,
    get_duplicate_candidates as get_duplicate_candidates_workflow,
    request_report_session_analysis as request_report_session_analysis_workflow,
)
from app.schemas.common import envelope
from app.schemas.report_sessions import (
    CreateReportSessionRequest,
    MediaCompleteRequest,
    MediaUploadUrlRequest,
    MergeActionRequest,
)
from app.services.dev_runtime import can_use_database_fallback, fallback_actor_context, get_demo_runtime_store
from app.services.worker_jobs import (
    enqueue_notification_processing_job,
    enqueue_video_analysis_job,
)

router = APIRouter(prefix="/report-sessions", tags=["report-sessions"])


@router.post("")
async def create_report_session(request: Request, principal: CurrentPrincipal, session: DBSession, payload: CreateReportSessionRequest):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_report_session_workflow(
            session,
            actor,
            title=payload.title,
            description=payload.description,
            city_id=payload.cityId,
            locality_id=payload.localityId,
            society_id=payload.societyId,
            address_text=payload.addressText,
            latitude=payload.latitude,
            longitude=payload.longitude,
        )
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().create_report_session(
            actor,
            title=payload.title,
            description=payload.description,
            city_id=payload.cityId,
            locality_id=payload.localityId,
            society_id=payload.societyId,
            address_text=payload.addressText,
            latitude=payload.latitude,
            longitude=payload.longitude,
        )
    return envelope(data, request)


@router.post("/{session_id}/media/upload-url")
async def create_report_session_upload_url(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    session_id: UUID,
    payload: MediaUploadUrlRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_report_session_upload_url_workflow(session, actor, session_id, payload.fileName)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().create_upload_url(session_id, payload.fileName)
    return envelope(data, request)


@router.post("/{session_id}/media/complete")
async def complete_report_session_media(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    session_id: UUID,
    payload: MediaCompleteRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await complete_report_session_media_workflow(
            session,
            actor,
            report_session_id=session_id,
            storage_bucket=payload.storageBucket,
            storage_path=payload.storagePath,
            media_type=payload.mediaType,
            mime_type=payload.mimeType,
            size_bytes=payload.sizeBytes,
        )
        queued_jobs: list[dict[str, object]] = []
        if payload.mediaType == "video" and not data["idempotent"]:
            queued_jobs.append(await enqueue_video_analysis_job(session_id, data["mediaId"], session=session))
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().complete_report_session_media(
            session_id,
            storage_bucket=payload.storageBucket,
            storage_path=payload.storagePath,
            media_type=payload.mediaType,
            mime_type=payload.mimeType,
            size_bytes=payload.sizeBytes,
        )
        queued_jobs = [{"jobId": f"sync-video-{data['mediaId']}", "jobType": "video_analysis", "mode": "sync_fallback"}] if payload.mediaType == "video" and not data["idempotent"] else []
    if queued_jobs:
        data["queuedJobs"] = queued_jobs
    return envelope(data, request)


@router.post("/{session_id}/analyze")
async def analyze_report_session(request: Request, principal: CurrentPrincipal, session: DBSession, session_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        await request_report_session_analysis_workflow(session, actor, session_id)
        data = await analyze_report_session_workflow(session, actor, session_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().analyze_report_session(session_id)
    return envelope(data, request)


@router.get("/{session_id}/duplicate-candidates")
async def get_duplicate_candidates(request: Request, principal: CurrentPrincipal, session: DBSession, session_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await get_duplicate_candidates_workflow(session, actor, session_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().get_duplicate_candidates(session_id)
    return envelope(data, request)


@router.post("/{session_id}/merge-actions")
async def create_merge_action(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    session_id: UUID,
    payload: MergeActionRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await apply_merge_action_workflow(
            session,
            actor,
            report_session_id=session_id,
            target_issue_id=payload.targetIssueId,
            action=payload.action,
            notes=payload.notes,
        )
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().apply_merge_action(
            actor,
            report_session_id=session_id,
            target_issue_id=payload.targetIssueId,
            action=payload.action,
            notes=payload.notes,
        )
    return envelope(data, request)


@router.post("/{session_id}/finalize")
async def finalize_report_session(request: Request, principal: CurrentPrincipal, session: DBSession, session_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await finalize_report_session_workflow(session, actor, session_id)
        if data["isEmergency"] and not data["idempotent"]:
            job = await enqueue_notification_processing_job(session=session)
            data["notificationJobId"] = job["jobId"]
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().finalize_report_session(actor, session_id)
        if data["isEmergency"] and not data["idempotent"]:
            data["notificationJobId"] = f"sync-notification-{data['issueId']}"
    return envelope(data, request)
