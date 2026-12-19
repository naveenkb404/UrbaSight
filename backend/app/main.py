from collections import defaultdict, deque
import time
from typing import Deque, Dict

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.endpoints.health import router as health_router
from app.api.v1.router import api_router
from app.core.config import settings
from app.schemas.health import RootInfoResponse

_AUTH_RATE_LIMITED_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/auth/register",
}


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings.validate_production_readiness()

    docs_enabled = (not settings.is_production) or settings.DEBUG
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json" if docs_enabled else None,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # Lightweight sliding-window rate limiter for auth endpoints (demo- & test-friendly defaults)
    auth_request_windows: Dict[str, Deque[float]] = defaultdict(deque)

    @application.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        if (
            settings.RATE_LIMIT_ENABLED
            and request.method == "POST"
            and request.url.path in _AUTH_RATE_LIMITED_PATHS
        ):
            client_ip = request.client.host if request.client else "unknown"
            key = f"{client_ip}:{request.url.path}"
            now = time.monotonic()
            window = auth_request_windows[key]
            while window and (now - window[0]) > 60.0:
                window.popleft()
            if len(window) >= settings.AUTH_RATE_LIMIT_PER_MINUTE:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Too many authentication requests. Please retry shortly."},
                    headers={"Retry-After": "60"},
                )
            window.append(now)

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        return response

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."},
        )

    @application.get(
        "/",
        response_model=RootInfoResponse,
        tags=["root"],
        summary="Application root info",
    )
    def read_root() -> RootInfoResponse:
        return RootInfoResponse(
            application=settings.APP_NAME,
            status="running",
            version=settings.APP_VERSION,
        )

    # Top-level health endpoints (/health, /health/db)
    application.include_router(health_router, tags=["health"])

    # Versioned API v1 router (/api/v1/...)
    application.include_router(api_router, prefix=settings.API_V1_PREFIX)

    return application


app = create_application()
