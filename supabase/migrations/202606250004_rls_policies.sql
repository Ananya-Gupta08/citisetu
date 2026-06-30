grant usage on schema public to anon, authenticated;

revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;

create or replace function public.current_user_city_id()
returns uuid
language sql
stable
security definer
set search_path = public, auth
as $$
    select p.city_id
    from public.profiles p
    where p.id = auth.uid();
$$;

create or replace function public.current_user_society_id()
returns uuid
language sql
stable
security definer
set search_path = public, auth
as $$
    select p.society_id
    from public.profiles p
    where p.id = auth.uid();
$$;

create or replace function public.is_admin()
returns boolean
language sql
stable
security definer
set search_path = public, auth
as $$
    select exists (
        select 1
        from public.user_role_assignments ura
        where ura.user_id = auth.uid()
          and ura.role = 'admin'
          and ura.is_active
    );
$$;

create or replace function public.is_department_member(p_department_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public, auth
as $$
    select exists (
        select 1
        from public.department_memberships dm
        where dm.user_id = auth.uid()
          and dm.department_id = p_department_id
          and dm.is_active
    );
$$;

create or replace function public.is_department_head(p_department_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public, auth
as $$
    select exists (
        select 1
        from public.department_memberships dm
        where dm.user_id = auth.uid()
          and dm.department_id = p_department_id
          and dm.is_active
          and dm.membership_role = 'department_head'
    );
$$;

create or replace function public.can_access_report_session(p_report_session_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public, auth
as $$
    select exists (
        select 1
        from public.issue_report_sessions rs
        where rs.id = p_report_session_id
          and (
              rs.reporter_id = auth.uid()
              or public.is_admin()
          )
    );
$$;

create or replace function public.can_access_issue(p_issue_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public, auth
as $$
    select exists (
        select 1
        from public.issues i
        where i.id = p_issue_id
          and (
              public.is_admin()
              or i.reporter_id = auth.uid()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
              or (
                  i.city_id = public.current_user_city_id()
                  and i.archived_at is null
              )
          )
    );
$$;

revoke all on function public.current_user_city_id() from public;
revoke all on function public.current_user_society_id() from public;
revoke all on function public.is_admin() from public;
revoke all on function public.is_department_member(uuid) from public;
revoke all on function public.is_department_head(uuid) from public;
revoke all on function public.can_access_report_session(uuid) from public;
revoke all on function public.can_access_issue(uuid) from public;

grant execute on function public.current_user_city_id() to anon, authenticated;
grant execute on function public.current_user_society_id() to authenticated;
grant execute on function public.is_admin() to authenticated;
grant execute on function public.is_department_member(uuid) to authenticated;
grant execute on function public.is_department_head(uuid) to authenticated;
grant execute on function public.can_access_report_session(uuid) to authenticated;
grant execute on function public.can_access_issue(uuid) to authenticated;

alter table public.cities enable row level security;
alter table public.localities enable row level security;
alter table public.societies enable row level security;
alter table public.departments enable row level security;
alter table public.issue_categories enable row level security;
alter table public.issue_types enable row level security;
alter table public.profiles enable row level security;
alter table public.user_role_assignments enable row level security;
alter table public.user_points_ledger enable row level security;
alter table public.department_memberships enable row level security;
alter table public.routing_rules enable row level security;
alter table public.sla_policies enable row level security;
alter table public.city_emergency_contacts enable row level security;
alter table public.issue_report_sessions enable row level security;
alter table public.report_session_media enable row level security;
alter table public.issues enable row level security;
alter table public.issue_media enable row level security;
alter table public.issue_ai_runs enable row level security;
alter table public.issue_duplicate_candidates enable row level security;
alter table public.issue_merge_actions enable row level security;
alter table public.issue_assignments enable row level security;
alter table public.issue_transfers enable row level security;
alter table public.issue_updates enable row level security;
alter table public.issue_verifications enable row level security;
alter table public.issue_supports enable row level security;
alter table public.issue_comments enable row level security;
alter table public.issue_resolutions enable row level security;
alter table public.issue_confirmations enable row level security;
alter table public.issue_ratings enable row level security;
alter table public.issue_priority_snapshots enable row level security;
alter table public.issue_escalations enable row level security;
alter table public.notifications enable row level security;
alter table public.notification_outbox enable row level security;
alter table public.audit_logs enable row level security;
alter table public.community_challenges enable row level security;
alter table public.challenge_activity_events enable row level security;
alter table public.challenge_rewards enable row level security;
alter table public.user_badges enable row level security;

grant select on public.cities to anon, authenticated;
grant select on public.localities to anon, authenticated;
grant select on public.societies to anon, authenticated;
grant select on public.departments to anon, authenticated;
grant select on public.issue_categories to anon, authenticated;
grant select on public.issue_types to anon, authenticated;
grant select on public.city_emergency_contacts to anon, authenticated;

grant select, update (full_name, phone, society_id, primary_locale, avatar_url)
    on public.profiles to authenticated;
grant select on public.user_role_assignments to authenticated;
grant select on public.user_points_ledger to authenticated;
grant select on public.department_memberships to authenticated;
grant select, insert, update on public.routing_rules to authenticated;
grant select, insert, update on public.sla_policies to authenticated;
grant select on public.issue_report_sessions to authenticated;
grant insert (reporter_id, city_id, locality_id, society_id, title, description, address_text, location)
    on public.issue_report_sessions to authenticated;
grant update (title, description, locality_id, society_id, address_text, location)
    on public.issue_report_sessions to authenticated;
grant select on public.report_session_media to authenticated;
grant insert (report_session_id, uploaded_by, media_type, storage_bucket, storage_path, thumbnail_path, mime_type, size_bytes, metadata)
    on public.report_session_media to authenticated;
grant select on public.issues to authenticated;
grant select on public.issue_media to authenticated;
grant insert (issue_id, context_type, context_id, uploaded_by, media_type, storage_bucket, storage_path, thumbnail_path, mime_type, size_bytes, metadata)
    on public.issue_media to authenticated;
grant select on public.issue_duplicate_candidates to authenticated;
grant select on public.issue_merge_actions to authenticated;
grant insert (report_session_id, target_issue_id, actor_user_id, action, notes)
    on public.issue_merge_actions to authenticated;
grant select on public.issue_assignments to authenticated;
grant insert (issue_id, department_id, officer_user_id, assigned_by, assignment_reason)
    on public.issue_assignments to authenticated;
grant select on public.issue_transfers to authenticated;
grant insert (issue_id, from_department_id, to_department_id, reason, transferred_by)
    on public.issue_transfers to authenticated;
grant select on public.issue_updates to authenticated;
grant insert (issue_id, update_type, visibility, actor_user_id, message, metadata)
    on public.issue_updates to authenticated;
grant select on public.issue_verifications to authenticated;
grant insert (issue_id, user_id, decision, notes)
    on public.issue_verifications to authenticated;
grant select, delete on public.issue_supports to authenticated;
grant insert (issue_id, user_id) on public.issue_supports to authenticated;
grant select on public.issue_comments to authenticated;
grant insert (issue_id, user_id, parent_comment_id, message)
    on public.issue_comments to authenticated;
grant select on public.issue_resolutions to authenticated;
grant insert (issue_id, submitted_by, notes)
    on public.issue_resolutions to authenticated;
grant select on public.issue_confirmations to authenticated;
grant insert (issue_id, resolution_id, reviewer_user_id, decision, feedback)
    on public.issue_confirmations to authenticated;
grant select on public.issue_ratings to authenticated;
grant insert (issue_id, resolution_id, user_id, rating, feedback)
    on public.issue_ratings to authenticated;
grant select on public.issue_priority_snapshots to authenticated;
grant select on public.issue_escalations to authenticated;
grant select, update (read_at) on public.notifications to authenticated;
grant select on public.audit_logs to authenticated;
grant select on public.community_challenges to authenticated;
grant insert (city_id, title, slug, description, status, start_at, end_at, reward_points, rules, created_by)
    on public.community_challenges to authenticated;
grant update (title, slug, description, status, start_at, end_at, reward_points, rules)
    on public.community_challenges to authenticated;
grant select on public.challenge_activity_events to authenticated;
grant select on public.challenge_rewards to authenticated;
grant select on public.user_badges to authenticated;

drop policy if exists cities_public_read on public.cities;
create policy cities_public_read
on public.cities
for select
to anon, authenticated
using (is_active);

drop policy if exists localities_public_read on public.localities;
create policy localities_public_read
on public.localities
for select
to anon, authenticated
using (
    exists (
        select 1
        from public.cities c
        where c.id = city_id
          and c.is_active
    )
);

drop policy if exists societies_public_read on public.societies;
create policy societies_public_read
on public.societies
for select
to anon, authenticated
using (
    exists (
        select 1
        from public.cities c
        where c.id = city_id
          and c.is_active
    )
);

drop policy if exists departments_public_read on public.departments;
create policy departments_public_read
on public.departments
for select
to anon, authenticated
using (is_active);

drop policy if exists issue_categories_public_read on public.issue_categories;
create policy issue_categories_public_read
on public.issue_categories
for select
to anon, authenticated
using (true);

drop policy if exists issue_types_public_read on public.issue_types;
create policy issue_types_public_read
on public.issue_types
for select
to anon, authenticated
using (is_active);

drop policy if exists city_emergency_contacts_public_read on public.city_emergency_contacts;
create policy city_emergency_contacts_public_read
on public.city_emergency_contacts
for select
to anon, authenticated
using (is_active);

drop policy if exists profiles_self_select on public.profiles;
create policy profiles_self_select
on public.profiles
for select
to authenticated
using (id = auth.uid());

drop policy if exists profiles_self_update on public.profiles;
create policy profiles_self_update
on public.profiles
for update
to authenticated
using (id = auth.uid())
with check (id = auth.uid());

drop policy if exists profiles_admin_all on public.profiles;
create policy profiles_admin_all
on public.profiles
for all
to authenticated
using (public.is_admin())
with check (public.is_admin());

drop policy if exists user_role_assignments_self_or_admin_read on public.user_role_assignments;
create policy user_role_assignments_self_or_admin_read
on public.user_role_assignments
for select
to authenticated
using (user_id = auth.uid() or public.is_admin());

drop policy if exists user_points_ledger_self_or_admin_read on public.user_points_ledger;
create policy user_points_ledger_self_or_admin_read
on public.user_points_ledger
for select
to authenticated
using (user_id = auth.uid() or public.is_admin());

drop policy if exists department_memberships_scope_read on public.department_memberships;
create policy department_memberships_scope_read
on public.department_memberships
for select
to authenticated
using (
    user_id = auth.uid()
    or public.is_admin()
    or public.is_department_member(department_id)
);

drop policy if exists routing_rules_admin_all on public.routing_rules;
create policy routing_rules_admin_all
on public.routing_rules
for all
to authenticated
using (public.is_admin())
with check (public.is_admin());

drop policy if exists sla_policies_scope_read on public.sla_policies;
create policy sla_policies_scope_read
on public.sla_policies
for select
to authenticated
using (
    public.is_admin()
    or public.is_department_member(department_id)
);

drop policy if exists sla_policies_scope_write on public.sla_policies;
create policy sla_policies_scope_write
on public.sla_policies
for all
to authenticated
using (
    public.is_admin()
    or public.is_department_head(department_id)
)
with check (
    public.is_admin()
    or public.is_department_head(department_id)
);

drop policy if exists issue_report_sessions_owner_read on public.issue_report_sessions;
create policy issue_report_sessions_owner_read
on public.issue_report_sessions
for select
to authenticated
using (
    reporter_id = auth.uid()
    or public.is_admin()
);

drop policy if exists issue_report_sessions_owner_insert on public.issue_report_sessions;
create policy issue_report_sessions_owner_insert
on public.issue_report_sessions
for insert
to authenticated
with check (
    reporter_id = auth.uid()
    and city_id = public.current_user_city_id()
    and status = 'draft'
);

drop policy if exists issue_report_sessions_owner_update_draft on public.issue_report_sessions;
create policy issue_report_sessions_owner_update_draft
on public.issue_report_sessions
for update
to authenticated
using (
    reporter_id = auth.uid()
    and status = 'draft'
)
with check (
    reporter_id = auth.uid()
    and city_id = public.current_user_city_id()
    and status = 'draft'
);

drop policy if exists issue_report_sessions_admin_all on public.issue_report_sessions;
create policy issue_report_sessions_admin_all
on public.issue_report_sessions
for all
to authenticated
using (public.is_admin())
with check (public.is_admin());

drop policy if exists report_session_media_owner_read on public.report_session_media;
create policy report_session_media_owner_read
on public.report_session_media
for select
to authenticated
using (public.can_access_report_session(report_session_id));

drop policy if exists report_session_media_owner_insert on public.report_session_media;
create policy report_session_media_owner_insert
on public.report_session_media
for insert
to authenticated
with check (
    uploaded_by = auth.uid()
    and exists (
        select 1
        from public.issue_report_sessions rs
        where rs.id = report_session_id
          and rs.reporter_id = auth.uid()
          and rs.status in ('draft', 'processing', 'duplicate_review')
    )
);

drop policy if exists issues_scope_read on public.issues;
create policy issues_scope_read
on public.issues
for select
to authenticated
using (
    public.is_admin()
    or reporter_id = auth.uid()
    or (
        current_department_id is not null
        and public.is_department_member(current_department_id)
    )
    or (
        city_id = public.current_user_city_id()
        and archived_at is null
    )
);

drop policy if exists issue_media_scope_read on public.issue_media;
create policy issue_media_scope_read
on public.issue_media
for select
to authenticated
using (public.can_access_issue(issue_id));

drop policy if exists issue_media_scope_insert on public.issue_media;
create policy issue_media_scope_insert
on public.issue_media
for insert
to authenticated
with check (
    uploaded_by = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.archived_at is null
          and (
              i.reporter_id = auth.uid()
              or public.is_admin()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
              or i.city_id = public.current_user_city_id()
          )
    )
);

drop policy if exists issue_duplicate_candidates_owner_read on public.issue_duplicate_candidates;
create policy issue_duplicate_candidates_owner_read
on public.issue_duplicate_candidates
for select
to authenticated
using (public.can_access_report_session(report_session_id));

drop policy if exists issue_merge_actions_owner_read on public.issue_merge_actions;
create policy issue_merge_actions_owner_read
on public.issue_merge_actions
for select
to authenticated
using (public.can_access_report_session(report_session_id));

drop policy if exists issue_merge_actions_owner_insert on public.issue_merge_actions;
create policy issue_merge_actions_owner_insert
on public.issue_merge_actions
for insert
to authenticated
with check (
    actor_user_id = auth.uid()
    and exists (
        select 1
        from public.issue_report_sessions rs
        where rs.id = report_session_id
          and rs.reporter_id = auth.uid()
          and rs.status = 'duplicate_review'
    )
);

drop policy if exists issue_assignments_scope_read on public.issue_assignments;
create policy issue_assignments_scope_read
on public.issue_assignments
for select
to authenticated
using (
    public.is_admin()
    or public.is_department_member(department_id)
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.reporter_id = auth.uid()
    )
);

drop policy if exists issue_assignments_scope_insert on public.issue_assignments;
create policy issue_assignments_scope_insert
on public.issue_assignments
for insert
to authenticated
with check (
    assigned_by = auth.uid()
    and (
        public.is_admin()
        or public.is_department_head(department_id)
    )
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.current_department_id = department_id
          and i.archived_at is null
    )
);

drop policy if exists issue_transfers_scope_read on public.issue_transfers;
create policy issue_transfers_scope_read
on public.issue_transfers
for select
to authenticated
using (
    public.is_admin()
    or public.is_department_member(from_department_id)
    or public.is_department_member(to_department_id)
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.reporter_id = auth.uid()
    )
);

