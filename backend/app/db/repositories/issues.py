from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import bad_request, conflict, forbidden, not_found
from app.db.repositories.audit import create_audit_log
from app.db.repositories.auth import ActorContext
from app.db.repositories.notifications import create_department_notifications, create_in_app_notification
from app.services.media import build_issue_media_storage_url
from app.services.scoring import recalculate_issue_priority


def _build_issue_visibility_clause(actor: ActorContext, table_alias: str = "i") -> tuple[str, dict[str, Any]]:
    if actor.is_admin:
        return "1 = 1", {}

    params: dict[str, Any] = {
        "actor_user_id": str(actor.user_id),
        "actor_city_id": str(actor.city_id),
    }
    clauses = [
        f"{table_alias}.reporter_id = :actor_user_id",
        f"({table_alias}.city_id = :actor_city_id and {table_alias}.archived_at is null)",
    ]
    if actor.department_ids:
        department_placeholders: list[str] = []
        for index, department_id in enumerate(actor.department_ids):
            key = f"department_id_{index}"
            params[key] = str(department_id)
            department_placeholders.append(f":{key}")
        clauses.append(f"{table_alias}.current_department_id in ({', '.join(department_placeholders)})")
    return f"({' or '.join(clauses)})", params


async def _get_issue_record(session: AsyncSession, issue_id: UUID) -> dict:
    result = await session.execute(
        text(
            """
            select
                i.*,
                st_y(i.location::geometry) as latitude,
                st_x(i.location::geometry) as longitude,
                d.name as department_name,
                p.full_name as reporter_name
            from public.issues i
            join public.profiles p on p.id = i.reporter_id
            left join public.departments d on d.id = i.current_department_id
            where i.id = :issue_id
            """
        ),
        {"issue_id": str(issue_id)},
    )
    issue = result.mappings().first()
    if issue is None:
        raise not_found("issue_not_found", "Issue not found.")
    return dict(issue)


def _assert_issue_visible(actor: ActorContext, issue: dict) -> None:
    if actor.is_admin:
        return
    if issue["reporter_id"] == actor.user_id:
        return
    if actor.is_department_member(issue["current_department_id"]):
        return
    if issue["city_id"] == actor.city_id and issue["archived_at"] is None:
        return
    raise forbidden("issue_forbidden", "You do not have access to this issue.")


def _format_issue_list_item(row: dict) -> dict:
    return {
        "id": row["id"],
        "publicId": row["public_id"],
        "title": row["title"],
        "status": row["status"],
        "communityState": row["community_state"],
        "severity": row["severity"],
        "priorityScore": float(row["priority_score"]),
        "verificationCount": row["verification_count"],
        "supportCount": row["support_count"],
        "evidenceCount": row["evidence_count"],
        "isEmergency": row["is_emergency"],
        "department": {
            "id": row["department_id"],
            "name": row["department_name"],
        }
        if row["department_id"]
        else None,
        "reporter": {
            "id": row["reporter_id"],
            "fullName": row["reporter_name"],
        },
        "createdAt": row["created_at"],
    }


async def _create_issue_update(
    session: AsyncSession,
    issue_id: UUID,
    actor_user_id: UUID,
    update_type: str,
    message: str,
    metadata: dict | None = None,
) -> None:
    await session.execute(
        text(
            """
            insert into public.issue_updates (
                issue_id,
                update_type,
                visibility,
                actor_user_id,
                message,
                metadata
            )
            values (
                :issue_id,
                :update_type,
                'public',
                :actor_user_id,
                :message,
                cast(:metadata as jsonb)
            )
            """
        ),
        {
            "issue_id": str(issue_id),
            "update_type": update_type,
            "actor_user_id": str(actor_user_id),
            "message": message,
            "metadata": json.dumps(metadata or {}),
        },
    )


def _assert_department_actor(
    actor: ActorContext,
    issue: dict,
    *,
    require_head: bool = False,
) -> UUID:
    if actor.is_admin:
        if issue["current_department_id"] is None:
            raise conflict("issue_department_missing", "This issue is not currently routed to a department.")
        return issue["current_department_id"]

    department_id = issue["current_department_id"]
    if department_id is None:
        raise conflict("issue_department_missing", "This issue is not currently routed to a department.")
    if require_head and not actor.is_department_head(department_id):
        raise forbidden("department_head_required", "Department head access is required for this action.")
    if not require_head and not actor.is_department_member(department_id):
        raise forbidden("department_membership_required", "You must belong to the current department to perform this action.")
    return department_id


def _validate_status_transition(current_status: str, next_status: str, actor: ActorContext) -> None:
    if next_status == current_status:
        return

    if next_status == "cancelled":
        if not actor.is_admin:
            raise forbidden("admin_cancel_required", "Only admins can cancel issues as an exceptional action.")
        return

    allowed_transitions = {
        "submitted": {"triaged"},
        "triaged": {"assigned"},
        "assigned": {"in_progress"},
        "in_progress": {"resolution_submitted"},
        "resolution_submitted": {"resolved", "reopened"},
        "reopened": {"assigned"},
        "resolved": {"archived"},
        "cancelled": {"archived"},
    }
    if next_status not in allowed_transitions.get(current_status, set()):
        raise conflict(
            "invalid_status_transition",
            f"Issue status cannot move from {current_status} to {next_status}.",
        )


async def _get_department_record(session: AsyncSession, department_id: UUID) -> dict:
    result = await session.execute(
        text(
            """
            select id, city_id, name, is_active
            from public.departments
            where id = :department_id
            """
        ),
        {"department_id": str(department_id)},
    )
    department = result.mappings().first()
    if department is None:
        raise not_found("department_not_found", "Department not found.")
    return dict(department)


