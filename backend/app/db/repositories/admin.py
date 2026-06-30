from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


ACTIVE_STATUSES = ("submitted", "triaged", "assigned", "in_progress", "resolution_submitted", "reopened")


async def get_admin_summary(
    session: AsyncSession,
    *,
    city_id: UUID | None = None,
) -> dict:
    filters = ["i.archived_at is null"]
    params: dict[str, Any] = {}
    if city_id is not None:
        filters.append("i.city_id = :city_id")
        params["city_id"] = str(city_id)

    summary_result = await session.execute(
        text(
            f"""
            select
                count(*) as total_issues,
                count(*) filter (where i.status in {ACTIVE_STATUSES}) as active_issues,
                count(*) filter (where i.status = 'resolved') as resolved_issues,
                count(*) filter (where i.is_emergency and i.status not in ('resolved', 'cancelled', 'archived')) as open_emergencies,
                coalesce(avg(i.priority_score), 0)::numeric(10, 2) as avg_priority_score,
                max(i.updated_at) as last_issue_updated_at
            from public.issues i
            where {' and '.join(filters)}
            """
        ),
        params,
    )
    summary = summary_result.mappings().one()

    status_result = await session.execute(
        text(
            f"""
            select
                i.status::text as status,
                count(*) as issue_count
            from public.issues i
            where {' and '.join(filters)}
            group by i.status
            order by issue_count desc, status asc
            """
        ),
        params,
    )

    severity_result = await session.execute(
        text(
            f"""
            select
                coalesce(i.severity::text, 'unclassified') as severity,
                count(*) as issue_count
            from public.issues i
            where {' and '.join(filters)}
            group by coalesce(i.severity::text, 'unclassified')
            order by issue_count desc, severity asc
            """
        ),
        params,
    )

    department_params = dict(params)
    department_filters = ["1 = 1"]
    if city_id is not None:
        department_filters.append("mdp.city_id = :city_id")
    department_result = await session.execute(
        text(
            f"""
            select
                mdp.department_id,
                mdp.city_id,
                c.name as city_name,
                mdp.department_name,
                mdp.total_issues,
                mdp.active_issues,
                mdp.in_progress_issues,
                mdp.resolved_issues,
                mdp.open_emergency_issues,
                mdp.avg_age_hours,
                mdp.avg_rating,
                mdp.last_issue_updated_at
            from backend_private.mv_department_performance mdp
            join public.cities c on c.id = mdp.city_id
            where {' and '.join(department_filters)}
            order by mdp.open_emergency_issues desc, mdp.active_issues desc, mdp.department_name asc
            limit 5
            """
        ),
        department_params,
    )

    pending_notifications_result = await session.execute(
        text(
            """
            select count(*) as pending_count
            from public.notification_outbox no
            left join public.issues i
              on no.aggregate_type = 'issue'
             and i.id = no.aggregate_id
            where no.status = 'pending'
              and (:city_id is null or i.city_id = :city_id)
            """
        ),
        {"city_id": str(city_id) if city_id else None},
    )
    open_escalations_result = await session.execute(
        text(
            """
            select count(*) as open_count
            from public.issue_escalations ie
            join public.issues i on i.id = ie.issue_id
            where ie.resolved_at is null
              and (:city_id is null or i.city_id = :city_id)
            """
        ),
        {"city_id": str(city_id) if city_id else None},
    )

    return {
        "scope": {"cityId": city_id},
        "totals": {
            "totalIssues": summary["total_issues"],
            "activeIssues": summary["active_issues"],
            "resolvedIssues": summary["resolved_issues"],
            "openEmergencies": summary["open_emergencies"],
            "pendingNotifications": pending_notifications_result.scalar_one(),
            "openEscalations": open_escalations_result.scalar_one(),
            "avgPriorityScore": float(summary["avg_priority_score"] or 0),
            "lastIssueUpdatedAt": summary["last_issue_updated_at"],
        },
        "statusBreakdown": [
            {"status": row["status"], "issueCount": row["issue_count"]}
            for row in status_result.mappings().all()
        ],
        "severityBreakdown": [
            {"severity": row["severity"], "issueCount": row["issue_count"]}
            for row in severity_result.mappings().all()
        ],
        "topDepartments": [
            {
                "departmentId": row["department_id"],
                "departmentName": row["department_name"],
                "cityId": row["city_id"],
                "cityName": row["city_name"],
                "totalIssues": row["total_issues"],
                "activeIssues": row["active_issues"],
                "inProgressIssues": row["in_progress_issues"],
                "resolvedIssues": row["resolved_issues"],
                "openEmergencyIssues": row["open_emergency_issues"],
                "avgAgeHours": float(row["avg_age_hours"] or 0),
                "avgRating": float(row["avg_rating"] or 0),
                "lastIssueUpdatedAt": row["last_issue_updated_at"],
            }
            for row in department_result.mappings().all()
        ],
    }


