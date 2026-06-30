# CitiSetu Architecture Blueprint

This blueprint is based on the three source documents:

- `CitiSetu_Project_overview.md.docx`
- `Database&architecture.docx`
- `CitiSetu_feature prioritymd.docx`

No application code is proposed here. This document finalizes the architecture first so implementation can begin on a stable foundation.

## Architecture Principles

1. Use a modular monolith first.
Reason: CitiSetu has clear domains, but the team is still in MVP stage. A modular monolith in FastAPI keeps deployment simple while preserving clean boundaries for later service extraction.

2. Keep long-running work off the request path.
Reason: AI categorization, duplicate detection, video analysis, notifications, and score recalculation will create latency spikes if handled inline.

3. Make the database the source of truth for workflow and audit.
Reason: issue lifecycle, transfers, confirmations, and role-scoped access all need strong consistency and history.

4. Treat geospatial capability as a first-class requirement.
Reason: nearby discovery, society-based verification, heatmaps, and duplicate detection all depend on location queries.

5. Separate public workflow data from internal operational control.
Reason: citizens need transparency, but department notes, transfers, and escalation reasons may require restricted visibility.

## 1. Complete System Architecture

### Recommended stack

- Frontend: `Next.js` with `TypeScript` and `Tailwind CSS`
- Backend API: `FastAPI`
- Primary database: `Supabase PostgreSQL`
- Auth: `Supabase Auth`
- File storage: `Supabase Storage`
- Realtime updates: `Supabase Realtime`
- Geospatial support: `PostGIS`
- Background jobs: `Redis + arq` workers
- AI provider: `Gemini Vision API` and `Gemini Text API`
- Maps/geocoding: `Google Maps API`
- MVP monitoring: structured logs and basic error alerting

### MVP infrastructure boundary

Keep as core implementation:

- `Next.js`
- `FastAPI`
- `Supabase`
- `PostgreSQL`
- `PostGIS`
- `Redis`
- `Gemini AI`
- `Google Maps API`

Keep optional or future-only:

- `OpenTelemetry`
- advanced production monitoring
- enterprise-grade observability
- complex deployment infrastructure

Reason: the MVP must be fully functional within one week, so the architecture should preserve scalability without forcing enterprise infrastructure work into the hackathon critical path.

### Why Supabase Auth instead of Clerk

Use `Supabase Auth` as the default choice.

Reason:

- It integrates directly with PostgreSQL row-level security.
- It reduces system complexity because auth, database, storage, and realtime live in one platform.
- It keeps the MVP cheaper and faster to ship.
- Clerk is stronger when enterprise auth and advanced identity flows become a top priority, which is not the current requirement.

### High-level component model

1. `Citizen Web App`
Reason: a mobile-first web app is enough for the MVP and hackathon demo, while still being usable on desktop.

2. `Department Dashboard`
Reason: officers and department heads need a focused operational interface, not the same workflow as citizens.

3. `Admin Dashboard`
Reason: city-wide analytics, heatmaps, and escalations require separate permissions and data aggregation.

4. `FastAPI Application`
Reason: the backend should centralize business rules, AI orchestration, workflow transitions, notifications, and authorization checks instead of pushing logic into the frontend or database only.

5. `Supabase PostgreSQL`
Reason: it stores the operational data model, supports relational consistency, JSON metadata, RLS, and audit-friendly writes.

6. `Supabase Storage`
Reason: media evidence is core to the product and should use private buckets with signed URLs.

7. `Redis Job Queue + Workers`
Reason: AI categorization, video analysis, smart duplicate merge detection, notification fan-out, priority recalculation, emergency dispatch support, leaderboard recomputation, and analytics refresh should run asynchronously.

8. `Gemini Adapter Layer`
Reason: model calls should be isolated behind one backend module so providers can be swapped later without changing domain code.

9. `Notification Service`
Reason: issue assignment, verification requests, work started, resolution submitted, and confirmation required are event-driven by nature.

10. `Analytics Layer`
Reason: admin dashboards and heatmaps should not run directly against the busiest transactional queries every time a page loads.

### Deployment view

```text
Browser Clients
  -> Next.js frontend
  -> FastAPI API
  -> Supabase Postgres / Auth / Storage / Realtime
  -> Redis queue
  -> Worker processes
  -> Gemini APIs / Google Maps API
```

### Redis responsibilities

Keep Redis in the core MVP architecture for:

- AI categorization
- video analysis
- smart duplicate detection
- notification queueing
- priority score recalculation
- analytics refresh
- general background processing

Reason: these workloads are asynchronous by nature, and removing Redis would either slow down the user experience or force fragile in-process background execution.

### Recommended architecture style

Use a `modular monolith` with explicit domain modules:

- `auth`
- `profiles`
- `location`
- `issue_intake`
- `issues`
- `ai_triage`
- `emergency`
- `community`
- `challenges`
- `assignments`
- `resolutions`
- `notifications`
- `analytics`
- `admin`

Reason: this preserves clean domain boundaries, makes testing straightforward, and avoids premature microservice overhead.

### Core runtime flows

#### Issue reporting flow

1. Citizen starts an `issue_report_session`.
2. Citizen uploads media to a private storage bucket using a signed upload URL tied to the session.
3. Frontend submits metadata to FastAPI for AI triage.
4. Backend enqueues AI categorization, emergency detection, and smart duplicate detection jobs in Redis.
5. If no strong duplicate exists, the session is finalized into a new issue in `submitted` state.
6. If a potential duplicate exists, the citizen is shown the existing issue and a Smart Duplicate Merge choice.
7. If the citizen chooses merge-style actions, the uploaded evidence is attached to the existing issue and no duplicate issue row is created by default.
8. If the citizen explicitly confirms `Continue Creating New Issue`, the session is finalized into a new issue with duplicate lineage preserved.
9. Backend applies routing rules, emergency overrides if needed, and creates the current assignment.
10. Notifications go to same-society citizens, nearby citizens, and relevant department users.

Reason: this keeps the UX fast, preserves evidence, reduces duplicate issue rows, and still gives the citizen an explicit override path.

#### Smart Duplicate Merge flow

1. AI evaluates a report session using location, description, image similarity, and category.
2. The frontend presents the best existing issue match with issue details, status, location, and current evidence.
3. The citizen can choose:
   - `Support Existing Issue`
   - `Add More Photos`
   - `Add Another Camera Angle`
   - `Add Additional Evidence`
   - `Continue Creating New Issue`
4. For the first four options, the backend:
   - attaches the uploaded media to the matched issue
   - records a merge action
   - adds a support record if missing
   - records a positive verification when the citizen is affirming the issue with new evidence and has not already verified it
   - recalculates evidence count, support count, verification count, and priority score
5. Only the last option creates a separate issue, and only after explicit confirmation.

