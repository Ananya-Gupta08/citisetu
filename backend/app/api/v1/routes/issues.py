from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.api.dependencies import CurrentPrincipal, DBSession
from app.db.repositories.auth import get_actor_context
from app.services.dev_runtime import can_use_database_fallback, fallback_actor_context, get_demo_runtime_store
from app.db.repositories.issues import (
    assign_issue as assign_issue_workflow,
    create_issue_comment as create_issue_comment_workflow,
    create_issue_confirmation as create_issue_confirmation_workflow,
    create_issue_rating as create_issue_rating_workflow,
    create_issue_resolution as create_issue_resolution_workflow,
    create_issue_support as create_issue_support_workflow,
    create_issue_verification as create_issue_verification_workflow,
    delete_issue_support as delete_issue_support_workflow,
    get_issue_detail as get_issue_detail_workflow,
    list_emergency_queue as list_emergency_queue_workflow,
    list_issue_comments as list_issue_comments_workflow,
    list_issue_timeline as list_issue_timeline_workflow,
    list_issues as list_issues_workflow,
    list_nearby_issues as list_nearby_issues_workflow,
    reopen_issue as reopen_issue_workflow,
    transfer_issue as transfer_issue_workflow,
    update_issue_status as update_issue_status_workflow,
)
from app.schemas.common import envelope
from app.schemas.issues import (
    AssignmentRequest,
    CommentCreateRequest,
    ConfirmationCreateRequest,
    RatingCreateRequest,
    ReopenIssueRequest,
    ResolutionCreateRequest,
    StatusUpdateRequest,
    TransferRequest,
    VerificationRequest,
)

router = APIRouter(prefix="/issues", tags=["issues"])


