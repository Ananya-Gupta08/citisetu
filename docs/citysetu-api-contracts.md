# CitiSetu API Contracts

This document is the implementation contract for the MVP backend and frontend.

- Base path: `/api/v1`
- Auth model: `Bearer` token using Supabase access tokens validated by FastAPI
- Default response type: `application/json`
- Time format: ISO 8601 UTC
- Identifier type: `uuid`

## Conventions

### Success envelope

```json
{
  "data": {},
  "meta": {
    "requestId": "2fc37790-6b3c-4d52-b7ac-d1b2dd6d9e95"
  }
}
```

### Error envelope

```json
{
  "error": {
    "code": "duplicate_candidates_found",
    "message": "Potential duplicate issues were found for this report session.",
    "details": {}
  },
  "meta": {
    "requestId": "2fc37790-6b3c-4d52-b7ac-d1b2dd6d9e95"
  }
}
```

### Pagination

Cursor pagination is preferred for issue lists and notification feeds.

```json
{
  "data": [],
  "meta": {
    "nextCursor": "eyJjcmVhdGVkQXQiOiIyMDI2LTA2LTI1VDEwOjAwOjAwWiIsImlkIjoiLi4uIn0="
  }
}
```

## Auth and Session

### `GET /auth/me`

Returns the authenticated profile, primary role, city, society, and department memberships.

```json
{
  "data": {
    "id": "uuid",
    "fullName": "Ananya Gupta",
    "email": "user@example.com",
    "phone": "+919999999999",
    "city": {
      "id": "uuid",
      "name": "Gurugram"
    },
    "society": {
      "id": "uuid",
      "name": "Palm Heights"
    },
    "primaryRole": "citizen",
    "roles": [
      {
        "role": "citizen",
        "scopeType": "city",
        "scopeId": "uuid"
      }
    ],
    "departmentMemberships": []
  }
}
```

## Master Data

### `GET /master/cities`
### `GET /master/localities?cityId={uuid}`
### `GET /master/societies?cityId={uuid}&localityId={uuid}`
### `GET /master/departments?cityId={uuid}`
### `GET /master/categories`
### `GET /master/issue-types?categoryId={uuid}`

All master data endpoints return arrays of reference records used by signup, filters, and reporting.

## Report Sessions and Smart Duplicate Merge

This is the core issue-intake contract. A citizen starts a report session before a real issue row is created.

### `POST /report-sessions`

Creates a draft report session.

Request:

```json
{
  "title": "Large pothole near Gate 2",
  "description": "A deep pothole is causing bikes to skid.",
  "cityId": "uuid",
  "localityId": "uuid",
  "societyId": "uuid",
  "addressText": "Gate 2, Palm Heights, Sector 56",
  "latitude": 28.4354,
  "longitude": 77.1032
}
```

Response:

```json
{
  "data": {
    "sessionId": "uuid",
    "status": "draft"
  }
}
```

Validation:

- `title` max 150 chars
- `description` max 2000 chars
- `latitude` and `longitude` required

### `POST /report-sessions/{sessionId}/media/upload-url`

Returns a signed upload URL for session media.

Request:

```json
{
  "fileName": "pothole-front.jpg",
  "mimeType": "image/jpeg",
  "sizeBytes": 412003
}
```

Response:

```json
{
  "data": {
    "uploadUrl": "https://...",
    "storagePath": "report-sessions/{sessionId}/pothole-front.jpg",
    "expiresAt": "2026-06-25T10:30:00Z"
  }
}
```

### `POST /report-sessions/{sessionId}/media/complete`

Registers uploaded media after the client finishes the signed upload.

Request:

```json
{
  "storageBucket": "issue-evidence",
  "storagePath": "report-sessions/{sessionId}/pothole-front.jpg",
  "mediaType": "image",
  "mimeType": "image/jpeg",
  "sizeBytes": 412003
}
```

Behavior:

- This endpoint must be idempotent.
- Repeating the same request for the same `(storageBucket, storagePath)` must return success without creating a duplicate media row.

### `POST /report-sessions/{sessionId}/analyze`

Triggers Redis-backed AI processing for categorization, emergency detection, and duplicate analysis.

AI audit behavior:

- analysis records are created against the `reportSessionId`
- a linked `issueId` may be added later if the session becomes or merges into a tracked issue outcome

Response:

```json
{
  "data": {
    "sessionId": "uuid",
    "status": "processing"
  }
}
```

