create or replace function public.sync_issue_counters(p_issue_id uuid)
returns void
language plpgsql
as $$
begin
    if p_issue_id is null then
        return;
    end if;

    update public.issues
    set
        verification_count = (
            select count(*)
            from public.issue_verifications iv
            where iv.issue_id = p_issue_id
              and iv.decision = 'verified'
        ),
        support_count = (
            select count(*)
            from public.issue_supports isup
            where isup.issue_id = p_issue_id
        ),
        evidence_count = (
            select count(*)
            from public.issue_media im
            where im.issue_id = p_issue_id
        ),
        updated_at = now()
    where id = p_issue_id;
end;
$$;

create or replace function public.handle_issue_counter_refresh()
returns trigger
language plpgsql
as $$
begin
    if tg_op = 'DELETE' then
        perform public.sync_issue_counters(old.issue_id);
        return old;
    end if;

    if tg_op = 'UPDATE' and old.issue_id is distinct from new.issue_id then
        perform public.sync_issue_counters(old.issue_id);
    end if;

    perform public.sync_issue_counters(new.issue_id);
    return new;
end;
$$;

create or replace function public.ensure_department_membership_city_consistency()
returns trigger
language plpgsql
as $$
declare
    profile_city_id uuid;
    department_city_id uuid;
begin
    select city_id into profile_city_id
    from public.profiles
    where id = new.user_id;

    select city_id into department_city_id
    from public.departments
    where id = new.department_id;

    if profile_city_id is null or department_city_id is null then
        raise exception 'Invalid department membership reference.';
    end if;

    if profile_city_id <> department_city_id then
        raise exception 'Department membership city mismatch between user % and department %.', new.user_id, new.department_id;
    end if;

    return new;
end;
$$;

create or replace function public.ensure_society_locality_city_consistency()
returns trigger
language plpgsql
as $$
declare
    locality_city_id uuid;
begin
    if new.locality_id is null then
        return new;
    end if;

    select city_id into locality_city_id
    from public.localities
    where id = new.locality_id;

    if locality_city_id is null or locality_city_id <> new.city_id then
        raise exception 'Society locality must belong to the same city as the society.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_profile_geo_consistency()
returns trigger
language plpgsql
as $$
declare
    society_city_id uuid;
begin
    if new.society_id is null then
        return new;
    end if;

    select city_id into society_city_id
    from public.societies
    where id = new.society_id;

    if society_city_id is null or society_city_id <> new.city_id then
        raise exception 'Profile society must belong to the same city as the profile.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_report_session_geo_consistency()
returns trigger
language plpgsql
as $$
declare
    locality_city_id uuid;
    society_city_id uuid;
    society_locality_id uuid;
    department_city_id uuid;
begin
    if new.locality_id is not null then
        select city_id into locality_city_id
        from public.localities
        where id = new.locality_id;

        if locality_city_id is null or locality_city_id <> new.city_id then
            raise exception 'Report session locality must belong to the same city as the report session.';
        end if;
    end if;

    if new.society_id is not null then
        select city_id, locality_id into society_city_id, society_locality_id
        from public.societies
        where id = new.society_id;

        if society_city_id is null or society_city_id <> new.city_id then
            raise exception 'Report session society must belong to the same city as the report session.';
        end if;
    end if;

    if new.society_id is not null and new.locality_id is not null then
        if society_locality_id is not null and society_locality_id <> new.locality_id then
            raise exception 'Report session locality does not match the selected society locality.';
        end if;
    end if;

    if new.predicted_department_id is not null then
        select city_id into department_city_id
        from public.departments
        where id = new.predicted_department_id;

        if department_city_id is null or department_city_id <> new.city_id then
            raise exception 'Predicted department must belong to the same city as the report session.';
        end if;
    end if;

    return new;
end;
$$;

create or replace function public.ensure_issue_geo_and_officer_consistency()
returns trigger
language plpgsql
as $$
declare
    locality_city_id uuid;
    society_city_id uuid;
    society_locality_id uuid;
    department_city_id uuid;
    officer_city_id uuid;
    membership_exists boolean;
