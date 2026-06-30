from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass
from typing import Any, Iterable, Sequence
from urllib import error, parse, request
from uuid import UUID

from app.core.config import get_settings

GEMINI_API_VERSION = "v1beta"
GEMINI_FILE_READY_TIMEOUT_SECONDS = 75
GEMINI_FILE_POLL_INTERVAL_SECONDS = 3.0


@dataclass(slots=True)
class HeuristicAnalysis:
    category_slug: str | None
    issue_type_slug: str | None
    severity: str | None
    confidence: float
    is_emergency_candidate: bool
    emergency_type: str | None
    emergency_confidence: float | None
    summary: str


@dataclass(slots=True)
class MediaAttachment:
    media_id: UUID
    media_type: str
    storage_bucket: str
    storage_path: str
    mime_type: str
    size_bytes: int
    public_url: str


@dataclass(slots=True)
class MediaFinding:
    storage_path: str
    summary: str
    signals: tuple[str, ...]
    confidence: float | None


@dataclass(slots=True)
class AIAnalysis:
    provider: str
    model: str
    input_mode: str
    category_slug: str | None
    issue_type_slug: str | None
    severity: str | None
    confidence: float
    is_emergency_candidate: bool
    emergency_type: str | None
    emergency_confidence: float | None
    summary: str
    visual_signals: tuple[str, ...]
    duplicate_hints: tuple[str, ...]
    evidence_summary: str | None
    media_findings: tuple[MediaFinding, ...]
    raw_response: dict[str, Any]
    fallback_used: bool = False


def _dedupe_text(values: Iterable[str | None]) -> tuple[str, ...]:
    deduped: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = re.sub(r"\s+", " ", (value or "").strip())
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(cleaned)
    return tuple(deduped)


def _normalize_signal(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _clamp_confidence(value: Any, default: float) -> float:
    try:
        resolved = float(value)
    except (TypeError, ValueError):
        return round(default, 2)
    return round(max(0.0, min(100.0, resolved)), 2)


def _coerce_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return default


def _coerce_slug(value: Any, allowed: set[str]) -> str | None:
    if not isinstance(value, str):
        return None
    candidate = value.strip().lower()
    if not candidate:
        return None
    return candidate if candidate in allowed else None


def _extract_json_object(payload: str) -> dict[str, Any]:
    cleaned = payload.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            return {}
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}