async def get_admin_heatmap(
    session: AsyncSession,
    *,
    city_id: UUID | None = None,
    department_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    is_emergency: bool | None = None,
    limit: int = 500,
) -> list[dict]:
    filters = ["1 = 1"]
    params: dict[str, Any] = {"limit": max(1, min(limit, 2000))}
    if city_id is not None:
        filters.append("h.city_id = :city_id")
        params["city_id"] = str(city_id)
    if department_id is not None:
        filters.append("h.department_id = :department_id")
        params["department_id"] = str(department_id)
    if date_from is not None:
        filters.append("h.activity_date >= :date_from")
        params["date_from"] = date_from
    if date_to is not None:
        filters.append("h.activity_date <= :date_to")
        params["date_to"] = date_to
    if is_emergency is not None:
        filters.append("h.is_emergency = :is_emergency")
        params["is_emergency"] = is_emergency

    result = await session.execute(
        text(
            f"""
            select
                h.activity_date,
                h.city_id,
                c.name as city_name,
                h.department_id,
                d.name as department_name,
                h.category_id,
                ic.name as category_name,
                h.issue_type_id,
                it.name as issue_type_name,
                h.is_emergency,
                h.latitude_bucket,
                h.longitude_bucket,
                h.issue_count
            from backend_private.mv_issue_heatmap_daily h
            join public.cities c on c.id = h.city_id
            left join public.departments d on d.id = h.department_id
            left join public.issue_categories ic on ic.id = h.category_id
            left join public.issue_types it on it.id = h.issue_type_id
            where {' and '.join(filters)}
            order by h.activity_date desc, h.issue_count desc
            limit :limit
            """
        ),
        params,
    )
    return [
        {
            "activityDate": row["activity_date"],
            "city": {"id": row["city_id"], "name": row["city_name"]},
            "department": {
                "id": row["department_id"],
                "name": row["department_name"],
            }
            if row["department_id"]
            else None,
            "category": {
                "id": row["category_id"],
                "name": row["category_name"],
            }
            if row["category_id"]
            else None,
            "issueType": {
                "id": row["issue_type_id"],
                "name": row["issue_type_name"],
            }
            if row["issue_type_id"]
            else None,
            "isEmergency": row["is_emergency"],
            "latitudeBucket": float(row["latitude_bucket"]),
            "longitudeBucket": float(row["longitude_bucket"]),
            "issueCount": row["issue_count"],
        }
        for row in result.mappings().all()
    ]


async def get_admin_funnel(
    session: AsyncSession,
    *,
    city_id: UUID | None = None,
) -> list[dict]:
    result = await session.execute(
        text(
            """
            select
                f.city_id,
                c.name as city_name,
                f.status::text as status,
                f.issue_count
            from backend_private.mv_resolution_funnel f
            join public.cities c on c.id = f.city_id
            where (:city_id is null or f.city_id = :city_id)
            order by c.name asc, f.issue_count desc, f.status asc
            """
        ),
        {"city_id": str(city_id) if city_id else None},
    )
    return [
        {
            "city": {"id": row["city_id"], "name": row["city_name"]},
            "status": row["status"],
            "issueCount": row["issue_count"],
        }
        for row in result.mappings().all()
    ]