async def _get_resolution_record(session: AsyncSession, resolution_id: UUID) -> dict:
    result = await session.execute(
        text(
            """
            select id, issue_id, submitted_by, notes, submitted_at
            from public.issue_resolutions
            where id = :resolution_id
            """
        ),
        {"resolution_id": str(resolution_id)},
    )
    resolution = result.mappings().first()
    if resolution is None:
        raise not_found("resolution_not_found", "Resolution not found.")
    return dict(resolution)


async def _get_active_assignment(session: AsyncSession, issue_id: UUID) -> dict | None:
    result = await session.execute(
        text(
            """
            select
                ia.id,
                ia.department_id,
                ia.officer_user_id,
                ia.assignment_reason,
                ia.assigned_at,
                p.full_name as officer_name
            from public.issue_assignments ia
            left join public.profiles p on p.id = ia.officer_user_id
            where ia.issue_id = :issue_id
              and ia.status = 'active'
            order by ia.assigned_at desc
            limit 1
            """
        ),
        {"issue_id": str(issue_id)},
    )
    assignment = result.mappings().first()
    return dict(assignment) if assignment else None


async def _validate_officer_membership(session: AsyncSession, department_id: UUID, officer_user_id: UUID) -> dict:
    result = await session.execute(
        text(
            """
            select
                p.id,
                p.full_name,
                dm.membership_role::text as membership_role
            from public.department_memberships dm
            join public.profiles p on p.id = dm.user_id
            where dm.department_id = :department_id
              and dm.user_id = :officer_user_id
              and dm.is_active
            """
        ),
        {
            "department_id": str(department_id),
            "officer_user_id": str(officer_user_id),
        },
    )
    officer = result.mappings().first()
    if officer is None:
        raise bad_request("officer_not_in_department", "The selected officer is not an active member of this department.")
    return dict(officer)


async def list_issues(
    session: AsyncSession,
    actor: ActorContext,
    *,
    status: str | None = None,
    city_id: UUID | None = None,
    department_id: UUID | None = None,
    society_id: UUID | None = None,
    is_emergency: bool | None = None,
    near_lat: float | None = None,
    near_lng: float | None = None,
    radius_meters: float | None = None,
    limit: int = 20,
) -> list[dict]:
    visibility_clause, params = _build_issue_visibility_clause(actor)
    filters = [visibility_clause]

    if status:
        filters.append("i.status = cast(:status as public.issue_status)")
        params["status"] = status
    if city_id:
        filters.append("i.city_id = :city_id")
        params["city_id"] = str(city_id)
    if department_id:
        filters.append("i.current_department_id = :department_id")
        params["department_id"] = str(department_id)
    if society_id:
        filters.append("i.society_id = :society_id")
        params["society_id"] = str(society_id)
    if is_emergency is not None:
        filters.append("i.is_emergency = :is_emergency")
        params["is_emergency"] = is_emergency
    if near_lat is not None and near_lng is not None and radius_meters is not None:
        filters.append(
            "st_dwithin(i.location, st_setsrid(st_makepoint(:near_lng, :near_lat), 4326)::geography, :radius_meters)"
        )
        params["near_lng"] = near_lng
        params["near_lat"] = near_lat
        params["radius_meters"] = radius_meters

    params["limit"] = max(1, min(limit, 100))
    query = f"""
        select
            i.id,
            i.public_id,
            i.title,
            i.status::text as status,
            i.community_state::text as community_state,
            i.severity::text as severity,
            i.priority_score,
            i.verification_count,
            i.support_count,
            i.evidence_count,
            i.is_emergency,
            i.created_at,
            d.id as department_id,
            d.name as department_name,
            p.id as reporter_id,
            p.full_name as reporter_name
        from public.issues i
        join public.profiles p on p.id = i.reporter_id
        left join public.departments d on d.id = i.current_department_id
        where {' and '.join(filters)}
        order by i.is_emergency desc, i.priority_score desc, i.created_at desc
        limit :limit
    """
    result = await session.execute(text(query), params)
    return [_format_issue_list_item(dict(row)) for row in result.mappings().all()]


