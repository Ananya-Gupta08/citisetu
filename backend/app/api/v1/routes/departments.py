from uuid import UUID

from fastapi import APIRouter, Request

from app.api.dependencies import CurrentPrincipal, DBSession
from app.core.errors import forbidden
from app.db.repositories.auth import get_actor_context
from app.db.repositories.departments import get_department_dashboard as get_department_dashboard_workflow
from app.db.repositories.issues import list_emergency_queue as list_emergency_queue_workflow, list_issues as list_issues_workflow
from app.schemas.common import envelope
from app.services.dev_runtime import can_use_database_fallback, get_demo_runtime_store
from app.services.dev_seed_data import DEMO_ADMIN_USER_ID, DEMO_DEPARTMENT_HEAD_USER_ID, DEMO_DEPARTMENT_USER_ID, DEFAULT_DEPARTMENT_ID

router = APIRouter(prefix="/departments", tags=["departments"])


def _fallback_department_access(principal: CurrentPrincipal, department_id: UUID) -> tuple[bool, bool]:
    claims = principal.claims if isinstance(principal.claims, dict) else {}
    app_metadata = claims.get("app_metadata") if isinstance(claims.get("app_metadata"), dict) else {}
    primary_role = str(app_metadata.get("primary_role") or "").strip()
    is_admin = primary_role == "admin" or principal.user_id == DEMO_ADMIN_USER_ID
    is_department_member = (
        primary_role in {"department_officer", "department_head"}
        or principal.user_id in {DEMO_DEPARTMENT_USER_ID, DEMO_DEPARTMENT_HEAD_USER_ID}
    ) and department_id == DEFAULT_DEPARTMENT_ID
    return is_admin, is_department_member


@router.get("/{department_id}/dashboard")
async def get_department_dashboard(request: Request, principal: CurrentPrincipal, session: DBSession, department_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        data = await get_department_dashboard_workflow(session, actor, department_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        is_admin, is_department_member = _fallback_department_access(principal, department_id)
        if not is_admin and not is_department_member:
            raise forbidden("department_scope_forbidden", "You cannot access another department's dashboard.")
        data = get_demo_runtime_store().get_department_dashboard(department_id)
    return envelope(data, request)


@router.get("/{department_id}/issues")
async def list_department_issues(request: Request, principal: CurrentPrincipal, session: DBSession, department_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin and not actor.is_department_member(department_id):
            raise forbidden("department_scope_forbidden", "You cannot access another department's issue queue.")
        data = await list_issues_workflow(session, actor, department_id=department_id, limit=100)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        is_admin, is_department_member = _fallback_department_access(principal, department_id)
        if not is_admin and not is_department_member:
            raise forbidden("department_scope_forbidden", "You cannot access another department's issue queue.")
        data = get_demo_runtime_store().list_issues(department_id=department_id, limit=100)
    return envelope(data, request)


@router.get("/{department_id}/emergency-queue")
async def get_department_emergency_queue(request: Request, principal: CurrentPrincipal, session: DBSession, department_id: UUID):
    try:
        actor = await get_actor_context(session, principal.user_id)
        if not actor.is_admin and not actor.is_department_member(department_id):
            raise forbidden("department_scope_forbidden", "You cannot access another department's emergency queue.")
        data = await list_emergency_queue_workflow(session, actor, department_id=department_id)
    except Exception as exc:
        if not can_use_database_fallback(exc):
            raise
        is_admin, is_department_member = _fallback_department_access(principal, department_id)
        if not is_admin and not is_department_member:
            raise forbidden("department_scope_forbidden", "You cannot access another department's emergency queue.")
        data = get_demo_runtime_store().get_department_emergency_queue(department_id)
    return envelope(data, request)