begin
    if new.locality_id is not null then
        select city_id into locality_city_id
        from public.localities
        where id = new.locality_id;

        if locality_city_id is null or locality_city_id <> new.city_id then
            raise exception 'Issue locality must belong to the same city as the issue.';
        end if;
    end if;

    if new.society_id is not null then
        select city_id, locality_id into society_city_id, society_locality_id
        from public.societies
        where id = new.society_id;

        if society_city_id is null or society_city_id <> new.city_id then
            raise exception 'Issue society must belong to the same city as the issue.';
        end if;
    end if;

    if new.society_id is not null and new.locality_id is not null then
        if society_locality_id is not null and society_locality_id <> new.locality_id then
            raise exception 'Issue locality does not match the selected society locality.';
        end if;
    end if;

    if new.current_department_id is not null then
        select city_id into department_city_id
        from public.departments
        where id = new.current_department_id;

        if department_city_id is null or department_city_id <> new.city_id then
            raise exception 'Current department must belong to the same city as the issue.';
        end if;
    end if;

    if new.current_officer_id is not null then
        select city_id into officer_city_id
        from public.profiles
        where id = new.current_officer_id;

        if officer_city_id is null or officer_city_id <> new.city_id then
            raise exception 'Officer city must match issue city.';
        end if;

        select exists (
            select 1
            from public.department_memberships dm
            where dm.user_id = new.current_officer_id
              and dm.department_id = new.current_department_id
              and dm.is_active
        ) into membership_exists;

        if not membership_exists then
            raise exception 'Officer must be an active member of the current department.';
        end if;
    end if;

    return new;
end;
$$;

create or replace function public.ensure_routing_rule_department_city_consistency()
returns trigger
language plpgsql
as $$
declare
    department_city_id uuid;
begin
    select city_id into department_city_id
    from public.departments
    where id = new.department_id;

    if department_city_id is null or department_city_id <> new.city_id then
        raise exception 'Routing rule department must belong to the same city as the routing rule.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_sla_policy_department_city_consistency()
returns trigger
language plpgsql
as $$
declare
    department_city_id uuid;
begin
    select city_id into department_city_id
    from public.departments
    where id = new.department_id;

    if department_city_id is null or department_city_id <> new.city_id then
        raise exception 'SLA policy department must belong to the same city as the SLA policy.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_city_emergency_contact_department_city_consistency()
returns trigger
language plpgsql
as $$
declare
    department_city_id uuid;
begin
    if new.department_id is null then
        return new;
    end if;

    select city_id into department_city_id
    from public.departments
    where id = new.department_id;

    if department_city_id is null or department_city_id <> new.city_id then
        raise exception 'Emergency contact department must belong to the same city as the contact.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_issue_assignment_consistency()
returns trigger
language plpgsql
as $$
declare
    issue_city_id uuid;
    department_city_id uuid;
    officer_city_id uuid;
    membership_exists boolean;
begin
    select city_id into issue_city_id
    from public.issues
    where id = new.issue_id;

    select city_id into department_city_id
    from public.departments
    where id = new.department_id;

    if issue_city_id is null or department_city_id is null then
        raise exception 'Invalid issue assignment reference.';
    end if;

    if issue_city_id <> department_city_id then
        raise exception 'Assigned department city must match the issue city.';
    end if;

    if new.officer_user_id is not null then
        select city_id into officer_city_id
        from public.profiles
        where id = new.officer_user_id;

        if officer_city_id is null or officer_city_id <> issue_city_id then
            raise exception 'Assigned officer city must match the issue city.';
        end if;

        select exists (
            select 1
            from public.department_memberships dm
            where dm.user_id = new.officer_user_id
              and dm.department_id = new.department_id
              and dm.is_active
        ) into membership_exists;

        if not membership_exists then
            raise exception 'Assigned officer must be an active member of the assigned department.';
        end if;
    end if;

    return new;
end;
$$;

create or replace function public.ensure_issue_ai_run_consistency()
returns trigger
language plpgsql
as $$
declare
    session_city_id uuid;
    issue_city_id uuid;
