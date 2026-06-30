from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.api.dependencies import CurrentPrincipal, DBSession
from app.db.repositories.auth import get_actor_context
from app.db.repositories.notifications import (
    list_notifications as list_notifications_workflow,
    mark_all_notifications_read as mark_all_notifications_read_workflow,
    mark_notification_read as mark_notification_read_workflow,
)
from app.schemas.common import envelope
from app.services.dev_runtime import can_use_database_fallback, fallback_actor_context, get_demo_runtime_store

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    request: Request,
    principal: CurrentPrincipal,
    session: DBSession,
    limit: int = Query(default=50, alias="limit"),
):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await list_notifications_workflow(session, actor, limit=limit)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().list_notifications_for_user(principal.user_id, limit=limit)
    return envelope(data, request)


@router.post("/read-all")
async def read_all_notifications(request: Request, principal: CurrentPrincipal, session: DBSession):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await mark_all_notifications_read_workflow(session, actor)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().mark_all_notifications_read_for_user(principal.user_id)
    return envelope(data, request)


@router.post("/{notification_id}/read")
async def read_notification(request: Request, principal: CurrentPrincipal, session: DBSession, notification_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await mark_notification_read_workflow(session, actor, notification_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        data = get_demo_runtime_store().mark_notification_read_for_user(principal.user_id, notification_id)
    return envelope(data, request)
