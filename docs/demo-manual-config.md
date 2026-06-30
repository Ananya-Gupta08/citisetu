# CitiSetu Demo Manual Configuration

This project is build-ready, but the database transport is not fully auto-configurable on this machine.

## Backend

Create `backend/.env` from `backend/.env.example`.

Required values:

- `CITYSETU_DATABASE_URL`
  - Do not use the current direct `db.<project-ref>.supabase.co:5432` URL if it is unreachable from your network.
  - Set this to one of the following:
    - The Supabase pooled PostgreSQL connection string from:
      `Supabase Dashboard -> Project Settings -> Database -> Connection string`
    - A local PostgreSQL connection string for a database with the CitiSetu migrations applied
  - The currently checked-in pooled URL is not authenticating successfully. The live backend is now returning
    `InvalidPasswordError`, which means the app can reach PostgreSQL but the configured pooled credentials are not valid.
  - If you set the value from PowerShell, wrap it in single quotes so `$` characters in the password are not interpolated.
- `CITYSETU_GEMINI_API_KEY`
  - Set a real Gemini API key
- `CITYSETU_INTERNAL_API_TOKEN`
  - Set any strong shared token for internal worker endpoints
- `CITYSETU_REDIS_JOB_MODE`
  - Use `auto` for hackathon development so the backend falls back to synchronous in-process job execution when Redis is unavailable

Already known from the linked project:

- Supabase project ref: `lrfdadquxozqzwylhlfr`
- Supabase region: `ap-southeast-1`
- Supabase URL: `https://lrfdadquxozqzwylhlfr.supabase.co`

## Frontend

Create `frontend/.env.local` from `frontend/.env.example`.

Required values:

- `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1`
- `NEXT_PUBLIC_SUPABASE_URL=https://lrfdadquxozqzwylhlfr.supabase.co`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`
  - Use the anon key already placed in `frontend/.env.example`
- `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY`
  - Set a real browser Maps key if you want full map rendering instead of the coordinate fallback

Optional demo values:

- `NEXT_PUBLIC_ENABLE_DEBUG_AUTH=true`
- `NEXT_PUBLIC_DEMO_DEBUG_USER_ID=<existing public.profiles.id>`
  - Only needed if you want frontend debug-header login instead of Supabase browser auth

## Signup Provisioning

Apply migration:

- `supabase/migrations/202606250006_auth_user_bootstrap.sql`

This migration creates `public.profiles` and a primary `citizen` role assignment when a new `auth.users` record is created.

## Verified Local Status

- Backend Python runtime repaired: `backend/.venv`
- Frontend build passes
- Frontend lint passes
- Backend source compiles

## Remaining Manual Blocker

- A reachable PostgreSQL connection string is still required before full backend route verification can complete.
