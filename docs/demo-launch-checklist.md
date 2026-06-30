# CitiSetu Demo Launch Checklist

## Verified Now

- Frontend lint passes.
- Frontend production build passes.
- Backend health check returns `200` at `GET /healthz`.
- Master data endpoints return live data for signup:
  - `/api/v1/master/cities`
  - `/api/v1/master/societies`
- Signup can proceed with the fixed city/society flow.
- Redis fallback mode is active when Redis is unavailable.
- Citizen report-session workflow has been verified in one live session:
  - create report session
  - analyze
  - duplicate check
  - finalize
- Citizen resolution confirmation and rating flow has been verified.
- Admin summary and audit APIs return live data.
- Frontend department pages now use the stable generic `/issues` APIs instead of the failing `/departments/...` endpoints.

## Required Environment Variables

### Backend

Create or review `backend/.env` from `backend/.env.example`.

Required:

- `CITYSETU_DATABASE_URL`
- `CITYSETU_SUPABASE_URL`
- `CITYSETU_SUPABASE_JWT_SECRET`
- `CITYSETU_SUPABASE_JWT_AUDIENCE=authenticated`
- `CITYSETU_INTERNAL_API_TOKEN`

Recommended for demo:

- `CITYSETU_APP_ENV=development`
- `CITYSETU_DEBUG=true`
- `CITYSETU_AUTH_BYPASS_ENABLED=true`
- `CITYSETU_REDIS_JOB_MODE=auto`

Optional:

- `CITYSETU_REDIS_URL=redis://127.0.0.1:6379/0`
- `CITYSETU_GEMINI_API_KEY=<real key>`

### Frontend

Review `frontend/.env.local`.

Required:

- `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1`
- `NEXT_PUBLIC_ENABLE_DEBUG_AUTH=true`

Optional:

- `NEXT_PUBLIC_SUPABASE_URL=<real supabase url>`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY=<real anon key>`
- `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY=<browser maps key>`

## Demo Users

Use the debug login buttons on `/login`, or these UUIDs directly:

- Citizen demo: `77777777-7777-7777-7777-777777777777`
- Department demo: `44444444-4444-4444-4444-444444444444`
- Admin demo: `33333333-3333-3333-3333-333333333333`

## Start Commands

### Backend

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health check:

```powershell
curl.exe http://127.0.0.1:8000/healthz
```

### Frontend

From `frontend/`:

```powershell
npm run dev
```

Production-style build:

```powershell
npm run build
npm run start -- --port 3000
```

### Redis

Redis is optional for this demo because sync fallback exists.

If you do want Redis:

```powershell
redis-server
```

or

```powershell
docker run --name citysetu-redis -p 6379:6379 redis:7-alpine
```

## Migration Command

```powershell
supabase db push --db-url "$env:CITYSETU_DATABASE_URL"
```

## Known Limitations

- The current backend listener on this machine appears to be multi-process, and demo fallback state is process-local.
- Report-session flows behave correctly when the browser keeps a single live session, which matched the verified PowerShell web-session tests.
- The original `/departments/{departmentId}/...` backend endpoints are not reliable on the current listener, so the frontend department dashboard and queue now use `/issues` instead.
- Department-user notification reads are still unreliable on the current live listener.
- If `CITYSETU_GEMINI_API_KEY` is missing, AI degrades to the implemented heuristic fallback.
- If `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` is missing, maps fall back to the non-map experience.

## Demo Order

1. Start backend on `127.0.0.1:8000`.
2. Start frontend on `127.0.0.1:3000`.
3. Open `/login`.
4. Use `Citizen demo`.
5. Show citizen dashboard, tracking, notifications, and report issue.
6. Submit a new issue from the citizen report flow and show AI classification plus emergency handling.
7. Log out and use `Admin demo`.
8. Open `/department/dashboard` and `/department/issues` to show the operational queue.
9. Open an issue detail from the department view and demonstrate department actions.
10. Open `/admin`, `/admin/heatmap`, `/admin/funnel`, `/admin/departments`, `/admin/escalations`, and `/admin/audit`.
11. Log in as the seeded citizen tied to a resolution-ready issue if you want to demo confirmation and rating:
    `99999999-9999-9999-9999-999999999999`

## Final Pre-Demo Check

- Backend responds at `GET /healthz`
- Frontend loads at `http://127.0.0.1:3000`
- Signup city and society dropdowns populate
- Citizen login works
- Admin login works
- Report-session create/analyze/finalize works
- Resolution confirmation works
- Rating works
- Admin summary works
- Admin audit works
- Frontend build passes