drop policy if exists issue_transfers_scope_insert on public.issue_transfers;
create policy issue_transfers_scope_insert
on public.issue_transfers
for insert
to authenticated
with check (
    transferred_by = auth.uid()
    and (
        public.is_admin()
        or public.is_department_head(from_department_id)
    )
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.current_department_id = from_department_id
          and i.archived_at is null
    )
);

drop policy if exists issue_updates_scope_read on public.issue_updates;
create policy issue_updates_scope_read
on public.issue_updates
for select
to authenticated
using (
    exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and (
              public.is_admin()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
              or (
                  visibility = 'public'
                  and (
                      i.reporter_id = auth.uid()
                      or (
                          i.city_id = public.current_user_city_id()
                          and i.archived_at is null
                      )
                  )
              )
          )
    )
);

drop policy if exists issue_updates_scope_insert on public.issue_updates;
create policy issue_updates_scope_insert
on public.issue_updates
for insert
to authenticated
with check (
    actor_user_id = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.archived_at is null
          and (
              public.is_admin()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
          )
    )
);

drop policy if exists issue_verifications_scope_read on public.issue_verifications;
create policy issue_verifications_scope_read
on public.issue_verifications
for select
to authenticated
using (
    user_id = auth.uid()
    or public.is_admin()
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and (
              i.reporter_id = auth.uid()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
          )
    )
);