def analyze_issue_text(title: str, description: str, address_text: str | None = None) -> HeuristicAnalysis:
    corpus = " ".join(part for part in [title, description, address_text or ""] if part).lower()

    rules: list[tuple[tuple[str, ...], HeuristicAnalysis]] = [
        (
            ("fire", "smoke", "flames", "burning"),
            HeuristicAnalysis(
                category_slug="public-safety-emergency",
                issue_type_slug="fire",
                severity="critical",
                confidence=96.0,
                is_emergency_candidate=True,
                emergency_type="fire",
                emergency_confidence=98.0,
                summary="Detected a likely fire-related public safety emergency.",
            ),
        ),
        (
            ("live wire", "electric wire", "exposed wire", "electrocution", "sparking wire"),
            HeuristicAnalysis(
                category_slug="electrical-lighting",
                issue_type_slug="live-electric-wire",
                severity="critical",
                confidence=95.0,
                is_emergency_candidate=True,
                emergency_type="live_electric_wire",
                emergency_confidence=97.0,
                summary="Detected a likely live electrical hazard that should be treated as emergency priority.",
            ),
        ),
        (
            ("gas leak", "gas leakage", "gas smell", "cylinder leak"),
            HeuristicAnalysis(
                category_slug="public-safety-emergency",
                issue_type_slug="gas-leakage",
                severity="critical",
                confidence=95.0,
                is_emergency_candidate=True,
                emergency_type="gas_leakage",
                emergency_confidence=97.0,
                summary="Detected a likely gas leakage emergency.",
            ),
        ),
        (
            ("road collapse", "road caved in", "sinkhole", "collapsed road"),
            HeuristicAnalysis(
                category_slug="roads-infrastructure",
                issue_type_slug="road-collapse",
                severity="critical",
                confidence=92.0,
                is_emergency_candidate=True,
                emergency_type="road_collapse",
                emergency_confidence=95.0,
                summary="Detected a likely road-collapse hazard that requires emergency handling.",
            ),
        ),
        (
            ("building collapse", "collapsed building", "structure collapsed", "wall collapse"),
            HeuristicAnalysis(
                category_slug="public-safety-emergency",
                issue_type_slug="building-collapse",
                severity="critical",
                confidence=95.0,
                is_emergency_candidate=True,
                emergency_type="building_collapse",
                emergency_confidence=97.0,
                summary="Detected a likely structural-collapse emergency.",
            ),
        ),
        (
            ("major sewage burst", "sewage burst", "burst sewer", "manhole burst"),
            HeuristicAnalysis(
                category_slug="water-drainage",
                issue_type_slug="major-sewage-burst",
                severity="critical",
                confidence=91.0,
                is_emergency_candidate=True,
                emergency_type="major_sewage_burst",
                emergency_confidence=94.0,
                summary="Detected a likely major sewage burst with emergency handling needs.",
            ),
        ),
        (
            ("flood", "flooding", "waterlogging", "street flooded"),
            HeuristicAnalysis(
                category_slug="water-drainage",
                issue_type_slug="flooding",
                severity="critical",
                confidence=90.0,
                is_emergency_candidate=True,
                emergency_type="flooding",
                emergency_confidence=93.0,
                summary="Detected a likely flooding incident that may require emergency routing.",
            ),
        ),
        (
            ("pothole", "road pothole"),
            HeuristicAnalysis(
                category_slug="roads-infrastructure",
                issue_type_slug="pothole",
                severity="high",
                confidence=88.0,
                is_emergency_candidate=False,
                emergency_type=None,
                emergency_confidence=None,
                summary="Detected a likely pothole or road-surface issue.",
            ),
        ),
        (
            ("footpath", "sidewalk broken", "broken pavement"),
            HeuristicAnalysis(
                category_slug="roads-infrastructure",
                issue_type_slug="damaged-footpath",
                severity="medium",
                confidence=84.0,
                is_emergency_candidate=False,
                emergency_type=None,
                emergency_confidence=None,
                summary="Detected a likely damaged footpath or pedestrian-access issue.",
            ),
        ),
        (
            ("water leak", "water leakage", "pipeline leak", "pipe leak"),
            HeuristicAnalysis(
                category_slug="water-drainage",
                issue_type_slug="water-leakage",
                severity="medium",
                confidence=86.0,
                is_emergency_candidate=False,
                emergency_type=None,
                emergency_confidence=None,
                summary="Detected a likely water-leakage issue.",
            ),
        ),
        (
            ("sewage overflow", "overflowing drain", "dirty water overflow", "drain overflow"),
            HeuristicAnalysis(
                category_slug="water-drainage",
                issue_type_slug="sewage-overflow",
                severity="high",
                confidence=87.0,
                is_emergency_candidate=False,
                emergency_type=None,
                emergency_confidence=None,
                summary="Detected a likely sewage-overflow issue.",
            ),
        ),
        (
            ("streetlight", "street light", "light not working", "dark street"),
            HeuristicAnalysis(
                category_slug="electrical-lighting",
                issue_type_slug="streetlight-outage",
                severity="medium",
                confidence=83.0,
                is_emergency_candidate=False,
                emergency_type=None,
                emergency_confidence=None,
                summary="Detected a likely streetlight outage or public-lighting issue.",
            ),
        ),
        (
            ("transformer", "electric pole spark", "power box"),
            HeuristicAnalysis(
                category_slug="electrical-lighting",
                issue_type_slug="transformer-fault",
                severity="high",
                confidence=85.0,
                is_emergency_candidate=False,
                emergency_type=None,
                emergency_confidence=None,
                summary="Detected a likely transformer or electrical-infrastructure fault.",
            ),
        ),
        (
            ("garbage", "waste", "overflowing dustbin", "trash", "dead animal"),
            HeuristicAnalysis(
                category_slug="cleanliness-waste",
                issue_type_slug="garbage-dumping",
                severity="medium",
                confidence=80.0,
                is_emergency_candidate=False,
                emergency_type=None,
                emergency_confidence=None,
                summary="Detected a likely waste-management or cleanliness issue.",
            ),
        ),
    ]

    for keywords, analysis in rules:
        if any(keyword in corpus for keyword in keywords):
            if analysis.issue_type_slug == "garbage-dumping":
                if "dead animal" in corpus:
                    analysis = HeuristicAnalysis(
                        category_slug="cleanliness-waste",
                        issue_type_slug="dead-animal",
                        severity="medium",
                        confidence=84.0,
                        is_emergency_candidate=False,
                        emergency_type=None,
                        emergency_confidence=None,
                        summary="Detected a likely dead-animal sanitation issue.",
                    )
                elif "dustbin" in corpus:
                    analysis = HeuristicAnalysis(
                        category_slug="cleanliness-waste",
                        issue_type_slug="overflowing-dustbin",
                        severity="medium",
                        confidence=82.0,
                        is_emergency_candidate=False,
                        emergency_type=None,
                        emergency_confidence=None,
                        summary="Detected a likely overflowing-dustbin cleanliness issue.",
                    )
            return analysis

    return HeuristicAnalysis(
        category_slug="roads-infrastructure",
        issue_type_slug=None,
        severity="medium",
        confidence=55.0,
        is_emergency_candidate=False,
        emergency_type=None,
        emergency_confidence=None,
        summary="Could not confidently map the report to a specific issue type, so a general civic classification was applied.",
    )


