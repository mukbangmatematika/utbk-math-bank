"""Central API router combining all module routers with authentication & RBAC guards."""

from fastapi import APIRouter, Depends

from app.api.routes import (
    activity,
    ai_settings,
    auth,
    backups,
    categories,
    dashboard,
    exports,
    generator,
    health,
    library,
    materials,
    ocr,
    reviews,
    storage,
    suggestions,
    system,
    trash,
    uploads,
)
from app.core.security import require_admin, require_user

api_router = APIRouter(prefix="/api")

# Public / self-guarded routes
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(storage.router)  # per-route auth so OAuth callback works seamlessly

# Authenticated routes (Admin + Coworker/Tutor)
auth_deps = [Depends(require_user)]
api_router.include_router(categories.router, dependencies=auth_deps)
api_router.include_router(uploads.router, dependencies=auth_deps)
api_router.include_router(ocr.router, dependencies=auth_deps)
api_router.include_router(reviews.router, dependencies=auth_deps)
api_router.include_router(library.router, dependencies=auth_deps)
api_router.include_router(materials.router, dependencies=auth_deps)
api_router.include_router(generator.router, dependencies=auth_deps)
api_router.include_router(exports.router, dependencies=auth_deps)
api_router.include_router(trash.router, dependencies=auth_deps)
api_router.include_router(suggestions.router, dependencies=auth_deps)
api_router.include_router(activity.router, dependencies=auth_deps)
api_router.include_router(ai_settings.router, dependencies=auth_deps)
api_router.include_router(dashboard.router, dependencies=auth_deps)

# Admin-only routers
admin_deps = [Depends(require_admin)]
api_router.include_router(backups.router, dependencies=admin_deps)
api_router.include_router(system.router, dependencies=admin_deps)
