from datetime import datetime

from pydantic import BaseModel, Field


class ChallengeAdminCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    slug: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=2000)
    startAt: datetime
    endAt: datetime
    rewardPoints: int = Field(ge=0)
    rules: dict[str, object] = Field(default_factory=dict)


class ChallengeAdminUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    status: str | None = None
    startAt: datetime | None = None
    endAt: datetime | None = None
    rewardPoints: int | None = Field(default=None, ge=0)
    rules: dict[str, object] | None = None