async def get_department_performance(
    session: AsyncSession,
    *,
    city_id: UUID | None = None,
    limit: int = 100,
) -> list[dict]:
    result = await session.execute(
        text(
            """
            select
                mdp.department_id,
                mdp.city_id,
                c.name as city_name,
                mdp.department_name,
                mdp.total_issues,
                mdp.active_issues,
                mdp.in_progress_issues,
                mdp.resolved_issues,
                mdp.open_emergency_issues,
                mdp.avg_age_hours,
                mdp.avg_rating,
                mdp.last_issue_updated_at
            from backend_private.mv_department_performance mdp
            join public.cities c on c.id = mdp.city_id
            where (:city_id is null or mdp.city_id = :city_id)
            order by mdp.open_emergency_issues desc, mdp.active_issues desc, mdp.department_name asc
            limit :limit
            """
        ),
        {
            "city_id": str(city_id) if city_id else None,
            "limit": max(1, min(limit, 250)),
        },
    )
    return [
        {
            "departmentId": row["department_id"],
            "departmentName": row["department_name"],
            "city": {"id": row["city_id"], "name": row["city_name"]},
            "totalIssues": row["total_issues"],
            "activeIssues": row["active_issues"],
            "inProgressIssues": row["in_progress_issues"],
            "resolvedIssues": row["resolved_issues"],
            "openEmergencyIssues": row["open_emergency_issues"],
            "avgAgeHours": float(row["avg_age_hours"] or 0),
            "avgRating": float(row["avg_rating"] or 0),
            "lastIssueUpdatedAt": row["last_issue_updated_at"],
        }
        for row in result.mappings().all()
    ]


async def list_issue_escalations(
    session: AsyncSession,
    *,
    city_id: UUID | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[dict]:
    result = await session.execute(
        text(
            """
            select
                ie.id,
                ie.issue_id,
                i.public_id,
                i.title,
                i.city_id,
                c.name as city_name,
                i.current_department_id as department_id,
                d.name as department_name,
                ie.from_role::text as from_role,
                ie.to_role::text as to_role,
                ie.reason,
                ie.status,
                ie.created_at,
                ie.resolved_at
            from public.issue_escalations ie
            join public.issues i on i.id = ie.issue_id
            join public.cities c on c.id = i.city_id
            left join public.departments d on d.id = i.current_department_id
            where (:city_id is null or i.city_id = :city_id)
              and (:status is null or ie.status = :status)
            order by ie.resolved_at asc nulls first, ie.created_at desc
            limit :limit
            """
        ),
        {
            "city_id": str(city_id) if city_id else None,
            "status": status,
            "limit": max(1, min(limit, 250)),
        },
    )
    return [
        {
            "id": row["id"],
            "issue": {
                "id": row["issue_id"],
                "publicId": row["public_id"],
                "title": row["title"],
            },
            "city": {"id": row["city_id"], "name": row["city_name"]},
            "department": {
                "id": row["department_id"],
                "name": row["department_name"],
            }
            if row["department_id"]
            else None,
            "fromRole": row["from_role"],
            "toRole": row["to_role"],
            "reason": row["reason"],
            "status": row["status"],
            "createdAt": row["created_at"],
            "resolvedAt": row["resolved_at"],
        }
        for row in result.mappings().all()
    ]


async def list_audit_logs(
    session: AsyncSession,
    *,
    entity_type: str | None = None,
    entity_id: UUID | None = None,
    actor_user_id: UUID | None = None,
    limit: int = 100,
) -> list[dict]:
    result = await session.execute(
        text(
            """
            select
                al.id,
                al.actor_user_id,
                p.full_name as actor_name,
                al.entity_type::text as entity_type,
                al.entity_id,
                al.action,
                al.old_values,
                al.new_values,
                al.ip_address,
                al.user_agent,
                al.created_at
            from public.audit_logs al
            left join public.profiles p on p.id = al.actor_user_id
            where (:entity_type is null or al.entity_type::text = :entity_type)
              and (:entity_id is null or al.entity_id = :entity_id)
              and (:actor_user_id is null or al.actor_user_id = :actor_user_id)
            order by al.created_at desc, al.id desc
            limit :limit
            """
        ),
        {
            "entity_type": entity_type,
            "entity_id": str(entity_id) if entity_id else None,
            "actor_user_id": str(actor_user_id) if actor_user_id else None,
            "limit": max(1, min(limit, 250)),
        },
    )
    return [
        {
            "id": row["id"],
            "actor": {
                "userId": row["actor_user_id"],
                "fullName": row["actor_name"],
            }
            if row["actor_user_id"]
            else None,
            "entityType": row["entity_type"],
            "entityId": row["entity_id"],
            "action": row["action"],
            "oldValues": row["old_values"],
            "newValues": row["new_values"],
            "ipAddress": row["ip_address"],
            "userAgent": row["user_agent"],
            "createdAt": row["created_at"],
        }
        for row in result.mappings().all()
    ]