def _heuristic_fallback_analysis(
    title: str,
    description: str,
    address_text: str | None,
    media: Sequence[MediaAttachment],
    failure_reason: str | None = None,
) -> AIAnalysis:
    heuristic = analyze_issue_text(title, description, address_text)
    raw_response: dict[str, Any] = {
        "categorySlug": heuristic.category_slug,
        "issueTypeSlug": heuristic.issue_type_slug,
        "severity": heuristic.severity,
        "confidence": heuristic.confidence,
        "isEmergencyCandidate": heuristic.is_emergency_candidate,
        "emergencyType": heuristic.emergency_type,
        "emergencyConfidence": heuristic.emergency_confidence,
        "summary": heuristic.summary,
        "visualSignals": [],
        "duplicateHints": [],
        "evidenceSummary": None,
        "mediaFindings": [],
        "fallbackReason": failure_reason,
    }
    return AIAnalysis(
        provider="heuristic-fallback",
        model="rules-v1",
        input_mode="text" if not media else "multimodal-fallback",
        category_slug=heuristic.category_slug,
        issue_type_slug=heuristic.issue_type_slug,
        severity=heuristic.severity,
        confidence=heuristic.confidence,
        is_emergency_candidate=heuristic.is_emergency_candidate,
        emergency_type=heuristic.emergency_type,
        emergency_confidence=heuristic.emergency_confidence,
        summary=heuristic.summary,
        visual_signals=(),
        duplicate_hints=(),
        evidence_summary=None,
        media_findings=(),
        raw_response=raw_response,
        fallback_used=True,
    )


def _request_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 60,
) -> tuple[dict[str, Any], dict[str, str]]:
    req = request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with request.urlopen(req, timeout=timeout) as response:
            payload = response.read()
            if payload:
                decoded = payload.decode("utf-8", errors="ignore")
                try:
                    data = json.loads(decoded)
                except json.JSONDecodeError:
                    data = {"rawText": decoded}
            else:
                data = {}
            return data if isinstance(data, dict) else {}, dict(response.headers.items())
    except error.HTTPError as exc:
        response_body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {exc.code} calling {url}: {response_body}") from exc
    except error.URLError as exc:
        raise RuntimeError(f"Network error calling {url}: {exc.reason}") from exc


def _download_media_bytes(media: MediaAttachment, timeout: int) -> bytes:
    try:
        with request.urlopen(media.public_url, timeout=timeout) as response:
            data = response.read()
            if media.size_bytes and len(data) != media.size_bytes:
                return data
            return data
    except error.HTTPError as exc:
        raise RuntimeError(
            f"Failed to download media {media.storage_path} from storage: HTTP {exc.code}"
        ) from exc
    except error.URLError as exc:
        raise RuntimeError(f"Failed to download media {media.storage_path}: {exc.reason}") from exc


