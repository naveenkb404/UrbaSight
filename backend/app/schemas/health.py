from pydantic import BaseModel


class RootInfoResponse(BaseModel):
    """Metadata returned by the root endpoint."""

    application: str
    status: str
    version: str


class HealthResponse(BaseModel):
    """Application health status."""

    status: str
    service: str


class DatabaseHealthResponse(BaseModel):
    """PostgreSQL connectivity status without sensitive credentials."""

    status: str
    database: str
    detail: str