begin
    if new.issue_id is null then
        return new;
    end if;

    select city_id into session_city_id
    from public.issue_report_sessions
    where id = new.report_session_id;

    select city_id into issue_city_id
    from public.issues
    where id = new.issue_id;

    if session_city_id is null or issue_city_id is null or session_city_id <> issue_city_id then
        raise exception 'AI run issue link must stay within the same city as the report session.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_duplicate_candidate_consistency()
returns trigger
language plpgsql
as $$
declare
    session_city_id uuid;
    candidate_city_id uuid;
begin
    select city_id into session_city_id
    from public.issue_report_sessions
    where id = new.report_session_id;

    select city_id into candidate_city_id
    from public.issues
    where id = new.candidate_issue_id;

    if session_city_id is null or candidate_city_id is null or session_city_id <> candidate_city_id then
        raise exception 'Duplicate candidates must belong to the same city as the report session.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_issue_merge_action_consistency()
returns trigger
language plpgsql
as $$
declare
    session_city_id uuid;
    target_city_id uuid;
begin
    select city_id into session_city_id
    from public.issue_report_sessions
    where id = new.report_session_id;

    select city_id into target_city_id
    from public.issues
    where id = new.target_issue_id;

    if session_city_id is null or target_city_id is null or session_city_id <> target_city_id then
        raise exception 'Merge target issue must belong to the same city as the report session.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_issue_transfer_consistency()
returns trigger
language plpgsql
as $$
declare
    issue_city_id uuid;
    from_department_city_id uuid;
    to_department_city_id uuid;
begin
    select city_id into issue_city_id
    from public.issues
    where id = new.issue_id;

    select city_id into from_department_city_id
    from public.departments
    where id = new.from_department_id;

    select city_id into to_department_city_id
    from public.departments
    where id = new.to_department_id;

    if issue_city_id is null or from_department_city_id is null or to_department_city_id is null then
        raise exception 'Invalid issue transfer reference.';
    end if;

    if issue_city_id <> from_department_city_id or issue_city_id <> to_department_city_id then
        raise exception 'Both transfer departments must belong to the issue city.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_issue_confirmation_consistency()
returns trigger
language plpgsql
as $$
declare
    resolution_issue_id uuid;
begin
    select issue_id into resolution_issue_id
    from public.issue_resolutions
    where id = new.resolution_id;

    if resolution_issue_id is null or resolution_issue_id <> new.issue_id then
        raise exception 'Issue confirmation must reference a resolution from the same issue.';
    end if;

    return new;
end;
$$;

create or replace function public.ensure_issue_rating_consistency()
returns trigger
language plpgsql
as $$
declare
    resolution_issue_id uuid;
begin
    select issue_id into resolution_issue_id
    from public.issue_resolutions
    where id = new.resolution_id;

    if resolution_issue_id is null or resolution_issue_id <> new.issue_id then
        raise exception 'Issue rating must reference a resolution from the same issue.';
    end if;

    return new;
end;
$$;

create or replace function public.prevent_issue_hard_delete()
returns trigger
language plpgsql
as $$
begin
    raise exception 'Hard delete is disabled for issues. Archive the issue by setting status = archived instead.';
end;
$$;

drop trigger if exists profiles_set_updated_at on public.profiles;
create trigger profiles_set_updated_at
before update on public.profiles
for each row
execute function public.set_updated_at();

drop trigger if exists profiles_geo_consistency on public.profiles;
create trigger profiles_geo_consistency
before insert or update on public.profiles
for each row
execute function public.ensure_profile_geo_consistency();

drop trigger if exists societies_locality_city_consistency on public.societies;
create trigger societies_locality_city_consistency
before insert or update on public.societies
for each row
execute function public.ensure_society_locality_city_consistency();

drop trigger if exists issue_report_sessions_set_updated_at on public.issue_report_sessions;
create trigger issue_report_sessions_set_updated_at
before update on public.issue_report_sessions
for each row
execute function public.set_updated_at();

