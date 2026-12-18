"""Health endpoint tests."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_ok(monkeypatch: object) -> None:
    """Health endpoint returns 200 when database check succeeds."""
    from app.api.v1 import health as health_module

    monkeypatch.setattr(health_module, "check_database_health", lambda: True)  # type: ignore[attr-defined]
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_degraded_when_db_down(monkeypatch: object) -> None:
    """Health endpoint returns 503 when database check fails."""
    from app.api.v1 import health as health_module

    monkeypatch.setattr(health_module, "check_database_health", lambda: False)  # type: ignore[attr-defined]
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