Reason: the default workflow should convert probable duplicates into stronger evidence and participation for the original issue instead of fragmenting the queue.

#### Emergency flow

1. AI triage checks whether the report is a life-threatening public safety hazard.
2. If matched, the backend flags the issue as `is_emergency = true`.
3. The issue is routed into a dedicated Emergency Queue instead of the normal queue.
4. Immediate notifications go to the mapped department and admins.
5. The citizen is shown emergency contact numbers relevant to the city and hazard.
6. Department and admin dashboards highlight the issue until resolved.

Reason: critical hazards cannot wait for the normal priority algorithm or standard queue ordering.

#### Challenge scoring flow

1. Monthly community challenges are defined with rules and reward configuration.
2. Issue actions such as verified reports, resolved issues, and challenge participation emit challenge activity events.
3. Workers compute society leaderboard standings and user reward outcomes.
4. Bonus points, badges, and challenge rewards are awarded through auditable records.

Reason: engagement features must be event-driven and measurable so they do not distort core issue workflows.

#### Resolution flow

1. Officer updates progress and uploads resolution evidence.
2. Backend stores a resolution record and moves the issue to `resolution_submitted`.
3. Reporter receives a confirmation request.
4. Reporter marks `fixed`, `partially_fixed`, or `not_fixed`.
5. Backend either resolves the issue or reopens it.

Reason: the reporter remains part of the closure loop, which improves trust and reduces false closures.

#### Analytics flow

1. Transactional tables emit audit and domain events.
2. Workers update materialized views or summary tables.
3. Admin, challenge leaderboard, and emergency summary screens read from pre-aggregated analytics data.

Reason: dashboard performance stays stable even when issue volume grows.

### Non-functional requirements

- Availability target for MVP: 99.5%
- P95 issue list API: under 500 ms
- P95 dashboard summary API: under 700 ms
- Audit log writes: append-only
- Storage access: private by default
- Media upload limit policies: required before launch

Reason: defining these early prevents accidental architecture drift.

## 2. Database Schema (PostgreSQL / Supabase)

### Required PostgreSQL extensions

- `pgcrypto`
Reason: generate UUIDs safely.

- `postgis`
Reason: powers radius search, nearby issue discovery, heatmaps, and duplicate detection by location.

- `pg_trgm`
Reason: supports fuzzy text matching for duplicate detection.

- `btree_gist`
Reason: improves mixed geospatial and relational indexing patterns.

### Recommended enums

- `user_status`: `active`, `suspended`, `deleted`
- `role_code`: `citizen`, `department_officer`, `department_head`, `admin`
- `issue_status`: `submitted`, `triaged`, `assigned`, `in_progress`, `resolution_submitted`, `resolved`, `reopened`, `cancelled`
- `community_state`: `open_for_verification`, `verified`, `disputed`, `closed`
- `severity_level`: `low`, `medium`, `high`, `critical`
- `report_session_status`: `draft`, `processing`, `duplicate_review`, `merged`, `converted_to_issue`, `abandoned`
- `duplicate_resolution_action`: `support_existing`, `add_photos`, `add_camera_angle`, `add_evidence`, `continue_new_issue`
- `emergency_type`: `fire`, `live_electric_wire`, `gas_leakage`, `road_collapse`, `major_sewage_burst`, `building_collapse`, `flooding`, `life_threatening_other`
- `verification_decision`: `verified`, `rejected`
- `resolution_decision`: `fixed`, `partially_fixed`, `not_fixed`
- `media_type`: `image`, `video`, `audio`, `document`
- `media_context`: `report`, `verification`, `update`, `resolution`, `comment`, `duplicate_merge`
- `assignment_status`: `pending`, `active`, `completed`, `reassigned`
- `notification_channel`: `in_app`, `email`, `sms`, `push`
- `notification_status`: `queued`, `sent`, `failed`, `read`
- `challenge_status`: `draft`, `scheduled`, `active`, `completed`, `archived`
- `audit_entity_type`: `report_session`, `issue`, `merge_action`, `assignment`, `transfer`, `verification`, `support`, `comment`, `resolution`, `notification`, `profile`, `challenge`, `badge`, `emergency_contact`

Reason: explicit enums keep workflow values consistent across backend, frontend, and analytics.

### Important improvement to the source status model

Do not model `community_support` as the main issue status.

Reason:

- community verification and support happen in parallel with department work
- if support is modeled as the single issue status, the workflow becomes inaccurate

Use two fields instead:

- `issue_status` for operational progress
- `community_state` for citizen verification health

### Core tables

#### Identity and access

`auth.users`

- Managed by Supabase Auth.
- Credentials and auth lifecycle live here.

Reason: avoid rebuilding credential management in the application schema.

`profiles`

- `id uuid pk` references `auth.users.id`
- `full_name text not null`
- `email text not null`
- `phone text`
- `city_id uuid not null`
- `society_id uuid null`
- `primary_locale text not null default 'en'`
- `trust_score numeric(5,2) not null default 50.00`
- `points integer not null default 0`
- `status user_status not null default 'active'`
- `avatar_url text null`
- `created_at timestamptz not null`
- `updated_at timestamptz not null`

Reason: keep app profile data separate from auth internals, and support trust score and community features directly.

`user_role_assignments`

- `id uuid pk`
- `user_id uuid not null`
- `role role_code not null`
- `scope_type text not null` with values like `platform`, `city`, `department`, `society`
- `scope_id uuid null`
- `is_primary boolean not null default false`
- `is_active boolean not null default true`
- `granted_by uuid null`
- `created_at timestamptz not null`
- `ended_at timestamptz null`

Reason: a scoped role table is more flexible than a single `users.role` column and avoids future schema rewrites when one user needs multiple responsibilities.

`user_points_ledger`

- `id uuid pk`
- `user_id uuid not null`
- `issue_id uuid null`
- `points_delta integer not null`
- `trust_delta numeric(5,2) not null default 0`
- `reason text not null`
- `metadata jsonb not null default '{}'`
- `created_at timestamptz not null`

Reason: points and trust should be auditable events, not only mutable counters.

#### Geography and organization

`cities`

- `id uuid pk`
- `name text not null unique`
- `state_name text null`
- `country_code text not null`
- `is_active boolean not null default true`
- `created_at timestamptz not null`

Reason: the source docs mention city-level dashboards, so the model must support multi-city operation cleanly.

`localities`

- `id uuid pk`
- `city_id uuid not null`
- `name text not null`
- `boundary geography(multipolygon, 4326) null`
- `created_at timestamptz not null`

Reason: localities are needed for cleaner routing, filtering, and future analytics beyond only society labels.

`societies`

- `id uuid pk`
- `city_id uuid not null`
- `locality_id uuid null`
- `name text not null`
- `address text null`
- `latitude numeric(9,6) null`
- `longitude numeric(9,6) null`
- `created_at timestamptz not null`