drop trigger if exists issue_report_sessions_geo_consistency on public.issue_report_sessions;
create trigger issue_report_sessions_geo_consistency
before insert or update on public.issue_report_sessions
for each row
execute function public.ensure_report_session_geo_consistency();

drop trigger if exists issues_set_updated_at on public.issues;
create trigger issues_set_updated_at
before update on public.issues
for each row
execute function public.set_updated_at();

drop trigger if exists issues_geo_and_officer_consistency on public.issues;
create trigger issues_geo_and_officer_consistency
before insert or update on public.issues
for each row
execute function public.ensure_issue_geo_and_officer_consistency();

drop trigger if exists issues_prevent_hard_delete on public.issues;
create trigger issues_prevent_hard_delete
before delete on public.issues
for each row
execute function public.prevent_issue_hard_delete();

drop trigger if exists issue_comments_set_updated_at on public.issue_comments;
create trigger issue_comments_set_updated_at
before update on public.issue_comments
for each row
execute function public.set_updated_at();

drop trigger if exists community_challenges_set_updated_at on public.community_challenges;
create trigger community_challenges_set_updated_at
before update on public.community_challenges
for each row
execute function public.set_updated_at();

drop trigger if exists department_memberships_city_consistency on public.department_memberships;
create trigger department_memberships_city_consistency
before insert or update on public.department_memberships
for each row
execute function public.ensure_department_membership_city_consistency();

drop trigger if exists routing_rules_department_city_consistency on public.routing_rules;
create trigger routing_rules_department_city_consistency
before insert or update on public.routing_rules
for each row
execute function public.ensure_routing_rule_department_city_consistency();

drop trigger if exists sla_policies_department_city_consistency on public.sla_policies;
create trigger sla_policies_department_city_consistency
before insert or update on public.sla_policies
for each row
execute function public.ensure_sla_policy_department_city_consistency();

drop trigger if exists city_emergency_contacts_department_city_consistency on public.city_emergency_contacts;
create trigger city_emergency_contacts_department_city_consistency
before insert or update on public.city_emergency_contacts
for each row
execute function public.ensure_city_emergency_contact_department_city_consistency();

drop trigger if exists issue_media_refresh_counters on public.issue_media;
create trigger issue_media_refresh_counters
after insert or update or delete on public.issue_media
for each row
execute function public.handle_issue_counter_refresh();

drop trigger if exists issue_verifications_refresh_counters on public.issue_verifications;
create trigger issue_verifications_refresh_counters
after insert or update or delete on public.issue_verifications
for each row
execute function public.handle_issue_counter_refresh();

drop trigger if exists issue_supports_refresh_counters on public.issue_supports;
create trigger issue_supports_refresh_counters
after insert or update or delete on public.issue_supports
for each row
execute function public.handle_issue_counter_refresh();

drop trigger if exists issue_ai_runs_consistency on public.issue_ai_runs;
create trigger issue_ai_runs_consistency
before insert or update on public.issue_ai_runs
for each row
execute function public.ensure_issue_ai_run_consistency();

drop trigger if exists issue_duplicate_candidates_consistency on public.issue_duplicate_candidates;
create trigger issue_duplicate_candidates_consistency
before insert or update on public.issue_duplicate_candidates
for each row
execute function public.ensure_duplicate_candidate_consistency();

drop trigger if exists issue_merge_actions_consistency on public.issue_merge_actions;
create trigger issue_merge_actions_consistency
before insert or update on public.issue_merge_actions
for each row
execute function public.ensure_issue_merge_action_consistency();

drop trigger if exists issue_assignments_consistency on public.issue_assignments;
create trigger issue_assignments_consistency
before insert or update on public.issue_assignments
for each row
execute function public.ensure_issue_assignment_consistency();

drop trigger if exists issue_transfers_consistency on public.issue_transfers;
create trigger issue_transfers_consistency
before insert or update on public.issue_transfers
for each row
execute function public.ensure_issue_transfer_consistency();

