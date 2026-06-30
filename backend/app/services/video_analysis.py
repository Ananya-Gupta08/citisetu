from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
from uuid import UUID

from app.services.ai_triage import MediaAttachment, analyze_issue_submission


@dataclass(slots=True)
class VideoAnalysisResult:
    summary: str
    frames_sampled: int
    confidence: float
    is_emergency_candidate: bool
    detected_category_slug: str | None
    detected_issue_type_slug: str | None
    visual_signals: tuple[str, ...]
    provider: str
    model: str
    input_mode: str


async def analyze_video_context(
    *,
    title: str,
    description: str,
    address_text: str | None,
    media_id: UUID,
    storage_bucket: str,
    storage_path: str,
    mime_type: str,
    size_bytes: int,
    public_url: str,
    allowed_categories: Sequence[dict[str, object]],
    allowed_issue_types: Sequence[dict[str, object]],
) -> VideoAnalysisResult:
    analysis = await analyze_issue_submission(
        title=title,
        description=description,
        address_text=address_text,
        media=[
            MediaAttachment(
                media_id=media_id,
                media_type="video",
                storage_bucket=storage_bucket,
                storage_path=storage_path,
                mime_type=mime_type,
                size_bytes=size_bytes,
                public_url=public_url,
            )
        ],
        allowed_categories=allowed_categories,
        allowed_issue_types=allowed_issue_types,
    )
    return VideoAnalysisResult(
        summary=analysis.summary,
        frames_sampled=max(1, len(analysis.media_findings) or len(analysis.visual_signals) or 1),
        confidence=analysis.confidence,
        is_emergency_candidate=analysis.is_emergency_candidate,
        detected_category_slug=analysis.category_slug,
        detected_issue_type_slug=analysis.issue_type_slug,
        visual_signals=analysis.visual_signals,
        provider=analysis.provider,
        model=analysis.model,
        input_mode=analysis.input_mode,
    )
