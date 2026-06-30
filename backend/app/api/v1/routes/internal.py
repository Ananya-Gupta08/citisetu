from fastapi import APIRouter, Request

from app.api.dependencies import DBSession, InternalAccess
from app.schemas.common import envelope
from app.schemas.internal import (
    AIIssueTriageCallbackRequest,
    AnalyticsRefreshJobRequest,
    AnalyzeReportSessionJobRequest,
    DuplicateDetectionJobRequest,
    NotificationProcessingJobRequest,
    PriorityRecalculationJobRequest,
    VideoAnalysisJobRequest,
)
from app.services.worker_jobs import (
    process_ai_issue_triage_callback as process_ai_issue_triage_callback_workflow,
    process_analytics_refresh_job as process_analytics_refresh_job_workflow,
    process_analyze_report_session_job as process_analyze_report_session_job_workflow,
    process_duplicate_detection_job as process_duplicate_detection_job_workflow,
    process_notification_processing_job as process_notification_processing_job_workflow,
    process_priority_recalculation_job as process_priority_recalculation_job_workflow,
    process_video_analysis_job as process_video_analysis_job_workflow,
)

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post("/ai/issue-triage-callback")
async def ai_issue_triage_callback(
    request: Request,
    _: InternalAccess,
    session: DBSession,
    payload: AIIssueTriageCallbackRequest,
):
    data = await process_ai_issue_triage_callback_workflow(
        session,
        report_session_id=payload.reportSessionId,
        provider=payload.provider,
        model=payload.model,
        input_mode=payload.inputMode,
        category_slug=payload.predictedCategorySlug,
        issue_type_slug=payload.predictedIssueTypeSlug,
        severity=payload.predictedSeverity,
        confidence=payload.confidence,
        is_emergency_candidate=payload.isEmergencyCandidate,
        emergency_type=payload.emergencyType,
        emergency_confidence=payload.emergencyConfidence,
        summary=payload.summary,
        raw_response=payload.rawResponse,
        enqueue_duplicate_detection=payload.enqueueDuplicateDetection,
    )
    return envelope(data, request)


@router.post("/jobs/analyze-report-session")
async def analyze_report_session_job(
    request: Request,
    _: InternalAccess,
    session: DBSession,
    payload: AnalyzeReportSessionJobRequest | None = None,
):
    resolved_payload = payload.model_dump(exclude_none=True) if payload else None
    data = await process_analyze_report_session_job_workflow(session, resolved_payload)
    return envelope(data, request)


@router.post("/jobs/process-video-analysis")
async def process_video_analysis_job(
    request: Request,
    _: InternalAccess,
    session: DBSession,
    payload: VideoAnalysisJobRequest | None = None,
):
    resolved_payload = payload.model_dump(exclude_none=True) if payload else None
    data = await process_video_analysis_job_workflow(session, resolved_payload)
    return envelope(data, request)


@router.post("/jobs/detect-duplicates")
async def detect_duplicates_job(
    request: Request,
    _: InternalAccess,
    session: DBSession,
    payload: DuplicateDetectionJobRequest | None = None,
):
    resolved_payload = payload.model_dump(exclude_none=True) if payload else None
    data = await process_duplicate_detection_job_workflow(session, resolved_payload)
    return envelope(data, request)


@router.post("/jobs/recalculate-priority")
async def recalculate_priority_job(
    request: Request,
    _: InternalAccess,
    session: DBSession,
    payload: PriorityRecalculationJobRequest | None = None,
):
    resolved_payload = payload.model_dump(exclude_none=True) if payload else None
    data = await process_priority_recalculation_job_workflow(session, resolved_payload)
    return envelope(data, request)


@router.post("/jobs/process-notifications")
async def process_notifications_job(
    request: Request,
    _: InternalAccess,
    session: DBSession,
    payload: NotificationProcessingJobRequest | None = None,
):
    resolved_payload = payload.model_dump(exclude_none=True) if payload else None
    data = await process_notification_processing_job_workflow(session, resolved_payload)
    return envelope(data, request)


@router.post("/jobs/refresh-analytics")
async def refresh_analytics_job(
    request: Request,
    _: InternalAccess,
    session: DBSession,
    payload: AnalyticsRefreshJobRequest | None = None,
):
    resolved_payload = payload.model_dump(exclude_none=True) if payload else None
    data = await process_analytics_refresh_job_workflow(session, resolved_payload)
    return envelope(data, request)
