from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ReopenIssueRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class VerificationRequest(BaseModel):
    decision: Literal["verified", "rejected"]
    notes: str | None = None


class CommentCreateRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    parentCommentId: UUID | None = None


class AssignmentRequest(BaseModel):
    officerUserId: UUID | None = None
    assignmentReason: str | None = None


class TransferRequest(BaseModel):
    toDepartmentId: UUID
    reason: str = Field(min_length=1, max_length=2000)


class StatusUpdateRequest(BaseModel):
    status: Literal[
        "submitted",
        "triaged",
        "assigned",
        "in_progress",
        "resolution_submitted",
        "resolved",
        "reopened",
        "cancelled",
        "archived",
    ]
    message: str | None = None


class ResolutionCreateRequest(BaseModel):
    notes: str = Field(min_length=1, max_length=2000)


class ConfirmationCreateRequest(BaseModel):
    resolutionId: UUID
    decision: Literal["fixed", "partially_fixed", "not_fixed"]
    feedback: str | None = None


class RatingCreateRequest(BaseModel):
    resolutionId: UUID
    rating: int = Field(ge=1, le=5)
    feedback: str | None = None

