from datetime import date
from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.api.dependencies import CurrentPrincipal, DBSession
from app.core.errors import forbidden, not_implemented
from app.db.repositories.auth import get_actor_context
from app.db.repositories.admin import (
    get_admin_funnel as get_admin_funnel_workflow,
    get_admin_heatmap as get_admin_heatmap_workflow,
    get_admin_summary as get_admin_summary_workflow,
    get_department_performance as get_department_performance_workflow,
    list_audit_logs as list_audit_logs_workflow,
    list_issue_escalations as list_issue_escalations_workflow,
)
from app.db.repositories.issues import list_emergency_queue as list_emergency_queue_workflow
from app.schemas.common import envelope
from app.schemas.admin import ChallengeAdminCreateRequest, ChallengeAdminUpdateRequest
from app.services.dev_runtime import can_use_database_fallback, fallback_actor_context, get_demo_runtime_store

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/emergency-queue")
async def get_admin_emergency_queue(request: Request, principal: CurrentPrincipal, session: DBSession):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = await list_emergency_queue_workflow(session, actor)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = get_demo_runtime_store().list_emergency_issue_summaries()
    return envelope(data, request)


@router.get("/summary")
async def get_admin_summary(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    city_id: UUID | None = Query(default=None, alias="cityId"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = await get_admin_summary_workflow(session, city_id=city_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = get_demo_runtime_store().get_admin_summary(city_id=city_id)
    return envelope(data, request)


@router.get("/heatmap")
async def get_admin_heatmap(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    city_id: UUID | None = Query(default=None, alias="cityId"),
    department_id: UUID | None = Query(default=None, alias="departmentId"),
    date_from: date | None = Query(default=None, alias="dateFrom"),
    date_to: date | None = Query(default=None, alias="dateTo"),
    is_emergency: bool | None = Query(default=None, alias="isEmergency"),
    limit: int = Query(default=500, alias="limit"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = await get_admin_heatmap_workflow(
            session,
            city_id=city_id,
            department_id=department_id,
            date_from=date_from,
            date_to=date_to,
            is_emergency=is_emergency,
            limit=limit,
        )
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = get_demo_runtime_store().get_admin_heatmap(
            city_id=city_id,
            department_id=department_id,
            is_emergency=is_emergency,
            limit=limit,
        )
    return envelope(data, request)


@router.get("/funnel")
async def get_admin_funnel(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    city_id: UUID | None = Query(default=None, alias="cityId"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = await get_admin_funnel_workflow(session, city_id=city_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = get_demo_runtime_store().get_admin_funnel(city_id=city_id)
    return envelope(data, request)


@router.get("/departments/performance")
async def get_department_performance(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    city_id: UUID | None = Query(default=None, alias="cityId"),
    limit: int = Query(default=100, alias="limit"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = await get_department_performance_workflow(session, city_id=city_id, limit=limit)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = get_demo_runtime_store().get_department_performance(city_id=city_id, limit=limit)
    return envelope(data, request)


@router.get("/escalations")
async def get_admin_escalations(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    city_id: UUID | None = Query(default=None, alias="cityId"),
    status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, alias="limit"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = await list_issue_escalations_workflow(session, city_id=city_id, status=status, limit=limit)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = get_demo_runtime_store().list_issue_escalations(city_id=city_id, status=status, limit=limit)
    return envelope(data, request)


@router.get("/audit")
async def get_admin_audit(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    entity_type: str | None = Query(default=None, alias="entityType"),
    entity_id: UUID | None = Query(default=None, alias="entityId"),
    actor_user_id: UUID | None = Query(default=None, alias="actorUserId"),
    limit: int = Query(default=100, alias="limit"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = await list_audit_logs_workflow(
            session,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_user_id=actor_user_id,
            limit=limit,
        )
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        actor = fallback_actor_context(principal)
        if not actor.is_admin:
            raise forbidden("admin_required", "Admin access is required for this endpoint.")
        data = get_demo_runtime_store().list_audit_logs(
            entity_type=entity_type,
            entity_id=entity_id,
            actor_user_id=actor_user_id,
            limit=limit,
        )
    return envelope(data, request)


@router.post("/challenges")
async def create_admin_challenge(_: CurrentPrincipal, payload: ChallengeAdminCreateRequest):
    raise not_implemented("Admin challenge creation")


@router.patch("/challenges/{challenge_id}")
async def update_admin_challenge(_: CurrentPrincipal, challenge_id: UUID, payload: ChallengeAdminUpdateRequest):
    raise not_implemented("Admin challenge update")
