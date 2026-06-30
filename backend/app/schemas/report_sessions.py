from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CreateReportSessionRequest(BaseModel):
    title: str = Field(max_length=150)
    description: str = Field(max_length=2000)
    cityId: UUID
    localityId: UUID | None = None
    societyId: UUID | None = None
    addressText: str
    latitude: float
    longitude: float


class MediaUploadUrlRequest(BaseModel):
    fileName: str
    mimeType: str
    sizeBytes: int = Field(gt=0)


class MediaCompleteRequest(BaseModel):
    storageBucket: str
    storagePath: str
    mediaType: Literal["image", "video", "audio", "document"]
    mimeType: str
    sizeBytes: int = Field(ge=0)


class MergeActionRequest(BaseModel):
    targetIssueId: UUID
    action: Literal[
        "support_existing",
        "add_photos",
        "add_camera_angle",
        "add_evidence",
        "continue_new_issue",
    ]
    notes: str | None = None

