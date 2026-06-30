from __future__ import annotations

from datetime import UTC, datetime
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import bad_request, conflict, forbidden, not_found
from app.db.repositories.audit import create_audit_log
from app.db.repositories.auth import ActorContext
from app.db.repositories.master import get_issue_taxonomy_catalog
from app.services.ai_triage import MediaAttachment, analyze_issue_submission
from app.services.media import DEFAULT_STORAGE_BUCKET, build_issue_media_storage_url, build_report_session_storage_path, build_upload_url
from app.services.scoring import recalculate_issue_priority

DUPLICATE_SCORE_THRESHOLD = 70.0
DUPLICATE_QUERY_RADIUS_METERS = 300.0


async def _get_report_session_for_actor(session: AsyncSession, actor: ActorContext, report_session_id: UUID) -> dict:
    result = await session.execute(
        text(
            """
            select
                rs.*,
                st_y(rs.location::geometry) as latitude,
                st_x(rs.location::geometry) as longitude
            from public.issue_report_sessions rs
            where rs.id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    report_session = result.mappings().first()
    if report_session is None:
        raise not_found("report_session_not_found", "Report session not found.")
    if report_session["reporter_id"] != actor.user_id and not actor.is_admin:
        raise forbidden("report_session_forbidden", "You cannot access this report session.")
    return dict(report_session)


async def _get_report_session(session: AsyncSession, report_session_id: UUID) -> dict:
    result = await session.execute(
        text(
            """
            select
                rs.*,
                st_y(rs.location::geometry) as latitude,
                st_x(rs.location::geometry) as longitude
            from public.issue_report_sessions rs
            where rs.id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    report_session = result.mappings().first()
    if report_session is None:
        raise not_found("report_session_not_found", "Report session not found.")
    return dict(report_session)


async def _resolve_reference_ids(
    session: AsyncSession,
    category_slug: str | None,
    issue_type_slug: str | None,
) -> tuple[UUID | None, UUID | None]:
    category_id: UUID | None = None
    issue_type_id: UUID | None = None

    if category_slug:
        category_result = await session.execute(
            text("select id from public.issue_categories where slug = :slug"),
            {"slug": category_slug},
        )
        category_id = category_result.scalar_one_or_none()

    if issue_type_slug:
        issue_type_result = await session.execute(
            text("select id from public.issue_types where slug = :slug"),
            {"slug": issue_type_slug},
        )
        issue_type_id = issue_type_result.scalar_one_or_none()

    return category_id, issue_type_id


async def _resolve_department_id(
    session: AsyncSession,
    city_id: UUID,
    category_id: UUID | None,
    issue_type_id: UUID | None,
) -> UUID | None:
    if category_id is None:
        return None

    rule_result = await session.execute(
        text(
            """
            select department_id
            from public.routing_rules
            where city_id = :city_id
              and category_id = :category_id
              and is_active
              and (
                  issue_type_id = :issue_type_id
                  or issue_type_id is null
              )
            order by
                case when issue_type_id = :issue_type_id then 0 else 1 end,
                priority asc
            limit 1
            """
        ),
        {
            "city_id": str(city_id),
            "category_id": str(category_id),
            "issue_type_id": str(issue_type_id) if issue_type_id else None,
        },
    )
    return rule_result.scalar_one_or_none()


async def _get_report_session_media_attachments(session: AsyncSession, report_session_id: UUID) -> list[MediaAttachment]:
    media_result = await session.execute(
        text(
            """
            select
                id,
                media_type::text as media_type,
                storage_bucket,
                storage_path,
                mime_type,
                size_bytes
            from public.report_session_media
            where report_session_id = :report_session_id
            order by created_at asc
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    return [
        MediaAttachment(
            media_id=row["id"],
            media_type=row["media_type"],
            storage_bucket=row["storage_bucket"],
            storage_path=row["storage_path"],
            mime_type=row["mime_type"],
            size_bytes=int(row["size_bytes"] or 0),
            public_url=build_issue_media_storage_url(row["storage_bucket"], row["storage_path"]),
        )
        for row in media_result.mappings().all()
    ]


async def _get_latest_ai_visual_signals_for_report_session(session: AsyncSession, report_session_id: UUID) -> set[str]:
    result = await session.execute(
        text(
            """
            select raw_response
            from public.issue_ai_runs
            where report_session_id = :report_session_id
            order by created_at desc
            limit 1
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    row = result.mappings().first()
    if row is None:
        return set()
    raw_response = row["raw_response"] or {}
    parsed_output = raw_response.get("parsedOutput") if isinstance(raw_response, dict) else {}
    candidate_values = []
    if isinstance(parsed_output, dict):
        candidate_values.extend(parsed_output.get("visualSignals") or [])
        candidate_values.extend(parsed_output.get("duplicateHints") or [])
    if isinstance(raw_response, dict):
        candidate_values.extend(raw_response.get("visualSignals") or [])
        candidate_values.extend(raw_response.get("duplicateHints") or [])
    return {
        normalized
        for value in candidate_values
        if isinstance(value, str) and (normalized := value.strip().lower())
    }


async def _get_latest_ai_visual_signals_for_issue(session: AsyncSession, issue_id: UUID) -> set[str]:
    result = await session.execute(
        text(
            """
            select raw_response
            from public.issue_ai_runs
            where issue_id = :issue_id
            order by created_at desc
            limit 1
            """
        ),
        {"issue_id": str(issue_id)},
    )
    row = result.mappings().first()
    if row is None:
        return set()
    raw_response = row["raw_response"] or {}
    parsed_output = raw_response.get("parsedOutput") if isinstance(raw_response, dict) else {}
    candidate_values = []
    if isinstance(parsed_output, dict):
        candidate_values.extend(parsed_output.get("visualSignals") or [])
        candidate_values.extend(parsed_output.get("duplicateHints") or [])
    if isinstance(raw_response, dict):
        candidate_values.extend(raw_response.get("visualSignals") or [])
        candidate_values.extend(raw_response.get("duplicateHints") or [])
    return {
        normalized
        for value in candidate_values
        if isinstance(value, str) and (normalized := value.strip().lower())
    }


def _calculate_signal_similarity(source_signals: set[str], target_signals: set[str]) -> float | None:
    if not source_signals or not target_signals:
        return None
    intersection = len(source_signals & target_signals)
    union = len(source_signals | target_signals)
    if union == 0:
        return None
    return round((intersection / union) * 100, 2)


async def _refresh_duplicate_candidates(
    session: AsyncSession,
    report_session_id: UUID,
    predicted_category_id: UUID | None,
    predicted_issue_type_id: UUID | None,
) -> tuple[list[dict], str]:
    await session.execute(
        text("delete from public.issue_duplicate_candidates where report_session_id = :report_session_id"),
        {"report_session_id": str(report_session_id)},
    )

    candidate_result = await session.execute(
        text(
            """
            with session_context as (
                select id, city_id, title, description, location
                from public.issue_report_sessions
                where id = :report_session_id
            )
            select
                i.id as candidate_issue_id,
                round(st_distance(i.location, sc.location)::numeric, 2) as distance_meters,
                round(
                    greatest(
                        similarity(i.title, sc.title),
                        similarity(coalesce(i.description, ''), sc.description),
                        similarity(i.title || ' ' || coalesce(i.description, ''), sc.title || ' ' || sc.description)
                    )::numeric * 100,
                    2
                ) as text_similarity,
                case
                    when :predicted_issue_type_id is not null and i.issue_type_id = :predicted_issue_type_id then 100
                    when :predicted_category_id is not null and i.category_id = :predicted_category_id then 80
                    else 0
                end as category_similarity
            from session_context sc
            join public.issues i
              on i.city_id = sc.city_id
             and i.archived_at is null
             and not i.is_duplicate
             and i.status not in ('resolved', 'cancelled', 'archived')
             and st_dwithin(i.location, sc.location, :radius_meters)
            order by distance_meters asc
            limit 25
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "predicted_category_id": str(predicted_category_id) if predicted_category_id else None,
            "predicted_issue_type_id": str(predicted_issue_type_id) if predicted_issue_type_id else None,
            "radius_meters": DUPLICATE_QUERY_RADIUS_METERS,
        },
    )

    source_visual_signals = await _get_latest_ai_visual_signals_for_report_session(session, report_session_id)
    candidates: list[dict] = []
    for row in candidate_result.mappings().all():
        distance_factor = max(0.0, 1.0 - (float(row["distance_meters"] or 0.0) / DUPLICATE_QUERY_RADIUS_METERS))
        distance_similarity = round(distance_factor * 100, 2)
        text_similarity = float(row["text_similarity"] or 0.0)
        category_similarity = float(row["category_similarity"] or 0.0)
        candidate_visual_signals = await _get_latest_ai_visual_signals_for_issue(session, row["candidate_issue_id"])
        image_similarity = _calculate_signal_similarity(source_visual_signals, candidate_visual_signals)
        weighted_components = [
            (distance_similarity, 0.35),
            (text_similarity, 0.30),
            (category_similarity, 0.15),
        ]
        if image_similarity is not None:
            weighted_components.append((image_similarity, 0.20))
        total_weight = sum(weight for _, weight in weighted_components)
        combined_score = round(
            sum(score * weight for score, weight in weighted_components) / total_weight,
            2,
        )
        if combined_score < 40.0:
            continue

        recommended_action = "continue_new_issue"
        if combined_score >= 85.0:
            recommended_action = "support_existing"
        elif combined_score >= DUPLICATE_SCORE_THRESHOLD:
            recommended_action = "add_evidence"

        candidate = {
            "candidate_issue_id": row["candidate_issue_id"],
            "distance_meters": float(row["distance_meters"] or 0.0),
            "text_similarity": text_similarity,
            "image_similarity": image_similarity,
            "category_similarity": category_similarity,
            "combined_score": combined_score,
            "recommended_action": recommended_action,
        }
        candidates.append(candidate)

    candidates = sorted(candidates, key=lambda item: (-item["combined_score"], item["distance_meters"]))[:5]

    for candidate in candidates:
        await session.execute(
            text(
                """
                insert into public.issue_duplicate_candidates (
                    report_session_id,
                    candidate_issue_id,
                    distance_meters,
                    text_similarity,
                    image_similarity,
                    category_similarity,
                    combined_score,
                    recommended_action
                )
                values (
                    :report_session_id,
                    :candidate_issue_id,
                    :distance_meters,
                    :text_similarity,
                    :image_similarity,
                    :category_similarity,
                    :combined_score,
                    cast(:recommended_action as public.duplicate_resolution_action)
                )
                """
            ),
            {
                "report_session_id": str(report_session_id),
                "candidate_issue_id": str(candidate["candidate_issue_id"]),
                "distance_meters": candidate["distance_meters"],
                "text_similarity": candidate["text_similarity"],
                "image_similarity": candidate["image_similarity"],
                "category_similarity": candidate["category_similarity"],
                "combined_score": candidate["combined_score"],
                "recommended_action": candidate["recommended_action"],
            },
        )

    next_status = "duplicate_review" if any(candidate["combined_score"] >= DUPLICATE_SCORE_THRESHOLD for candidate in candidates) else "processing"
    return candidates, next_status


async def _create_issue_update(
    session: AsyncSession,
    issue_id: UUID,
    actor_user_id: UUID,
    update_type: str,
    message: str,
    visibility: str = "public",
    metadata: dict | None = None,
) -> None:
    await session.execute(
        text(
            """
            insert into public.issue_updates (
                issue_id,
                update_type,
                visibility,
                actor_user_id,
                message,
                metadata
            )
            values (
                :issue_id,
                :update_type,
                :visibility,
                :actor_user_id,
                :message,
                cast(:metadata as jsonb)
            )
            """
        ),
        {
            "issue_id": str(issue_id),
            "update_type": update_type,
            "visibility": visibility,
            "actor_user_id": str(actor_user_id),
            "message": message,
            "metadata": json.dumps(metadata or {}),
        },
    )


async def _enqueue_emergency_notifications(
    session: AsyncSession,
    issue_id: UUID,
    department_id: UUID | None,
    reporter_id: UUID,
    title: str,
    message: str,
) -> None:
    await session.execute(
        text(
            """
            insert into public.notification_outbox (
                aggregate_type,
                aggregate_id,
                event_type,
                payload
            )
            values (
                'issue',
                :issue_id,
                'emergency_detected',
                cast(:payload as jsonb)
            )
            """
        ),
        {
            "issue_id": str(issue_id),
            "payload": json.dumps(
                {
                    "issueId": str(issue_id),
                    "departmentId": str(department_id) if department_id else None,
                    "reporterId": str(reporter_id),
                    "title": title,
                    "message": message,
                }
            ),
        },
    )


async def create_report_session(
    session: AsyncSession,
    actor: ActorContext,
    title: str,
    description: str,
    city_id: UUID,
    locality_id: UUID | None,
    society_id: UUID | None,
    address_text: str,
    latitude: float,
    longitude: float,
) -> dict:
    if city_id != actor.city_id and not actor.is_admin:
        raise forbidden("cross_city_report_session", "Citizens can only create report sessions in their own city.")

    result = await session.execute(
        text(
            """
            insert into public.issue_report_sessions (
                reporter_id,
                city_id,
                locality_id,
                society_id,
                title,
                description,
                address_text,
                location,
                status
            )
            values (
                :reporter_id,
                :city_id,
                :locality_id,
                :society_id,
                :title,
                :description,
                :address_text,
                st_setsrid(st_makepoint(:longitude, :latitude), 4326)::geography,
                'draft'
            )
            returning id, status::text as status
            """
        ),
        {
            "reporter_id": str(actor.user_id),
            "city_id": str(city_id),
            "locality_id": str(locality_id) if locality_id else None,
            "society_id": str(society_id) if society_id else None,
            "title": title,
            "description": description,
            "address_text": address_text,
            "latitude": latitude,
            "longitude": longitude,
        },
    )
    report_session = result.mappings().one()
    await create_audit_log(session, actor.user_id, "report_session", report_session["id"], "created")
    await session.commit()
    return {
        "sessionId": report_session["id"],
        "status": report_session["status"],
    }


async def create_report_session_upload_url(
    session: AsyncSession,
    actor: ActorContext,
    report_session_id: UUID,
    file_name: str,
) -> dict:
    await _get_report_session_for_actor(session, actor, report_session_id)
    storage_path = build_report_session_storage_path(str(report_session_id), file_name)
    upload_url, expires_at = build_upload_url(DEFAULT_STORAGE_BUCKET, storage_path)
    return {
        "uploadUrl": upload_url,
        "storagePath": storage_path,
        "expiresAt": expires_at,
    }


async def complete_report_session_media(
    session: AsyncSession,
    actor: ActorContext,
    report_session_id: UUID,
    storage_bucket: str,
    storage_path: str,
    media_type: str,
    mime_type: str,
    size_bytes: int,
) -> dict:
    await _get_report_session_for_actor(session, actor, report_session_id)

    if storage_path != build_report_session_storage_path(str(report_session_id), storage_path.split("/")[-1]) and f"report-sessions/{report_session_id}/" not in storage_path:
        raise bad_request("invalid_storage_path", "Storage path must belong to the report session.")

    existing_result = await session.execute(
        text(
            """
            select id, report_session_id, storage_bucket, storage_path, media_type::text as media_type, mime_type, size_bytes, created_at
            from public.report_session_media
            where storage_bucket = :storage_bucket
              and storage_path = :storage_path
            """
        ),
        {
            "storage_bucket": storage_bucket,
            "storage_path": storage_path,
        },
    )
    existing = existing_result.mappings().first()
    if existing is not None:
        if existing["report_session_id"] != report_session_id:
            raise conflict("media_storage_path_conflict", "This storage path is already linked to another report session.")
        return {
            "mediaId": existing["id"],
            "storageBucket": existing["storage_bucket"],
            "storagePath": existing["storage_path"],
            "mediaType": existing["media_type"],
            "mimeType": existing["mime_type"],
            "sizeBytes": existing["size_bytes"],
            "createdAt": existing["created_at"],
            "idempotent": True,
        }

    result = await session.execute(
        text(
            """
            insert into public.report_session_media (
                report_session_id,
                uploaded_by,
                media_type,
                storage_bucket,
                storage_path,
                mime_type,
                size_bytes
            )
            values (
                :report_session_id,
                :uploaded_by,
                cast(:media_type as public.media_type),
                :storage_bucket,
                :storage_path,
                :mime_type,
                :size_bytes
            )
            returning id, created_at
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "uploaded_by": str(actor.user_id),
            "media_type": media_type,
            "storage_bucket": storage_bucket,
            "storage_path": storage_path,
            "mime_type": mime_type,
            "size_bytes": size_bytes,
        },
    )
    media = result.mappings().one()
    await create_audit_log(session, actor.user_id, "report_session", report_session_id, "media_registered")
    await session.commit()
    return {
        "mediaId": media["id"],
        "storageBucket": storage_bucket,
        "storagePath": storage_path,
        "mediaType": media_type,
        "mimeType": mime_type,
        "sizeBytes": size_bytes,
        "createdAt": media["created_at"],
        "idempotent": False,
    }


async def analyze_report_session(session: AsyncSession, actor: ActorContext, report_session_id: UUID) -> dict:
    report_session = await _get_report_session_for_actor(session, actor, report_session_id)
    taxonomy = await get_issue_taxonomy_catalog(session)
    media_attachments = await _get_report_session_media_attachments(session, report_session_id)
    analysis = await analyze_issue_submission(
        title=report_session["title"],
        description=report_session["description"],
        address_text=report_session["address_text"],
        media=media_attachments,
        allowed_categories=taxonomy["categories"],
        allowed_issue_types=taxonomy["issueTypes"],
    )
    category_id, issue_type_id = await _resolve_reference_ids(session, analysis.category_slug, analysis.issue_type_slug)
    department_id = await _resolve_department_id(session, report_session["city_id"], category_id, issue_type_id)

    await session.execute(
        text(
            """
            update public.issue_report_sessions
            set
                status = 'processing',
                predicted_category_id = :predicted_category_id,
                predicted_issue_type_id = :predicted_issue_type_id,
                predicted_department_id = :predicted_department_id,
                predicted_severity = cast(:predicted_severity as public.severity_level),
                ai_confidence = :ai_confidence,
                is_emergency_candidate = :is_emergency_candidate,
                emergency_type = cast(:emergency_type as public.emergency_type),
                emergency_confidence = :emergency_confidence
            where id = :report_session_id
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "predicted_category_id": str(category_id) if category_id else None,
            "predicted_issue_type_id": str(issue_type_id) if issue_type_id else None,
            "predicted_department_id": str(department_id) if department_id else None,
            "predicted_severity": analysis.severity,
            "ai_confidence": analysis.confidence,
            "is_emergency_candidate": analysis.is_emergency_candidate,
            "emergency_type": analysis.emergency_type,
            "emergency_confidence": analysis.emergency_confidence,
        },
    )

    await session.execute(
        text(
            """
            insert into public.issue_ai_runs (
                report_session_id,
                provider,
                model,
                input_mode,
                predicted_category_id,
                predicted_issue_type_id,
                predicted_department_id,
                predicted_severity,
                confidence,
                prompt_version,
                raw_response
            )
            values (
                :report_session_id,
                :provider,
                :model,
                :input_mode,
                :predicted_category_id,
                :predicted_issue_type_id,
                :predicted_department_id,
                cast(:predicted_severity as public.severity_level),
                :confidence,
                :prompt_version,
                cast(:raw_response as jsonb)
            )
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "provider": analysis.provider,
            "model": analysis.model,
            "input_mode": analysis.input_mode,
            "predicted_category_id": str(category_id) if category_id else None,
            "predicted_issue_type_id": str(issue_type_id) if issue_type_id else None,
            "predicted_department_id": str(department_id) if department_id else None,
            "predicted_severity": analysis.severity,
            "confidence": analysis.confidence,
            "prompt_version": "hackathon-mvp-v2",
            "raw_response": json.dumps(analysis.raw_response),
        },
    )

    _, next_status = await _refresh_duplicate_candidates(session, report_session_id, category_id, issue_type_id)
    await session.execute(
        text(
            """
            update public.issue_report_sessions
            set status = cast(:next_status as public.report_session_status)
            where id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id), "next_status": next_status},
    )

    await create_audit_log(
        session,
        actor.user_id,
        "report_session",
        report_session_id,
        "analyzed",
        new_values={
            "provider": analysis.provider,
            "model": analysis.model,
            "inputMode": analysis.input_mode,
            "predictedCategoryId": str(category_id) if category_id else None,
            "predictedIssueTypeId": str(issue_type_id) if issue_type_id else None,
            "predictedDepartmentId": str(department_id) if department_id else None,
            "nextStatus": next_status,
            "isEmergencyCandidate": analysis.is_emergency_candidate,
            "aiConfidence": analysis.confidence,
            "fallbackUsed": analysis.fallback_used,
        },
    )
    await session.commit()
    return {
        "sessionId": report_session_id,
        "status": next_status,
        "predictedCategoryId": category_id,
        "predictedIssueTypeId": issue_type_id,
        "predictedDepartmentId": department_id,
        "predictedSeverity": analysis.severity,
        "aiConfidence": analysis.confidence,
        "isEmergencyCandidate": analysis.is_emergency_candidate,
        "emergencyType": analysis.emergency_type,
        "emergencyConfidence": analysis.emergency_confidence,
        "aiSummary": analysis.summary,
        "provider": analysis.provider,
        "model": analysis.model,
        "inputMode": analysis.input_mode,
        "fallbackUsed": analysis.fallback_used,
    }


async def request_report_session_analysis(session: AsyncSession, actor: ActorContext, report_session_id: UUID) -> dict:
    report_session = await _get_report_session_for_actor(session, actor, report_session_id)
    if report_session["status"] in ("merged", "converted_to_issue", "abandoned"):
        raise conflict("report_session_not_analyzable", "This report session can no longer be analyzed.")

    await session.execute(
        text(
            """
            update public.issue_report_sessions
            set status = 'processing'
            where id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    await create_audit_log(
        session,
        actor.user_id,
        "report_session",
        report_session_id,
        "analysis_requested",
    )
    await session.commit()
    return {
        "sessionId": report_session_id,
        "status": "processing",
    }


async def detect_duplicate_candidates(session: AsyncSession, report_session_id: UUID) -> dict:
    report_session = await _get_report_session(session, report_session_id)
    candidates, next_status = await _refresh_duplicate_candidates(
        session,
        report_session_id,
        report_session["predicted_category_id"],
        report_session["predicted_issue_type_id"],
    )
    await session.execute(
        text(
            """
            update public.issue_report_sessions
            set status = cast(:next_status as public.report_session_status)
            where id = :report_session_id
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "next_status": next_status,
        },
    )
    await create_audit_log(
        session,
        None,
        "report_session",
        report_session_id,
        "duplicate_candidates_refreshed",
        new_values={"status": next_status, "candidateCount": len(candidates)},
    )
    await session.commit()
    return {
        "sessionId": report_session_id,
        "status": next_status,
        "candidateCount": len(candidates),
    }


async def apply_ai_triage_result(
    session: AsyncSession,
    *,
    report_session_id: UUID,
    provider: str,
    model: str,
    input_mode: str,
    category_slug: str | None,
    issue_type_slug: str | None,
    severity: str | None,
    confidence: float,
    is_emergency_candidate: bool,
    emergency_type: str | None,
    emergency_confidence: float | None,
    summary: str | None,
    raw_response: dict[str, object] | None = None,
) -> dict:
    report_session = await _get_report_session(session, report_session_id)
    category_id, issue_type_id = await _resolve_reference_ids(session, category_slug, issue_type_slug)
    department_id = await _resolve_department_id(session, report_session["city_id"], category_id, issue_type_id)

    await session.execute(
        text(
            """
            update public.issue_report_sessions
            set
                status = 'processing',
                predicted_category_id = :predicted_category_id,
                predicted_issue_type_id = :predicted_issue_type_id,
                predicted_department_id = :predicted_department_id,
                predicted_severity = cast(:predicted_severity as public.severity_level),
                ai_confidence = :ai_confidence,
                is_emergency_candidate = :is_emergency_candidate,
                emergency_type = cast(:emergency_type as public.emergency_type),
                emergency_confidence = :emergency_confidence
            where id = :report_session_id
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "predicted_category_id": str(category_id) if category_id else None,
            "predicted_issue_type_id": str(issue_type_id) if issue_type_id else None,
            "predicted_department_id": str(department_id) if department_id else None,
            "predicted_severity": severity,
            "ai_confidence": confidence,
            "is_emergency_candidate": is_emergency_candidate,
            "emergency_type": emergency_type,
            "emergency_confidence": emergency_confidence,
        },
    )

    await session.execute(
        text(
            """
            insert into public.issue_ai_runs (
                report_session_id,
                provider,
                model,
                input_mode,
                predicted_category_id,
                predicted_issue_type_id,
                predicted_department_id,
                predicted_severity,
                confidence,
                prompt_version,
                raw_response
            )
            values (
                :report_session_id,
                :provider,
                :model,
                :input_mode,
                :predicted_category_id,
                :predicted_issue_type_id,
                :predicted_department_id,
                cast(:predicted_severity as public.severity_level),
                :confidence,
                'external-callback-v1',
                cast(:raw_response as jsonb)
            )
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "provider": provider,
            "model": model,
            "input_mode": input_mode,
            "predicted_category_id": str(category_id) if category_id else None,
            "predicted_issue_type_id": str(issue_type_id) if issue_type_id else None,
            "predicted_department_id": str(department_id) if department_id else None,
            "predicted_severity": severity,
            "confidence": confidence,
            "raw_response": json.dumps(
                {
                    **(raw_response or {}),
                    "summary": summary,
                    "categorySlug": category_slug,
                    "issueTypeSlug": issue_type_slug,
                    "severity": severity,
                    "isEmergencyCandidate": is_emergency_candidate,
                    "emergencyType": emergency_type,
                }
            ),
        },
    )
    await create_audit_log(
        session,
        None,
        "report_session",
        report_session_id,
        "ai_callback_applied",
        new_values={
            "provider": provider,
            "model": model,
            "predictedCategoryId": str(category_id) if category_id else None,
            "predictedIssueTypeId": str(issue_type_id) if issue_type_id else None,
            "predictedDepartmentId": str(department_id) if department_id else None,
            "confidence": confidence,
        },
    )
    await session.commit()
    return {
        "sessionId": report_session_id,
        "status": "processing",
        "predictedDepartmentId": department_id,
        "predictedCategoryId": category_id,
        "predictedIssueTypeId": issue_type_id,
    }


async def get_duplicate_candidates(session: AsyncSession, actor: ActorContext, report_session_id: UUID) -> dict:
    report_session = await _get_report_session_for_actor(session, actor, report_session_id)

    category_result = await session.execute(
        text(
            """
            select id, name
            from public.issue_categories
            where id = :category_id
            """
        ),
        {"category_id": str(report_session["predicted_category_id"]) if report_session["predicted_category_id"] else None},
    )
    predicted_category = category_result.mappings().first()

    department_result = await session.execute(
        text(
            """
            select id, name
            from public.departments
            where id = :department_id
            """
        ),
        {"department_id": str(report_session["predicted_department_id"]) if report_session["predicted_department_id"] else None},
    )
    predicted_department = department_result.mappings().first()

    latest_ai_run_result = await session.execute(
        text(
            """
            select raw_response
            from public.issue_ai_runs
            where report_session_id = :report_session_id
            order by created_at desc
            limit 1
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    latest_ai_run = latest_ai_run_result.mappings().first()
    raw_response = (latest_ai_run or {}).get("raw_response") or {}
    parsed_output = raw_response.get("parsedOutput") if isinstance(raw_response, dict) else {}
    analysis_summary = None
    if isinstance(parsed_output, dict):
        analysis_summary = parsed_output.get("summary")
    if analysis_summary is None and isinstance(raw_response, dict):
        analysis_summary = raw_response.get("summary")

    candidate_result = await session.execute(
        text(
            """
            select
                idc.candidate_issue_id as issue_id,
                i.public_id,
                i.title,
                i.status::text as status,
                i.priority_score,
                i.support_count,
                i.verification_count,
                idc.distance_meters,
                idc.image_similarity,
                idc.combined_score,
                idc.recommended_action::text as recommended_action,
                pm.storage_bucket as preview_storage_bucket,
                pm.storage_path as preview_storage_path
            from public.issue_duplicate_candidates idc
            join public.issues i on i.id = idc.candidate_issue_id
            left join lateral (
                select storage_bucket, storage_path
                from public.issue_media im
                where im.issue_id = i.id
                order by im.created_at desc
                limit 1
            ) pm on true
            where idc.report_session_id = :report_session_id
            order by idc.combined_score desc, idc.distance_meters asc
            """
        ),
        {"report_session_id": str(report_session_id)},
    )

    candidates = []
    for row in candidate_result.mappings().all():
        preview_media = []
        if row["preview_storage_bucket"] and row["preview_storage_path"]:
            preview_media.append(
                {
                    "url": build_issue_media_storage_url(row["preview_storage_bucket"], row["preview_storage_path"]),
                }
            )
        candidates.append(
            {
                "issueId": row["issue_id"],
                "publicId": row["public_id"],
                "title": row["title"],
                "status": row["status"],
                "priorityScore": float(row["priority_score"]),
                "supportCount": row["support_count"],
                "verificationCount": row["verification_count"],
                "distanceMeters": float(row["distance_meters"] or 0.0),
                "imageSimilarity": float(row["image_similarity"]) if row["image_similarity"] is not None else None,
                "combinedScore": float(row["combined_score"]),
                "recommendedAction": row["recommended_action"],
                "previewMedia": preview_media,
            }
        )

    return {
        "sessionId": report_session_id,
        "status": report_session["status"],
        "predictedCategory": {
            "id": predicted_category["id"],
            "name": predicted_category["name"],
        }
        if predicted_category
        else None,
        "predictedDepartment": {
            "id": predicted_department["id"],
            "name": predicted_department["name"],
        }
        if predicted_department
        else None,
        "predictedSeverity": report_session["predicted_severity"],
        "aiConfidence": float(report_session["ai_confidence"]) if report_session["ai_confidence"] is not None else None,
        "isEmergencyCandidate": report_session["is_emergency_candidate"],
        "emergencyType": report_session["emergency_type"],
        "emergencyConfidence": float(report_session["emergency_confidence"]) if report_session["emergency_confidence"] is not None else None,
        "analysisSummary": analysis_summary,
        "candidates": candidates,
    }


async def apply_merge_action(
    session: AsyncSession,
    actor: ActorContext,
    report_session_id: UUID,
    target_issue_id: UUID,
    action: str,
    notes: str | None,
) -> dict:
    report_session = await _get_report_session_for_actor(session, actor, report_session_id)

    candidate_result = await session.execute(
        text(
            """
            select
                id,
                combined_score,
                recommended_action::text as recommended_action
            from public.issue_duplicate_candidates
            where report_session_id = :report_session_id
              and candidate_issue_id = :target_issue_id
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "target_issue_id": str(target_issue_id),
        },
    )
    candidate = candidate_result.mappings().first()
    if candidate is None:
        raise bad_request("invalid_merge_target", "The selected target issue is not a current duplicate candidate for this session.")

    issue_result = await session.execute(
        text(
            """
            select reporter_id
            from public.issues
            where id = :issue_id
            """
        ),
        {"issue_id": str(target_issue_id)},
    )
    issue = issue_result.mappings().first()
    if issue is None:
        raise not_found("issue_not_found", "Target issue not found.")

    existing_merge_result = await session.execute(
        text(
            """
            select
                id,
                target_issue_id,
                action::text as action
            from public.issue_merge_actions
            where report_session_id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    existing_merge = existing_merge_result.mappings().first()
    if existing_merge is not None:
        if existing_merge["target_issue_id"] == target_issue_id and existing_merge["action"] == action:
            return {
                "sessionId": report_session_id,
                "result": "continue_new_issue_confirmed" if action == "continue_new_issue" else "merged_into_existing_issue",
                "targetIssueId": target_issue_id,
                "idempotent": True,
            }
        raise conflict("merge_action_already_recorded", "A duplicate-resolution action has already been recorded for this report session.")

    support_created = False
    verification_created = False
    merged_media_count = 0

    if action != "continue_new_issue":
        if issue["reporter_id"] != actor.user_id:
            support_insert = await session.execute(
                text(
                    """
                    insert into public.issue_supports (issue_id, user_id)
                    values (:issue_id, :user_id)
                    on conflict (issue_id, user_id) do nothing
                    returning id
                    """
                ),
                {"issue_id": str(target_issue_id), "user_id": str(actor.user_id)},
            )
            support_created = support_insert.mappings().first() is not None

            verification_insert = await session.execute(
                text(
                    """
                    insert into public.issue_verifications (issue_id, user_id, decision, notes)
                    values (
                        :issue_id,
                        :user_id,
                        'verified',
                        :notes
                    )
                    on conflict (issue_id, user_id) do nothing
                    returning id
                    """
                ),
                {
                    "issue_id": str(target_issue_id),
                    "user_id": str(actor.user_id),
                    "notes": notes or "Verified via Smart Duplicate Merge.",
                },
            )
            verification_created = verification_insert.mappings().first() is not None

        merged_media_result = await session.execute(
            text(
                """
                insert into public.issue_media (
                    issue_id,
                    context_type,
                    context_id,
                    uploaded_by,
                    media_type,
                    storage_bucket,
                    storage_path,
                    thumbnail_path,
                    mime_type,
                    size_bytes,
                    metadata
                )
                select
                    :target_issue_id,
                    'duplicate_merge',
                    :report_session_id,
                    rsm.uploaded_by,
                    rsm.media_type,
                    rsm.storage_bucket,
                    rsm.storage_path,
                    rsm.thumbnail_path,
                    rsm.mime_type,
                    rsm.size_bytes,
                    rsm.metadata
                from public.report_session_media rsm
                where rsm.report_session_id = :report_session_id
                on conflict (storage_bucket, storage_path) do nothing
                returning id
                """
            ),
            {
                "target_issue_id": str(target_issue_id),
                "report_session_id": str(report_session_id),
            },
        )
        merged_media_count = len(merged_media_result.mappings().all())

    merge_result = await session.execute(
        text(
            """
            insert into public.issue_merge_actions (
                report_session_id,
                target_issue_id,
                actor_user_id,
                action,
                support_created,
                verification_created,
                merged_media_count,
                notes
            )
            values (
                :report_session_id,
                :target_issue_id,
                :actor_user_id,
                cast(:action as public.duplicate_resolution_action),
                :support_created,
                :verification_created,
                :merged_media_count,
                :notes
            )
            returning id
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "target_issue_id": str(target_issue_id),
            "actor_user_id": str(actor.user_id),
            "action": action,
            "support_created": support_created,
            "verification_created": verification_created,
            "merged_media_count": merged_media_count,
            "notes": notes,
        },
    )
    merge_action = merge_result.mappings().one()

    if action != "continue_new_issue":
        await session.execute(
            text(
                """
                update public.issue_report_sessions
                set status = 'merged'
                where id = :report_session_id
                """
            ),
            {"report_session_id": str(report_session_id)},
        )
        await session.execute(
            text(
                """
                update public.issue_ai_runs
                set issue_id = :target_issue_id
                where report_session_id = :report_session_id
                  and issue_id is null
                """
            ),
            {
                "report_session_id": str(report_session_id),
                "target_issue_id": str(target_issue_id),
            },
        )
        await _create_issue_update(
            session,
            target_issue_id,
            actor.user_id,
            "duplicate_merge",
            "Additional evidence and community confirmation were merged from a duplicate report session.",
            metadata={
                "reportSessionId": str(report_session_id),
                "mergeAction": action,
                "mergedMediaCount": merged_media_count,
            },
        )
        await recalculate_issue_priority(session, target_issue_id, override_reason="Automatic emergency override")
    else:
        await session.execute(
            text(
                """
                update public.issue_report_sessions
                set status = cast(:status as public.report_session_status)
                where id = :report_session_id
                """
            ),
            {"report_session_id": str(report_session_id), "status": report_session["status"]},
        )

    await session.execute(
        text(
            """
            update public.issue_duplicate_candidates
            set decision = case
                when candidate_issue_id = :target_issue_id then :selected_decision
                else coalesce(decision, 'not_selected')
            end
            where report_session_id = :report_session_id
            """
        ),
        {
            "report_session_id": str(report_session_id),
            "target_issue_id": str(target_issue_id),
            "selected_decision": action,
        },
    )
    await create_audit_log(
        session,
        actor.user_id,
        "merge_action",
        merge_action["id"],
        "created",
        new_values={
            "action": action,
            "targetIssueId": str(target_issue_id),
            "supportCreated": support_created,
            "verificationCreated": verification_created,
            "mergedMediaCount": merged_media_count,
            "candidateScore": float(candidate["combined_score"]),
        },
    )
    await session.commit()
    return {
        "sessionId": report_session_id,
        "result": "continue_new_issue_confirmed" if action == "continue_new_issue" else "merged_into_existing_issue",
        "targetIssueId": target_issue_id,
        "idempotent": False,
    }


async def finalize_report_session(session: AsyncSession, actor: ActorContext, report_session_id: UUID) -> dict:
    report_session = await _get_report_session_for_actor(session, actor, report_session_id)

    existing_issue_result = await session.execute(
        text(
            """
            select id, public_id, status::text as status, is_emergency
            from public.issues
            where created_from_report_session_id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    existing_issue = existing_issue_result.mappings().first()
    if existing_issue is not None:
        return {
            "issueId": existing_issue["id"],
            "publicId": existing_issue["public_id"],
            "status": existing_issue["status"],
            "isEmergency": existing_issue["is_emergency"],
            "idempotent": True,
        }

    merge_action_result = await session.execute(
        text(
            """
            select action::text as action
            from public.issue_merge_actions
            where report_session_id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    merge_action = merge_action_result.mappings().first()
    if merge_action is not None and merge_action["action"] != "continue_new_issue":
        raise conflict("report_session_already_merged", "This report session was already merged into an existing issue.")

    strongest_candidate_result = await session.execute(
        text(
            """
            select combined_score
            from public.issue_duplicate_candidates
            where report_session_id = :report_session_id
            order by combined_score desc
            limit 1
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    strongest_candidate_score = strongest_candidate_result.scalar_one_or_none()
    if (
        strongest_candidate_score is not None
        and float(strongest_candidate_score) >= DUPLICATE_SCORE_THRESHOLD
        and (merge_action is None or merge_action["action"] != "continue_new_issue")
    ):
        raise conflict(
            "duplicate_candidates_found",
            "Potential duplicate issues were found for this report session.",
            {"reportSessionId": str(report_session_id)},
        )

    latest_ai_run_result = await session.execute(
        text(
            """
            select raw_response->>'summary' as summary
            from public.issue_ai_runs
            where report_session_id = :report_session_id
            order by created_at desc
            limit 1
            """
        ),
        {"report_session_id": str(report_session_id)},
    )
    latest_summary = latest_ai_run_result.scalar_one_or_none()

    is_emergency = bool(report_session["is_emergency_candidate"] and report_session["emergency_type"])
    issue_result = await session.execute(
        text(
            """
            insert into public.issues (
                title,
                description,
                reporter_id,
                city_id,
                locality_id,
                society_id,
                category_id,
                issue_type_id,
                current_department_id,
                status,
                severity,
                ai_confidence,
                ai_summary,
                created_from_report_session_id,
                is_emergency,
                emergency_type,
                emergency_confidence,
                emergency_detected_at,
                priority_override_reason,
                address_text,
                location
            )
            values (
                :title,
                :description,
                :reporter_id,
                :city_id,
                :locality_id,
                :society_id,
                :category_id,
                :issue_type_id,
                :current_department_id,
                'submitted',
                cast(:severity as public.severity_level),
                :ai_confidence,
                :ai_summary,
                :created_from_report_session_id,
                :is_emergency,
                cast(:emergency_type as public.emergency_type),
                :emergency_confidence,
                :emergency_detected_at,
                :priority_override_reason,
                :address_text,
                st_setsrid(st_makepoint(:longitude, :latitude), 4326)::geography
            )
            returning id, public_id, status::text as status, is_emergency
            """
        ),
        {
            "title": report_session["title"],
            "description": report_session["description"],
            "reporter_id": str(report_session["reporter_id"]),
            "city_id": str(report_session["city_id"]),
            "locality_id": str(report_session["locality_id"]) if report_session["locality_id"] else None,
            "society_id": str(report_session["society_id"]) if report_session["society_id"] else None,
            "category_id": str(report_session["predicted_category_id"]) if report_session["predicted_category_id"] else None,
            "issue_type_id": str(report_session["predicted_issue_type_id"]) if report_session["predicted_issue_type_id"] else None,
            "current_department_id": str(report_session["predicted_department_id"]) if report_session["predicted_department_id"] else None,
            "severity": report_session["predicted_severity"],
            "ai_confidence": report_session["ai_confidence"],
            "ai_summary": latest_summary,
            "created_from_report_session_id": str(report_session_id),
            "is_emergency": is_emergency,
            "emergency_type": report_session["emergency_type"],
            "emergency_confidence": report_session["emergency_confidence"],
            "emergency_detected_at": datetime.now(tz=UTC) if is_emergency else None,
            "priority_override_reason": "Automatic SOS emergency override" if is_emergency else None,
            "address_text": report_session["address_text"],
            "latitude": float(report_session["latitude"]),
            "longitude": float(report_session["longitude"]),
        },
    )
    issue = issue_result.mappings().one()
    issue_id = issue["id"]

    await session.execute(
        text(
            """
            insert into public.issue_media (
                issue_id,
                context_type,
                context_id,
                uploaded_by,
                media_type,
                storage_bucket,
                storage_path,
                thumbnail_path,
                mime_type,
                size_bytes,
                metadata
            )
            select
                :issue_id,
                'report',
                :report_session_id,
                rsm.uploaded_by,
                rsm.media_type,
                rsm.storage_bucket,
                rsm.storage_path,
                rsm.thumbnail_path,
                rsm.mime_type,
                rsm.size_bytes,
                rsm.metadata
            from public.report_session_media rsm
            where rsm.report_session_id = :report_session_id
            on conflict (storage_bucket, storage_path) do nothing
            """
        ),
        {
            "issue_id": str(issue_id),
            "report_session_id": str(report_session_id),
        },
    )
    await session.execute(
        text(
            """
            update public.issue_ai_runs
            set issue_id = :issue_id
            where report_session_id = :report_session_id
              and issue_id is null
            """
        ),
        {
            "issue_id": str(issue_id),
            "report_session_id": str(report_session_id),
        },
    )
    await session.execute(
        text(
            """
            update public.issue_report_sessions
            set status = 'converted_to_issue'
            where id = :report_session_id
            """
        ),
        {"report_session_id": str(report_session_id)},
    )

    await _create_issue_update(
        session,
        issue_id,
        actor.user_id,
        "submitted",
        "Issue created from citizen report session.",
        metadata={"reportSessionId": str(report_session_id)},
    )
    if is_emergency:
        await _create_issue_update(
            session,
            issue_id,
            actor.user_id,
            "emergency",
            "Issue automatically marked as emergency and routed with highest priority.",
            metadata={"emergencyType": report_session["emergency_type"]},
        )

    await recalculate_issue_priority(
        session,
        issue_id,
        override_reason="Automatic SOS emergency override" if is_emergency else None,
    )

    if is_emergency:
        await _enqueue_emergency_notifications(
            session,
            issue_id=issue_id,
            department_id=report_session["predicted_department_id"],
            reporter_id=report_session["reporter_id"],
            title="Emergency issue detected",
            message="Your issue was marked as emergency and routed for immediate attention.",
        )

    await create_audit_log(
        session,
        actor.user_id,
        "issue",
        issue_id,
        "created",
        new_values={
            "reportSessionId": str(report_session_id),
            "isEmergency": is_emergency,
            "departmentId": str(report_session["predicted_department_id"]) if report_session["predicted_department_id"] else None,
        },
    )
    await session.commit()
    return {
        "issueId": issue_id,
        "publicId": issue["public_id"],
        "status": issue["status"],
        "isEmergency": issue["is_emergency"],
        "idempotent": False,
    }