drop trigger if exists issue_confirmations_consistency on public.issue_confirmations;
create trigger issue_confirmations_consistency
before insert or update on public.issue_confirmations
for each row
execute function public.ensure_issue_confirmation_consistency();

drop trigger if exists issue_ratings_consistency on public.issue_ratings;
create trigger issue_ratings_consistency
before insert or update on public.issue_ratings
for each row
execute function public.ensure_issue_rating_consistency();

create schema if not exists backend_private;
revoke all on schema backend_private from public;

create materialized view if not exists backend_private.mv_department_performance as
with rating_stats as (
    select
        i.current_department_id as department_id,
        avg(ir.rating)::numeric(5, 2) as avg_rating
    from public.issues i
    join public.issue_ratings ir on ir.issue_id = i.id
    where i.current_department_id is not null
      and i.archived_at is null
    group by i.current_department_id
)
select
    d.id as department_id,
    d.city_id,
    d.name as department_name,
    count(i.id) as total_issues,
    count(i.id) filter (
        where i.status in ('submitted', 'triaged', 'assigned', 'in_progress', 'resolution_submitted', 'reopened')
    ) as active_issues,
    count(i.id) filter (where i.status = 'in_progress') as in_progress_issues,
    count(i.id) filter (where i.status = 'resolved') as resolved_issues,
    count(i.id) filter (where i.is_emergency and i.status not in ('resolved', 'cancelled')) as open_emergency_issues,
    coalesce(
        avg(extract(epoch from (coalesce(i.resolved_at, now()) - i.submitted_at)) / 3600.0) filter (where i.id is not null),
        0
    )::numeric(10, 2) as avg_age_hours,
    coalesce(rs.avg_rating, 0)::numeric(5, 2) as avg_rating,
    max(i.updated_at) as last_issue_updated_at
from public.departments d
left join public.issues i on i.current_department_id = d.id and i.archived_at is null
left join rating_stats rs on rs.department_id = d.id
group by d.id, d.city_id, d.name, rs.avg_rating;

create unique index if not exists backend_private_mv_department_performance_department_uidx
    on backend_private.mv_department_performance (department_id);

create materialized view if not exists backend_private.mv_emergency_queue as
select
    i.id as issue_id,
    i.public_id,
    i.city_id,
    c.name as city_name,
    i.current_department_id as department_id,
    d.name as department_name,
    i.reporter_id,
    i.title,
    i.status,
    i.priority_score,
    i.emergency_type,
    i.address_text,
    i.submitted_at,
    i.updated_at
from public.issues i
left join public.cities c on c.id = i.city_id
left join public.departments d on d.id = i.current_department_id
where i.is_emergency
  and i.archived_at is null
  and i.status not in ('resolved', 'cancelled', 'archived');

create unique index if not exists backend_private_mv_emergency_queue_issue_uidx
    on backend_private.mv_emergency_queue (issue_id);

create materialized view if not exists backend_private.mv_issue_heatmap_daily as
select
    date_trunc('day', i.submitted_at)::date as activity_date,
    i.city_id,
    i.current_department_id as department_id,
    i.category_id,
    i.issue_type_id,
    i.is_emergency,
    round(st_y(i.location::geometry)::numeric, 4) as latitude_bucket,
    round(st_x(i.location::geometry)::numeric, 4) as longitude_bucket,
    count(i.id) as issue_count
from public.issues i
where i.archived_at is null
group by
    date_trunc('day', i.submitted_at)::date,
    i.city_id,
    i.current_department_id,
    i.category_id,
    i.issue_type_id,
    i.is_emergency,
    round(st_y(i.location::geometry)::numeric, 4),
    round(st_x(i.location::geometry)::numeric, 4);

create index if not exists backend_private_mv_issue_heatmap_daily_lookup_idx
    on backend_private.mv_issue_heatmap_daily (activity_date, city_id, department_id);

create materialized view if not exists backend_private.mv_resolution_funnel as
select
    city_id,
    status,
    count(*) as issue_count
from public.issues
where archived_at is null
group by city_id, status;

create unique index if not exists backend_private_mv_resolution_funnel_city_status_uidx
    on backend_private.mv_resolution_funnel (city_id, status);