def _upload_gemini_file(
    *,
    api_base_url: str,
    api_key: str,
    model_timeout_seconds: int,
    media: MediaAttachment,
) -> dict[str, Any]:
    upload_start_url = f"{api_base_url.rstrip('/')}/upload/{GEMINI_API_VERSION}/files?key={parse.quote(api_key)}"
    media_bytes = _download_media_bytes(media, model_timeout_seconds)
    _, start_headers = _request_json(
        "POST",
        upload_start_url,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(len(media_bytes)),
            "X-Goog-Upload-Header-Content-Type": media.mime_type,
        },
        body=json.dumps(
            {
                "file": {
                    "displayName": f"citysetu-{media.media_type}-{media.media_id}",
                }
            }
        ).encode("utf-8"),
        timeout=model_timeout_seconds,
    )
    upload_url = start_headers.get("X-Goog-Upload-URL") or start_headers.get("x-goog-upload-url")
    if not upload_url:
        raise RuntimeError("Gemini file upload did not return a resumable upload URL.")

    upload_response, _ = _request_json(
        "POST",
        upload_url,
        headers={
            "Content-Type": media.mime_type,
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
        body=media_bytes,
        timeout=model_timeout_seconds,
    )
    file_resource = upload_response.get("file", upload_response)
    if not isinstance(file_resource, dict):
        raise RuntimeError("Gemini file upload returned an invalid file payload.")

    file_name = file_resource.get("name")
    deadline = time.monotonic() + GEMINI_FILE_READY_TIMEOUT_SECONDS
    while file_name and time.monotonic() < deadline:
        state = str(file_resource.get("state") or "").upper()
        if state in {"ACTIVE", "READY"}:
            break
        if state in {"FAILED", "ERROR"}:
            raise RuntimeError(f"Gemini file processing failed for {media.storage_path}.")
        time.sleep(GEMINI_FILE_POLL_INTERVAL_SECONDS)
        status_url = f"{api_base_url.rstrip('/')}/{GEMINI_API_VERSION}/{file_name}?key={parse.quote(api_key)}"
        status_response, _ = _request_json("GET", status_url, timeout=model_timeout_seconds)
        file_resource = status_response.get("file", status_response)
        if not isinstance(file_resource, dict):
            break

    uri = file_resource.get("uri")
    if not uri:
        raise RuntimeError(f"Gemini file upload did not return a file URI for {media.storage_path}.")
    return file_resource


def _extract_gemini_text(response_payload: dict[str, Any]) -> str:
    candidates = response_payload.get("candidates")
    if not isinstance(candidates, list):
        return ""
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content")
        if not isinstance(content, dict):
            continue
        parts = content.get("parts")
        if not isinstance(parts, list):
            continue
        text_parts = [
            part.get("text", "")
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        ]
        if text_parts:
            return "\n".join(text_parts).strip()
    return ""


def _build_analysis_prompt(
    *,
    title: str,
    description: str,
    address_text: str | None,
    media: Sequence[MediaAttachment],
    allowed_categories: Sequence[dict[str, object]],
    allowed_issue_types: Sequence[dict[str, object]],
) -> str:
    media_manifest = [
        {
            "storagePath": media_item.storage_path,
            "mediaType": media_item.media_type,
            "mimeType": media_item.mime_type,
            "sizeBytes": media_item.size_bytes,
        }
        for media_item in media
    ]
    prompt_payload = {
        "report": {
            "title": title,
            "description": description,
            "addressText": address_text,
        },
        "allowedCategories": allowed_categories,
        "allowedIssueTypes": allowed_issue_types,
        "mediaManifest": media_manifest,
        "allowedEmergencyTypes": [
            "fire",
            "live_electric_wire",
            "gas_leakage",
            "road_collapse",
            "major_sewage_burst",
            "building_collapse",
            "flooding",
            "life_threatening_other",
        ],
    }
    return (
        "Analyze this civic issue report for an Indian city operations platform. "
        "Use the text and attached media together. "
        "Return only valid JSON with the following keys: "
        "categorySlug, issueTypeSlug, severity, confidence, isEmergencyCandidate, "
        "emergencyType, emergencyConfidence, summary, visualSignals, duplicateHints, "
        "evidenceSummary, mediaFindings. "
        "Choose categorySlug and issueTypeSlug only from the provided allowed lists, otherwise return null. "
        "Use severity only from low, medium, high, critical. "
        "Use emergencyType only from the allowed emergency types or null. "
        "visualSignals and duplicateHints must be short factual phrases. "
        "mediaFindings must be an array of objects with storagePath, summary, signals, confidence. "
        "Confidence values must be numbers between 0 and 100.\n\n"
        f"{json.dumps(prompt_payload, ensure_ascii=True)}"
    )


def _parse_media_findings(raw_findings: Any) -> tuple[MediaFinding, ...]:
    findings: list[MediaFinding] = []
    if not isinstance(raw_findings, list):
        return ()
    for finding in raw_findings:
        if not isinstance(finding, dict):
            continue
        storage_path = str(finding.get("storagePath") or "").strip()
        if not storage_path:
            continue
        signals = _dedupe_text(signal if isinstance(signal, str) else None for signal in finding.get("signals", []))
        findings.append(
            MediaFinding(
                storage_path=storage_path,
                summary=str(finding.get("summary") or "").strip(),
                signals=signals,
                confidence=_clamp_confidence(finding.get("confidence"), 0.0) if finding.get("confidence") is not None else None,
            )
        )
    return tuple(findings)


def _analyze_issue_submission_sync(
    *,
    title: str,
    description: str,
    address_text: str | None,
    media: Sequence[MediaAttachment],
    allowed_categories: Sequence[dict[str, object]],
    allowed_issue_types: Sequence[dict[str, object]],
) -> AIAnalysis:
    settings = get_settings()
    if not settings.gemini_api_key:
        return _heuristic_fallback_analysis(title, description, address_text, media, "CITYSETU_GEMINI_API_KEY is not configured.")

    model = settings.gemini_model
    api_base_url = settings.gemini_api_base_url.rstrip("/")
    prompt = _build_analysis_prompt(
        title=title,
        description=description,
        address_text=address_text,
        media=media,
        allowed_categories=allowed_categories,
        allowed_issue_types=allowed_issue_types,
    )

    uploaded_files: list[dict[str, Any]] = []
    for media_item in media:
        uploaded_files.append(
            _upload_gemini_file(
                api_base_url=api_base_url,
                api_key=settings.gemini_api_key,
                model_timeout_seconds=settings.gemini_timeout_seconds,
                media=media_item,
            )
        )

    parts: list[dict[str, Any]] = [{"text": prompt}]
    for uploaded in uploaded_files:
        parts.append(
            {
                "fileData": {
                    "mimeType": uploaded.get("mimeType") or uploaded.get("mime_type"),
                    "fileUri": uploaded.get("uri"),
                }
            }
        )

    response_payload, _ = _request_json(
        "POST",
        f"{api_base_url}/{GEMINI_API_VERSION}/models/{parse.quote(model, safe='.-')}:generateContent?key={parse.quote(settings.gemini_api_key)}",
        headers={"Content-Type": "application/json"},
        body=json.dumps(
            {
                "systemInstruction": {
                    "parts": [
                        {
                            "text": (
                                "You are a senior civic operations triage assistant. "
                                "Classify public infrastructure issues conservatively and surface emergency hazards immediately."
                            )
                        }
                    ]
                },
                "contents": [{"parts": parts}],
                "generationConfig": {
                    "temperature": 0.2,
                    "responseMimeType": "application/json",
                },
            }
        ).encode("utf-8"),
        timeout=settings.gemini_timeout_seconds,
    )

    model_text = _extract_gemini_text(response_payload)
    structured = _extract_json_object(model_text)
    if not model_text and not structured:
        raise RuntimeError("Gemini returned no structured output.")
    allowed_category_slugs = {str(item["slug"]).lower() for item in allowed_categories if item.get("slug")}
    allowed_issue_type_slugs = {str(item["slug"]).lower() for item in allowed_issue_types if item.get("slug")}
    allowed_emergency_types = {
        "fire",
        "live_electric_wire",
        "gas_leakage",
        "road_collapse",
        "major_sewage_burst",
        "building_collapse",
        "flooding",
        "life_threatening_other",
    }

    heuristic = analyze_issue_text(title, description, address_text)
    category_slug = _coerce_slug(structured.get("categorySlug"), allowed_category_slugs) or heuristic.category_slug
    issue_type_slug = _coerce_slug(structured.get("issueTypeSlug"), allowed_issue_type_slugs) or heuristic.issue_type_slug
    severity = str(structured.get("severity") or heuristic.severity or "medium").strip().lower()
    if severity not in {"low", "medium", "high", "critical"}:
        severity = heuristic.severity or "medium"

    is_emergency_candidate = _coerce_bool(structured.get("isEmergencyCandidate"), heuristic.is_emergency_candidate)
    emergency_type = str(structured.get("emergencyType") or "").strip().lower() or None
    if emergency_type not in allowed_emergency_types:
        emergency_type = heuristic.emergency_type if heuristic.emergency_type in allowed_emergency_types else None
    if emergency_type is None:
        is_emergency_candidate = False

    confidence = _clamp_confidence(structured.get("confidence"), heuristic.confidence)
    emergency_confidence = None
    if emergency_type:
        emergency_confidence = _clamp_confidence(
            structured.get("emergencyConfidence"),
            heuristic.emergency_confidence or confidence,
        )

    summary = str(structured.get("summary") or "").strip() or heuristic.summary
    visual_signals = _dedupe_text(
        signal if isinstance(signal, str) else None
        for signal in structured.get("visualSignals", [])
    )
    duplicate_hints = _dedupe_text(
        signal if isinstance(signal, str) else None
        for signal in structured.get("duplicateHints", [])
    )
    evidence_summary = str(structured.get("evidenceSummary") or "").strip() or None
    media_findings = _parse_media_findings(structured.get("mediaFindings"))

    raw_response: dict[str, Any] = {
        **response_payload,
        "parsedOutput": {
            "categorySlug": category_slug,
            "issueTypeSlug": issue_type_slug,
            "severity": severity,
            "confidence": confidence,
            "isEmergencyCandidate": is_emergency_candidate,
            "emergencyType": emergency_type,
            "emergencyConfidence": emergency_confidence,
            "summary": summary,
            "visualSignals": list(visual_signals),
            "duplicateHints": list(duplicate_hints),
            "evidenceSummary": evidence_summary,
            "mediaFindings": [
                {
                    "storagePath": finding.storage_path,
                    "summary": finding.summary,
                    "signals": list(finding.signals),
                    "confidence": finding.confidence,
                }
                for finding in media_findings
            ],
        },
    }

    return AIAnalysis(
        provider="gemini",
        model=model,
        input_mode="multimodal" if media else "text",
        category_slug=category_slug,
        issue_type_slug=issue_type_slug,
        severity=severity,
        confidence=confidence,
        is_emergency_candidate=is_emergency_candidate,
        emergency_type=emergency_type,
        emergency_confidence=emergency_confidence,
        summary=summary,
        visual_signals=visual_signals,
        duplicate_hints=duplicate_hints,
        evidence_summary=evidence_summary,
        media_findings=media_findings,
        raw_response=raw_response,
    )


async def analyze_issue_submission(
    *,
    title: str,
    description: str,
    address_text: str | None,
    media: Sequence[MediaAttachment],
    allowed_categories: Sequence[dict[str, object]],
    allowed_issue_types: Sequence[dict[str, object]],
) -> AIAnalysis:
    try:
        return await asyncio.to_thread(
            _analyze_issue_submission_sync,
            title=title,
            description=description,
            address_text=address_text,
            media=media,
            allowed_categories=allowed_categories,
            allowed_issue_types=allowed_issue_types,
        )
    except Exception as exc:
        return _heuristic_fallback_analysis(title, description, address_text, media, str(exc))
