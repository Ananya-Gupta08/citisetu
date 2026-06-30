import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def create_audit_log(
    session: AsyncSession,
    actor_user_id: UUID | None,
    entity_type: str,
    entity_id: UUID,
    action: str,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
) -> None:
    await session.execute(
        text(
            """
            insert into public.audit_logs (
                actor_user_id,
                entity_type,
                entity_id,
                action,
                old_values,
                new_values
            )
            values (
                :actor_user_id,
                cast(:entity_type as public.audit_entity_type),
                :entity_id,
                :action,
                cast(:old_values as jsonb),
                cast(:new_values as jsonb)
            )
            """
        ),
        {
            "actor_user_id": str(actor_user_id) if actor_user_id else None,
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "action": action,
            "old_values": json.dumps(old_values or {}),
            "new_values": json.dumps(new_values or {}),
        },
    )