create materialized view if not exists backend_private.mv_society_leaderboard as
with member_counts as (
    select
        society_id,
        count(*) as member_count
    from public.profiles
    where society_id is not null
    group by society_id
),
reported_issues as (
    select
        p.society_id,
        count(i.id) as reported_issue_count,
        count(i.id) filter (where i.status = 'resolved') as resolved_issue_count
    from public.profiles p
    join public.issues i on i.reporter_id = p.id and i.archived_at is null
    where p.society_id is not null
    group by p.society_id
),
verification_counts as (
    select
        p.society_id,
        count(iv.id) filter (where iv.decision = 'verified') as verified_count
    from public.profiles p
    join public.issue_verifications iv on iv.user_id = p.id
    where p.society_id is not null
    group by p.society_id
),
support_counts as (
    select
        p.society_id,
        count(isup.id) as support_count
    from public.profiles p
    join public.issue_supports isup on isup.user_id = p.id
    where p.society_id is not null
    group by p.society_id
),
point_totals as (
    select
        p.society_id,
        coalesce(sum(upl.points_delta), 0) as total_points
    from public.profiles p
    join public.user_points_ledger upl on upl.user_id = p.id
    where p.society_id is not null
    group by p.society_id
)
select
    s.id as society_id,
    s.city_id,
    s.name as society_name,
    coalesce(mc.member_count, 0) as member_count,
    coalesce(ri.reported_issue_count, 0) as reported_issue_count,
    coalesce(ri.resolved_issue_count, 0) as resolved_issue_count,
    coalesce(vc.verified_count, 0) as verified_count,
    coalesce(sc.support_count, 0) as support_count,
    coalesce(pt.total_points, 0) as total_points
from public.societies s
left join member_counts mc on mc.society_id = s.id
left join reported_issues ri on ri.society_id = s.id
left join verification_counts vc on vc.society_id = s.id
left join support_counts sc on sc.society_id = s.id
left join point_totals pt on pt.society_id = s.id;

create unique index if not exists backend_private_mv_society_leaderboard_society_uidx
    on backend_private.mv_society_leaderboard (society_id);

create materialized view if not exists backend_private.mv_challenge_society_leaderboard as
select
    cae.challenge_id,
    cae.society_id,
    s.name as society_name,
    count(*) as total_events,
    count(distinct cae.user_id) as participant_count,
    coalesce(sum(cae.points_awarded), 0) as total_points
from public.challenge_activity_events cae
join public.societies s on s.id = cae.society_id
group by cae.challenge_id, cae.society_id, s.name;

create unique index if not exists backend_private_mv_challenge_society_leaderboard_uidx
    on backend_private.mv_challenge_society_leaderboard (challenge_id, society_id);

create materialized view if not exists backend_private.mv_challenge_user_leaderboard as
select
    cae.challenge_id,
    cae.user_id,
    p.full_name,
    p.society_id,
    count(*) as total_events,
    coalesce(sum(cae.points_awarded), 0) as total_points
from public.challenge_activity_events cae
join public.profiles p on p.id = cae.user_id
group by cae.challenge_id, cae.user_id, p.full_name, p.society_id;

create unique index if not exists backend_private_mv_challenge_user_leaderboard_uidx
    on backend_private.mv_challenge_user_leaderboard (challenge_id, user_id);

create or replace function backend_private.refresh_dashboard_materialized_views()
returns void
language plpgsql
as $$
begin
    refresh materialized view backend_private.mv_department_performance;
    refresh materialized view backend_private.mv_emergency_queue;
    refresh materialized view backend_private.mv_issue_heatmap_daily;
    refresh materialized view backend_private.mv_resolution_funnel;
    refresh materialized view backend_private.mv_society_leaderboard;
    refresh materialized view backend_private.mv_challenge_society_leaderboard;
    refresh materialized view backend_private.mv_challenge_user_leaderboard;
end;
$$;

revoke all on all tables in schema backend_private from public;
revoke all on all functions in schema backend_private from public;