drop policy if exists issue_verifications_scope_insert on public.issue_verifications;
create policy issue_verifications_scope_insert
on public.issue_verifications
for insert
to authenticated
with check (
    user_id = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.archived_at is null
          and i.reporter_id <> auth.uid()
          and (
              public.is_admin()
              or i.city_id = public.current_user_city_id()
          )
    )
);

drop policy if exists issue_supports_scope_read on public.issue_supports;
create policy issue_supports_scope_read
on public.issue_supports
for select
to authenticated
using (
    user_id = auth.uid()
    or public.is_admin()
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and (
              i.reporter_id = auth.uid()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
          )
    )
);

drop policy if exists issue_supports_scope_insert on public.issue_supports;
create policy issue_supports_scope_insert
on public.issue_supports
for insert
to authenticated
with check (
    user_id = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.archived_at is null
          and i.reporter_id <> auth.uid()
          and (
              public.is_admin()
              or i.city_id = public.current_user_city_id()
          )
    )
);

drop policy if exists issue_supports_scope_delete on public.issue_supports;
create policy issue_supports_scope_delete
on public.issue_supports
for delete
to authenticated
using (user_id = auth.uid() or public.is_admin());

drop policy if exists issue_comments_scope_read on public.issue_comments;
create policy issue_comments_scope_read
on public.issue_comments
for select
to authenticated
using (
    not is_deleted
    and public.can_access_issue(issue_id)
);