Reason: society membership is central to verification quality and local engagement, but it must remain city-scoped to avoid name collisions.

`departments`

- `id uuid pk`
- `city_id uuid not null`
- `code text not null`
- `name text not null`
- `description text null`
- `is_active boolean not null default true`
- `created_at timestamptz not null`

Reason: departments must be city-scoped because performance, routing, and SLA tracking are local operational concerns.

`department_memberships`

- `id uuid pk`
- `user_id uuid not null`
- `department_id uuid not null`
- `membership_role role_code not null`
- `designation text null`
- `is_active boolean not null default true`
- `created_at timestamptz not null`
- `ended_at timestamptz null`

Reason: this replaces a separate `officers` table and avoids duplicating user identity data.

`issue_categories`

- `id uuid pk`
- `slug text not null unique`
- `name text not null`
- `description text null`
- `display_order integer not null`

Reason: categories should be reference data, not uncontrolled free text.

`issue_types`

- `id uuid pk`
- `category_id uuid not null`
- `slug text not null unique`
- `name text not null`
- `description text null`
- `is_active boolean not null default true`

Reason: issue types drive AI labeling, analytics quality, and department routing.

`routing_rules`

- `id uuid pk`
- `city_id uuid not null`
- `category_id uuid not null`
- `issue_type_id uuid null`
- `department_id uuid not null`
- `priority integer not null default 100`
- `is_active boolean not null default true`
- `created_at timestamptz not null`

Reason: AI should suggest a department, but deterministic routing rules are still required for override, fallback, and auditability.

`sla_policies`

- `id uuid pk`
- `city_id uuid not null`
- `department_id uuid not null`
- `severity severity_level not null`
- `target_hours integer not null`
- `warning_hours integer not null`
- `escalation_hours integer not null`
- `is_active boolean not null default true`

Reason: department heads and admins cannot track SLA compliance unless the policy exists as structured data.

`city_emergency_contacts`

- `id uuid pk`
- `city_id uuid not null`
- `department_id uuid null`
- `emergency_type emergency_type null`
- `display_name text not null`
- `phone_number text not null`
- `description text null`
- `is_primary boolean not null default false`
- `is_active boolean not null default true`
- `created_at timestamptz not null`

Reason: emergency contact numbers shown to citizens should be configurable by city instead of hardcoded in the frontend.

#### Issue management

`issue_report_sessions`

- `id uuid pk`
- `reporter_id uuid not null`
- `city_id uuid not null`
- `locality_id uuid null`
- `society_id uuid null`
- `title text not null`
- `description text not null`
- `address_text text not null`
- `location geography(point, 4326) not null`
- `status report_session_status not null default 'draft'`
- `predicted_category_id uuid null`
- `predicted_issue_type_id uuid null`
- `predicted_department_id uuid null`
- `predicted_severity severity_level null`
- `ai_confidence numeric(5,2) null`
- `is_emergency_candidate boolean not null default false`
- `emergency_type emergency_type null`
- `emergency_confidence numeric(5,2) null`
- `created_at timestamptz not null`
- `updated_at timestamptz not null`

Reason: smart duplicate merge needs a pre-issue staging object so the system can analyze evidence and present merge choices before deciding whether a real issue row should be created. The reverse relationship should be derived from `issues.created_from_report_session_id` rather than stored twice.

`report_session_media`

- `id uuid pk`
- `report_session_id uuid not null`
- `uploaded_by uuid not null`
- `media_type media_type not null`
- `storage_bucket text not null`
- `storage_path text not null`
- `thumbnail_path text null`
- `mime_type text not null`
- `size_bytes bigint not null`
- `metadata jsonb not null default '{}'`
- `created_at timestamptz not null`
- unique on `(storage_bucket, storage_path)`

Reason: uploaded evidence must exist before the issue is finalized, merged, or intentionally converted into a new issue, and upload completion must be idempotent.

`issues`

- `id uuid pk`
- `public_id text not null unique`
- `title text not null`
- `description text not null`
- `reporter_id uuid not null`
- `city_id uuid not null`
- `locality_id uuid null`
- `society_id uuid null`
- `category_id uuid null`
- `issue_type_id uuid null`
- `current_department_id uuid null`
- `current_officer_id uuid null`
- `status issue_status not null default 'submitted'`
- `community_state community_state not null default 'open_for_verification'`
- `severity severity_level null`
- `severity_score numeric(5,2) not null default 0`
- `priority_score numeric(8,2) not null default 0`
- `verification_count integer not null default 0`
- `support_count integer not null default 0`
- `evidence_count integer not null default 0`
- `ai_confidence numeric(5,2) null`
- `ai_summary text null`
- `created_from_report_session_id uuid null`
- `is_emergency boolean not null default false`
- `emergency_type emergency_type null`
- `emergency_confidence numeric(5,2) null`
- `emergency_detected_at timestamptz null`
- `priority_override_reason text null`
- `address_text text not null`
- `location geography(point, 4326) not null`
- `geohash text null`
- `duplicate_of_issue_id uuid null`
- `is_duplicate boolean not null default false`
- `submitted_at timestamptz not null`
- `assigned_at timestamptz null`
- `resolved_at timestamptz null`
- `closed_at timestamptz null`
- `archived_at timestamptz null`
- `archived_by uuid null`
- `archive_reason text null`
- `created_at timestamptz not null`
- `updated_at timestamptz not null`

Reason: the issue table stores the current truth used by all major workflows, while still allowing history to live in event tables. Issues should be archived instead of hard-deleted so media, verifications, assignments, comments, resolutions, ratings, and audit records remain intact.

`issue_media`

- `id uuid pk`
- `issue_id uuid not null`
- `context_type media_context not null`
- `context_id uuid null`
- `uploaded_by uuid not null`
- `media_type media_type not null`
- `storage_bucket text not null`
- `storage_path text not null`
- `thumbnail_path text null`
- `mime_type text not null`
- `size_bytes bigint not null`
- `metadata jsonb not null default '{}'`
- `created_at timestamptz not null`
- unique on `(storage_bucket, storage_path)`

Reason: one issue-centric media table is simpler than separate upload tables for every workflow step, and the storage key uniqueness makes registration idempotent.

`issue_ai_runs`

- `id uuid pk`
- `report_session_id uuid not null`
- `issue_id uuid null`
- `provider text not null`
- `model text not null`
- `input_mode text not null`
- `predicted_category_id uuid null`
- `predicted_issue_type_id uuid null`
- `predicted_department_id uuid null`
- `predicted_severity severity_level null`
- `confidence numeric(5,2) not null`
- `prompt_version text not null`
- `raw_response jsonb not null`
- `created_at timestamptz not null`

Reason: AI outputs must be logged for explainability, tuning, and incident review, and the audit record must exist even before a report session becomes a finalized issue.

