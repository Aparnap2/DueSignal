"""Health check endpoints for liveness and readiness."""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.database import check_database_health

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Structured health check response."""

    status: str
    service: str
    environment: str
    database: str


@router.get("/health", response_model=HealthResponse)
def health_check() -> JSONResponse:
    """Return service liveness and database connectivity status."""
    settings = get_settings()
    db_ok = check_database_health()
    payload = HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.app_name,
        environment=settings.app_env,
        database="ok" if db_ok else "unavailable",
    )
    http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=http_status, content=payload.model_dump())
