create extension if not exists pgcrypto;
create extension if not exists postgis;
create extension if not exists pg_trgm;
create extension if not exists btree_gist;

do $$
begin
    if not exists (select 1 from pg_type where typname = 'user_status') then
        create type public.user_status as enum ('active', 'suspended', 'deleted');
    end if;

    if not exists (select 1 from pg_type where typname = 'role_code') then
        create type public.role_code as enum ('citizen', 'department_officer', 'department_head', 'admin');
    end if;

    if not exists (select 1 from pg_type where typname = 'issue_status') then
        create type public.issue_status as enum (
            'submitted',
            'triaged',
            'assigned',
            'in_progress',
            'resolution_submitted',
            'resolved',
            'reopened',
            'cancelled',
            'archived'
        );
    end if;

    if not exists (select 1 from pg_type where typname = 'community_state') then
        create type public.community_state as enum (
            'open_for_verification',
            'verified',
            'disputed',
            'closed'
        );
    end if;

    if not exists (select 1 from pg_type where typname = 'severity_level') then
        create type public.severity_level as enum ('low', 'medium', 'high', 'critical');
    end if;

    if not exists (select 1 from pg_type where typname = 'report_session_status') then
        create type public.report_session_status as enum (
            'draft',
            'processing',
            'duplicate_review',
            'merged',
            'converted_to_issue',
            'abandoned'
        );
    end if;

    if not exists (select 1 from pg_type where typname = 'duplicate_resolution_action') then
        create type public.duplicate_resolution_action as enum (
            'support_existing',
            'add_photos',
            'add_camera_angle',
            'add_evidence',
            'continue_new_issue'
        );
    end if;

    if not exists (select 1 from pg_type where typname = 'emergency_type') then
        create type public.emergency_type as enum (
            'fire',
            'live_electric_wire',
            'gas_leakage',
            'road_collapse',
            'major_sewage_burst',
            'building_collapse',
            'flooding',
            'life_threatening_other'
        );
    end if;

    if not exists (select 1 from pg_type where typname = 'verification_decision') then
        create type public.verification_decision as enum ('verified', 'rejected');
    end if;

    if not exists (select 1 from pg_type where typname = 'resolution_decision') then
        create type public.resolution_decision as enum ('fixed', 'partially_fixed', 'not_fixed');
    end if;

    if not exists (select 1 from pg_type where typname = 'media_type') then
        create type public.media_type as enum ('image', 'video', 'audio', 'document');
    end if;

    if not exists (select 1 from pg_type where typname = 'media_context') then
        create type public.media_context as enum (
            'report',
            'verification',
            'update',
            'resolution',
            'comment',
            'duplicate_merge'
        );
    end if;

    if not exists (select 1 from pg_type where typname = 'assignment_status') then
        create type public.assignment_status as enum ('pending', 'active', 'completed', 'reassigned');
    end if;

    if not exists (select 1 from pg_type where typname = 'notification_channel') then
        create type public.notification_channel as enum ('in_app', 'email', 'sms', 'push');
    end if;

    if not exists (select 1 from pg_type where typname = 'notification_status') then
        create type public.notification_status as enum ('queued', 'sent', 'failed', 'read');
    end if;

    if not exists (select 1 from pg_type where typname = 'challenge_status') then
        create type public.challenge_status as enum ('draft', 'scheduled', 'active', 'completed', 'archived');
    end if;

    if not exists (select 1 from pg_type where typname = 'audit_entity_type') then
        create type public.audit_entity_type as enum (
            'report_session',
            'issue',
            'merge_action',
            'assignment',
            'transfer',
            'verification',
            'support',
            'comment',
            'resolution',
            'notification',
            'profile',
            'challenge',
            'badge',
            'emergency_contact'
        );
    end if;
end
$$;

create sequence if not exists public.issue_public_id_seq start with 1000 increment by 1;

create or replace function public.generate_issue_public_id()
returns text
language plpgsql
as $$
declare
    next_id bigint;
begin
    next_id := nextval('public.issue_public_id_seq');
    return 'ISS-' || lpad(next_id::text, 8, '0');
end;
$$;

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at := now();
    return new;
end;
$$;