async def get_issue_detail(session: AsyncSession, actor: ActorContext, issue_id: UUID) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)

    media_result = await session.execute(
        text(
            """
            select
                id,
                context_type::text as context_type,
                context_id,
                media_type::text as media_type,
                storage_bucket,
                storage_path,
                thumbnail_path,
                mime_type,
                size_bytes,
                created_at
            from public.issue_media
            where issue_id = :issue_id
            order by created_at asc
            """
        ),
        {"issue_id": str(issue_id)},
    )
    media = [
        {
            "id": row["id"],
            "contextType": row["context_type"],
            "contextId": row["context_id"],
            "mediaType": row["media_type"],
            "url": build_issue_media_storage_url(row["storage_bucket"], row["storage_path"]),
            "thumbnailUrl": build_issue_media_storage_url(row["storage_bucket"], row["thumbnail_path"])
            if row["thumbnail_path"]
            else None,
            "mimeType": row["mime_type"],
            "sizeBytes": row["size_bytes"],
            "createdAt": row["created_at"],
        }
        for row in media_result.mappings().all()
    ]

    assignment_result = await session.execute(
        text(
            """
            select
                ia.department_id,
                d.name as department_name,
                ia.officer_user_id,
                p.full_name as officer_name,
                ia.status::text as status,
                ia.assigned_at
            from public.issue_assignments ia
            join public.departments d on d.id = ia.department_id
            left join public.profiles p on p.id = ia.officer_user_id
            where ia.issue_id = :issue_id
              and ia.status = 'active'
            order by ia.assigned_at desc
            limit 1
            """
        ),
        {"issue_id": str(issue_id)},
    )
    assignment = assignment_result.mappings().first()

    resolution_result = await session.execute(
        text(
            """
            select
                ir.id,
                ir.notes,
                ir.submitted_at,
                ir.submitted_by,
                p.full_name as submitted_by_name
            from public.issue_resolutions ir
            join public.profiles p on p.id = ir.submitted_by
            where ir.issue_id = :issue_id
            order by ir.submitted_at desc
            limit 1
            """
        ),
        {"issue_id": str(issue_id)},
    )
    latest_resolution = resolution_result.mappings().first()

    return {
        "id": issue["id"],
        "publicId": issue["public_id"],
        "title": issue["title"],
        "description": issue["description"],
        "status": issue["status"],
        "communityState": issue["community_state"],
        "severity": issue["severity"],
        "priorityScore": float(issue["priority_score"]),
        "verificationCount": issue["verification_count"],
        "supportCount": issue["support_count"],
        "evidenceCount": issue["evidence_count"],
        "isEmergency": issue["is_emergency"],
        "emergencyType": issue["emergency_type"],
        "aiConfidence": float(issue["ai_confidence"]) if issue["ai_confidence"] is not None else None,
        "aiSummary": issue["ai_summary"],
        "addressText": issue["address_text"],
        "location": {
            "latitude": float(issue["latitude"]),
            "longitude": float(issue["longitude"]),
        },
        "department": {
            "id": issue["current_department_id"],
            "name": issue["department_name"],
        }
        if issue["current_department_id"]
        else None,
        "reporter": {
            "id": issue["reporter_id"],
            "fullName": issue["reporter_name"],
        },
        "currentAssignment": {
            "departmentId": assignment["department_id"],
            "departmentName": assignment["department_name"],
            "officerUserId": assignment["officer_user_id"],
            "officerName": assignment["officer_name"],
            "status": assignment["status"],
            "assignedAt": assignment["assigned_at"],
        }
        if assignment
        else None,
        "latestResolution": {
            "id": latest_resolution["id"],
            "notes": latest_resolution["notes"],
            "submittedAt": latest_resolution["submitted_at"],
            "submittedBy": {
                "id": latest_resolution["submitted_by"],
                "fullName": latest_resolution["submitted_by_name"],
            },
        }
        if latest_resolution
        else None,
        "media": media,
        "createdAt": issue["created_at"],
        "updatedAt": issue["updated_at"],
    }


async def list_issue_timeline(session: AsyncSession, actor: ActorContext, issue_id: UUID) -> list[dict]:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)

    result = await session.execute(
        text(
            """
            with timeline as (
                select
                    iu.id::text as event_id,
                    iu.created_at,
                    'update' as event_type,
                    iu.update_type as subtype,
                    iu.message,
                    p.full_name as actor_name
                from public.issue_updates iu
                join public.profiles p on p.id = iu.actor_user_id
                where iu.issue_id = :issue_id
                  and iu.visibility = 'public'

                union all

                select
                    ic.id::text as event_id,
                    ic.created_at,
                    'comment' as event_type,
                    'comment' as subtype,
                    ic.message,
                    p.full_name as actor_name
                from public.issue_comments ic
                join public.profiles p on p.id = ic.user_id
                where ic.issue_id = :issue_id
                  and not ic.is_deleted

                union all

                select
                    ir.id::text as event_id,
                    ir.submitted_at as created_at,
                    'resolution' as event_type,
                    'resolution_submitted' as subtype,
                    ir.notes as message,
                    p.full_name as actor_name
                from public.issue_resolutions ir
                join public.profiles p on p.id = ir.submitted_by
                where ir.issue_id = :issue_id

                union all

                select
                    icf.id::text as event_id,
                    icf.created_at,
                    'confirmation' as event_type,
                    icf.decision::text as subtype,
                    coalesce(icf.feedback, icf.decision::text) as message,
                    p.full_name as actor_name
                from public.issue_confirmations icf
                join public.profiles p on p.id = icf.reviewer_user_id
                where icf.issue_id = :issue_id
            )
            select *
            from timeline
            order by created_at desc, event_id desc
            """
        ),
        {"issue_id": str(issue_id)},
    )
    return [
        {
            "id": row["event_id"],
            "createdAt": row["created_at"],
            "type": row["event_type"],
            "subtype": row["subtype"],
            "message": row["message"],
            "actorName": row["actor_name"],
        }
        for row in result.mappings().all()
    ]


async def list_nearby_issues(
    session: AsyncSession,
    actor: ActorContext,
    latitude: float,
    longitude: float,
    radius_meters: float,
) -> list[dict]:
    result = await session.execute(
        text(
            """
            select
                i.id,
                i.public_id,
                i.title,
                i.status::text as status,
                i.community_state::text as community_state,
                i.severity::text as severity,
                i.priority_score,
                i.verification_count,
                i.support_count,
                i.evidence_count,
                i.is_emergency,
                i.created_at,
                st_y(i.location::geometry) as latitude,
                st_x(i.location::geometry) as longitude,
                round(st_distance(i.location, st_setsrid(st_makepoint(:longitude, :latitude), 4326)::geography)::numeric, 2) as distance_meters,
                d.id as department_id,
                d.name as department_name,
                p.id as reporter_id,
                p.full_name as reporter_name
            from public.issues i
            join public.profiles p on p.id = i.reporter_id
            left join public.departments d on d.id = i.current_department_id
            where i.city_id = :city_id
              and i.archived_at is null
              and st_dwithin(i.location, st_setsrid(st_makepoint(:longitude, :latitude), 4326)::geography, :radius_meters)
            order by distance_meters asc, i.priority_score desc
            limit 50
            """
        ),
        {
            "city_id": str(actor.city_id),
            "longitude": longitude,
            "latitude": latitude,
            "radius_meters": radius_meters,
        },
    )
    items = []
    for row in result.mappings().all():
        item = _format_issue_list_item(dict(row))
        item["distanceMeters"] = float(row["distance_meters"])
        item["location"] = {
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
        }
        items.append(item)
    return items


