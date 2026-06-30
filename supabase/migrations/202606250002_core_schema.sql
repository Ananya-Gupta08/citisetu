create table if not exists public.cities (
    id uuid primary key default gen_random_uuid(),
    name text not null unique,
    state_name text,
    country_code text not null,
    is_active boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.localities (
    id uuid primary key default gen_random_uuid(),
    city_id uuid not null references public.cities(id) on delete cascade,
    name text not null,
    boundary geography(MultiPolygon, 4326),
    created_at timestamptz not null default now(),
    constraint localities_city_name_key unique (city_id, name),
    constraint localities_id_city_key unique (id, city_id)
);

create table if not exists public.societies (
    id uuid primary key default gen_random_uuid(),
    city_id uuid not null references public.cities(id) on delete cascade,
    locality_id uuid references public.localities(id) on delete set null,
    name text not null,
    address text,
    latitude numeric(9, 6),
    longitude numeric(9, 6),
    created_at timestamptz not null default now(),
    constraint societies_city_name_key unique (city_id, name),
    constraint societies_id_city_key unique (id, city_id)
);

create table if not exists public.departments (
    id uuid primary key default gen_random_uuid(),
    city_id uuid not null references public.cities(id) on delete cascade,
    code text not null,
    name text not null,
    description text,
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    constraint departments_city_code_key unique (city_id, code),
    constraint departments_city_name_key unique (city_id, name),
    constraint departments_id_city_key unique (id, city_id)
);

create table if not exists public.issue_categories (
    id uuid primary key default gen_random_uuid(),
    slug text not null unique,
    name text not null,
    description text,
    display_order integer not null default 0
);

create table if not exists public.issue_types (
    id uuid primary key default gen_random_uuid(),
    category_id uuid not null references public.issue_categories(id) on delete cascade,
    slug text not null unique,
    name text not null,
    description text,
    is_active boolean not null default true
);

create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    full_name text not null,
    email text not null unique,
    phone text,
    city_id uuid not null references public.cities(id) on delete restrict,
    society_id uuid references public.societies(id) on delete set null,
    primary_locale text not null default 'en',
    trust_score numeric(5, 2) not null default 50.00 check (trust_score >= 0 and trust_score <= 100),
    points integer not null default 0,
    status public.user_status not null default 'active',
    avatar_url text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.user_role_assignments (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles(id) on delete cascade,
    role public.role_code not null,
    scope_type text not null check (scope_type in ('platform', 'city', 'department', 'society')),
    scope_id uuid,
    is_primary boolean not null default false,
    is_active boolean not null default true,
    granted_by uuid references public.profiles(id) on delete set null,
    created_at timestamptz not null default now(),
    ended_at timestamptz
);

create unique index if not exists user_role_assignments_active_scope_uidx
    on public.user_role_assignments (user_id, role, scope_type, coalesce(scope_id, '00000000-0000-0000-0000-000000000000'::uuid))
    where is_active;

create unique index if not exists user_role_assignments_active_primary_uidx
    on public.user_role_assignments (user_id)
    where is_primary and is_active;

create table if not exists public.user_points_ledger (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles(id) on delete cascade,
    issue_id uuid,
    points_delta integer not null,
    trust_delta numeric(5, 2) not null default 0,
    reason text not null,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create table if not exists public.department_memberships (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles(id) on delete cascade,
    department_id uuid not null references public.departments(id) on delete cascade,
    membership_role public.role_code not null,
    designation text,
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    ended_at timestamptz,
    constraint department_memberships_role_check check (membership_role in ('department_officer', 'department_head'))
);

create unique index if not exists department_memberships_active_uidx
    on public.department_memberships (user_id, department_id)
    where is_active;

create table if not exists public.routing_rules (
    id uuid primary key default gen_random_uuid(),
    city_id uuid not null references public.cities(id) on delete cascade,
    category_id uuid not null references public.issue_categories(id) on delete cascade,
    issue_type_id uuid references public.issue_types(id) on delete cascade,
    department_id uuid not null references public.departments(id) on delete cascade,
    priority integer not null default 100,
    is_active boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.sla_policies (
    id uuid primary key default gen_random_uuid(),
    city_id uuid not null references public.cities(id) on delete cascade,
    department_id uuid not null references public.departments(id) on delete cascade,
    severity public.severity_level not null,
    target_hours integer not null check (target_hours > 0),
    warning_hours integer not null check (warning_hours > 0),
    escalation_hours integer not null check (escalation_hours > 0),
    is_active boolean not null default true,
    constraint sla_policies_city_department_severity_key unique (city_id, department_id, severity)
);

create table if not exists public.city_emergency_contacts (
    id uuid primary key default gen_random_uuid(),
    city_id uuid not null references public.cities(id) on delete cascade,
    department_id uuid references public.departments(id) on delete set null,
    emergency_type public.emergency_type,
    display_name text not null,
    phone_number text not null,
    description text,
    is_primary boolean not null default false,
    is_active boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.issue_report_sessions (
    id uuid primary key default gen_random_uuid(),
    reporter_id uuid not null references public.profiles(id) on delete cascade,
    city_id uuid not null references public.cities(id) on delete restrict,
    locality_id uuid references public.localities(id) on delete set null,
    society_id uuid references public.societies(id) on delete set null,
    title text not null,
    description text not null,
    address_text text not null,
    location geography(Point, 4326) not null,
    status public.report_session_status not null default 'draft',
    predicted_category_id uuid references public.issue_categories(id) on delete set null,
    predicted_issue_type_id uuid references public.issue_types(id) on delete set null,
    predicted_department_id uuid references public.departments(id) on delete set null,
    predicted_severity public.severity_level,
    ai_confidence numeric(5, 2) check (ai_confidence is null or (ai_confidence >= 0 and ai_confidence <= 100)),
    is_emergency_candidate boolean not null default false,
    emergency_type public.emergency_type,
    emergency_confidence numeric(5, 2) check (emergency_confidence is null or (emergency_confidence >= 0 and emergency_confidence <= 100)),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.report_session_media (
    id uuid primary key default gen_random_uuid(),
    report_session_id uuid not null references public.issue_report_sessions(id) on delete cascade,
    uploaded_by uuid not null references public.profiles(id) on delete cascade,
    media_type public.media_type not null,
    storage_bucket text not null,
    storage_path text not null,
    thumbnail_path text,
    mime_type text not null,
    size_bytes bigint not null check (size_bytes >= 0),
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint report_session_media_storage_key unique (storage_bucket, storage_path)
);

create table if not exists public.issues (
    id uuid primary key default gen_random_uuid(),
    public_id text not null unique default public.generate_issue_public_id(),
    title text not null,
    description text not null,
    reporter_id uuid not null references public.profiles(id) on delete restrict,
    city_id uuid not null references public.cities(id) on delete restrict,
    locality_id uuid references public.localities(id) on delete set null,
    society_id uuid references public.societies(id) on delete set null,
    category_id uuid references public.issue_categories(id) on delete set null,
    issue_type_id uuid references public.issue_types(id) on delete set null,
    current_department_id uuid references public.departments(id) on delete set null,
    current_officer_id uuid references public.profiles(id) on delete set null,
    status public.issue_status not null default 'submitted',
    community_state public.community_state not null default 'open_for_verification',
    severity public.severity_level,
    severity_score numeric(5, 2) not null default 0 check (severity_score >= 0),
    priority_score numeric(8, 2) not null default 0,
    verification_count integer not null default 0 check (verification_count >= 0),
    support_count integer not null default 0 check (support_count >= 0),
    evidence_count integer not null default 0 check (evidence_count >= 0),
    ai_confidence numeric(5, 2) check (ai_confidence is null or (ai_confidence >= 0 and ai_confidence <= 100)),
    ai_summary text,
    created_from_report_session_id uuid unique references public.issue_report_sessions(id) on delete set null,
    is_emergency boolean not null default false,
    emergency_type public.emergency_type,
    emergency_confidence numeric(5, 2) check (emergency_confidence is null or (emergency_confidence >= 0 and emergency_confidence <= 100)),
    emergency_detected_at timestamptz,
    priority_override_reason text,
    address_text text not null,
    location geography(Point, 4326) not null,
    geohash text,
    duplicate_of_issue_id uuid references public.issues(id) on delete set null,
    is_duplicate boolean not null default false,
    submitted_at timestamptz not null default now(),
    assigned_at timestamptz,
    resolved_at timestamptz,
    closed_at timestamptz,
    archived_at timestamptz,
    archived_by uuid references public.profiles(id) on delete set null,
    archive_reason text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint issues_duplicate_not_self check (duplicate_of_issue_id is null or duplicate_of_issue_id <> id),
    constraint issues_emergency_requires_type check ((not is_emergency) or emergency_type is not null),
    constraint issues_current_officer_requires_department check (current_officer_id is null or current_department_id is not null),
    constraint issues_archived_state_check check (
        (status = 'archived' and archived_at is not null)
        or (status <> 'archived' and archived_at is null)
    ),
    constraint issues_archive_reason_check check (archive_reason is null or status = 'archived')
);

alter table public.user_points_ledger
    add constraint user_points_ledger_issue_id_fkey
    foreign key (issue_id) references public.issues(id) on delete set null;

create table if not exists public.issue_media (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    context_type public.media_context not null,
    context_id uuid,
    uploaded_by uuid not null references public.profiles(id) on delete cascade,
    media_type public.media_type not null,
    storage_bucket text not null,
    storage_path text not null,
    thumbnail_path text,
    mime_type text not null,
    size_bytes bigint not null check (size_bytes >= 0),
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint issue_media_storage_key unique (storage_bucket, storage_path)
);

create table if not exists public.issue_ai_runs (
    id uuid primary key default gen_random_uuid(),
    report_session_id uuid not null references public.issue_report_sessions(id) on delete restrict,
    issue_id uuid references public.issues(id) on delete set null,
    provider text not null,
    model text not null,
    input_mode text not null,
    predicted_category_id uuid references public.issue_categories(id) on delete set null,
    predicted_issue_type_id uuid references public.issue_types(id) on delete set null,
    predicted_department_id uuid references public.departments(id) on delete set null,
    predicted_severity public.severity_level,
    confidence numeric(5, 2) not null check (confidence >= 0 and confidence <= 100),
    prompt_version text not null,
    raw_response jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create table if not exists public.issue_duplicate_candidates (
    id uuid primary key default gen_random_uuid(),
    report_session_id uuid not null references public.issue_report_sessions(id) on delete cascade,
    candidate_issue_id uuid not null references public.issues(id) on delete restrict,
    distance_meters numeric(10, 2) check (distance_meters is null or distance_meters >= 0),
    text_similarity numeric(5, 2) check (text_similarity is null or (text_similarity >= 0 and text_similarity <= 100)),
    image_similarity numeric(5, 2) check (image_similarity is null or (image_similarity >= 0 and image_similarity <= 100)),
    category_similarity numeric(5, 2) check (category_similarity is null or (category_similarity >= 0 and category_similarity <= 100)),
    combined_score numeric(5, 2) not null check (combined_score >= 0 and combined_score <= 100),
    recommended_action public.duplicate_resolution_action,
    decision text,
    created_at timestamptz not null default now(),
    constraint issue_duplicate_candidates_unique_match unique (report_session_id, candidate_issue_id)
);

create table if not exists public.issue_merge_actions (
    id uuid primary key default gen_random_uuid(),
    report_session_id uuid not null unique references public.issue_report_sessions(id) on delete cascade,
    target_issue_id uuid not null references public.issues(id) on delete restrict,
    actor_user_id uuid not null references public.profiles(id) on delete cascade,
    action public.duplicate_resolution_action not null,
    support_created boolean not null default false,
    verification_created boolean not null default false,
    merged_media_count integer not null default 0 check (merged_media_count >= 0),
    notes text,
    created_at timestamptz not null default now()
);

create table if not exists public.issue_assignments (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    department_id uuid not null references public.departments(id) on delete cascade,
    officer_user_id uuid references public.profiles(id) on delete set null,
    assigned_by uuid not null references public.profiles(id) on delete restrict,
    status public.assignment_status not null default 'active',
    assignment_reason text,
    assigned_at timestamptz not null default now(),
    ended_at timestamptz
);

create unique index if not exists issue_assignments_active_uidx
    on public.issue_assignments (issue_id)
    where status = 'active';

create table if not exists public.issue_transfers (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    from_department_id uuid not null references public.departments(id) on delete restrict,
    to_department_id uuid not null references public.departments(id) on delete restrict,
    reason text not null,
    transferred_by uuid not null references public.profiles(id) on delete restrict,
    created_at timestamptz not null default now(),
    constraint issue_transfers_departments_differ check (from_department_id <> to_department_id)
);

create table if not exists public.issue_updates (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    update_type text not null,
    visibility text not null default 'public' check (visibility in ('public', 'internal')),
    actor_user_id uuid not null references public.profiles(id) on delete restrict,
    message text not null,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create table if not exists public.issue_verifications (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    user_id uuid not null references public.profiles(id) on delete cascade,
    decision public.verification_decision not null,
    notes text,
    created_at timestamptz not null default now(),
    constraint issue_verifications_issue_user_key unique (issue_id, user_id)
);

create table if not exists public.issue_supports (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    user_id uuid not null references public.profiles(id) on delete cascade,
    created_at timestamptz not null default now(),
    constraint issue_supports_issue_user_key unique (issue_id, user_id)
);

create table if not exists public.issue_comments (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    user_id uuid not null references public.profiles(id) on delete cascade,
    parent_comment_id uuid references public.issue_comments(id) on delete set null,
    message text not null,
    is_deleted boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.issue_resolutions (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    submitted_by uuid not null references public.profiles(id) on delete restrict,
    notes text not null,
    submitted_at timestamptz not null default now()
);

create table if not exists public.issue_confirmations (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    resolution_id uuid not null references public.issue_resolutions(id) on delete restrict,
    reviewer_user_id uuid not null references public.profiles(id) on delete restrict,
    decision public.resolution_decision not null,
    feedback text,
    created_at timestamptz not null default now(),
    constraint issue_confirmations_resolution_reviewer_key unique (resolution_id, reviewer_user_id)
);

create table if not exists public.issue_ratings (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    resolution_id uuid not null references public.issue_resolutions(id) on delete restrict,
    user_id uuid not null references public.profiles(id) on delete cascade,
    rating smallint not null check (rating between 1 and 5),
    feedback text,
    created_at timestamptz not null default now(),
    constraint issue_ratings_resolution_user_key unique (resolution_id, user_id)
);

create table if not exists public.issue_priority_snapshots (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    severity_component numeric(8, 2) not null default 0,
    verification_component numeric(8, 2) not null default 0,
    support_component numeric(8, 2) not null default 0,
    time_component numeric(8, 2) not null default 0,
    is_emergency_override boolean not null default false,
    override_reason text,
    total_score numeric(8, 2) not null default 0,
    created_at timestamptz not null default now()
);

create table if not exists public.issue_escalations (
    id uuid primary key default gen_random_uuid(),
    issue_id uuid not null references public.issues(id) on delete restrict,
    from_role public.role_code not null,
    to_role public.role_code not null,
    reason text not null,
    status text not null,
    created_at timestamptz not null default now(),
    resolved_at timestamptz
);

create table if not exists public.notifications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles(id) on delete cascade,
    event_type text not null,
    title text not null,
    message text not null,
    channel public.notification_channel not null,
    status public.notification_status not null default 'queued',
    deep_link text,
    payload jsonb not null default '{}'::jsonb,
    read_at timestamptz,
    created_at timestamptz not null default now()
);

create table if not exists public.notification_outbox (
    id uuid primary key default gen_random_uuid(),
    aggregate_type text not null,
    aggregate_id uuid not null,
    event_type text not null,
    payload jsonb not null default '{}'::jsonb,
    status text not null default 'pending',
    attempt_count integer not null default 0 check (attempt_count >= 0),
    next_attempt_at timestamptz,
    created_at timestamptz not null default now()
);

create table if not exists public.audit_logs (
    id bigserial primary key,
    actor_user_id uuid references public.profiles(id) on delete set null,
    entity_type public.audit_entity_type not null,
    entity_id uuid not null,
    action text not null,
    old_values jsonb,
    new_values jsonb,
    ip_address inet,
    user_agent text,
    created_at timestamptz not null default now()
);

create table if not exists public.community_challenges (
    id uuid primary key default gen_random_uuid(),
    city_id uuid not null references public.cities(id) on delete cascade,
    title text not null,
    slug text not null unique,
    description text not null,
    status public.challenge_status not null default 'draft',
    start_at timestamptz not null,
    end_at timestamptz not null,
    reward_points integer not null default 0 check (reward_points >= 0),
    rules jsonb not null default '{}'::jsonb,
    created_by uuid not null references public.profiles(id) on delete restrict,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint community_challenges_time_window_check check (end_at > start_at)
);

create table if not exists public.challenge_activity_events (
    id uuid primary key default gen_random_uuid(),
    challenge_id uuid not null references public.community_challenges(id) on delete cascade,
    issue_id uuid references public.issues(id) on delete set null,
    user_id uuid not null references public.profiles(id) on delete cascade,
    society_id uuid references public.societies(id) on delete set null,
    source_key text not null,
    metric_type text not null,
    points_awarded integer not null default 0,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint challenge_activity_events_source_key_uidx unique (challenge_id, source_key)
);

create table if not exists public.challenge_rewards (
    id uuid primary key default gen_random_uuid(),
    challenge_id uuid not null references public.community_challenges(id) on delete cascade,
    recipient_user_id uuid references public.profiles(id) on delete restrict,
    recipient_society_id uuid references public.societies(id) on delete restrict,
    reward_type text not null,
    reward_value jsonb not null default '{}'::jsonb,
    awarded_at timestamptz not null default now(),
    constraint challenge_rewards_single_recipient_check check (
        (recipient_user_id is not null and recipient_society_id is null)
        or (recipient_user_id is null and recipient_society_id is not null)
    )
);

create table if not exists public.user_badges (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles(id) on delete cascade,
    badge_code text not null,
    badge_name text not null,
    source_type text not null,
    source_id uuid,
    awarded_at timestamptz not null default now()
);

create index if not exists localities_boundary_gix
    on public.localities using gist (boundary);

create index if not exists societies_locality_idx
    on public.societies (locality_id, name);

create index if not exists departments_city_active_idx
    on public.departments (city_id, is_active);

create index if not exists profiles_city_society_idx
    on public.profiles (city_id, society_id);

create index if not exists user_points_ledger_user_created_idx
    on public.user_points_ledger (user_id, created_at desc);

create index if not exists department_memberships_department_active_idx
    on public.department_memberships (department_id, is_active);

create index if not exists routing_rules_city_category_idx
    on public.routing_rules (city_id, category_id, priority desc);

create index if not exists routing_rules_department_idx
    on public.routing_rules (department_id)
    where is_active;

create index if not exists city_emergency_contacts_city_type_idx
    on public.city_emergency_contacts (city_id, emergency_type)
    where is_active;

create index if not exists issue_report_sessions_location_gix
    on public.issue_report_sessions using gist (location);

create index if not exists issue_report_sessions_reporter_created_idx
    on public.issue_report_sessions (reporter_id, created_at desc);

create index if not exists issue_report_sessions_status_idx
    on public.issue_report_sessions (status, created_at desc);

create index if not exists issue_report_sessions_title_trgm_idx
    on public.issue_report_sessions using gin (title gin_trgm_ops);

create index if not exists issue_report_sessions_description_trgm_idx
    on public.issue_report_sessions using gin (description gin_trgm_ops);

create index if not exists report_session_media_session_created_idx
    on public.report_session_media (report_session_id, created_at desc);

create index if not exists issues_location_gix
    on public.issues using gist (location);

create index if not exists issues_status_priority_idx
    on public.issues (status, priority_score desc, created_at desc)
    where archived_at is null;

create index if not exists issues_department_status_priority_idx
    on public.issues (current_department_id, status, priority_score desc)
    where archived_at is null;

create index if not exists issues_emergency_department_idx
    on public.issues (current_department_id, updated_at desc)
    where is_emergency and archived_at is null;

create index if not exists issues_reporter_created_idx
    on public.issues (reporter_id, created_at desc);

create index if not exists issues_society_created_idx
    on public.issues (society_id, created_at desc);

create index if not exists issues_city_status_idx
    on public.issues (city_id, status, created_at desc)
    where archived_at is null;

create index if not exists issues_title_trgm_idx
    on public.issues using gin (title gin_trgm_ops);

create index if not exists issues_description_trgm_idx
    on public.issues using gin (description gin_trgm_ops);

create index if not exists issue_media_issue_created_idx
    on public.issue_media (issue_id, created_at desc);

create index if not exists issue_ai_runs_issue_created_idx
    on public.issue_ai_runs (issue_id, created_at desc)
    where issue_id is not null;

create index if not exists issue_ai_runs_report_session_created_idx
    on public.issue_ai_runs (report_session_id, created_at desc);

create index if not exists issue_duplicate_candidates_session_score_idx
    on public.issue_duplicate_candidates (report_session_id, combined_score desc);

create index if not exists issue_merge_actions_target_issue_idx
    on public.issue_merge_actions (target_issue_id, created_at desc);

create index if not exists issue_assignments_department_status_idx
    on public.issue_assignments (department_id, status, assigned_at desc);

create index if not exists issue_transfers_issue_created_idx
    on public.issue_transfers (issue_id, created_at desc);

create index if not exists issue_updates_issue_created_idx
    on public.issue_updates (issue_id, created_at desc);

create index if not exists issue_verifications_issue_created_idx
    on public.issue_verifications (issue_id, created_at desc);

create index if not exists issue_supports_issue_created_idx
    on public.issue_supports (issue_id, created_at desc);

create index if not exists issue_comments_issue_created_idx
    on public.issue_comments (issue_id, created_at desc);

create index if not exists issue_resolutions_issue_submitted_idx
    on public.issue_resolutions (issue_id, submitted_at desc);

create index if not exists issue_ratings_issue_created_idx
    on public.issue_ratings (issue_id, created_at desc);

create index if not exists issue_priority_snapshots_issue_created_idx
    on public.issue_priority_snapshots (issue_id, created_at desc);

create index if not exists issue_escalations_issue_created_idx
    on public.issue_escalations (issue_id, created_at desc);

create index if not exists notifications_user_read_idx
    on public.notifications (user_id, read_at, created_at desc);

create index if not exists notification_outbox_status_next_attempt_idx
    on public.notification_outbox (status, next_attempt_at, created_at);

create index if not exists audit_logs_entity_idx
    on public.audit_logs (entity_type, entity_id, created_at desc);

create index if not exists audit_logs_actor_idx
    on public.audit_logs (actor_user_id, created_at desc);

create index if not exists community_challenges_city_status_idx
    on public.community_challenges (city_id, status, start_at desc);

create index if not exists challenge_activity_events_challenge_society_idx
    on public.challenge_activity_events (challenge_id, society_id, created_at desc);

create index if not exists challenge_activity_events_user_idx
    on public.challenge_activity_events (user_id, created_at desc);

create index if not exists challenge_rewards_challenge_recipient_idx
    on public.challenge_rewards (challenge_id, awarded_at desc);

create index if not exists user_badges_user_awarded_idx
    on public.user_badges (user_id, awarded_at desc);
