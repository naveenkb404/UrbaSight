from fastapi import APIRouter

from app.api.v1.endpoints import (
    access,
    admin_workspace,
    auth,
    citizen,
    evidence,
    explain_audit,
    fair_cost,
    geotemporal,
    health,
    network_guard,
    officer_applications,
    project_pulse,
    projects,
    risk_fusion,
    terra_verify,
    vision_verify,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router)
api_router.include_router(access.router)
api_router.include_router(projects.router)
api_router.include_router(citizen.router)
api_router.include_router(officer_applications.router)
api_router.include_router(admin_workspace.router)
api_router.include_router(project_pulse.router)
api_router.include_router(fair_cost.router)
api_router.include_router(geotemporal.router)
api_router.include_router(evidence.router)
api_router.include_router(vision_verify.router)
api_router.include_router(network_guard.router)
api_router.include_router(terra_verify.router)
api_router.include_router(risk_fusion.router)
api_router.include_router(explain_audit.router)