async def list_emergency_queue(
    session: AsyncSession,
    actor: ActorContext,
    department_id: UUID | None = None,
) -> list[dict]:
    if not actor.is_admin and not actor.is_department_user:
        raise forbidden("emergency_queue_forbidden", "Only department users and admins can access the emergency queue.")
    if department_id is not None and not actor.is_admin and not actor.is_department_member(department_id):
        raise forbidden("department_scope_forbidden", "You cannot access another department's emergency queue.")

    query = """
        select
            i.id as issue_id,
            i.public_id,
            i.city_id,
            c.name as city_name,
            i.current_department_id as department_id,
            d.name as department_name,
            i.reporter_id,
            i.title,
            i.status::text as status,
            i.priority_score,
            i.emergency_type::text as emergency_type,
            i.address_text,
            i.submitted_at,
            i.updated_at
        from public.issues i
        left join public.cities c on c.id = i.city_id
        left join public.departments d on d.id = i.current_department_id
        where i.is_emergency
          and i.archived_at is null
          and i.status not in ('resolved', 'cancelled', 'archived')
    """
    params: dict[str, Any] = {}
    if department_id is not None:
        query += " and i.current_department_id = :department_id"
        params["department_id"] = str(department_id)
    elif not actor.is_admin and actor.department_ids:
        placeholders = []
        for index, actor_department_id in enumerate(actor.department_ids):
            key = f"queue_department_id_{index}"
            params[key] = str(actor_department_id)
            placeholders.append(f":{key}")
        query += f" and i.current_department_id in ({', '.join(placeholders)})"

    query += " order by i.updated_at desc, i.priority_score desc"
    result = await session.execute(text(query), params)
    return [
        {
            "issueId": row["issue_id"],
            "publicId": row["public_id"],
            "city": {
                "id": row["city_id"],
                "name": row["city_name"],
            },
            "department": {
                "id": row["department_id"],
                "name": row["department_name"],
            }
            if row["department_id"]
            else None,
            "title": row["title"],
            "status": row["status"],
            "priorityScore": float(row["priority_score"]),
            "emergencyType": row["emergency_type"],
            "addressText": row["address_text"],
            "submittedAt": row["submitted_at"],
            "updatedAt": row["updated_at"],
        }
        for row in result.mappings().all()
    ]


async def create_issue_support(session: AsyncSession, actor: ActorContext, issue_id: UUID) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    if issue["archived_at"] is not None:
        raise conflict("issue_archived", "Archived issues cannot receive new support.")
    if issue["reporter_id"] == actor.user_id:
        raise bad_request("self_support_not_allowed", "The original reporter cannot add a support record to the same issue.")

    insert_result = await session.execute(
        text(
            """
            insert into public.issue_supports (issue_id, user_id)
            values (:issue_id, :user_id)
            on conflict (issue_id, user_id) do nothing
            returning id, created_at
            """
        ),
        {"issue_id": str(issue_id), "user_id": str(actor.user_id)},
    )
    created = insert_result.mappings().first()
    if created is not None:
        await _create_issue_update(session, issue_id, actor.user_id, "support_added", "A citizen marked this issue as affecting them too.")
        await create_audit_log(session, actor.user_id, "support", created["id"], "created")
    await recalculate_issue_priority(session, issue_id)
    await session.commit()
    return {
        "issueId": issue_id,
        "supported": True,
        "created": created is not None,
    }


async def delete_issue_support(session: AsyncSession, actor: ActorContext, issue_id: UUID) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)

    existing_result = await session.execute(
        text(
            """
            select id
            from public.issue_supports
            where issue_id = :issue_id
              and user_id = :user_id
            """
        ),
        {"issue_id": str(issue_id), "user_id": str(actor.user_id)},
    )
    existing = existing_result.mappings().first()
    if existing is None:
        return {
            "issueId": issue_id,
            "supported": False,
            "deleted": False,
        }

    await session.execute(
        text(
            """
            delete from public.issue_supports
            where issue_id = :issue_id
              and user_id = :user_id
            """
        ),
        {"issue_id": str(issue_id), "user_id": str(actor.user_id)},
    )
    await _create_issue_update(session, issue_id, actor.user_id, "support_removed", "A citizen removed their support record from this issue.")
    await create_audit_log(session, actor.user_id, "support", existing["id"], "deleted")
    await recalculate_issue_priority(session, issue_id)
    await session.commit()
    return {
        "issueId": issue_id,
        "supported": False,
        "deleted": True,
    }


async def create_issue_verification(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    decision: str,
    notes: str | None,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    if issue["archived_at"] is not None:
        raise conflict("issue_archived", "Archived issues cannot receive new verification.")
    if issue["reporter_id"] == actor.user_id:
        raise bad_request("self_verification_not_allowed", "The original reporter cannot verify the same issue.")

    existing_result = await session.execute(
        text(
            """
            select id, decision::text as decision
            from public.issue_verifications
            where issue_id = :issue_id
              and user_id = :user_id
            """
        ),
        {"issue_id": str(issue_id), "user_id": str(actor.user_id)},
    )
    existing = existing_result.mappings().first()
    if existing is not None:
        if existing["decision"] == decision:
            return {
                "issueId": issue_id,
                "verificationId": existing["id"],
                "decision": existing["decision"],
                "created": False,
            }
        raise conflict("verification_already_exists", "A verification already exists for this issue. Use the future update flow to change it.")

    insert_result = await session.execute(
        text(
            """
            insert into public.issue_verifications (issue_id, user_id, decision, notes)
            values (
                :issue_id,
                :user_id,
                cast(:decision as public.verification_decision),
                :notes
            )
            returning id
            """
        ),
        {
            "issue_id": str(issue_id),
            "user_id": str(actor.user_id),
            "decision": decision,
            "notes": notes,
        },
    )
    verification = insert_result.mappings().one()
    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        "verification_added",
        f"A citizen marked this issue as {decision}.",
        metadata={"decision": decision},
    )
    await create_audit_log(session, actor.user_id, "verification", verification["id"], "created", new_values={"decision": decision})
    await recalculate_issue_priority(session, issue_id)
    await session.commit()
    return {
        "issueId": issue_id,
        "verificationId": verification["id"],
        "decision": decision,
        "created": True,
    }


