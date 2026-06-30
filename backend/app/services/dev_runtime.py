from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from math import cos, radians, sqrt
from typing import Any
from urllib.parse import quote
from uuid import UUID, uuid4

from app.core.errors import APIError, not_found
from app.core.security import AuthPrincipal
from app.db.repositories.auth import ActorContext
from app.services.dev_seed_data import (
    CITY_ID,
    DEMO_ADMIN_USER_ID,
    DEMO_DEPARTMENT_HEAD_USER_ID,
    DEMO_DEPARTMENT_USER_ID,
    DEFAULT_DEPARTMENT_ID,
    DEPARTMENT_DISASTER_ID,
    DEPARTMENT_FIRE_ID,
)

CITY_NAME = "Gurugram"
CITY_ID_STR = str(CITY_ID)
SOCIETY_ID_STR = "12000000-0000-0000-0000-000000000001"
ROADS_DEPARTMENT_ID_STR = str(DEFAULT_DEPARTMENT_ID)
FIRE_DEPARTMENT_ID_STR = str(DEPARTMENT_FIRE_ID)
DISASTER_DEPARTMENT_ID_STR = str(DEPARTMENT_DISASTER_ID)

DEPARTMENTS: dict[str, dict[str, str]] = {
    ROADS_DEPARTMENT_ID_STR: {"id": ROADS_DEPARTMENT_ID_STR, "name": "Roads Department", "cityId": CITY_ID_STR, "code": "ROADS"},
    "13000000-0000-0000-0000-000000000002": {"id": "13000000-0000-0000-0000-000000000002", "name": "Water Supply Department", "cityId": CITY_ID_STR, "code": "WATER"},
    "13000000-0000-0000-0000-000000000003": {"id": "13000000-0000-0000-0000-000000000003", "name": "Electricity Department", "cityId": CITY_ID_STR, "code": "ELECTRICITY"},
    "13000000-0000-0000-0000-000000000004": {"id": "13000000-0000-0000-0000-000000000004", "name": "Sanitation Department", "cityId": CITY_ID_STR, "code": "SANITATION"},
    "13000000-0000-0000-0000-000000000005": {"id": "13000000-0000-0000-0000-000000000005", "name": "Sewerage Department", "cityId": CITY_ID_STR, "code": "SEWERAGE"},
    FIRE_DEPARTMENT_ID_STR: {"id": FIRE_DEPARTMENT_ID_STR, "name": "Fire & Hazard Response", "cityId": CITY_ID_STR, "code": "FIRE"},
    DISASTER_DEPARTMENT_ID_STR: {"id": DISASTER_DEPARTMENT_ID_STR, "name": "Disaster Management Cell", "cityId": CITY_ID_STR, "code": "DISASTER"},
}

CATEGORY_MAP: dict[str, dict[str, str]] = {
    "roads": {"id": "14000000-0000-0000-0000-000000000001", "name": "Roads & Infrastructure"},
    "water": {"id": "14000000-0000-0000-0000-000000000002", "name": "Water & Drainage"},
    "electrical": {"id": "14000000-0000-0000-0000-000000000003", "name": "Electrical & Lighting"},
    "cleanliness": {"id": "14000000-0000-0000-0000-000000000004", "name": "Cleanliness & Waste"},
    "emergency": {"id": "14000000-0000-0000-0000-000000000005", "name": "Public Safety & Emergency"},
}


def can_use_database_fallback(exc: Exception) -> bool:
    if isinstance(exc, APIError):
        return exc.code in {"database_not_configured", "database_query_failed", "profile_not_found"}
    module_name = exc.__class__.__module__
    return module_name.startswith("sqlalchemy") or module_name.startswith("asyncpg")


def fallback_actor_context(principal: AuthPrincipal) -> ActorContext:
    claims = principal.claims if isinstance(principal.claims, dict) else {}
    user_metadata = claims.get("user_metadata") if isinstance(claims.get("user_metadata"), dict) else {}
    app_metadata = claims.get("app_metadata") if isinstance(claims.get("app_metadata"), dict) else {}
    primary_role = str(app_metadata.get("primary_role") or "").strip()
    if not primary_role:
        if principal.user_id == DEMO_ADMIN_USER_ID:
            primary_role = "admin"
        elif principal.user_id == DEMO_DEPARTMENT_HEAD_USER_ID:
            primary_role = "department_head"
        elif principal.user_id == DEMO_DEPARTMENT_USER_ID:
            primary_role = "department_officer"
        else:
            primary_role = "citizen"

    full_name = str(user_metadata.get("full_name") or "").strip()
    if not full_name:
        if primary_role == "admin":
            full_name = "Demo Admin"
        elif primary_role == "department_head":
            full_name = "Roads Head"
        elif primary_role == "department_officer":
            full_name = "Roads Officer"
        else:
            full_name = "Demo Citizen"

    email = str(claims.get("email") or f"debug+{principal.user_id}@citysetu.local").strip()
    city_id_raw = user_metadata.get("city_id")
    society_id_raw = user_metadata.get("society_id")
    try:
        city_id = UUID(str(city_id_raw)) if city_id_raw else CITY_ID
    except ValueError:
        city_id = CITY_ID
    try:
        society_id = UUID(str(society_id_raw)) if society_id_raw else None
    except ValueError:
        society_id = None

    department_ids = (DEFAULT_DEPARTMENT_ID,) if primary_role in {"department_officer", "department_head"} else ()
    department_head_ids = (DEFAULT_DEPARTMENT_ID,) if primary_role == "department_head" else ()
    return ActorContext(
        user_id=principal.user_id,
        full_name=full_name,
        email=email,
        city_id=city_id,
        city_name=CITY_NAME,
        society_id=society_id,
        is_admin=primary_role == "admin",
        role_codes=(primary_role,),
        department_ids=department_ids,
        department_head_ids=department_head_ids,
    )


def fallback_department_queue_item(issue: dict[str, Any]) -> dict[str, Any]:
    return {
        "issueId": issue["id"],
        "publicId": issue["publicId"],
        "title": issue["title"],
        "status": issue["status"],
        "priorityScore": issue["priorityScore"],
        "emergencyType": issue.get("emergencyType"),
        "addressText": issue["addressText"],
        "updatedAt": issue["updatedAt"],
    }