drop policy if exists issue_comments_scope_insert on public.issue_comments;
create policy issue_comments_scope_insert
on public.issue_comments
for insert
to authenticated
with check (
    user_id = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.archived_at is null
          and (
              public.is_admin()
              or i.city_id = public.current_user_city_id()
              or i.reporter_id = auth.uid()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
          )
    )
);

drop policy if exists issue_resolutions_scope_read on public.issue_resolutions;
create policy issue_resolutions_scope_read
on public.issue_resolutions
for select
to authenticated
using (
    public.is_admin()
    or submitted_by = auth.uid()
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and (
              i.reporter_id = auth.uid()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
          )
    )
);

drop policy if exists issue_resolutions_scope_insert on public.issue_resolutions;
create policy issue_resolutions_scope_insert
on public.issue_resolutions
for insert
to authenticated
with check (
    submitted_by = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.archived_at is null
          and i.status in ('assigned', 'in_progress', 'reopened', 'resolution_submitted')
          and (
              public.is_admin()
              or (
                  i.current_department_id is not null
                  and public.is_department_member(i.current_department_id)
              )
          )
    )
);

drop policy if exists issue_confirmations_scope_read on public.issue_confirmations;
create policy issue_confirmations_scope_read
on public.issue_confirmations
for select
to authenticated
using (
    reviewer_user_id = auth.uid()
    or public.is_admin()
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.current_department_id is not null
          and public.is_department_member(i.current_department_id)
    )
);

