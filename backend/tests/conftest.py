"""Pytest fixtures for DueSignal backend tests."""

import uuid
from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import FixedClock
from app.core.database import Base, SessionLocal, engine
from app.core.dependencies import get_clock
from app.main import app
from app.models.core import Tenant

FIXED_NOW_UTC = datetime(2026, 12, 18, 15, 0, 0, tzinfo=UTC)  # 2026-12-18 10:00 AM EST


@pytest.fixture(scope="session", autouse=True)
def setup_test_schema() -> Generator[None, None, None]:
    """Ensure tables exist for integration tests."""
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide a clean database session by truncating tables before each test."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE audit_events, email_drafts, follow_up_tasks, disputes, "
                "payment_promises, classifications, invoice_email_links, email_messages, "
                "invoices, import_batches, customers, users, tenants RESTART IDENTITY CASCADE"
            )
        )
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def fixed_clock() -> FixedClock:
    """Return a deterministic clock pinned to 2026-12-18 EST."""
    return FixedClock(FIXED_NOW_UTC, timezone_name="America/New_York")


@pytest.fixture()
def client(fixed_clock: FixedClock) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient with injected FixedClock."""
    app.dependency_overrides[get_clock] = lambda: fixed_clock
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def tenant_a(db_session: Session) -> Tenant:
    """Create Tenant A for multi-tenant tests."""
    tenant = Tenant(id=uuid.UUID("11111111-1111-1111-1111-111111111111"), name="Agency Alpha")
    db_session.add(tenant)
    db_session.commit()
    return tenant


@pytest.fixture()
def tenant_b(db_session: Session) -> Tenant:
    """Create Tenant B for multi-tenant isolation tests."""
    tenant = Tenant(id=uuid.UUID("22222222-2222-2222-2222-222222222222"), name="Agency Beta")
    db_session.add(tenant)
    db_session.commit()
    return tenant