async def list_issue_comments(session: AsyncSession, actor: ActorContext, issue_id: UUID) -> list[dict]:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)

    result = await session.execute(
        text(
            """
            select
                ic.id,
                ic.parent_comment_id,
                ic.message,
                ic.created_at,
                ic.updated_at,
                p.id as user_id,
                p.full_name
            from public.issue_comments ic
            join public.profiles p on p.id = ic.user_id
            where ic.issue_id = :issue_id
              and not ic.is_deleted
            order by ic.created_at asc
            """
        ),
        {"issue_id": str(issue_id)},
    )
    return [
        {
            "id": row["id"],
            "parentCommentId": row["parent_comment_id"],
            "message": row["message"],
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
            "user": {
                "id": row["user_id"],
                "fullName": row["full_name"],
            },
        }
        for row in result.mappings().all()
    ]


async def create_issue_comment(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    message: str,
    parent_comment_id: UUID | None,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    if issue["archived_at"] is not None:
        raise conflict("issue_archived", "Archived issues cannot receive new comments.")

    if parent_comment_id is not None:
        parent_result = await session.execute(
            text(
                """
                select issue_id
                from public.issue_comments
                where id = :parent_comment_id
                """
            ),
            {"parent_comment_id": str(parent_comment_id)},
        )
        parent = parent_result.mappings().first()
        if parent is None or parent["issue_id"] != issue_id:
            raise bad_request("invalid_parent_comment", "Parent comment must belong to the same issue.")

    result = await session.execute(
        text(
            """
            insert into public.issue_comments (
                issue_id,
                user_id,
                parent_comment_id,
                message
            )
            values (
                :issue_id,
                :user_id,
                :parent_comment_id,
                :message
            )
            returning id, created_at, updated_at
            """
        ),
        {
            "issue_id": str(issue_id),
            "user_id": str(actor.user_id),
            "parent_comment_id": str(parent_comment_id) if parent_comment_id else None,
            "message": message,
        },
    )
    comment = result.mappings().one()
    await create_audit_log(session, actor.user_id, "comment", comment["id"], "created")
    await session.commit()
    return {
        "id": comment["id"],
        "parentCommentId": parent_comment_id,
        "message": message,
        "createdAt": comment["created_at"],
        "updatedAt": comment["updated_at"],
        "user": {
            "id": actor.user_id,
            "fullName": actor.full_name,
        },
    }


async def reopen_issue(session: AsyncSession, actor: ActorContext, issue_id: UUID, reason: str) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    if not actor.is_admin and issue["reporter_id"] != actor.user_id:
        raise forbidden("reopen_forbidden", "Only the original reporter or an admin can reopen this issue.")
    if issue["status"] not in ("resolution_submitted", "resolved"):
        raise conflict("invalid_reopen_state", "Only issues with a resolution attempt can be reopened.")

    await session.execute(
        text(
            """
            update public.issues
            set
                status = 'reopened',
                resolved_at = null,
                archived_at = null,
                archived_by = null,
                archive_reason = null
            where id = :issue_id
            """
        ),
        {"issue_id": str(issue_id)},
    )
    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        "reopened",
        reason,
    )
    await create_audit_log(session, actor.user_id, "issue", issue_id, "reopened", new_values={"reason": reason})
    await recalculate_issue_priority(session, issue_id)
    await session.commit()
    return {
        "issueId": issue_id,
        "status": "reopened",
        "reason": reason,
    }


async def assign_issue(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    officer_user_id: UUID | None,
    assignment_reason: str | None,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    department_id = _assert_department_actor(actor, issue, require_head=True)

    if issue["archived_at"] is not None or issue["status"] in ("cancelled", "archived"):
        raise conflict("issue_closed", "Closed issues cannot be assigned.")

    officer = None
    if officer_user_id is not None:
        officer = await _validate_officer_membership(session, department_id, officer_user_id)

    existing_assignment = await _get_active_assignment(session, issue_id)
    if (
        existing_assignment is not None
        and existing_assignment["officer_user_id"] == officer_user_id
        and issue["status"] == "assigned"
    ):
        return {
            "issueId": issue_id,
            "assignmentId": existing_assignment["id"],
            "departmentId": department_id,
            "officerUserId": officer_user_id,
            "status": "assigned",
            "idempotent": True,
        }

    now = datetime.now(tz=UTC)
    if existing_assignment is not None:
        await session.execute(
            text(
                """
                update public.issue_assignments
                set
                    status = 'reassigned',
                    ended_at = :ended_at
                where id = :assignment_id
                """
            ),
            {
                "assignment_id": str(existing_assignment["id"]),
                "ended_at": now,
            },
        )

    result = await session.execute(
        text(
            """
            insert into public.issue_assignments (
                issue_id,
                department_id,
                officer_user_id,
                assigned_by,
                status,
                assignment_reason,
                assigned_at
            )
            values (
                :issue_id,
                :department_id,
                :officer_user_id,
                :assigned_by,
                'active',
                :assignment_reason,
                :assigned_at
            )
            returning id, assigned_at
            """
        ),
        {
            "issue_id": str(issue_id),
            "department_id": str(department_id),
            "officer_user_id": str(officer_user_id) if officer_user_id else None,
            "assigned_by": str(actor.user_id),
            "assignment_reason": assignment_reason,
            "assigned_at": now,
        },
    )
    assignment = result.mappings().one()

    await session.execute(
        text(
            """
            update public.issues
            set
                current_officer_id = :officer_user_id,
                assigned_at = :assigned_at,
                status = 'assigned'
            where id = :issue_id
            """
        ),
        {
            "issue_id": str(issue_id),
            "officer_user_id": str(officer_user_id) if officer_user_id else None,
            "assigned_at": assignment["assigned_at"],
        },
    )
    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        "assigned",
        assignment_reason or "Issue assigned to a department officer.",
        metadata={"officerUserId": str(officer_user_id) if officer_user_id else None},
    )
    if officer_user_id is not None and officer is not None:
        await create_in_app_notification(
            session,
            officer_user_id,
            "issue_assigned",
            "New issue assigned",
            f"{issue['title']} was assigned to you.",
            deep_link=f"/issues/{issue_id}",
            payload={"issueId": str(issue_id), "departmentId": str(department_id)},
        )
    await create_audit_log(
        session,
        actor.user_id,
        "assignment",
        assignment["id"],
        "created",
        new_values={
            "issueId": str(issue_id),
            "departmentId": str(department_id),
            "officerUserId": str(officer_user_id) if officer_user_id else None,
        },
    )
    await session.commit()
    return {
        "issueId": issue_id,
        "assignmentId": assignment["id"],
        "departmentId": department_id,
        "officerUserId": officer_user_id,
        "status": "assigned",
        "assignedAt": assignment["assigned_at"],
        "idempotent": False,
    }


