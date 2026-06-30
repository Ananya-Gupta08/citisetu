from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.db.repositories.audit import create_audit_log
from app.db.repositories.auth import ActorContext


async def create_in_app_notification(
    session: AsyncSession,
    user_id: UUID,
    event_type: str,
    title: str,
    message: str,
    *,
    deep_link: str | None = None,
    payload: dict[str, Any] | None = None,
) -> UUID:
    result = await session.execute(
        text(
            """
            insert into public.notifications (
                user_id,
                event_type,
                title,
                message,
                channel,
                status,
                deep_link,
                payload
            )
            values (
                :user_id,
                :event_type,
                :title,
                :message,
                'in_app',
                'sent',
                :deep_link,
                cast(:payload as jsonb)
            )
            returning id
            """
        ),
        {
            "user_id": str(user_id),
            "event_type": event_type,
            "title": title,
            "message": message,
            "deep_link": deep_link,
            "payload": json.dumps(payload or {}),
        },
    )
    return result.scalar_one()


async def create_department_notifications(
    session: AsyncSession,
    department_id: UUID,
    event_type: str,
    title: str,
    message: str,
    *,
    deep_link: str | None = None,
    payload: dict[str, Any] | None = None,
    exclude_user_id: UUID | None = None,
) -> int:
    result = await session.execute(
        text(
            """
            insert into public.notifications (
                user_id,
                event_type,
                title,
                message,
                channel,
                status,
                deep_link,
                payload
            )
            select
                dm.user_id,
                :event_type,
                :title,
                :message,
                'in_app',
                'sent',
                :deep_link,
                cast(:payload as jsonb)
            from public.department_memberships dm
            where dm.department_id = :department_id
              and dm.is_active
              and (:exclude_user_id is null or dm.user_id <> :exclude_user_id)
            returning id
            """
        ),
        {
            "department_id": str(department_id),
            "event_type": event_type,
            "title": title,
            "message": message,
            "deep_link": deep_link,
            "payload": json.dumps(payload or {}),
            "exclude_user_id": str(exclude_user_id) if exclude_user_id else None,
        },
    )
    return len(result.mappings().all())


async def list_notifications(
    session: AsyncSession,
    actor: ActorContext,
    *,
    limit: int = 50,
) -> list[dict]:
    result = await session.execute(
        text(
            """
            select
                id,
                event_type,
                title,
                message,
                channel::text as channel,
                status::text as status,
                deep_link,
                payload,
                read_at,
                created_at
            from public.notifications
            where user_id = :user_id
            order by created_at desc
            limit :limit
            """
        ),
        {
            "user_id": str(actor.user_id),
            "limit": max(1, min(limit, 100)),
        },
    )
    return [
        {
            "id": row["id"],
            "eventType": row["event_type"],
            "title": row["title"],
            "message": row["message"],
            "channel": row["channel"],
            "status": row["status"],
            "deepLink": row["deep_link"],
            "payload": row["payload"],
            "readAt": row["read_at"],
            "createdAt": row["created_at"],
        }
        for row in result.mappings().all()
    ]


async def mark_notification_read(
    session: AsyncSession,
    actor: ActorContext,
    notification_id: UUID,
) -> dict:
    existing_result = await session.execute(
        text(
            """
            select id, read_at
            from public.notifications
            where id = :notification_id
              and user_id = :user_id
            """
        ),
        {
            "notification_id": str(notification_id),
            "user_id": str(actor.user_id),
        },
    )
    existing = existing_result.mappings().first()
    if existing is None:
        raise not_found("notification_not_found", "Notification not found.")

    if existing["read_at"] is None:
        now = datetime.now(tz=UTC)
        await session.execute(
            text(
                """
                update public.notifications
                set
                    status = 'read',
                    read_at = :read_at
                where id = :notification_id
                """
            ),
            {
                "notification_id": str(notification_id),
                "read_at": now,
            },
        )
        await create_audit_log(session, actor.user_id, "notification", notification_id, "read")
        await session.commit()
        return {
            "notificationId": notification_id,
            "readAt": now,
            "idempotent": False,
        }

    return {
        "notificationId": notification_id,
        "readAt": existing["read_at"],
        "idempotent": True,
    }


async def mark_all_notifications_read(session: AsyncSession, actor: ActorContext) -> dict:
    now = datetime.now(tz=UTC)
    result = await session.execute(
        text(
            """
            update public.notifications
            set
                status = 'read',
                read_at = :read_at
            where user_id = :user_id
              and read_at is null
            returning id
            """
        ),
        {
            "user_id": str(actor.user_id),
            "read_at": now,
        },
    )
    updated_count = len(result.mappings().all())
    await session.commit()
    return {
        "updatedCount": updated_count,
        "readAt": now if updated_count else None,
    }