class DemoRuntimeStore:
    def __init__(self) -> None:
        self._issue_counter = 1004
        self._issues: dict[str, dict[str, Any]] = {}
        self._report_sessions: dict[str, dict[str, Any]] = {}
        self._notifications: dict[str, list[dict[str, Any]]] = {}
        self._audit_logs: list[dict[str, Any]] = []
        self._escalations: list[dict[str, Any]] = []
        self._seed_demo_data()

    def _seed_demo_data(self) -> None:
        self._create_issue(
            issue_id="70000000-0000-0000-0000-000000000001",
            public_id="CTS-1001",
            title="Major road collapse near Palm Heights gate",
            description="A section of the service road has caved in and vehicles are being diverted.",
            status="in_progress",
            severity="critical",
            priority_score=96.0,
            verification_count=6,
            support_count=9,
            evidence_count=2,
            is_emergency=True,
            emergency_type="road_collapse",
            department_id=DISASTER_DEPARTMENT_ID_STR,
            reporter_id="77777777-7777-7777-7777-777777777777",
            reporter_name="Resident Volunteer",
            address_text="Gate 2 service lane, Palm Heights, Sector 56",
            latitude=28.4354,
            longitude=77.1032,
            ai_confidence=94.0,
            ai_summary="Critical surface collapse blocking access and creating immediate public risk.",
        )
        self._create_issue(
            issue_id="70000000-0000-0000-0000-000000000002",
            public_id="CTS-1002",
            title="Large pothole outside Emerald Residency",
            description="Deep pothole damaging two-wheelers at the society entrance.",
            status="assigned",
            severity="high",
            priority_score=74.0,
            verification_count=3,
            support_count=5,
            evidence_count=1,
            is_emergency=False,
            emergency_type=None,
            department_id=ROADS_DEPARTMENT_ID_STR,
            reporter_id="88888888-8888-8888-8888-888888888888",
            reporter_name="Civic Reporter",
            address_text="Emerald Residency entrance, Sector 57",
            latitude=28.4319,
            longitude=77.1007,
            ai_confidence=88.0,
            ai_summary="Road-surface failure requiring patch repair and barricading.",
        )
        self._create_issue(
            issue_id="70000000-0000-0000-0000-000000000003",
            public_id="CTS-1003",
            title="Streetlight outage on Magnolia Greens boulevard",
            description="Streetlights on the main boulevard are not working after midnight.",
            status="resolution_submitted",
            severity="medium",
            priority_score=52.0,
            verification_count=1,
            support_count=2,
            evidence_count=0,
            is_emergency=False,
            emergency_type=None,
            department_id="13000000-0000-0000-0000-000000000003",
            reporter_id="99999999-9999-9999-9999-999999999999",
            reporter_name="Asha Mehra",
            address_text="Main boulevard, Magnolia Greens, Sector 65",
            latitude=28.4086,
            longitude=77.0752,
            ai_confidence=81.0,
            ai_summary="Street-lighting outage affecting visibility and resident safety.",
        )
        issue = self._issues["70000000-0000-0000-0000-000000000003"]
        resolution_id = str(uuid4())
        issue["latestResolution"] = {
            "id": resolution_id,
            "notes": "Electrical inspection completed and feeder reset on site.",
            "submittedAt": _now_iso(),
            "submittedBy": {"id": "44444444-4444-4444-4444-444444444444", "fullName": "Roads Officer"},
        }
        issue["timeline"].append(_timeline_entry("resolution", "submitted", "Resolution submitted for citizen confirmation.", "Roads Officer"))
        self._append_notification(
            "99999999-9999-9999-9999-999999999999",
            "confirmation_required",
            "Resolution confirmation required",
            "The department marked CTS-1003 as fixed and is waiting for your confirmation.",
            deep_link="/issues/70000000-0000-0000-0000-000000000003",
        )
        self._audit_logs.append(_audit_entry("resolution", resolution_id, "resolution_submitted", "44444444-4444-4444-4444-444444444444", "Roads Officer"))
        self._escalations.append(
            {
                "id": str(uuid4()),
                "issue": {"id": "70000000-0000-0000-0000-000000000001", "publicId": "CTS-1001", "title": "Major road collapse near Palm Heights gate"},
                "city": {"id": CITY_ID_STR, "name": CITY_NAME},
                "department": {"id": DISASTER_DEPARTMENT_ID_STR, "name": DEPARTMENTS[DISASTER_DEPARTMENT_ID_STR]["name"]},
                "fromRole": "department_officer",
                "toRole": "admin",
                "reason": "Emergency issue requires city-level oversight due to immediate safety impact.",
                "status": "open",
                "createdAt": _now_iso(),
            }
        )

    def _create_issue(
        self,
        *,
        issue_id: str,
        public_id: str,
        title: str,
        description: str,
        status: str,
        severity: str,
        priority_score: float,
        verification_count: int,
        support_count: int,
        evidence_count: int,
        is_emergency: bool,
        emergency_type: str | None,
        department_id: str,
        reporter_id: str,
        reporter_name: str,
        address_text: str,
        latitude: float,
        longitude: float,
        ai_confidence: float,
        ai_summary: str,
    ) -> None:
        created_at = _now_iso()
        issue = {
            "id": issue_id,
            "publicId": public_id,
            "title": title,
            "description": description,
            "status": status,
            "communityState": "emergency" if is_emergency else "active",
            "severity": severity,
            "priorityScore": priority_score,
            "verificationCount": verification_count,
            "supportCount": support_count,
            "evidenceCount": evidence_count,
            "isEmergency": is_emergency,
            "emergencyType": emergency_type,
            "departmentId": department_id,
            "departmentName": DEPARTMENTS[department_id]["name"],
            "reporterId": reporter_id,
            "reporterName": reporter_name,
            "cityId": CITY_ID_STR,
            "societyId": SOCIETY_ID_STR,
            "createdAt": created_at,
            "updatedAt": created_at,
            "addressText": address_text,
            "location": {"latitude": latitude, "longitude": longitude},
            "aiConfidence": ai_confidence,
            "aiSummary": ai_summary,
            "media": [],
            "timeline": [_timeline_entry("issue", "created", "Issue created in the demo runtime.", reporter_name)],
            "comments": [],
            "currentAssignment": {
                "departmentId": department_id,
                "departmentName": DEPARTMENTS[department_id]["name"],
                "officerUserId": None,
                "officerName": None,
                "status": status,
                "assignedAt": created_at,
            },
            "latestResolution": None,
            "ratings": [],
            "supportUsers": set(),
            "verificationUsers": set(),
        }
        self._issues[issue_id] = issue
        self._audit_logs.append(_audit_entry("issue", issue_id, "issue_created", reporter_id, reporter_name))

    def create_report_session(
        self,
        actor: ActorContext,
        *,
        title: str,
        description: str,
        city_id: UUID,
        locality_id: UUID | None,
        society_id: UUID | None,
        address_text: str,
        latitude: float,
        longitude: float,
    ) -> dict[str, Any]:
        session_id = str(uuid4())
        self._report_sessions[session_id] = {
            "id": session_id,
            "reporterId": str(actor.user_id),
            "reporterName": actor.full_name,
            "title": title,
            "description": description,
            "cityId": str(city_id),
            "localityId": str(locality_id) if locality_id else None,
            "societyId": str(society_id) if society_id else None,
            "addressText": address_text,
            "latitude": latitude,
            "longitude": longitude,
            "media": [],
            "analysis": None,
            "mergeAction": None,
            "targetIssueId": None,
            "finalIssueId": None,
            "createdAt": _now_iso(),
        }
        self._audit_logs.append(_audit_entry("report_session", session_id, "report_session_created", str(actor.user_id), actor.full_name))
        return {"sessionId": session_id, "status": "draft"}

    def create_upload_url(self, session_id: UUID, file_name: str) -> dict[str, Any]:
        session_key = str(session_id)
        self._require_report_session(session_key)
        upload_id = str(uuid4())
        safe_name = quote(file_name or "evidence")
        return {
            "uploadUrl": f"http://127.0.0.1:8000/api/v1/dev/uploads/{upload_id}?name={safe_name}",
            "storagePath": f"dev-runtime/{session_key}/{safe_name}",
            "expiresAt": _now_iso(),
        }

    def complete_report_session_media(
        self,
        session_id: UUID,
        *,
        storage_bucket: str,
        storage_path: str,
        media_type: str,
        mime_type: str,
        size_bytes: int,
    ) -> dict[str, Any]:
        session_key = str(session_id)
        report_session = self._require_report_session(session_key)
        media_id = str(uuid4())
        report_session["media"].append(
            {
                "id": media_id,
                "storageBucket": storage_bucket,
                "storagePath": storage_path,
                "mediaType": media_type,
                "mimeType": mime_type,
                "sizeBytes": size_bytes,
            }
        )
        return {
            "mediaId": media_id,
            "storageBucket": storage_bucket,
            "storagePath": storage_path,
            "mediaType": media_type,
            "idempotent": False,
        }

    def analyze_report_session(self, session_id: UUID) -> dict[str, Any]:
        report_session = self._require_report_session(str(session_id))
        analysis = self._build_analysis(report_session)
        report_session["analysis"] = analysis
        return {
            "sessionId": report_session["id"],
            "status": "analyzed",
            "predictedDepartmentId": analysis["departmentId"],
            "predictedCategoryId": analysis["category"]["id"],
            "predictedSeverity": analysis["severity"],
            "aiConfidence": analysis["confidence"],
            "isEmergencyCandidate": analysis["isEmergency"],
            "emergencyType": analysis["emergencyType"],
            "aiSummary": analysis["summary"],
        }

    def get_duplicate_candidates(self, session_id: UUID) -> dict[str, Any]:
        report_session = self._require_report_session(str(session_id))
        analysis = report_session["analysis"] or self._build_analysis(report_session)
        report_session["analysis"] = analysis
        candidates = []
        for issue in self._issues.values():
            distance = _distance_meters(
                report_session["latitude"],
                report_session["longitude"],
                issue["location"]["latitude"],
                issue["location"]["longitude"],
            )
            if distance > 300:
                continue
            same_department = issue["departmentId"] == analysis["departmentId"]
            same_emergency = issue.get("emergencyType") == analysis["emergencyType"] if analysis["emergencyType"] else True
            if not same_department and not same_emergency:
                continue
            score = max(55.0, 100.0 - min(distance / 3.0, 40.0))
            candidates.append(
                {
                    "issueId": issue["id"],
                    "publicId": issue["publicId"],
                    "title": issue["title"],
                    "status": issue["status"],
                    "priorityScore": issue["priorityScore"],
                    "supportCount": issue["supportCount"],
                    "verificationCount": issue["verificationCount"],
                    "distanceMeters": distance,
                    "combinedScore": score,
                    "imageSimilarity": 72.0 if report_session["media"] else None,
                    "recommendedAction": "support_existing",
                    "previewMedia": [],
                }
            )
        candidates.sort(key=lambda item: (-item["combinedScore"], item["distanceMeters"]))
        return {
            "sessionId": report_session["id"],
            "status": "duplicate_review_ready" if candidates else "clear_to_create",
            "predictedCategory": analysis["category"],
            "predictedDepartment": {"id": analysis["departmentId"], "name": DEPARTMENTS[analysis["departmentId"]]["name"]},
            "predictedSeverity": analysis["severity"],
            "aiConfidence": analysis["confidence"],
            "isEmergencyCandidate": analysis["isEmergency"],
            "emergencyType": analysis["emergencyType"],
            "emergencyConfidence": analysis["confidence"] if analysis["isEmergency"] else None,
            "analysisSummary": analysis["summary"],
            "candidates": candidates,
        }

    def apply_merge_action(
        self,
        actor: ActorContext,
        *,
        report_session_id: UUID,
        target_issue_id: UUID,
        action: str,
        notes: str | None,
    ) -> dict[str, Any]:
        report_session = self._require_report_session(str(report_session_id))
        issue = self._require_issue(str(target_issue_id))
        report_session["mergeAction"] = action
        report_session["targetIssueId"] = issue["id"]
        if action != "continue_new_issue":
            issue["supportCount"] += 1
            issue["verificationCount"] += 1
            issue["evidenceCount"] += len(report_session["media"])
            issue["priorityScore"] = round(issue["priorityScore"] + 6.0 + len(report_session["media"]), 1)
            issue["updatedAt"] = _now_iso()
            issue["timeline"].append(
                _timeline_entry(
                    "merge",
                    action,
                    "Additional evidence and community support were merged into this issue.",
                    actor.full_name,
                )
            )
            self._append_notification(
                issue["reporterId"],
                "duplicate_merge",
                "A nearby duplicate strengthened your issue",
                f"{actor.full_name} supported {issue['publicId']} with additional evidence.",
                deep_link=f"/issues/{issue['id']}",
            )
            self._audit_logs.append(_audit_entry("issue", issue["id"], "duplicate_merge_applied", str(actor.user_id), actor.full_name))
        return {"result": "ok", "targetIssueId": issue["id"], "action": action}

    def finalize_report_session(self, actor: ActorContext, session_id: UUID) -> dict[str, Any]:
        report_session = self._require_report_session(str(session_id))
        if report_session["finalIssueId"]:
            issue = self._require_issue(report_session["finalIssueId"])
            return {"issueId": issue["id"], "publicId": issue["publicId"], "status": issue["status"], "isEmergency": issue["isEmergency"], "idempotent": True}

        analysis = report_session["analysis"] or self._build_analysis(report_session)
        report_session["analysis"] = analysis
        issue_id = str(uuid4())
        public_id = f"CTS-{self._issue_counter}"
        self._issue_counter += 1
        created_at = _now_iso()
        department = DEPARTMENTS[analysis["departmentId"]]
        issue = {
            "id": issue_id,
            "publicId": public_id,
            "title": report_session["title"],
            "description": report_session["description"],
            "status": "triaged" if analysis["isEmergency"] else "submitted",
            "communityState": "emergency" if analysis["isEmergency"] else "active",
            "severity": analysis["severity"],
            "priorityScore": analysis["priorityScore"],
            "verificationCount": 0,
            "supportCount": 0,
            "evidenceCount": len(report_session["media"]),
            "isEmergency": analysis["isEmergency"],
            "emergencyType": analysis["emergencyType"],
            "departmentId": department["id"],
            "departmentName": department["name"],
            "reporterId": str(actor.user_id),
            "reporterName": actor.full_name,
            "cityId": report_session["cityId"],
            "societyId": report_session["societyId"],
            "createdAt": created_at,
            "updatedAt": created_at,
            "addressText": report_session["addressText"],
            "location": {"latitude": report_session["latitude"], "longitude": report_session["longitude"]},
            "aiConfidence": analysis["confidence"],
            "aiSummary": analysis["summary"],
            "media": [
                {
                    "id": str(uuid4()),
                    "contextType": "issue",
                    "contextId": issue_id,
                    "mediaType": media["mediaType"],
                    "url": "",
                    "thumbnailUrl": None,
                    "mimeType": media["mimeType"],
                    "sizeBytes": media["sizeBytes"],
                    "createdAt": created_at,
                }
                for media in report_session["media"]
            ],
            "timeline": [_timeline_entry("issue", "created", "Issue created from citizen report session.", actor.full_name)],
            "comments": [],
            "currentAssignment": {
                "departmentId": department["id"],
                "departmentName": department["name"],
                "officerUserId": None,
                "officerName": None,
                "status": "triaged" if analysis["isEmergency"] else "submitted",
                "assignedAt": created_at,
            },
            "latestResolution": None,
            "ratings": [],
            "supportUsers": set(),
            "verificationUsers": set(),
        }
        self._issues[issue_id] = issue
        report_session["finalIssueId"] = issue_id
        self._append_notification(
            str(actor.user_id),
            "issue_created",
            "Issue reported successfully",
            f"Your issue {public_id} has been created and routed for action.",
            deep_link=f"/issues/{issue_id}",
        )
        if analysis["isEmergency"]:
            self._escalations.append(
                {
                    "id": str(uuid4()),
                    "issue": {"id": issue_id, "publicId": public_id, "title": issue["title"]},
                    "city": {"id": CITY_ID_STR, "name": CITY_NAME},
                    "department": {"id": department["id"], "name": department["name"]},
                    "fromRole": "system",
                    "toRole": "admin",
                    "reason": "Emergency issue skipped the normal queue and entered the emergency command flow.",
                    "status": "open",
                    "createdAt": created_at,
                }
            )
        self._audit_logs.append(_audit_entry("issue", issue_id, "issue_created", str(actor.user_id), actor.full_name))
        return {"issueId": issue_id, "publicId": public_id, "status": issue["status"], "isEmergency": issue["isEmergency"], "idempotent": False}

    def list_issues(
        self,
        *,
        status: str | None = None,
        city_id: UUID | None = None,
        department_id: UUID | None = None,
        society_id: UUID | None = None,
        is_emergency: bool | None = None,
        near_lat: float | None = None,
        near_lng: float | None = None,
        radius_meters: float | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        rows = list(self._issues.values())
        if status:
            rows = [issue for issue in rows if issue["status"] == status]
        if city_id:
            rows = [issue for issue in rows if issue["cityId"] == str(city_id)]
        if department_id:
            rows = [issue for issue in rows if issue["departmentId"] == str(department_id)]
        if society_id:
            rows = [issue for issue in rows if issue["societyId"] == str(society_id)]
        if is_emergency is not None:
            rows = [issue for issue in rows if issue["isEmergency"] == is_emergency]
        if near_lat is not None and near_lng is not None and radius_meters is not None:
            rows = [
                issue
                for issue in rows
                if _distance_meters(near_lat, near_lng, issue["location"]["latitude"], issue["location"]["longitude"]) <= radius_meters
            ]
        rows.sort(key=lambda issue: issue["createdAt"], reverse=True)
        return [self._to_issue_list_item(issue) for issue in rows[:limit]]

    def list_nearby_issues(self, latitude: float, longitude: float, radius_meters: float) -> list[dict[str, Any]]:
        results = []
        for issue in self._issues.values():
            distance = _distance_meters(latitude, longitude, issue["location"]["latitude"], issue["location"]["longitude"])
            if distance > radius_meters:
                continue
            item = self._to_issue_list_item(issue)
            item["distanceMeters"] = distance
            item["location"] = issue["location"]
            results.append(item)
        results.sort(key=lambda item: item["distanceMeters"])
        return results

    def list_emergency_issue_summaries(self, department_id: UUID | None = None) -> list[dict[str, Any]]:
        rows = [
            issue
            for issue in self._issues.values()
            if issue["isEmergency"] and (department_id is None or issue["departmentId"] == str(department_id))
        ]
        rows.sort(key=lambda issue: (-issue["priorityScore"], issue["updatedAt"]))
        return [self._to_issue_list_item(issue) for issue in rows]

    def get_department_emergency_queue(self, department_id: UUID) -> list[dict[str, Any]]:
        return [fallback_department_queue_item(issue) for issue in self._issues.values() if issue["isEmergency"] and issue["departmentId"] == str(department_id)]

    def get_issue_detail(self, issue_id: UUID) -> dict[str, Any]:
        return self._to_issue_detail(self._require_issue(str(issue_id)))

    def list_issue_timeline(self, issue_id: UUID) -> list[dict[str, Any]]:
        return list(self._require_issue(str(issue_id))["timeline"])

    def list_issue_comments(self, issue_id: UUID) -> list[dict[str, Any]]:
        return list(self._require_issue(str(issue_id))["comments"])

    def create_issue_comment(self, actor: ActorContext, issue_id: UUID, message: str, parent_comment_id: UUID | None) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        comment = {
            "id": str(uuid4()),
            "user": {"id": str(actor.user_id), "fullName": actor.full_name},
            "message": message,
            "createdAt": _now_iso(),
            "parentCommentId": str(parent_comment_id) if parent_comment_id else None,
        }
        issue["comments"].append(comment)
        issue["timeline"].append(_timeline_entry("comment", "created", "Comment added to the issue.", actor.full_name))
        issue["updatedAt"] = comment["createdAt"]
        self._audit_logs.append(_audit_entry("issue", issue["id"], "comment_created", str(actor.user_id), actor.full_name))
        return comment

    def create_issue_support(self, actor: ActorContext, issue_id: UUID) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        user_key = str(actor.user_id)
        if user_key not in issue["supportUsers"]:
            issue["supportUsers"].add(user_key)
            issue["supportCount"] += 1
            issue["priorityScore"] = round(issue["priorityScore"] + 2.0, 1)
            issue["updatedAt"] = _now_iso()
        issue["timeline"].append(_timeline_entry("support", "created", "Citizen support recorded.", actor.full_name))
        self._append_notification(issue["reporterId"], "issue_supported", "Your issue gained support", f"{actor.full_name} supported {issue['publicId']}.", deep_link=f"/issues/{issue['id']}")
        return {"issueId": issue["id"], "supportCount": issue["supportCount"]}

    def delete_issue_support(self, actor: ActorContext, issue_id: UUID) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        user_key = str(actor.user_id)
        if user_key in issue["supportUsers"]:
            issue["supportUsers"].remove(user_key)
            issue["supportCount"] = max(issue["supportCount"] - 1, 0)
            issue["updatedAt"] = _now_iso()
        return {"issueId": issue["id"], "supportCount": issue["supportCount"]}

    def create_issue_verification(self, actor: ActorContext, issue_id: UUID, decision: str, notes: str | None) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        if decision == "verified" and str(actor.user_id) not in issue["verificationUsers"]:
            issue["verificationUsers"].add(str(actor.user_id))
            issue["verificationCount"] += 1
            issue["priorityScore"] = round(issue["priorityScore"] + 3.0, 1)
        issue["updatedAt"] = _now_iso()
        issue["timeline"].append(_timeline_entry("verification", decision, notes or "Verification recorded.", actor.full_name))
        return {"issueId": issue["id"], "verificationCount": issue["verificationCount"], "decision": decision}

    def reopen_issue(self, actor: ActorContext, issue_id: UUID, reason: str) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        issue["status"] = "reopened"
        issue["communityState"] = "active"
        issue["updatedAt"] = _now_iso()
        issue["timeline"].append(_timeline_entry("issue", "reopened", reason, actor.full_name))
        self._append_notification(issue["departmentId"], "issue_reopened", "Issue reopened", f"{issue['publicId']} was reopened by the reporter.", deep_link=f"/issues/{issue['id']}")
        return {"issueId": issue["id"], "status": issue["status"]}

    def assign_issue(self, actor: ActorContext, issue_id: UUID, officer_user_id: UUID | None, assignment_reason: str | None) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        issue["currentAssignment"]["officerUserId"] = str(officer_user_id) if officer_user_id else None
        issue["currentAssignment"]["officerName"] = "Assigned Officer" if officer_user_id else None
        issue["status"] = "assigned"
        issue["currentAssignment"]["status"] = "assigned"
        issue["updatedAt"] = _now_iso()
        issue["timeline"].append(_timeline_entry("assignment", "assigned", assignment_reason or "Issue assigned to an officer.", actor.full_name))
        return {"issueId": issue["id"], "status": issue["status"]}

    def transfer_issue(self, actor: ActorContext, issue_id: UUID, to_department_id: UUID, reason: str) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        department = DEPARTMENTS.get(str(to_department_id), DEPARTMENTS[ROADS_DEPARTMENT_ID_STR])
        issue["departmentId"] = department["id"]
        issue["departmentName"] = department["name"]
        issue["currentAssignment"]["departmentId"] = department["id"]
        issue["currentAssignment"]["departmentName"] = department["name"]
        issue["updatedAt"] = _now_iso()
        issue["timeline"].append(_timeline_entry("transfer", "department_changed", reason, actor.full_name))
        return {"issueId": issue["id"], "departmentId": department["id"]}

    def update_issue_status(self, actor: ActorContext, issue_id: UUID, status: str, message: str | None) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        issue["status"] = status
        issue["currentAssignment"]["status"] = status
        issue["updatedAt"] = _now_iso()
        issue["timeline"].append(_timeline_entry("status", status, message or f"Issue status changed to {status}.", actor.full_name))
        self._append_notification(issue["reporterId"], "status_changed", "Issue status updated", f"{issue['publicId']} moved to {status}.", deep_link=f"/issues/{issue['id']}")
        return {"issueId": issue["id"], "status": status}

    def create_issue_resolution(self, actor: ActorContext, issue_id: UUID, notes: str) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        resolution = {
            "id": str(uuid4()),
            "notes": notes,
            "submittedAt": _now_iso(),
            "submittedBy": {"id": str(actor.user_id), "fullName": actor.full_name},
        }
        issue["latestResolution"] = resolution
        issue["status"] = "resolution_submitted"
        issue["currentAssignment"]["status"] = "resolution_submitted"
        issue["updatedAt"] = resolution["submittedAt"]
        issue["timeline"].append(_timeline_entry("resolution", "submitted", "Resolution submitted for citizen confirmation.", actor.full_name))
        self._append_notification(issue["reporterId"], "confirmation_required", "Resolution confirmation required", f"The department submitted a resolution for {issue['publicId']}.", deep_link=f"/issues/{issue['id']}")
        self._audit_logs.append(_audit_entry("resolution", resolution["id"], "resolution_submitted", str(actor.user_id), actor.full_name))
        return resolution

    def create_issue_confirmation(self, actor: ActorContext, issue_id: UUID, resolution_id: UUID, decision: str, feedback: str | None) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        if not issue.get("latestResolution") or issue["latestResolution"]["id"] != str(resolution_id):
            raise not_found("resolution_not_found", "Resolution not found for this issue.")
        issue["updatedAt"] = _now_iso()
        issue["timeline"].append(_timeline_entry("confirmation", decision, feedback or "Citizen confirmation submitted.", actor.full_name))
        if decision == "fixed":
            issue["status"] = "resolved"
            issue["communityState"] = "resolved"
            self._append_notification(issue["departmentId"], "issue_resolved", f"{issue['publicId']} resolved", "Citizen confirmed the resolution as fixed.")
        else:
            issue["status"] = "reopened"
            issue["communityState"] = "active"
            issue["priorityScore"] = round(issue["priorityScore"] + 4.0, 1)
            self._append_notification(issue["departmentId"], "issue_reopened", f"{issue['publicId']} needs more work", f"Citizen marked the resolution as {decision}.")
        return {"issueId": issue["id"], "status": issue["status"], "decision": decision}

    def create_issue_rating(self, actor: ActorContext, issue_id: UUID, resolution_id: UUID, rating: int, feedback: str | None) -> dict[str, Any]:
        issue = self._require_issue(str(issue_id))
        if not issue.get("latestResolution") or issue["latestResolution"]["id"] != str(resolution_id):
            raise not_found("resolution_not_found", "Resolution not found for this issue.")
        entry = {"rating": rating, "feedback": feedback, "userId": str(actor.user_id), "createdAt": _now_iso()}
        issue["ratings"].append(entry)
        issue["timeline"].append(_timeline_entry("rating", "submitted", f"Citizen rated the outcome {rating}/5.", actor.full_name))
        return {"issueId": issue["id"], "rating": rating}

    def list_notifications(self, actor: ActorContext, limit: int) -> list[dict[str, Any]]:
        self._ensure_actor_notification_channel(actor)
        rows = list(self._notifications.get(str(actor.user_id), []))
        rows.sort(key=lambda item: item["createdAt"], reverse=True)
        return rows[:limit]

    def list_notifications_for_user(self, user_id: UUID, limit: int) -> list[dict[str, Any]]:
        self._ensure_user_notification_channel(user_id)
        rows = list(self._notifications.get(str(user_id), []))
        rows.sort(key=lambda item: item["createdAt"], reverse=True)
        return rows[:limit]

    def mark_all_notifications_read(self, actor: ActorContext) -> dict[str, Any]:
        for item in self._notifications.get(str(actor.user_id), []):
            item["readAt"] = _now_iso()
            item["status"] = "read"
        return {"status": "ok"}

    def mark_all_notifications_read_for_user(self, user_id: UUID) -> dict[str, Any]:
        for item in self._notifications.get(str(user_id), []):
            item["readAt"] = _now_iso()
            item["status"] = "read"
        return {"status": "ok"}

    def mark_notification_read(self, actor: ActorContext, notification_id: UUID) -> dict[str, Any]:
        for item in self._notifications.get(str(actor.user_id), []):
            if item["id"] == str(notification_id):
                item["readAt"] = _now_iso()
                item["status"] = "read"
                return {"status": "ok"}
        raise not_found("notification_not_found", "Notification not found.")

    def mark_notification_read_for_user(self, user_id: UUID, notification_id: UUID) -> dict[str, Any]:
        for item in self._notifications.get(str(user_id), []):
            if item["id"] == str(notification_id):
                item["readAt"] = _now_iso()
                item["status"] = "read"
                return {"status": "ok"}
        raise not_found("notification_not_found", "Notification not found.")

    def get_department_dashboard(self, department_id: UUID) -> dict[str, Any]:
        dept_key = str(department_id)
        rows = [issue for issue in self._issues.values() if issue["departmentId"] == dept_key]
        queue_totals: dict[str, int] = {}
        for issue in rows:
            queue_totals[issue["status"]] = queue_totals.get(issue["status"], 0) + 1
        return {
            "department": {
                "id": dept_key,
                "name": DEPARTMENTS.get(dept_key, DEPARTMENTS[ROADS_DEPARTMENT_ID_STR])["name"],
                "cityId": CITY_ID_STR,
                "cityName": CITY_NAME,
            },
            "queueTotals": queue_totals or {"submitted": 0},
            "openEmergencies": len([issue for issue in rows if issue["isEmergency"]]),
            "sla": {"warningCount": 1, "breachedCount": 0},
            "avgAgeHours": round(sum(_age_hours(issue["createdAt"]) for issue in rows) / max(len(rows), 1), 1),
            "highPriorityIssues": [self._to_issue_list_item(issue) for issue in sorted(rows, key=lambda item: -item["priorityScore"])[:6]],
            "lastIssueUpdatedAt": max((issue["updatedAt"] for issue in rows), default=None),
        }

    def get_admin_summary(self, city_id: UUID | None = None) -> dict[str, Any]:
        rows = [issue for issue in self._issues.values() if city_id is None or issue["cityId"] == str(city_id)]
        status_breakdown = _count_rows(rows, "status")
        severity_breakdown = _count_rows(rows, "severity")
        return {
            "scope": {"cityId": str(city_id) if city_id else CITY_ID_STR},
            "totals": {
                "totalIssues": len(rows),
                "activeIssues": len([issue for issue in rows if issue["status"] not in {"resolved", "archived"}]),
                "resolvedIssues": len([issue for issue in rows if issue["status"] == "resolved"]),
                "openEmergencies": len([issue for issue in rows if issue["isEmergency"] and issue["status"] != "resolved"]),
                "pendingNotifications": sum(1 for items in self._notifications.values() for item in items if item["status"] != "read"),
                "openEscalations": len([item for item in self._escalations if item["status"] == "open"]),
                "avgPriorityScore": round(sum(issue["priorityScore"] for issue in rows) / max(len(rows), 1), 1),
                "lastIssueUpdatedAt": max((issue["updatedAt"] for issue in rows), default=None),
            },
            "statusBreakdown": status_breakdown,
            "severityBreakdown": severity_breakdown,
            "topDepartments": self.get_department_performance(city_id=city_id, limit=5),
        }

    def get_admin_heatmap(
        self,
        *,
        city_id: UUID | None,
        department_id: UUID | None,
        is_emergency: bool | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        rows = [issue for issue in self._issues.values() if city_id is None or issue["cityId"] == str(city_id)]
        if department_id:
            rows = [issue for issue in rows if issue["departmentId"] == str(department_id)]
        if is_emergency is not None:
            rows = [issue for issue in rows if issue["isEmergency"] == is_emergency]
        buckets: dict[tuple[float, float], dict[str, Any]] = {}
        for issue in rows:
            lat_bucket = round(issue["location"]["latitude"], 3)
            lng_bucket = round(issue["location"]["longitude"], 3)
            key = (lat_bucket, lng_bucket)
            bucket = buckets.setdefault(
                key,
                {
                    "activityDate": issue["createdAt"][:10],
                    "isEmergency": issue["isEmergency"],
                    "latitudeBucket": lat_bucket,
                    "longitudeBucket": lng_bucket,
                    "issueCount": 0,
                },
            )
            bucket["issueCount"] += 1
        return sorted(buckets.values(), key=lambda item: item["issueCount"], reverse=True)[:limit]

    def get_admin_funnel(self, city_id: UUID | None = None) -> list[dict[str, Any]]:
        rows = [issue for issue in self._issues.values() if city_id is None or issue["cityId"] == str(city_id)]
        counts = _count_rows(rows, "status")
        return [{"city": {"id": CITY_ID_STR, "name": CITY_NAME}, "status": item["status"], "issueCount": item["issueCount"]} for item in counts]

    def get_department_performance(self, city_id: UUID | None = None, limit: int = 100) -> list[dict[str, Any]]:
        results = []
        for department in DEPARTMENTS.values():
            if city_id and department["cityId"] != str(city_id):
                continue
            rows = [issue for issue in self._issues.values() if issue["departmentId"] == department["id"]]
            ratings = [entry["rating"] for issue in rows for entry in issue["ratings"]]
            results.append(
                {
                    "departmentId": department["id"],
                    "departmentName": department["name"],
                    "city": {"id": CITY_ID_STR, "name": CITY_NAME},
                    "cityId": CITY_ID_STR,
                    "cityName": CITY_NAME,
                    "totalIssues": len(rows),
                    "activeIssues": len([issue for issue in rows if issue["status"] not in {"resolved", "archived"}]),
                    "inProgressIssues": len([issue for issue in rows if issue["status"] in {"assigned", "in_progress", "resolution_submitted"}]),
                    "resolvedIssues": len([issue for issue in rows if issue["status"] == "resolved"]),
                    "openEmergencyIssues": len([issue for issue in rows if issue["isEmergency"] and issue["status"] != "resolved"]),
                    "avgAgeHours": round(sum(_age_hours(issue["createdAt"]) for issue in rows) / max(len(rows), 1), 1),
                    "avgRating": round(sum(ratings) / max(len(ratings), 1), 1) if ratings else 0.0,
                    "lastIssueUpdatedAt": max((issue["updatedAt"] for issue in rows), default=None),
                }
            )
        results.sort(key=lambda item: (-item["totalIssues"], item["departmentName"]))
        return results[:limit]

    def list_issue_escalations(self, city_id: UUID | None = None, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        rows = list(self._escalations)
        if city_id:
            rows = [item for item in rows if item["city"]["id"] == str(city_id)]
        if status:
            rows = [item for item in rows if item["status"] == status]
        return rows[:limit]

    def list_audit_logs(
        self,
        *,
        entity_type: str | None = None,
        entity_id: UUID | None = None,
        actor_user_id: UUID | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        rows = list(self._audit_logs)
        if entity_type:
            rows = [row for row in rows if row["entityType"] == entity_type]
        if entity_id:
            rows = [row for row in rows if row["entityId"] == str(entity_id)]
        if actor_user_id:
            rows = [row for row in rows if row.get("actor", {}).get("userId") == str(actor_user_id)]
        rows.sort(key=lambda row: row["createdAt"], reverse=True)
        return rows[:limit]

    def _build_analysis(self, report_session: dict[str, Any]) -> dict[str, Any]:
        text = f"{report_session['title']} {report_session['description']}".lower()
        category_key = "roads"
        department_id = ROADS_DEPARTMENT_ID_STR
        severity = "medium"
        emergency_type = None
        is_emergency = False

        if any(keyword in text for keyword in ("fire", "smoke", "burn")):
            category_key = "emergency"
            department_id = FIRE_DEPARTMENT_ID_STR
            severity = "critical"
            emergency_type = "fire"
            is_emergency = True
        elif any(keyword in text for keyword in ("gas", "leakage", "gas smell")):
            category_key = "emergency"
            department_id = FIRE_DEPARTMENT_ID_STR
            severity = "critical"
            emergency_type = "gas_leakage"
            is_emergency = True
        elif any(keyword in text for keyword in ("collapse", "caved", "subsidence")):
            category_key = "emergency"
            department_id = DISASTER_DEPARTMENT_ID_STR
            severity = "critical"
            emergency_type = "road_collapse"
            is_emergency = True
        elif any(keyword in text for keyword in ("flood", "waterlogging")):
            category_key = "water"
            department_id = DISASTER_DEPARTMENT_ID_STR
            severity = "high"
            emergency_type = "flooding"
            is_emergency = True
        elif any(keyword in text for keyword in ("wire", "electric", "streetlight", "transformer")):
            category_key = "electrical"
            department_id = "13000000-0000-0000-0000-000000000003"
            severity = "high" if "wire" in text else "medium"
            emergency_type = "live_electric_wire" if "wire" in text else None
            is_emergency = "wire" in text
        elif any(keyword in text for keyword in ("water", "sewage", "drain")):
            category_key = "water"
            department_id = "13000000-0000-0000-0000-000000000002"
            severity = "high" if "sewage" in text else "medium"
        elif any(keyword in text for keyword in ("garbage", "waste", "dustbin")):
            category_key = "cleanliness"
            department_id = "13000000-0000-0000-0000-000000000004"
            severity = "medium"

        confidence = 92.0 if is_emergency else 86.0
        priority_score = 95.0 if is_emergency else 68.0 if severity == "high" else 54.0
        return {
            "category": CATEGORY_MAP[category_key],
            "departmentId": department_id,
            "severity": severity,
            "confidence": confidence,
            "isEmergency": is_emergency,
            "emergencyType": emergency_type,
            "priorityScore": priority_score,
            "summary": f"AI categorized this report as {CATEGORY_MAP[category_key]['name']} and routed it to {DEPARTMENTS[department_id]['name']}.",
        }

    def _ensure_actor_notification_channel(self, actor: ActorContext) -> None:
        self._ensure_user_notification_channel(actor.user_id)

    def _ensure_user_notification_channel(self, user_id: UUID) -> None:
        actor_key = str(user_id)
        if actor_key not in self._notifications:
            self._notifications[actor_key] = [
                {
                    "id": str(uuid4()),
                    "eventType": "welcome",
                    "title": "Welcome to CitiSetu",
                    "message": "Your demo session is active and live workflow updates will appear here.",
                    "channel": "in_app",
                    "status": "unread",
                    "deepLink": "/citizen/dashboard",
                    "payload": {},
                    "readAt": None,
                    "createdAt": _now_iso(),
                }
            ]

    def _append_notification(
        self,
        user_or_scope: str,
        event_type: str,
        title: str,
        message: str,
        *,
        deep_link: str | None = None,
    ) -> None:
        items = self._notifications.setdefault(user_or_scope, [])
        items.append(
            {
                "id": str(uuid4()),
                "eventType": event_type,
                "title": title,
                "message": message,
                "channel": "in_app",
                "status": "unread",
                "deepLink": deep_link,
                "payload": {},
                "readAt": None,
                "createdAt": _now_iso(),
            }
        )

    def _require_issue(self, issue_id: str) -> dict[str, Any]:
        issue = self._issues.get(issue_id)
        if issue is None:
            raise not_found("issue_not_found", "Issue not found.")
        return issue

    def _require_report_session(self, session_id: str) -> dict[str, Any]:
        report_session = self._report_sessions.get(session_id)
        if report_session is None:
            raise not_found("report_session_not_found", "Report session not found.")
        return report_session

    def _to_issue_list_item(self, issue: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": issue["id"],
            "publicId": issue["publicId"],
            "title": issue["title"],
            "status": issue["status"],
            "communityState": issue["communityState"],
            "severity": issue["severity"],
            "priorityScore": issue["priorityScore"],
            "verificationCount": issue["verificationCount"],
            "supportCount": issue["supportCount"],
            "evidenceCount": issue["evidenceCount"],
            "isEmergency": issue["isEmergency"],
            "department": {"id": issue["departmentId"], "name": issue["departmentName"]},
            "reporter": {"id": issue["reporterId"], "fullName": issue["reporterName"]},
            "createdAt": issue["createdAt"],
        }

    def _to_issue_detail(self, issue: dict[str, Any]) -> dict[str, Any]:
        data = self._to_issue_list_item(issue)
        data.update(
            {
                "description": issue["description"],
                "aiConfidence": issue["aiConfidence"],
                "aiSummary": issue["aiSummary"],
                "emergencyType": issue.get("emergencyType"),
                "addressText": issue["addressText"],
                "location": issue["location"],
                "currentAssignment": issue["currentAssignment"],
                "latestResolution": issue["latestResolution"],
                "media": issue["media"],
                "updatedAt": issue["updatedAt"],
            }
        )
        return data


@lru_cache
def get_demo_runtime_store() -> DemoRuntimeStore:
    return DemoRuntimeStore()


def _now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _timeline_entry(event_type: str, subtype: str, message: str, actor_name: str) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "createdAt": _now_iso(),
        "type": event_type,
        "subtype": subtype,
        "message": message,
        "actorName": actor_name,
    }


def _audit_entry(entity_type: str, entity_id: str, action: str, actor_user_id: str, actor_name: str) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "actor": {"userId": actor_user_id, "fullName": actor_name},
        "entityType": entity_type,
        "entityId": entity_id,
        "action": action,
        "createdAt": _now_iso(),
    }


def _count_rows(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for row in rows:
        value = str(row.get(key) or "unknown")
        counts[value] = counts.get(value, 0) + 1
    return [
        {"status" if key == "status" else "severity": label, "issueCount": count}
        for label, count in sorted(counts.items(), key=lambda item: item[0])
    ]


def _age_hours(created_at: str) -> float:
    created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    return (datetime.now(UTC) - created).total_seconds() / 3600.0


def _distance_meters(lat_a: float, lng_a: float, lat_b: float, lng_b: float) -> float:
    lat_factor = 111_000
    lng_factor = 111_000 * cos(radians((lat_a + lat_b) / 2.0))
    return sqrt(((lat_a - lat_b) * lat_factor) ** 2 + ((lng_a - lng_b) * lng_factor) ** 2)