async def transfer_issue(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    to_department_id: UUID,
    reason: str,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    from_department_id = _assert_department_actor(actor, issue, require_head=True)

    if issue["archived_at"] is not None or issue["status"] in ("cancelled", "archived", "resolved"):
        raise conflict("issue_closed", "Closed issues cannot be transferred.")
    if from_department_id == to_department_id:
        raise bad_request("department_transfer_noop", "The destination department must be different from the current department.")

    to_department = await _get_department_record(session, to_department_id)
    if not to_department["is_active"]:
        raise conflict("department_inactive", "Issues cannot be transferred to an inactive department.")

    active_assignment = await _get_active_assignment(session, issue_id)
    now = datetime.now(tz=UTC)
    if active_assignment is not None:
        await session.execute(
            text(
                """
                update public.issue_assignments
                set
                    status = 'reassigned',
                    ended_at = :ended_at
                where id = :assignment_id
                """
            ),
            {
                "assignment_id": str(active_assignment["id"]),
                "ended_at": now,
            },
        )

    transfer_result = await session.execute(
        text(
            """
            insert into public.issue_transfers (
                issue_id,
                from_department_id,
                to_department_id,
                reason,
                transferred_by
            )
            values (
                :issue_id,
                :from_department_id,
                :to_department_id,
                :reason,
                :transferred_by
            )
            returning id, created_at
            """
        ),
        {
            "issue_id": str(issue_id),
            "from_department_id": str(from_department_id),
            "to_department_id": str(to_department_id),
            "reason": reason,
            "transferred_by": str(actor.user_id),
        },
    )
    transfer = transfer_result.mappings().one()

    await session.execute(
        text(
            """
            update public.issues
            set
                current_department_id = :to_department_id,
                current_officer_id = null,
                assigned_at = null,
                status = 'triaged'
            where id = :issue_id
            """
        ),
        {
            "issue_id": str(issue_id),
            "to_department_id": str(to_department_id),
        },
    )
    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        "transferred",
        reason,
        metadata={
            "fromDepartmentId": str(from_department_id),
            "toDepartmentId": str(to_department_id),
        },
    )
    await create_department_notifications(
        session,
        to_department_id,
        "issue_transferred",
        "Transferred issue awaiting triage",
        f"{issue['title']} was transferred to your department.",
        deep_link=f"/departments/{to_department_id}/issues",
        payload={"issueId": str(issue_id), "fromDepartmentId": str(from_department_id)},
        exclude_user_id=actor.user_id if actor.is_department_member(to_department_id) else None,
    )
    await create_audit_log(
        session,
        actor.user_id,
        "transfer",
        transfer["id"],
        "created",
        new_values={
            "issueId": str(issue_id),
            "fromDepartmentId": str(from_department_id),
            "toDepartmentId": str(to_department_id),
        },
    )
    await session.commit()
    return {
        "issueId": issue_id,
        "transferId": transfer["id"],
        "fromDepartmentId": from_department_id,
        "toDepartmentId": to_department_id,
        "status": "triaged",
        "createdAt": transfer["created_at"],
    }