drop policy if exists issue_confirmations_scope_insert on public.issue_confirmations;
create policy issue_confirmations_scope_insert
on public.issue_confirmations
for insert
to authenticated
with check (
    reviewer_user_id = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.reporter_id = auth.uid()
          and i.archived_at is null
    )
);

drop policy if exists issue_ratings_scope_read on public.issue_ratings;
create policy issue_ratings_scope_read
on public.issue_ratings
for select
to authenticated
using (
    user_id = auth.uid()
    or public.is_admin()
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.current_department_id is not null
          and public.is_department_member(i.current_department_id)
    )
);

drop policy if exists issue_ratings_scope_insert on public.issue_ratings;
create policy issue_ratings_scope_insert
on public.issue_ratings
for insert
to authenticated
with check (
    user_id = auth.uid()
    and exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.reporter_id = auth.uid()
          and i.archived_at is null
    )
);

drop policy if exists issue_priority_snapshots_scope_read on public.issue_priority_snapshots;
create policy issue_priority_snapshots_scope_read
on public.issue_priority_snapshots
for select
to authenticated
using (
    public.is_admin()
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.current_department_id is not null
          and public.is_department_member(i.current_department_id)
    )
);

drop policy if exists issue_escalations_scope_read on public.issue_escalations;
create policy issue_escalations_scope_read
on public.issue_escalations
for select
to authenticated
using (
    public.is_admin()
    or exists (
        select 1
        from public.issues i
        where i.id = issue_id
          and i.current_department_id is not null
          and public.is_department_member(i.current_department_id)
    )
);

