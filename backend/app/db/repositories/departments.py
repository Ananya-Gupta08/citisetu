from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import forbidden, not_found
from app.db.repositories.auth import ActorContext


def _format_dashboard_issue(row: dict[str, Any]) -> dict:
    return {
        "id": row["id"],
        "publicId": row["public_id"],
        "title": row["title"],
        "status": row["status"],
        "severity": row["severity"],
        "priorityScore": float(row["priority_score"]),
        "isEmergency": row["is_emergency"],
        "verificationCount": row["verification_count"],
        "supportCount": row["support_count"],
        "evidenceCount": row["evidence_count"],
        "reporter": {
            "id": row["reporter_id"],
            "fullName": row["reporter_name"],
        },
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


async def get_department_dashboard(
    session: AsyncSession,
    actor: ActorContext,
    department_id: UUID,
) -> dict:
    if not actor.is_admin and not actor.is_department_member(department_id):
        raise forbidden("department_scope_forbidden", "You cannot access another department's dashboard.")

    department_result = await session.execute(
        text(
            """
            select d.id, d.city_id, d.name, c.name as city_name
            from public.departments d
            join public.cities c on c.id = d.city_id
            where d.id = :department_id
            """
        ),
        {"department_id": str(department_id)},
    )
    department = department_result.mappings().first()
    if department is None:
        raise not_found("department_not_found", "Department not found.")

    metrics_result = await session.execute(
        text(
            """
            with active_issues as (
                select *
                from public.issues
                where current_department_id = :department_id
                  and archived_at is null
            ),
            issue_sla as (
                select
                    i.id,
                    extract(epoch from (now() - i.submitted_at)) / 3600.0 as age_hours,
                    sp.warning_hours,
                    sp.escalation_hours
                from active_issues i
                left join public.sla_policies sp
                  on sp.department_id = i.current_department_id
                 and sp.city_id = i.city_id
                 and sp.severity = i.severity
                 and sp.is_active
                where i.status in ('submitted', 'triaged', 'assigned', 'in_progress', 'resolution_submitted', 'reopened')
            )
            select
                count(*) filter (where status = 'submitted') as submitted_count,
                count(*) filter (where status = 'triaged') as triaged_count,
                count(*) filter (where status = 'assigned') as assigned_count,
                count(*) filter (where status = 'in_progress') as in_progress_count,
                count(*) filter (where status = 'resolution_submitted') as resolution_submitted_count,
                count(*) filter (where status = 'reopened') as reopened_count,
                count(*) filter (where status in ('submitted', 'triaged', 'assigned', 'in_progress', 'resolution_submitted', 'reopened')) as active_total,
                count(*) filter (where status = 'resolved') as resolved_count,
                count(*) filter (where is_emergency and status not in ('resolved', 'cancelled', 'archived')) as open_emergency_count,
                coalesce(avg(extract(epoch from (now() - submitted_at)) / 3600.0), 0)::numeric(10, 2) as avg_age_hours,
                (
                    select count(*)
                    from issue_sla
                    where warning_hours is not null
                      and age_hours >= warning_hours
                      and (escalation_hours is null or age_hours < escalation_hours)
                ) as sla_warning_count,
                (
                    select count(*)
                    from issue_sla
                    where escalation_hours is not null
                      and age_hours >= escalation_hours
                ) as sla_breached_count,
                max(updated_at) as last_issue_updated_at
            from active_issues
            """
        ),
        {"department_id": str(department_id)},
    )
    metrics = metrics_result.mappings().one()

    issues_result = await session.execute(
        text(
            """
            select
                i.id,
                i.public_id,
                i.title,
                i.status::text as status,
                i.severity::text as severity,
                i.priority_score,
                i.is_emergency,
                i.verification_count,
                i.support_count,
                i.evidence_count,
                i.created_at,
                i.updated_at,
                p.id as reporter_id,
                p.full_name as reporter_name
            from public.issues i
            join public.profiles p on p.id = i.reporter_id
            where i.current_department_id = :department_id
              and i.archived_at is null
              and i.status in ('submitted', 'triaged', 'assigned', 'in_progress', 'resolution_submitted', 'reopened')
            order by i.is_emergency desc, i.priority_score desc, i.created_at desc
            limit 5
            """
        ),
        {"department_id": str(department_id)},
    )

    return {
        "department": {
            "id": department["id"],
            "name": department["name"],
            "cityId": department["city_id"],
            "cityName": department["city_name"],
        },
        "queueTotals": {
            "submitted": metrics["submitted_count"],
            "triaged": metrics["triaged_count"],
            "assigned": metrics["assigned_count"],
            "inProgress": metrics["in_progress_count"],
            "resolutionSubmitted": metrics["resolution_submitted_count"],
            "reopened": metrics["reopened_count"],
            "activeTotal": metrics["active_total"],
            "resolved": metrics["resolved_count"],
        },
        "openEmergencies": metrics["open_emergency_count"],
        "sla": {
            "warningCount": metrics["sla_warning_count"],
            "breachedCount": metrics["sla_breached_count"],
        },
        "avgAgeHours": float(metrics["avg_age_hours"] or 0),
        "highPriorityIssues": [_format_dashboard_issue(dict(row)) for row in issues_result.mappings().all()],
        "lastIssueUpdatedAt": metrics["last_issue_updated_at"],
    }