async def update_issue_status(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    next_status: str,
    message: str | None,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    department_id = _assert_department_actor(actor, issue)

    if next_status == issue["status"]:
        return {
            "issueId": issue_id,
            "status": issue["status"],
            "idempotent": True,
        }

    if next_status in {"resolved", "reopened"} and not actor.is_admin:
        raise forbidden(
            "reporter_confirmation_required",
            "Use the confirmation or reopen workflow for final closure decisions.",
        )
    if next_status == "archived" and not (actor.is_admin or actor.is_department_head(department_id)):
        raise forbidden("archive_forbidden", "Only admins or department heads can archive issues.")

    _validate_status_transition(issue["status"], next_status, actor)

    if next_status == "resolution_submitted":
        notes = (message or "").strip()
        if not notes:
            raise bad_request("resolution_notes_required", "Resolution notes are required when moving to resolution_submitted.")
        return await create_issue_resolution(session, actor, issue_id, notes)

    if next_status == "assigned":
        active_assignment = await _get_active_assignment(session, issue_id)
        if active_assignment is None:
            raise conflict("assignment_required", "Create an assignment before moving an issue to assigned.")

    updates = ["status = cast(:status as public.issue_status)"]
    params: dict[str, Any] = {
        "issue_id": str(issue_id),
        "status": next_status,
    }
    if next_status == "archived":
        updates.extend(
            [
                "archived_at = :archived_at",
                "archived_by = :archived_by",
                "archive_reason = :archive_reason",
            ]
        )
        params["archived_at"] = datetime.now(tz=UTC)
        params["archived_by"] = str(actor.user_id)
        params["archive_reason"] = message or "Archived after workflow completion."
    if next_status == "cancelled":
        updates.append("archive_reason = :archive_reason")
        params["archive_reason"] = message or "Cancelled by admin."

    await session.execute(
        text(
            f"""
            update public.issues
            set {', '.join(updates)}
            where id = :issue_id
            """
        ),
        params,
    )

    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        next_status,
        message or f"Issue moved to {next_status.replace('_', ' ')}.",
    )
    if next_status == "in_progress":
        await create_in_app_notification(
            session,
            issue["reporter_id"],
            "work_started",
            "Work has started on your issue",
            message or f"The department started work on {issue['title']}.",
            deep_link=f"/issues/{issue_id}",
            payload={"issueId": str(issue_id), "status": next_status},
        )
    await create_audit_log(
        session,
        actor.user_id,
        "issue",
        issue_id,
        "status_updated",
        old_values={"status": issue["status"]},
        new_values={"status": next_status, "message": message},
    )
    await session.commit()
    return {
        "issueId": issue_id,
        "status": next_status,
        "message": message,
        "idempotent": False,
    }


async def create_issue_resolution(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    notes: str,
    *,
    auto_commit: bool = True,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    _assert_department_actor(actor, issue)

    latest_result = await session.execute(
        text(
            """
            select id, notes
            from public.issue_resolutions
            where issue_id = :issue_id
            order by submitted_at desc
            limit 1
            """
        ),
        {"issue_id": str(issue_id)},
    )
    latest = latest_result.mappings().first()
    if issue["archived_at"] is not None or issue["status"] in ("resolved", "cancelled", "archived"):
        raise conflict("issue_closed", "Closed issues cannot receive new resolution submissions.")
    if issue["status"] == "resolution_submitted":
        if latest is not None and latest["notes"] == notes:
            return {
                "issueId": issue_id,
                "resolutionId": latest["id"],
                "status": "resolution_submitted",
                "notes": notes,
                "idempotent": True,
            }
        raise conflict("resolution_already_submitted", "A resolution is already awaiting reporter confirmation.")
    if issue["status"] != "in_progress" and not actor.is_admin:
        raise conflict("resolution_invalid_state", "Resolution submissions require an in-progress issue.")

    result = await session.execute(
        text(
            """
            insert into public.issue_resolutions (
                issue_id,
                submitted_by,
                notes
            )
            values (
                :issue_id,
                :submitted_by,
                :notes
            )
            returning id, submitted_at
            """
        ),
        {
            "issue_id": str(issue_id),
            "submitted_by": str(actor.user_id),
            "notes": notes,
        },
    )
    resolution = result.mappings().one()

    await session.execute(
        text(
            """
            update public.issues
            set status = 'resolution_submitted'
            where id = :issue_id
            """
        ),
        {"issue_id": str(issue_id)},
    )
    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        "resolution_submitted",
        notes,
        metadata={"resolutionId": str(resolution["id"])},
    )
    await create_in_app_notification(
        session,
        issue["reporter_id"],
        "resolution_submitted",
        "Resolution submitted",
        f"The department marked {issue['title']} as fixed and requested your confirmation.",
        deep_link=f"/issues/{issue_id}",
        payload={"issueId": str(issue_id), "resolutionId": str(resolution["id"])},
    )
    await create_in_app_notification(
        session,
        issue["reporter_id"],
        "confirmation_required",
        "Your confirmation is required",
        "Please confirm whether the submitted resolution actually fixed the issue.",
        deep_link=f"/issues/{issue_id}",
        payload={"issueId": str(issue_id), "resolutionId": str(resolution["id"])},
    )
    await create_audit_log(
        session,
        actor.user_id,
        "resolution",
        resolution["id"],
        "created",
        new_values={"issueId": str(issue_id)},
    )
    if auto_commit:
        await session.commit()
    return {
        "issueId": issue_id,
        "resolutionId": resolution["id"],
        "status": "resolution_submitted",
        "notes": notes,
        "submittedAt": resolution["submitted_at"],
        "idempotent": False,
    }


