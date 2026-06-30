from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


SEVERITY_COMPONENTS = {
    "low": 12.0,
    "medium": 28.0,
    "high": 52.0,
    "critical": 80.0,
}


async def recalculate_issue_priority(
    session: AsyncSession,
    issue_id: UUID,
    override_reason: str | None = None,
) -> float:
    issue_result = await session.execute(
        text(
            """
            select
                severity::text as severity,
                verification_count,
                support_count,
                is_emergency,
                submitted_at
            from public.issues
            where id = :issue_id
            """
        ),
        {"issue_id": str(issue_id)},
    )
    issue = issue_result.mappings().first()
    if issue is None:
        return 0.0

    severity_component = SEVERITY_COMPONENTS.get(issue["severity"] or "", 18.0)
    verification_component = min(float(issue["verification_count"]) * 6.0, 30.0)
    support_component = min(float(issue["support_count"]) * 2.5, 20.0)

    submitted_at = issue["submitted_at"]
    age_hours = 0.0
    if submitted_at is not None:
        age_hours = max((datetime.now(tz=UTC) - submitted_at).total_seconds() / 3600.0, 0.0)
    time_component = min(age_hours / 6.0, 20.0)

    if issue["is_emergency"]:
        total_score = 1000.0
        severity_component = max(severity_component, 100.0)
        time_component = 0.0
        emergency_override = True
    else:
        total_score = round(severity_component + verification_component + support_component + time_component, 2)
        emergency_override = False

    await session.execute(
        text(
            """
            update public.issues
            set
                severity_score = :severity_score,
                priority_score = :priority_score,
                priority_override_reason = :override_reason
            where id = :issue_id
            """
        ),
        {
            "issue_id": str(issue_id),
            "severity_score": severity_component,
            "priority_score": total_score,
            "override_reason": override_reason if emergency_override else None,
        },
    )
    await session.execute(
        text(
            """
            insert into public.issue_priority_snapshots (
                issue_id,
                severity_component,
                verification_component,
                support_component,
                time_component,
                is_emergency_override,
                override_reason,
                total_score
            )
            values (
                :issue_id,
                :severity_component,
                :verification_component,
                :support_component,
                :time_component,
                :is_emergency_override,
                :override_reason,
                :total_score
            )
            """
        ),
        {
            "issue_id": str(issue_id),
            "severity_component": severity_component,
            "verification_component": verification_component,
            "support_component": support_component,
            "time_component": time_component,
            "is_emergency_override": emergency_override,
            "override_reason": override_reason if emergency_override else None,
            "total_score": total_score,
        },
    )
    return total_score