`issue_duplicate_candidates`

- `id uuid pk`
- `report_session_id uuid not null`
- `candidate_issue_id uuid not null`
- `distance_meters numeric(10,2) null`
- `text_similarity numeric(5,2) null`
- `image_similarity numeric(5,2) null`
- `category_similarity numeric(5,2) null`
- `combined_score numeric(5,2) not null`
- `recommended_action duplicate_resolution_action null`
- `decision text null`
- `created_at timestamptz not null`

Reason: duplicate detection now happens before issue creation, so the candidate record should attach to the report session and drive the Smart Duplicate Merge workflow.

`issue_merge_actions`

- `id uuid pk`
- `report_session_id uuid not null`
- `target_issue_id uuid not null`
- `actor_user_id uuid not null`
- `action duplicate_resolution_action not null`
- `support_created boolean not null default false`
- `verification_created boolean not null default false`
- `merged_media_count integer not null default 0`
- `notes text null`
- `created_at timestamptz not null`

Reason: merge actions must be auditable because they change evidence ownership and affect community counts without creating a new issue row.

`issue_assignments`

- `id uuid pk`
- `issue_id uuid not null`
- `department_id uuid not null`
- `officer_user_id uuid null`
- `assigned_by uuid not null`
- `status assignment_status not null default 'active'`
- `assignment_reason text null`
- `assigned_at timestamptz not null`
- `ended_at timestamptz null`

Reason: current assignee fields on `issues` are useful, but the assignment history must also exist as its own table.

`issue_transfers`

- `id uuid pk`
- `issue_id uuid not null`
- `from_department_id uuid not null`
- `to_department_id uuid not null`
- `reason text not null`
- `transferred_by uuid not null`
- `created_at timestamptz not null`

Reason: department transfer history is operationally important and should never be lost.

`issue_updates`

- `id uuid pk`
- `issue_id uuid not null`
- `update_type text not null`
- `visibility text not null default 'public'`
- `actor_user_id uuid not null`
- `message text not null`
- `metadata jsonb not null default '{}'`
- `created_at timestamptz not null`

Reason: timeline rendering should not rely on rebuilding events from many unrelated tables on every page view.

`issue_verifications`

- `id uuid pk`
- `issue_id uuid not null`
- `user_id uuid not null`
- `decision verification_decision not null`
- `notes text null`
- `created_at timestamptz not null`

Constraint:

- unique on `(issue_id, user_id)`

Reason: each citizen should only cast one verification decision per issue.

`issue_supports`

- `id uuid pk`
- `issue_id uuid not null`
- `user_id uuid not null`
- `created_at timestamptz not null`

Constraint:

- unique on `(issue_id, user_id)`

Reason: support counts must be reliable and free from duplicate taps.

`issue_comments`

- `id uuid pk`
- `issue_id uuid not null`
- `user_id uuid not null`
- `parent_comment_id uuid null`
- `message text not null`
- `is_deleted boolean not null default false`
- `created_at timestamptz not null`
- `updated_at timestamptz not null`

Reason: a comment tree supports community discussion and future moderation without hard deletes.

`issue_resolutions`

- `id uuid pk`
- `issue_id uuid not null`
- `submitted_by uuid not null`
- `notes text not null`
- `submitted_at timestamptz not null`

Reason: an issue may need more than one resolution attempt, so the record should be separate from the issue row.

`issue_confirmations`

- `id uuid pk`
- `issue_id uuid not null`
- `resolution_id uuid not null`
- `reviewer_user_id uuid not null`
- `decision resolution_decision not null`
- `feedback text null`
- `created_at timestamptz not null`

Reason: confirmation history is distinct from the original resolution evidence and must support reopen cycles.

`issue_ratings`

- `id uuid pk`
- `issue_id uuid not null`
- `resolution_id uuid not null`
- `user_id uuid not null`
- `rating smallint not null`
- `feedback text null`
- `created_at timestamptz not null`

Constraint:

- `rating` between `1` and `5`

Reason: ratings feed department analytics and user sentiment tracking.

`issue_priority_snapshots`

- `id uuid pk`
- `issue_id uuid not null`
- `severity_component numeric(8,2) not null`
- `verification_component numeric(8,2) not null`
- `support_component numeric(8,2) not null`
- `time_component numeric(8,2) not null`
- `is_emergency_override boolean not null default false`
- `override_reason text null`
- `total_score numeric(8,2) not null`
- `created_at timestamptz not null`

Reason: the priority formula and any emergency override must both remain transparent, auditable, and tunable over time.

`issue_escalations`

- `id uuid pk`
- `issue_id uuid not null`
- `from_role role_code not null`
- `to_role role_code not null`
- `reason text not null`
- `status text not null`
- `created_at timestamptz not null`
- `resolved_at timestamptz null`

Reason: escalations are explicitly mentioned in the source requirements and require independent tracking.

#### Community challenges and rewards

`community_challenges`

- `id uuid pk`
- `city_id uuid not null`
- `title text not null`
- `slug text not null unique`
- `description text not null`
- `status challenge_status not null default 'draft'`
- `start_at timestamptz not null`
- `end_at timestamptz not null`
- `reward_points integer not null default 0`
- `rules jsonb not null default '{}'`
- `created_by uuid not null`
- `created_at timestamptz not null`
- `updated_at timestamptz not null`

Reason: monthly challenges must be configurable as first-class product objects rather than hardcoded campaigns.

`challenge_activity_events`

- `id uuid pk`
- `challenge_id uuid not null`
- `issue_id uuid null`
- `user_id uuid not null`
- `society_id uuid null`
- `source_key text not null`
- `metric_type text not null`
- `points_awarded integer not null default 0`
- `metadata jsonb not null default '{}'`
- `created_at timestamptz not null`
- unique on `(challenge_id, source_key)`

Reason: user and society progress must be event-based so leaderboards and rewards can be recalculated reliably, and the unique source key prevents duplicate worker retries from double-counting the same activity.

`challenge_rewards`

- `id uuid pk`
- `challenge_id uuid not null`
- `recipient_user_id uuid null`
- `recipient_society_id uuid null`
- `reward_type text not null`
- `reward_value jsonb not null`
- `awarded_at timestamptz not null`
- exactly one of `recipient_user_id` or `recipient_society_id` must be present

Reason: challenge rewards need a durable record for points, badges, and society recognition outcomes, and explicit recipient columns are simpler and safer than a polymorphic recipient id for the MVP.

`user_badges`

- `id uuid pk`
- `user_id uuid not null`
- `badge_code text not null`
- `badge_name text not null`
- `source_type text not null`
- `source_id uuid null`
- `awarded_at timestamptz not null`

Reason: badges are persistent user achievements and should not be inferred only from point totals.

#### Notifications and audit

`notifications`

