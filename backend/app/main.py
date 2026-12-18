"""DueSignal FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.audit import router as audit_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.disputes import router as disputes_router
from app.api.v1.emails import router as emails_router
from app.api.v1.followups import router as followups_router
from app.api.v1.health import router as health_router
from app.api.v1.invoices import router as invoices_router
from app.api.v1.promises import router as promises_router
from app.core.config import get_settings
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title="DueSignal API",
        version="0.1.0",
        description="AI-assisted accounts receivable operations desk",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(health_router, prefix="/api/v1")
    application.include_router(invoices_router, prefix="/api/v1")
    application.include_router(dashboard_router, prefix="/api/v1")
    application.include_router(emails_router, prefix="/api/v1")
    application.include_router(promises_router, prefix="/api/v1")
    application.include_router(disputes_router, prefix="/api/v1")
    application.include_router(followups_router, prefix="/api/v1")
    application.include_router(audit_router, prefix="/api/v1")
    return application


app = create_app()