async def create_issue_confirmation(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    resolution_id: UUID,
    decision: str,
    feedback: str | None,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    if issue["reporter_id"] != actor.user_id:
        raise forbidden("confirmation_forbidden", "Only the original reporter can confirm a resolution.")

    resolution = await _get_resolution_record(session, resolution_id)
    if resolution["issue_id"] != issue_id:
        raise bad_request("resolution_issue_mismatch", "Resolution does not belong to this issue.")

    existing_result = await session.execute(
        text(
            """
            select id, decision::text as decision, feedback, created_at
            from public.issue_confirmations
            where resolution_id = :resolution_id
              and reviewer_user_id = :reviewer_user_id
            """
        ),
        {
            "resolution_id": str(resolution_id),
            "reviewer_user_id": str(actor.user_id),
        },
    )
    existing = existing_result.mappings().first()
    if existing is not None:
        if existing["decision"] == decision and existing["feedback"] == feedback:
            return {
                "issueId": issue_id,
                "resolutionId": resolution_id,
                "confirmationId": existing["id"],
                "decision": decision,
                "status": issue["status"],
                "idempotent": True,
            }
        raise conflict("confirmation_already_exists", "A confirmation already exists for this resolution.")
    if issue["status"] != "resolution_submitted":
        raise conflict("confirmation_invalid_state", "Only resolution-submitted issues can be confirmed.")

    result = await session.execute(
        text(
            """
            insert into public.issue_confirmations (
                issue_id,
                resolution_id,
                reviewer_user_id,
                decision,
                feedback
            )
            values (
                :issue_id,
                :resolution_id,
                :reviewer_user_id,
                cast(:decision as public.resolution_decision),
                :feedback
            )
            returning id, created_at
            """
        ),
        {
            "issue_id": str(issue_id),
            "resolution_id": str(resolution_id),
            "reviewer_user_id": str(actor.user_id),
            "decision": decision,
            "feedback": feedback,
        },
    )
    confirmation = result.mappings().one()

    if decision == "fixed":
        next_status = "resolved"
        next_community_state = "closed"
        update_message = feedback or "Reporter confirmed the issue was fixed."
    elif decision == "partially_fixed":
        next_status = "reopened"
        next_community_state = "verified"
        update_message = feedback or "Reporter marked the issue as only partially fixed, so it was reopened."
    else:
        next_status = "reopened"
        next_community_state = "disputed"
        update_message = feedback or "Reporter marked the issue as not fixed, so it was reopened."

    await session.execute(
        text(
            """
            update public.issues
            set
                status = cast(:status as public.issue_status),
                community_state = cast(:community_state as public.community_state),
                resolved_at = case when :status = 'resolved' then now() else null end,
                closed_at = case when :status = 'resolved' then now() else null end
            where id = :issue_id
            """
        ),
        {
            "issue_id": str(issue_id),
            "status": next_status,
            "community_state": next_community_state,
        },
    )
    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        next_status,
        update_message,
        metadata={"resolutionId": str(resolution_id), "decision": decision},
    )
    if issue["current_department_id"] is not None:
        if next_status == "resolved":
            await create_department_notifications(
                session,
                issue["current_department_id"],
                "issue_resolved",
                "Issue confirmed resolved",
                f"The reporter confirmed resolution for {issue['title']}.",
                deep_link=f"/issues/{issue_id}",
                payload={"issueId": str(issue_id), "resolutionId": str(resolution_id)},
            )
        else:
            await create_department_notifications(
                session,
                issue["current_department_id"],
                "issue_reopened",
                "Issue reopened after review",
                f"The reporter requested more work on {issue['title']}.",
                deep_link=f"/issues/{issue_id}",
                payload={"issueId": str(issue_id), "resolutionId": str(resolution_id), "decision": decision},
            )
    await create_audit_log(
        session,
        actor.user_id,
        "issue",
        issue_id,
        "confirmation_created",
        new_values={"resolutionId": str(resolution_id), "decision": decision},
    )
    await session.commit()
    return {
        "issueId": issue_id,
        "resolutionId": resolution_id,
        "confirmationId": confirmation["id"],
        "decision": decision,
        "status": next_status,
        "createdAt": confirmation["created_at"],
        "idempotent": False,
    }


async def create_issue_rating(
    session: AsyncSession,
    actor: ActorContext,
    issue_id: UUID,
    resolution_id: UUID,
    rating: int,
    feedback: str | None,
) -> dict:
    issue = await _get_issue_record(session, issue_id)
    _assert_issue_visible(actor, issue)
    if issue["reporter_id"] != actor.user_id:
        raise forbidden("rating_forbidden", "Only the original reporter can submit a rating.")
    if issue["status"] != "resolved":
        raise conflict("rating_invalid_state", "Ratings can only be submitted after the issue is resolved.")

    resolution = await _get_resolution_record(session, resolution_id)
    if resolution["issue_id"] != issue_id:
        raise bad_request("resolution_issue_mismatch", "Resolution does not belong to this issue.")

    confirmation_result = await session.execute(
        text(
            """
            select id
            from public.issue_confirmations
            where resolution_id = :resolution_id
              and reviewer_user_id = :reviewer_user_id
              and decision = 'fixed'
            """
        ),
        {
            "resolution_id": str(resolution_id),
            "reviewer_user_id": str(actor.user_id),
        },
    )
    confirmation = confirmation_result.mappings().first()
    if confirmation is None:
        raise conflict("fixed_confirmation_required", "Submit a fixed confirmation before rating the resolution.")

    existing_result = await session.execute(
        text(
            """
            select id, rating, feedback, created_at
            from public.issue_ratings
            where resolution_id = :resolution_id
              and user_id = :user_id
            """
        ),
        {
            "resolution_id": str(resolution_id),
            "user_id": str(actor.user_id),
        },
    )
    existing = existing_result.mappings().first()
    if existing is not None:
        if existing["rating"] == rating and existing["feedback"] == feedback:
            return {
                "issueId": issue_id,
                "resolutionId": resolution_id,
                "ratingId": existing["id"],
                "rating": rating,
                "idempotent": True,
            }
        raise conflict("rating_already_exists", "A rating already exists for this resolution.")

    result = await session.execute(
        text(
            """
            insert into public.issue_ratings (
                issue_id,
                resolution_id,
                user_id,
                rating,
                feedback
            )
            values (
                :issue_id,
                :resolution_id,
                :user_id,
                :rating,
                :feedback
            )
            returning id, created_at
            """
        ),
        {
            "issue_id": str(issue_id),
            "resolution_id": str(resolution_id),
            "user_id": str(actor.user_id),
            "rating": rating,
            "feedback": feedback,
        },
    )
    rating_row = result.mappings().one()
    await create_audit_log(
        session,
        actor.user_id,
        "issue",
        issue_id,
        "rating_created",
        new_values={"resolutionId": str(resolution_id), "rating": rating},
    )
    await session.commit()
    return {
        "issueId": issue_id,
        "resolutionId": resolution_id,
        "ratingId": rating_row["id"],
        "rating": rating,
        "feedback": feedback,
        "createdAt": rating_row["created_at"],
        "idempotent": False,
    }