- `id uuid pk`
- `user_id uuid not null`
- `event_type text not null`
- `title text not null`
- `message text not null`
- `channel notification_channel not null`
- `status notification_status not null default 'queued'`
- `deep_link text null`
- `payload jsonb not null default '{}'`
- `read_at timestamptz null`
- `created_at timestamptz not null`

Reason: users need an auditable inbox of system events, not only transient pushes.

`notification_outbox`

- `id uuid pk`
- `aggregate_type text not null`
- `aggregate_id uuid not null`
- `event_type text not null`
- `payload jsonb not null`
- `status text not null default 'pending'`
- `attempt_count integer not null default 0`
- `next_attempt_at timestamptz null`
- `created_at timestamptz not null`

Reason: the outbox pattern prevents lost notifications when database writes succeed but downstream delivery fails.

`audit_logs`

- `id bigserial pk`
- `actor_user_id uuid null`
- `entity_type audit_entity_type not null`
- `entity_id uuid not null`
- `action text not null`
- `old_values jsonb null`
- `new_values jsonb null`
- `ip_address inet null`
- `user_agent text null`
- `created_at timestamptz not null`

Reason: append-only audit logs are mandatory because the requirements explicitly say audit records must never be deleted.

### Analytics objects

Use backend-only materialized views or summary tables for:

- `backend_private.mv_department_performance`
- `backend_private.mv_emergency_queue`
- `backend_private.mv_issue_heatmap_daily`
- `backend_private.mv_resolution_funnel`
- `backend_private.mv_society_leaderboard`
- `backend_private.mv_challenge_society_leaderboard`
- `backend_private.mv_challenge_user_leaderboard`

Reason: admin, emergency, and leaderboard screens should read from pre-aggregated data instead of repeatedly scanning high-volume transactional tables, and these assets should be accessible only through the backend service layer rather than exposed directly to clients.

### Critical indexes

- `issues using gist(location)`
- `issue_report_sessions using gist(location)`
- `issues(status, priority_score desc, created_at desc)`
- `issues(current_department_id, status, priority_score desc)`
- `issues(is_emergency, current_department_id, updated_at desc)`
- `issues(reporter_id, created_at desc)`
- `issues(society_id, created_at desc)`
- `issues using gin(title gin_trgm_ops, description gin_trgm_ops)` or separate trigram indexes
- `issue_duplicate_candidates(report_session_id, combined_score desc)`
- `issue_verifications(issue_id, created_at desc)`
- `issue_supports(issue_id, created_at desc)`
- `issue_comments(issue_id, created_at desc)`
- `notifications(user_id, read_at, created_at desc)`
- `challenge_activity_events(challenge_id, society_id, created_at desc)`
- `audit_logs(entity_type, entity_id, created_at desc)`

Reason: these indexes directly support the highest-volume reads and the most expensive discovery queries.

## 3. Entity Relationship Diagram Description

### Main relationships

- One `city` has many `localities`, `societies`, and `departments`.
- One `locality` belongs to one `city` and has many `societies`.
- One `profile` belongs to one `city` and may belong to one `society`.
- One `profile` has many `user_role_assignments`.
- One `profile` may have many `department_memberships`.
- One `department` has many `department_memberships`, `routing_rules`, `sla_policies`, `issue_assignments`, and `issue_transfers`.
- One `issue_category` has many `issue_types`.
- One `profile` has many `issue_report_sessions`.
- One `issue_report_session` has many `report_session_media` and many `issue_duplicate_candidates`.
- One `issue_report_session` may end in one `issue` or one `issue_merge_action`.
- One `issue` belongs to one reporter `profile`.
- One `issue` belongs to one `city` and may belong to one `locality` and one `society`.
- One `issue` may have one current `department` and one current `officer`.
- One `issue` has many `issue_media`, `issue_ai_runs`, `issue_assignments`, `issue_transfers`, `issue_updates`, `issue_verifications`, `issue_supports`, `issue_comments`, `issue_resolutions`, `issue_confirmations`, `issue_ratings`, `issue_priority_snapshots`, `issue_escalations`, and `issue_merge_actions`.
- One `issue_resolution` belongs to one `issue` and can have many confirmation or rating records over time, though usually one reporter confirmation should be active per submitted resolution.
- One `city` has many `city_emergency_contacts`.
- One `city` has many `community_challenges`.
- One `community_challenge` has many `challenge_activity_events` and `challenge_rewards`.
- One `profile` can have many `user_badges`.
- One `notification` belongs to one `profile`.
- One `audit_log` references one entity instance by type and id.

### ERD interpretation notes

- Keep `issues` as the current-state table.
- Keep assignment, transfer, resolution, confirmation, and priority history in separate child tables.
- Avoid packing history into JSON fields on the `issues` row.

Reason: current-state reads stay fast, while history remains queryable and auditable.

## 4. API Route Structure

Use versioned REST routes under `/api/v1`.

Reason: versioning protects the frontend from breaking changes and makes later mobile clients easier to support.

### Auth and session

