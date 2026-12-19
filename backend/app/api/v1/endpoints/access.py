from fastapi import APIRouter, Depends

from app.core.deps import require_role
from app.models.user import User, UserRole

router = APIRouter(prefix="/access", tags=["rbac-access"])


@router.get("/admin-panel", summary="Verify Administrator panel access")
def verify_admin_panel_access(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> dict:
    """Protected endpoint accessible only to Administrators."""
    return {"authorized": True, "module": "admin_panel", "role": current_user.role}


@router.get("/government-dashboard", summary="Verify Government Dashboard access")
def verify_government_dashboard_access(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
) -> dict:
    """Protected endpoint accessible to Administrators and Government Officials."""
    return {
        "authorized": True,
        "module": "government_dashboard",
        "role": current_user.role,
    }


@router.get("/risk-investigation", summary="Verify Risk Investigation access")
def verify_risk_investigation_access(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
) -> dict:
    """Protected endpoint accessible to Administrators and Government Officials."""
    return {
        "authorized": True,
        "module": "risk_investigation",
        "role": current_user.role,
    }


@router.get("/public-portal", summary="Verify Public Portal access")
def verify_public_portal_access(
    current_user: User = Depends(
        require_role(UserRole.ADMIN, UserRole.OFFICIAL, UserRole.CITIZEN)
    ),
) -> dict:
    """Protected endpoint accessible to all authenticated active roles."""
    return {"authorized": True, "module": "public_portal", "role": current_user.role}