drop policy if exists notifications_self_read on public.notifications;
create policy notifications_self_read
on public.notifications
for select
to authenticated
using (user_id = auth.uid());

drop policy if exists notifications_self_update on public.notifications;
create policy notifications_self_update
on public.notifications
for update
to authenticated
using (user_id = auth.uid())
with check (user_id = auth.uid());

drop policy if exists audit_logs_admin_read on public.audit_logs;
create policy audit_logs_admin_read
on public.audit_logs
for select
to authenticated
using (public.is_admin());

drop policy if exists community_challenges_city_read on public.community_challenges;
create policy community_challenges_city_read
on public.community_challenges
for select
to authenticated
using (
    public.is_admin()
    or (
        city_id = public.current_user_city_id()
        and status <> 'draft'
    )
);

drop policy if exists community_challenges_admin_insert on public.community_challenges;
create policy community_challenges_admin_insert
on public.community_challenges
for insert
to authenticated
with check (
    public.is_admin()
    and created_by = auth.uid()
);

drop policy if exists community_challenges_admin_update on public.community_challenges;
create policy community_challenges_admin_update
on public.community_challenges
for update
to authenticated
using (public.is_admin())
with check (public.is_admin());

drop policy if exists challenge_activity_events_scope_read on public.challenge_activity_events;
create policy challenge_activity_events_scope_read
on public.challenge_activity_events
for select
to authenticated
using (
    user_id = auth.uid()
    or public.is_admin()
);

drop policy if exists challenge_rewards_scope_read on public.challenge_rewards;
create policy challenge_rewards_scope_read
on public.challenge_rewards
for select
to authenticated
using (
    public.is_admin()
    or recipient_user_id = auth.uid()
    or (
        recipient_society_id is not null
        and recipient_society_id = public.current_user_society_id()
    )
);

drop policy if exists user_badges_scope_read on public.user_badges;
create policy user_badges_scope_read
on public.user_badges
for select
to authenticated
using (
    user_id = auth.uid()
    or public.is_admin()
);