### `GET /report-sessions/{sessionId}/duplicate-candidates`

Returns the best matches for Smart Duplicate Merge.

Response:

```json
{
  "data": {
    "sessionId": "uuid",
    "status": "duplicate_review",
    "predictedCategory": {
      "id": "uuid",
      "name": "Roads & Infrastructure"
    },
    "predictedSeverity": "high",
    "isEmergencyCandidate": false,
    "candidates": [
      {
        "issueId": "uuid",
        "publicId": "ISS-00001024",
        "title": "Deep pothole outside Palm Heights Gate 2",
        "status": "assigned",
        "priorityScore": 72.4,
        "supportCount": 18,
        "verificationCount": 7,
        "distanceMeters": 31.2,
        "combinedScore": 91.3,
        "recommendedAction": "support_existing",
        "previewMedia": [
          {
            "url": "https://signed-url"
          }
        ]
      }
    ]
  }
}
```

### `POST /report-sessions/{sessionId}/merge-actions`

Applies the citizen's duplicate-resolution choice.

Request:

```json
{
  "targetIssueId": "uuid",
  "action": "add_evidence",
  "notes": "Uploading a clearer side angle taken this morning."
}
```

Allowed actions:

- `support_existing`
- `add_photos`
- `add_camera_angle`
- `add_evidence`
- `continue_new_issue`

Behavior:

- The first four actions attach evidence to the target issue and update support, verification, evidence, and priority state.
- `continue_new_issue` does not merge media; it unlocks session finalization into a new issue.

Response:

```json
{
  "data": {
    "sessionId": "uuid",
    "result": "merged_into_existing_issue",
    "targetIssueId": "uuid"
  }
}
```

### `POST /report-sessions/{sessionId}/finalize`

Creates a new issue from the session only when:

- no strong duplicate exists, or
- the citizen explicitly confirmed `continue_new_issue`

Response:

```json
{
  "data": {
    "issueId": "uuid",
    "publicId": "ISS-00001025",
    "status": "submitted",
    "isEmergency": false
  }
}
```

## Issue APIs

### `GET /issues`

Primary citizen and dashboard list endpoint.

Query parameters:

- `status`
- `cityId`
- `departmentId`
- `societyId`
- `isEmergency`
- `nearLat`
- `nearLng`
- `radiusMeters`
- `cursor`
- `limit`

Response item shape:

```json
{
  "id": "uuid",
  "publicId": "ISS-00001025",
  "title": "Large pothole near Gate 2",
  "status": "assigned",
  "communityState": "open_for_verification",
  "severity": "high",
  "priorityScore": 72.4,
  "verificationCount": 7,
  "supportCount": 18,
  "evidenceCount": 5,
  "isEmergency": false,
  "department": {
    "id": "uuid",
    "name": "Roads Department"
  },
  "reporter": {
    "id": "uuid",
    "fullName": "Ananya Gupta"
  },
  "createdAt": "2026-06-25T09:00:00Z"
}
```

### `GET /issues/{issueId}`

Returns full issue details, media, location, AI summary, current assignment, and emergency flag.

### `GET /issues/{issueId}/timeline`

Returns public timeline entries sorted by `createdAt desc`.

### `GET /issues/nearby?latitude=28.43&longitude=77.10&radiusMeters=1000`

Returns nearby issues for discovery and support.

### `GET /issues/emergency`

Returns the global emergency queue for authorized department and admin users.

### `POST /issues/{issueId}/reopen`

Allowed only for the original reporter or authorized admins after a resolution attempt.

Request:

```json
{
  "reason": "The road was patched only partially and the hazard remains."
}
```

## Community Actions

### `POST /issues/{issueId}/verifications`

Request:

```json
{
  "decision": "verified",
  "notes": "Confirmed this issue at 8:15 AM."
}
```

Rules:

- One verification per user per issue
- Evidence can be uploaded separately and attached with `contextType=verification`

### `POST /issues/{issueId}/supports`

Creates an `affected too` record. Duplicate calls should be idempotent.

### `DELETE /issues/{issueId}/supports/me`

Removes the citizen's support record.

### `GET /issues/{issueId}/comments`
### `POST /issues/{issueId}/comments`

Request:

```json
{
  "message": "The pothole is larger after last night's rain.",
  "parentCommentId": null
}
```

## Department Workflow