- `POST /api/v1/auth/session/exchange`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`

Reason: the backend should expose a clean session context even when Supabase handles the actual login.

### Master data

- `GET /api/v1/master/cities`
- `GET /api/v1/master/localities`
- `GET /api/v1/master/societies`
- `GET /api/v1/master/departments`
- `GET /api/v1/master/categories`
- `GET /api/v1/master/issue-types`

Reason: signup, filters, and AI label presentation depend on stable reference data endpoints.

### Profiles

- `GET /api/v1/profiles/me`
- `PATCH /api/v1/profiles/me`
- `GET /api/v1/profiles/me/points`
- `GET /api/v1/profiles/me/badges`
- `GET /api/v1/profiles/me/activity`

Reason: profile data and gamification should remain a distinct API area.

### Issue intake and Smart Duplicate Merge

- `POST /api/v1/report-sessions`
- `POST /api/v1/report-sessions/{sessionId}/media/upload-url`
- `POST /api/v1/report-sessions/{sessionId}/media/complete`
- `POST /api/v1/report-sessions/{sessionId}/analyze`
- `GET /api/v1/report-sessions/{sessionId}/duplicate-candidates`
- `POST /api/v1/report-sessions/{sessionId}/merge-actions`
- `POST /api/v1/report-sessions/{sessionId}/finalize`

Reason: duplicate resolution now happens before issue creation, so intake needs its own resource family instead of forcing provisional issue rows into the main issue API.

### Issues

- `POST /api/v1/issues`
- `GET /api/v1/issues`
- `GET /api/v1/issues/{issueId}`
- `PATCH /api/v1/issues/{issueId}`
- `GET /api/v1/issues/{issueId}/timeline`
- `GET /api/v1/issues/nearby`
- `GET /api/v1/issues/emergency`
- `POST /api/v1/issues/{issueId}/reopen`

Reason: issue lifecycle remains the center of the platform and should be easy to reason about as one resource family.

### Media

- `POST /api/v1/issues/{issueId}/media/upload-url`
- `POST /api/v1/issues/{issueId}/media/complete`
- `GET /api/v1/issues/{issueId}/media`

Reason: signed upload flows should be explicit and separate from core issue creation payloads.

### Community actions

- `POST /api/v1/issues/{issueId}/verifications`
- `PATCH /api/v1/issues/{issueId}/verifications/{verificationId}`
- `POST /api/v1/issues/{issueId}/supports`
- `DELETE /api/v1/issues/{issueId}/supports/me`
- `GET /api/v1/issues/{issueId}/comments`
- `POST /api/v1/issues/{issueId}/comments`

Reason: verification, support, and discussion are distinct citizen actions with different constraints.

### Assignment and department workflow

- `POST /api/v1/issues/{issueId}/assignments`
- `POST /api/v1/issues/{issueId}/transfers`
- `POST /api/v1/issues/{issueId}/status`
- `GET /api/v1/departments/{departmentId}/issues`
- `GET /api/v1/departments/{departmentId}/emergency-queue`
- `GET /api/v1/departments/{departmentId}/dashboard`
- `GET /api/v1/departments/{departmentId}/members`

Reason: operational workflows should be scoped to departments rather than mixed into citizen endpoints.

### Resolution and closure

- `POST /api/v1/issues/{issueId}/resolutions`
- `POST /api/v1/issues/{issueId}/confirmations`
- `POST /api/v1/issues/{issueId}/ratings`

Reason: resolution evidence, reporter confirmation, and sentiment are separate lifecycle events.

### Notifications

- `GET /api/v1/notifications`
- `POST /api/v1/notifications/{notificationId}/read`
- `POST /api/v1/notifications/read-all`

Reason: notification state should be queryable from a single inbox endpoint.

### Emergency support

- `GET /api/v1/cities/{cityId}/emergency-contacts`
- `GET /api/v1/admin/emergency-queue`

Reason: emergency handling needs dedicated queue visibility and citizen-facing contact retrieval without mixing those concerns into the standard issue list APIs.

### Challenges and leaderboards

- `GET /api/v1/challenges`
- `GET /api/v1/challenges/{challengeId}`
- `GET /api/v1/challenges/{challengeId}/leaderboard`
- `GET /api/v1/societies/{societyId}/leaderboard`
- `GET /api/v1/profiles/me/challenges`
- `POST /api/v1/admin/challenges`
- `PATCH /api/v1/admin/challenges/{challengeId}`

Reason: monthly challenge participation and future admin challenge management deserve explicit APIs instead of being folded into generic analytics endpoints.

### Analytics and admin

- `GET /api/v1/admin/summary`
- `GET /api/v1/admin/heatmap`
- `GET /api/v1/admin/funnel`
- `GET /api/v1/admin/departments/performance`
- `GET /api/v1/admin/escalations`
- `GET /api/v1/admin/audit`

Reason: admin screens should read from dedicated analytics endpoints instead of directly reusing transactional list APIs.

### Internal and worker endpoints

- `POST /api/v1/internal/ai/issue-triage-callback`
- `POST /api/v1/internal/jobs/analyze-report-session`
- `POST /api/v1/internal/jobs/process-video-analysis`
- `POST /api/v1/internal/jobs/recalculate-priority`
- `POST /api/v1/internal/jobs/refresh-analytics`

Reason: internal callbacks and worker triggers should not share the public route surface.

## 5. Backend Folder Structure

```text
backend/
  app/
    api/
      v1/
        routes/
    core/
      config.py
      security.py
      logging.py
      errors.py
    db/
      models/
      repositories/
      migrations/
      seeds/
      policies/
    domain/
      auth/
      profiles/
      location/
      issue_intake/
      issues/
      ai_triage/
      emergency/
      community/
      challenges/
      assignments/
      resolutions/
      notifications/
      analytics/
      admin/
    services/
      ai/
      duplicate_merge/
      geo/
      media/
      notification/
      scoring/
    workers/
      jobs/
      consumers/
    schemas/
    tests/
      unit/
      integration/
      api/
  scripts/
  docs/
