from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.main import create_application


def test_app_startup_and_cors_configuration():
    """Verify FastAPI app initializes with expected metadata and CORS middleware."""
    application = create_application()
    assert application.title == settings.APP_NAME
    assert application.version == settings.APP_VERSION
    middleware_classes = [m.cls.__name__ for m in application.user_middleware]
    assert "CORSMiddleware" in middleware_classes


def test_root_endpoint(client: TestClient):
    """Verify GET / returns application name, status, and version."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["application"] == settings.APP_NAME
    assert data["status"] == "running"
    assert data["version"] == settings.APP_VERSION


def test_health_endpoint(client: TestClient):
    """Verify GET /health and /api/v1/health return healthy status."""
    for path in ("/health", f"{settings.API_V1_PREFIX}/health"):
        response = client.get(path)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == settings.APP_NAME


def test_db_health_endpoint_when_disconnected(client: TestClient):
    """Verify GET /health/db returns 503 when PostgreSQL is unreachable or unconfigured."""
    with patch(
        "app.api.v1.endpoints.health.check_db_connection",
        return_value=(False, "Database is not configured."),
    ):
        response = client.get("/health/db")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["database"] == "postgresql"
        assert "password" not in data["detail"].lower()


def test_db_health_endpoint_live_if_configured(client: TestClient):
    """Verify GET /health/db against a real PostgreSQL instance when DATABASE_URL is configured."""
    if not settings.DATABASE_URL:
        # Real PostgreSQL is not configured in the test environment; do not fake success.
        response = client.get("/health/db")
        assert response.status_code == 503
        assert response.json()["status"] == "unhealthy"
        return

    response = client.get("/health/db")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "postgresql"


def test_settings_rejects_sqlite_and_parses_cors():
    """Verify SQLite is rejected and CORS origins are parsed into a list."""
    cfg = Settings(CORS_ORIGINS="http://localhost:5173, http://127.0.0.1:5173", DATABASE_URL=None)
    assert cfg.cors_origins_list == ["http://localhost:5173", "http://127.0.0.1:5173"]

    try:
        Settings(DATABASE_URL="sqlite:///./test.db")
        assert False, "Expected ValueError for sqlite DATABASE_URL"
    except ValueError as exc:
        assert "SQLite is not supported" in str(exc)
