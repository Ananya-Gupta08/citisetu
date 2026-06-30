create or replace function public.sync_profile_from_auth_user()
returns trigger
language plpgsql
security definer
set search_path = public, auth
as $$
declare
    v_full_name text;
    v_email text;
    v_phone text;
    v_city_id uuid;
    v_society_id uuid;
    v_primary_locale text;
begin
    v_full_name := coalesce(
        nullif(new.raw_user_meta_data ->> 'full_name', ''),
        split_part(coalesce(new.email, ''), '@', 1),
        'Citizen'
    );
    v_email := coalesce(new.email, (select p.email from public.profiles p where p.id = new.id));
    v_phone := coalesce(
        nullif(new.raw_user_meta_data ->> 'phone', ''),
        nullif(new.phone, ''),
        (select p.phone from public.profiles p where p.id = new.id)
    );
    v_city_id := coalesce(
        nullif(new.raw_user_meta_data ->> 'city_id', '')::uuid,
        (select p.city_id from public.profiles p where p.id = new.id)
    );
    v_society_id := coalesce(
        nullif(new.raw_user_meta_data ->> 'society_id', '')::uuid,
        (select p.society_id from public.profiles p where p.id = new.id)
    );
    v_primary_locale := coalesce(
        nullif(new.raw_user_meta_data ->> 'primary_locale', ''),
        (select p.primary_locale from public.profiles p where p.id = new.id),
        'en'
    );

    if v_email is null then
        raise exception 'email is required to create a CitiSetu profile';
    end if;

    if v_city_id is null then
        raise exception 'city_id is required in raw_user_meta_data for CitiSetu signup';
    end if;

    insert into public.profiles (
        id,
        full_name,
        email,
        phone,
        city_id,
        society_id,
        primary_locale
    )
    values (
        new.id,
        v_full_name,
        v_email,
        v_phone,
        v_city_id,
        v_society_id,
        v_primary_locale
    )
    on conflict (id) do update
    set
        full_name = excluded.full_name,
        email = excluded.email,
        phone = excluded.phone,
        city_id = excluded.city_id,
        society_id = excluded.society_id,
        primary_locale = excluded.primary_locale,
        updated_at = now();

    if tg_op = 'INSERT' then
        insert into public.user_role_assignments (
            user_id,
            role,
            scope_type,
            scope_id,
            is_primary,
            is_active
        )
        values (
            new.id,
            'citizen',
            case when v_society_id is not null then 'society' else 'city' end,
            coalesce(v_society_id, v_city_id),
            true,
            true
        )
        on conflict (user_id)
        where (is_primary and is_active)
        do nothing;
    end if;

    return new;
end;
$$;

drop trigger if exists auth_users_sync_profile on auth.users;
create trigger auth_users_sync_profile
after insert or update of email, phone, raw_user_meta_data
on auth.users
for each row
execute function public.sync_profile_from_auth_user();
