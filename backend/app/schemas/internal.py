from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class AIIssueTriageCallbackRequest(BaseModel):
    reportSessionId: UUID
    provider: str = Field(default="gemini", min_length=1, max_length=100)
    model: str = Field(default="gemini-2.5-flash", min_length=1, max_length=150)
    inputMode: str = Field(default="multimodal", min_length=1, max_length=50)
    predictedCategorySlug: str | None = None
    predictedIssueTypeSlug: str | None = None
    predictedSeverity: Literal["low", "medium", "high", "critical"] | None = None
    confidence: float = Field(ge=0, le=100)
    isEmergencyCandidate: bool = False
    emergencyType: Literal[
        "fire",
        "live_electric_wire",
        "gas_leakage",
        "road_collapse",
        "major_sewage_burst",
        "building_collapse",
        "flooding",
        "life_threatening_other",
    ] | None = None
    emergencyConfidence: float | None = Field(default=None, ge=0, le=100)
    summary: str | None = None
    rawResponse: dict[str, object] = Field(default_factory=dict)
    enqueueDuplicateDetection: bool = True


class AnalyzeReportSessionJobRequest(BaseModel):
    reportSessionId: UUID | None = None
    reporterUserId: UUID | None = None


class VideoAnalysisJobRequest(BaseModel):
    reportSessionId: UUID | None = None
    mediaId: UUID | None = None


class DuplicateDetectionJobRequest(BaseModel):
    reportSessionId: UUID | None = None


class PriorityRecalculationJobRequest(BaseModel):
    issueId: UUID | None = None
    overrideReason: str | None = None


class NotificationProcessingJobRequest(BaseModel):
    limit: int = Field(default=50, ge=1, le=500)


class AnalyticsRefreshJobRequest(BaseModel):
    force: bool = False
