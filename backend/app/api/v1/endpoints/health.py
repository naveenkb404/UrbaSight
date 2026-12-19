from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.core.database import check_db_connection
from app.schemas.health import DatabaseHealthResponse, HealthResponse

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application health check",
)
def get_health() -> HealthResponse:
    """Return service health status."""
    return HealthResponse(status="healthy", service=settings.APP_NAME)


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    summary="PostgreSQL database health check",
)
def get_db_health(response: Response) -> DatabaseHealthResponse:
    """Execute a live PostgreSQL connectivity check."""
    is_connected, detail = check_db_connection()
    if not is_connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return DatabaseHealthResponse(
            status="unhealthy",
            database="postgresql",
            detail=detail,
        )

    return DatabaseHealthResponse(
        status="healthy",
        database="postgresql",
        detail=detail,
    )