```

### Why this structure

- `api/routes`
Reason: keeps HTTP concerns separate from business logic.

- `core`
Reason: shared config, security, logging, and error handling should not be duplicated across modules; advanced observability can be added later without reshaping the codebase.

- `db/models`, `repositories`, `migrations`, `policies`
Reason: Supabase still benefits from explicit schema ownership, migration discipline, and RLS policy tracking.

- `domain/*`
Reason: each domain owns its workflows, validators, and orchestration logic.

- `services/*`
Reason: external integrations and cross-domain utilities should not live inside controllers or repositories.

- `workers/*`
Reason: async jobs deserve their own runtime boundary and test surface.

- `schemas`
Reason: request and response contracts should be shared cleanly across routes.

## 6. Frontend Folder Structure

```text
frontend/
  src/
    app/
      (public)/
      (auth)/
      (citizen)/
        issues/
        community/
        challenges/
        profile/
      (department)/
        dashboard/
        emergency/
        issues/
        team/
      (admin)/
        analytics/
        challenges/
        departments/
        emergency/
        escalations/
      layout.tsx
      page.tsx
    components/
      ui/
      forms/
      maps/
      media/
      charts/
    features/
      auth/
      report-intake/
      duplicate-merge/
      issues/
      emergency-queue/
      verification/
      support/
      comments/
      community-challenges/
      leaderboards/
      department-dashboard/
      admin-dashboard/
      notifications/
    lib/
      api/
      auth/
      constants/
      formatters/
      permissions/
      validators/
    hooks/
    stores/
    styles/
    types/
    tests/
      unit/
      e2e/
```

### Why this structure

- Route groups by audience
Reason: citizen, department, and admin experiences have very different layouts and access rules.

- `features/*`
Reason: business features are easier to scale than a purely technical component tree.

- `components/ui`
Reason: base reusable UI primitives should stay separate from feature-specific views.

- `lib/permissions`
Reason: route visibility and action guards should have one source of truth in the frontend.

- `stores`
Reason: notifications, auth context, filter state, and optimistic UI state need predictable shared state management.

## 7. Authentication and Authorization Design

### Authentication design

1. Use `Supabase Auth` for email-password login in MVP.
Reason: it is the simplest stable option that fits the required citizen, department, and admin logins.

2. Store profile attributes in `profiles`, not `auth.users`.
Reason: auth tables should stay identity-focused while app data evolves independently.

3. Use private storage buckets and signed URLs for all evidence uploads.
Reason: issue media may contain personal or sensitive location information.

4. Verify JWTs in FastAPI using Supabase JWKs.
Reason: backend authorization must not trust client claims without token verification.

5. Enrich the request context with roles, department memberships, city, and society.
Reason: most permissions are scope-based, not only identity-based.

### Authorization design

Enforce authorization in three layers:

1. Frontend route guards
Reason: improves UX by hiding inaccessible routes.

2. FastAPI policy checks
Reason: the backend must own workflow rules such as who can transfer, resolve, or reopen an issue.

3. PostgreSQL row-level security
Reason: direct data access should still remain safe even if an API bug exists.

### Recommended RLS model

- Citizens can read:
  - their own profile
  - issues they reported
  - public issue data from their city
  - society-priority discovery data that the product intentionally exposes

- Citizens can write:
  - their own report sessions and report-session media
  - their own issues
  - duplicate merge actions on their own report sessions
  - one verification per issue
  - one support per issue
  - comments on visible issues
  - confirmation and rating only when they are the reporter

- Department officers can read:
  - issues currently assigned to their department
  - operational timelines and related evidence

- Department officers can write:
  - progress updates
  - assignment acceptance actions
  - resolution submissions

- Department heads can also:
  - assign officers
  - transfer departments
  - manage SLA workflows inside their department

- Admins can read and write across all cities and departments, including emergency contact data and future challenge configuration.

Reason: this model aligns tightly with the source roles and limits accidental overexposure.

### Role-scoped claims

Add custom JWT claims or a fast lookup cache for:

- `primary_role`
- `city_id`
- `society_id`
- `department_ids`
- `is_admin`

Reason: frequent authorization checks should not require a full database join on every request.

## 8. User Role Permissions

| Capability | Citizen | Department Officer | Department Head | Admin |
| --- | --- | --- | --- | --- |
| Manage own profile | Yes | Yes | Yes | Yes |
| Join society/locality | Yes | Optional | Optional | Optional |
| Report issue | Yes | Optional | Optional | Optional |
| Upload report evidence | Yes | Yes | Yes | Yes |
| Use Smart Duplicate Merge options | Yes | No | No | Optional |
| View own reported issues | Yes | Yes | Yes | Yes |
| View public city issues | Yes | Department scope | Department scope | All |
| Verify issue | Yes | No | No | Optional |
| Support issue | Yes | No | No | Optional |
| Comment on issue | Yes | Yes | Yes | Yes |
| View emergency contact numbers | Yes | Yes | Yes | Yes |
| View internal operational notes | No | Department scope | Department scope | All |
| View emergency queue | No | Department scope | Department scope | All |
| Accept issue assignment | No | Yes | Yes | Yes |
| Update issue status | No | Yes | Yes | Yes |
| Submit resolution proof | No | Yes | Yes | Yes |
| Assign officer | No | No | Yes | Yes |
| Transfer issue to another department | No | No | Yes | Yes |
| Configure SLA policy | No | No | Department scope | Yes |
| Participate in community challenges | Yes | Optional | Optional | Yes |
| View community and challenge leaderboards | Yes | Yes | Yes | Yes |
| Create or manage challenges | No | No | No | Future |
| View department performance | No | Limited | Department scope | All |
| View city-wide heatmap and funnel | No | No | No | Yes |
| Manage departments and master data | No | No | No | Yes |
| View full audit logs | No | Limited entity scope | Department scope | All |

Reason: the permission matrix separates community actions from operational actions and keeps escalation authority narrow.

## 9. Feature-to-Database Mapping

| Feature | Main tables | Why this mapping works |
| --- | --- | --- |
| Authentication and login | `auth.users`, `profiles`, `user_role_assignments` | credentials stay in auth, app identity and role scope stay in public schema |
| Society-based onboarding | `cities`, `localities`, `societies`, `profiles` | supports city, locality, and society filters from day one |
| Issue reporting | `issue_report_sessions`, `report_session_media`, `issues`, `issue_media`, `audit_logs` | supports staged evidence upload, AI triage, and clean issue finalization |
| AI categorization | `issue_report_sessions`, `issue_ai_runs`, `issues`, `routing_rules` | preserves pre-issue and post-issue AI output while keeping routing deterministic |
| Smart Duplicate Merge | `issue_report_sessions`, `issue_duplicate_candidates`, `issue_merge_actions`, `issue_supports`, `issue_verifications`, `issue_media`, `issues` | default duplicate handling merges evidence and community actions into the existing issue instead of fragmenting the queue |
| SOS mode and emergency queue | `issues`, `city_emergency_contacts`, `notifications`, `backend_private.mv_emergency_queue` | emergency flags, contact retrieval, and queue visibility are all first-class data concerns |
| Department assignment | `issue_assignments`, `issues`, `department_memberships` | tracks both current assignee and historical assignment events |
| Department transfer | `issue_transfers`, `issue_updates`, `audit_logs` | keeps transfer history visible and immutable |
| Community verification | `issue_verifications`, `issue_media`, `issue_updates` | one vote per user plus optional evidence and timeline entries |
| Community support | `issue_supports`, `issue_priority_snapshots`, `issues` | support directly contributes to dynamic priority |
| Discussion feed | `issue_comments`, `issue_media`, `issue_updates` | comments and related evidence remain issue-centric |
| Priority engine | `issues`, `issue_verifications`, `issue_supports`, `issue_priority_snapshots` | stores both current score and component history |
| Resolution workflow | `issue_resolutions`, `issue_media`, `issue_confirmations`, `issue_updates` | supports multiple resolution attempts and reopen cycles |
| Resolution ratings | `issue_ratings`, `backend_private.mv_department_performance` | links citizen satisfaction to department analytics |
| Notifications | `notifications`, `notification_outbox` | reliable fan-out with an auditable inbox |
| Rewards and trust | `profiles`, `user_points_ledger`, `user_badges`, `challenge_rewards` | counters and recognition remain explainable and recalculable |
| Community challenges | `community_challenges`, `challenge_activity_events`, `challenge_rewards`, `backend_private.mv_challenge_society_leaderboard` | monthly challenges, society competition, and reward distribution remain configurable without overcomplicating the MVP rules model |
| Dashboards and heatmaps | `backend_private.mv_department_performance`, `backend_private.mv_issue_heatmap_daily`, `backend_private.mv_resolution_funnel`, `backend_private.mv_emergency_queue` | dashboard reads stay fast at scale even with emergency and leaderboard views |
| Audit trail | `audit_logs` | all critical actions remain reviewable and non-destructive |

## 10. Development Roadmap

### One-week MVP delivery rule

Build only the highest-value functional slice in the first week:

- issue intake with AI triage
- Smart Duplicate Merge
- SOS emergency routing
- verification, support, and tracking
- department workflow
- admin and department dashboards

Keep challenge administration, advanced observability, and non-essential production infrastructure out of the critical path.

Reason: the architecture must scale later, but the MVP wins only if the end-to-end citizen-to-resolution flow is polished and demo-ready within one week.

### Phase 0: finalize architecture and data contracts

- Freeze enums, table names, and workflow states.
- Confirm `Supabase Auth` as the auth provider.
- Confirm the department routing catalog and initial city/society seed data.
- Define SLA policy defaults by department and severity.
- Define emergency hazard taxonomy and city emergency contacts.

Reason: these decisions create the highest downstream rework if changed late.

### Phase 1: platform foundation

- Create Supabase project and schema migrations.
- Set up PostGIS, RLS, storage buckets, and audit framework.
- Scaffold FastAPI modular monolith and Next.js route groups.
- Implement profile onboarding with city and society selection.

Reason: security, geography, and identity are prerequisites for every other feature.

### Phase 2: Tier 1 issue intake and triage

- Build report-session based issue intake with signed media upload.
- Implement AI categorization, routing rules, and emergency detection.
- Implement Smart Duplicate Merge with location, text, image, and category matching.
- Persist issue timeline events and initial notifications.

Reason: issue intake is the platform's primary value path.

### Phase 3: Tier 1 community participation and priority

- Add verification, support, and discussion.
- Implement dynamic priority scoring and recalculation jobs.
- Build nearby discovery and same-society verification targeting.
- Attach merge evidence to existing issues and keep evidence, support, and verification counters in sync.

Reason: community input is the differentiator that improves prioritization quality.

### Phase 4: Tier 1 department operations

- Build department queue, dedicated emergency queue, officer assignment, transfer, and status updates.
- Add resolution evidence upload.
- Add reporter confirmation and reopen workflow.
- Add rating capture after closure.

Reason: this closes the operational loop from report to resolution.

### Phase 5: Tier 1 dashboards and analytics

- Build department dashboard summary cards, issue list, and emergency highlighting.
- Build admin summary, heatmap, funnel, SLA view, emergency queue, and escalations.
- Add materialized views and refresh jobs for performance.

Reason: visibility and accountability are core product promises.

### Phase 6: Tier 2 enhancements

- Voice-based reporting
- bilingual user interface
- video evidence analysis
- smart notifications
- nearby issue discovery filters
- community challenges, badges, and society leaderboards
- future admin challenge creation and management

Reason: these features improve engagement and accessibility after the core loop is stable.

### Phase 7: Tier 3 future intelligence

- predictive risk zones
- impact insights
- transfer analytics
- predictive maintenance recommendations

Reason: these features rely on historical data volume, so they should not block MVP delivery.

## Gaps, Scalability Risks, and Improvements Before Implementation

### Gaps in the source requirements

1. The original status flow mixes community activity and operational state.
Fix: use `issue_status` and `community_state` separately.

2. The documents mention city-wide analytics but only define `societies`.
Fix: add `cities` and `localities` as first-class entities.

3. The source `users.role` field is too rigid.
Fix: use `user_role_assignments` with scope.

4. The source `officers` table duplicates user data.
Fix: replace it with `department_memberships`.

5. SLA compliance is mentioned but the policy model is missing.
Fix: add `sla_policies` and `issue_escalations`.

6. Trust score and rewards are mentioned but mutation rules are undefined.
Fix: use `user_points_ledger` and derive counters from events.

7. Duplicate detection is defined logically but not operationally.
Fix: stage reports in `issue_report_sessions`, evaluate duplicate candidates there, and default to Smart Duplicate Merge instead of creating duplicate issue rows.

8. Media evidence rules are under-specified.
Fix: define file size limits, supported MIME types, private buckets, and signed download rules before build starts.

9. Emergency response is mentioned implicitly through safety hazards but not modeled explicitly.
Fix: add `is_emergency`, `emergency_type`, emergency contacts, and dedicated emergency queue handling.

10. Community engagement campaigns are not yet normalized into the data model.
Fix: add challenge definition, progress event, reward, and badge tables now even if admin management is implemented later.

### Scalability risks

1. Running Gemini calls synchronously during issue creation will hurt latency.
Mitigation: queue AI triage jobs, duplicate analysis, and emergency detection in Redis and return immediately after report-session submission.

2. Recomputing priority scores on every page view will become expensive.
Mitigation: recalculate on relevant events and store snapshots.

3. Admin analytics against raw transactional tables will degrade quickly.
Mitigation: use materialized views or summary tables refreshed by workers.

4. Nearby issue search without PostGIS will not scale.
Mitigation: store geography points and use GIST indexes from the beginning.

5. Notification delivery can become unreliable if writes and sends are coupled.
Mitigation: use the outbox pattern.

6. Issue comments and updates can become noisy and hard to moderate.
Mitigation: add soft delete, moderation flags, and visibility levels from day one.

7. Challenge leaderboards can become expensive if recomputed live from transactional tables.
Mitigation: emit challenge activity events and refresh leaderboard views asynchronously.

### Security and governance improvements

1. Never expose Supabase service-role keys to the browser.
Reason: that key bypasses RLS entirely.

2. Keep evidence buckets private and serve signed URLs.
Reason: public infrastructure reports may still contain sensitive personal context.

3. Add abuse protection.
Reason: issue spam, fake verification, and malicious uploads are realistic risks.

Recommended controls:

- per-user and per-IP rate limits
- MIME validation
- antivirus scanning where possible
- profanity and abuse moderation on comments

4. Define data retention and deletion policy.
Reason: audit logs must be append-only, but user-facing deletion rights still need a managed process.

### Product improvements worth locking in now

1. Add a `public_id` for issues.
Reason: human-readable ticket references improve support and dashboard usability.

2. Add routing rules in addition to AI.
Reason: deterministic overrides are essential when AI confidence is low.

3. Add separate internal and public timeline visibility.
Reason: transparency should not leak all operational notes.

4. Keep Redis and asynchronous workers as MVP-critical infrastructure.
Reason: AI categorization, video analysis, duplicate handling, notifications, priority updates, and analytics refresh all depend on background execution.

5. Add materialized leaderboard views, not only live queries.
Reason: community gamification should not slow down the main issue tables.

6. Make map provider access abstract in the backend.
Reason: Google Maps works well now, but provider flexibility avoids lock-in later.

## Final Recommendation

Proceed with:

- `Next.js` frontend
- `FastAPI` modular monolith backend
- `Supabase Auth + Postgres + Storage + Realtime`
- `PostGIS` for geospatial logic
- `Redis + arq` for async jobs
- `Gemini` behind an internal AI adapter
- `Google Maps API` for mapping and geocoding
- basic logging and error alerting only for MVP

This is the lowest-complexity architecture that still supports:

- AI-assisted issue routing
- Smart Duplicate Merge
- SOS emergency queueing
- society-based verification
- dynamic priority scoring
- challenge-driven community engagement
- transparent workflow history
- department operations
- city-wide analytics

It is suitable for a one-week hackathon MVP and cleanly extensible for Tier 2 and Tier 3 without forcing enterprise infrastructure work too early.
