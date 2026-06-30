from fastapi import APIRouter

from app.api.v1.routes import admin, auth, challenges, cities, departments, dev_uploads, internal, issues, master, notifications, report_sessions

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(master.router)
api_router.include_router(cities.router)
api_router.include_router(report_sessions.router)
api_router.include_router(dev_uploads.router)
api_router.include_router(issues.router)
api_router.include_router(departments.router)
api_router.include_router(notifications.router)
api_router.include_router(challenges.router)
api_router.include_router(admin.router)
api_router.include_router(internal.router)