### `GET /departments/{departmentId}/dashboard`

Returns queue totals, open emergencies, SLA status, and high-priority issues.

### `GET /departments/{departmentId}/issues`

Department-scoped issue list with sorting by emergency first, then priority score.

### `GET /departments/{departmentId}/emergency-queue`

Dedicated emergency list for urgent hazards.

### `POST /issues/{issueId}/assignments`

Request:

```json
{
  "officerUserId": "uuid",
  "assignmentReason": "Area ownership: Sector 56 roads cluster"
}
```

### `POST /issues/{issueId}/transfers`

Request:

```json
{
  "toDepartmentId": "uuid",
  "reason": "AI mapped to roads, but this is a water pipeline failure under the road."
}
```

### `POST /issues/{issueId}/status`

Request:

```json
{
  "status": "in_progress",
  "message": "Repair crew dispatched and site inspection started."
}
```

Allowed state transitions:

- `submitted -> triaged`
- `triaged -> assigned`
- `assigned -> in_progress`
- `in_progress -> resolution_submitted`
- `resolution_submitted -> resolved`
- `resolution_submitted -> reopened`
- `reopened -> assigned`
- `resolved -> archived`
- `cancelled -> archived`
- `* -> cancelled` for admin-only exceptional cases

Hard delete rule:

- issues are archived instead of deleted
- archived issues remain available for audit, analytics, and history review

## Resolution Workflow

### `POST /issues/{issueId}/resolutions`

Request:

```json
{
  "notes": "Pothole filled and compacted. Final inspection completed."
}
```

Resolution media is uploaded through the standard media upload flow and linked with `contextType=resolution`.

### `POST /issues/{issueId}/confirmations`

Reporter confirmation request.

```json
{
  "resolutionId": "uuid",
  "decision": "fixed",
  "feedback": "Resolved properly."
}
```

### `POST /issues/{issueId}/ratings`

```json
{
  "resolutionId": "uuid",
  "rating": 5,
  "feedback": "Quick response and clean repair."
}
```

## Notifications

### `GET /notifications`
### `POST /notifications/{notificationId}/read`
### `POST /notifications/read-all`

Notification event types should include at minimum:

- `issue_assigned`
- `verification_requested`
- `work_started`
- `resolution_submitted`
- `confirmation_required`
- `issue_resolved`
- `emergency_detected`

## Emergency Support

### `GET /cities/{cityId}/emergency-contacts`

Used by the citizen app when an emergency issue is detected or confirmed.

Response:

```json
{
  "data": [
    {
      "displayName": "Fire Control Room",
      "phoneNumber": "101",
      "emergencyType": "fire",
      "description": "City fire response desk"
    }
  ]
}
```

### `GET /admin/emergency-queue`

Admin-wide emergency queue with city, department, age, and current status.

## Analytics and Admin

### `GET /admin/summary`
### `GET /admin/heatmap`
### `GET /admin/funnel`
### `GET /admin/departments/performance`
### `GET /admin/escalations`
### `GET /admin/audit`

These endpoints should read from pre-aggregated views where possible.

Implementation note:

- materialized views are backend-only assets in a private schema
- clients must never query those views directly through Supabase

## Challenges and Leaderboards

Challenge administration is future-facing, but read contracts should be stable now.

### `GET /challenges`
### `GET /challenges/{challengeId}`
### `GET /challenges/{challengeId}/leaderboard`
### `GET /societies/{societyId}/leaderboard`
### `GET /profiles/me/challenges`

Response fields should include:

- challenge status
- date window
- reward points
- progress metrics
- society rank
- user rank

### `POST /admin/challenges`
### `PATCH /admin/challenges/{challengeId}`

Reserved for future admin tooling. The schema already supports these routes, but they are not in the one-week MVP critical path.

## Core Validation Rules

- Citizens can only mutate their own report sessions.
- Only one active support record per user per issue.
- Only one verification record per user per issue.
- Emergency issues bypass the normal queue ordering.
- Smart Duplicate Merge is the default duplicate path.
- `continue_new_issue` requires explicit user confirmation.
- Priority score writes should be handled by backend workers, not by the client.

## Out of Scope for This Contract Set

- direct client-side Supabase table access
- direct client-side access to backend-only materialized views
- websocket message formats
- internal worker payload schemas
- third-party Gemini prompt contracts

Those can be added after the FastAPI service layer is scaffolded.
