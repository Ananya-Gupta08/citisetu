from typing import Generic, TypeVar

from fastapi import Request
from pydantic import BaseModel

T = TypeVar("T")


class ResponseMeta(BaseModel):
    requestId: str | None
    nextCursor: str | None = None


class SuccessEnvelope(BaseModel, Generic[T]):
    data: T
    meta: ResponseMeta


def envelope(data: T, request: Request | None = None, next_cursor: str | None = None) -> dict[str, object]:
    request_id = getattr(request.state, "request_id", None) if request else None
    return {
        "data": data,
        "meta": {
            "requestId": request_id,
            "nextCursor": next_cursor,
        },
    }