@router.get("/nearby")
async def get_nearby_issues(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    latitude: float = Query(alias="latitude"),
    longitude: float = Query(alias="longitude"),
    radius_meters: float = Query(alias="radiusMeters"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await list_nearby_issues_workflow(session, actor, latitude, longitude, radius_meters)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().list_nearby_issues(latitude, longitude, radius_meters)
    return envelope(data, request)


@router.get("/emergency")
async def get_emergency_queue(request: Request, principal: CurrentPrincipal, session: DBSession):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await list_emergency_queue_workflow(session, actor)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().list_emergency_issue_summaries()
    return envelope(data, request)


@router.get("")
async def list_issues(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    status: str | None = Query(default=None, alias="status"),
    city_id: UUID | None = Query(default=None, alias="cityId"),
    department_id: UUID | None = Query(default=None, alias="departmentId"),
    society_id: UUID | None = Query(default=None, alias="societyId"),
    is_emergency: bool | None = Query(default=None, alias="isEmergency"),
    near_lat: float | None = Query(default=None, alias="nearLat"),
    near_lng: float | None = Query(default=None, alias="nearLng"),
    radius_meters: float | None = Query(default=None, alias="radiusMeters"),
    limit: int = Query(default=20, alias="limit"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await list_issues_workflow(
            session,
            actor,
            status=status,
            city_id=city_id,
            department_id=department_id,
            society_id=society_id,
            is_emergency=is_emergency,
            near_lat=near_lat,
            near_lng=near_lng,
            radius_meters=radius_meters,
            limit=limit,
        )
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().list_issues(
            status=status,
            city_id=city_id,
            department_id=department_id,
            society_id=society_id,
            is_emergency=is_emergency,
            near_lat=near_lat,
            near_lng=near_lng,
            radius_meters=radius_meters,
            limit=limit,
        )
    return envelope(data, request)


@router.get("/{issue_id}")
async def get_issue(request: Request, principal: CurrentPrincipal, session: DBSession, issue_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await get_issue_detail_workflow(session, actor, issue_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().get_issue_detail(issue_id)
    return envelope(data, request)


@router.get("/{issue_id}/timeline")
async def get_issue_timeline(request: Request, principal: CurrentPrincipal, session: DBSession, issue_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await list_issue_timeline_workflow(session, actor, issue_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().list_issue_timeline(issue_id)
    return envelope(data, request)


@router.post("/{issue_id}/reopen")
async def reopen_issue(request: Request, principal: CurrentPrincipal, session: DBSession, issue_id: UUID, payload: ReopenIssueRequest):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await reopen_issue_workflow(session, actor, issue_id, payload.reason)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().reopen_issue(actor, issue_id, payload.reason)
    return envelope(data, request)


@router.post("/{issue_id}/verifications")
async def create_issue_verification(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: VerificationRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_issue_verification_workflow(session, actor, issue_id, payload.decision, payload.notes)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().create_issue_verification(actor, issue_id, payload.decision, payload.notes)
    return envelope(data, request)


@router.post("/{issue_id}/supports")
async def create_issue_support(request: Request, principal: CurrentPrincipal, session: DBSession, issue_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_issue_support_workflow(session, actor, issue_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().create_issue_support(actor, issue_id)
    return envelope(data, request)


@router.delete("/{issue_id}/supports/me")
async def delete_issue_support(request: Request, principal: CurrentPrincipal, session: DBSession, issue_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await delete_issue_support_workflow(session, actor, issue_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().delete_issue_support(actor, issue_id)
    return envelope(data, request)


@router.get("/{issue_id}/comments")
async def list_issue_comments(request: Request, principal: CurrentPrincipal, session: DBSession, issue_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await list_issue_comments_workflow(session, actor, issue_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().list_issue_comments(issue_id)
    return envelope(data, request)


@router.post("/{issue_id}/comments")
async def create_issue_comment(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: CommentCreateRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_issue_comment_workflow(session, actor, issue_id, payload.message, payload.parentCommentId)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().create_issue_comment(actor, issue_id, payload.message, payload.parentCommentId)
    return envelope(data, request)


@router.post("/{issue_id}/assignments")
async def create_issue_assignment(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: AssignmentRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await assign_issue_workflow(session, actor, issue_id, payload.officerUserId, payload.assignmentReason)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().assign_issue(actor, issue_id, payload.officerUserId, payload.assignmentReason)
    return envelope(data, request)


@router.post("/{issue_id}/transfers")
async def create_issue_transfer(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: TransferRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await transfer_issue_workflow(session, actor, issue_id, payload.toDepartmentId, payload.reason)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().transfer_issue(actor, issue_id, payload.toDepartmentId, payload.reason)
    return envelope(data, request)


@router.post("/{issue_id}/status")
async def update_issue_status(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: StatusUpdateRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await update_issue_status_workflow(session, actor, issue_id, payload.status, payload.message)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().update_issue_status(actor, issue_id, payload.status, payload.message)
    return envelope(data, request)


@router.post("/{issue_id}/resolutions")
async def create_issue_resolution(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: ResolutionCreateRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_issue_resolution_workflow(session, actor, issue_id, payload.notes)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().create_issue_resolution(actor, issue_id, payload.notes)
    return envelope(data, request)


@router.post("/{issue_id}/confirmations")
async def create_issue_confirmation(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: ConfirmationCreateRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_issue_confirmation_workflow(
            session,
            actor,
            issue_id,
            payload.resolutionId,
            payload.decision,
            payload.feedback,
        )
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().create_issue_confirmation(
            actor,
            issue_id,
            payload.resolutionId,
            payload.decision,
            payload.feedback,
        )
    return envelope(data, request)


@router.post("/{issue_id}/ratings")
async def create_issue_rating(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    issue_id: UUID,
    payload: RatingCreateRequest,
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await create_issue_rating_workflow(
            session,
            actor,
            issue_id,
            payload.resolutionId,
            payload.rating,
            payload.feedback,
        )
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        data = get_demo_runtime_store().create_issue_rating(
            actor,
            issue_id,
            payload.resolutionId,
            payload.rating,
            payload.feedback,
        )
    return envelope(data, request)
