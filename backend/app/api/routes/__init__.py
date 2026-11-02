from fastapi import APIRouter
from app.api.routes.auth import router as auth_router
from app.api.routes.projects import router as projects_router
from app.api.routes.services import router as services_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.incidents import router as incidents_router
from app.api.routes.recovery import router as recovery_router
from app.api.routes.audit import router as audit_router

router = APIRouter()
for feature_router in (
    auth_router, projects_router, services_router, dashboard_router,
    incidents_router, recovery_router, audit_router,
):
    router.include_router(feature_router)
