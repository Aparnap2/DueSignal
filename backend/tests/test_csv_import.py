"""Integration tests for CSV invoice import & tenant isolation (Test Cases 1-9, 49, 52)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.core import Tenant


def _csv_file(content: str, filename: str = "invoices.csv") -> dict[str, tuple[str, bytes, str]]:
    return {"file": (filename, content.encode("utf-8"), "text/csv")}


def test_valid_csv_import_and_dashboard_summary(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-01: Valid CSV imports all valid invoices and dashboard summary reflects aging."""
    csv_data = (
        "invoice_number,customer_name,customer_email,amount,currency,issue_date,due_date,status\n"
        "INV-1001,Acme Studio,billing@acme.test,1500.50,USD,2026-10-01,2026-11-01,OPEN\n"
        "INV-1002,Bright Media,ap@bright.test,2000.00,USD,2026-12-01,2026-12-25,OPEN\n"
        "INV-1003,Clever Labs,finance@clever.test,500.00,USD,2026-09-01,2026-10-01,PAID\n"
    )
    resp = client.post(
        "/api/v1/invoices/import",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        files=_csv_file(csv_data),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["imported_count"] == 3
    assert body["error_count"] == 0

    summary = client.get(
        "/api/v1/dashboard/summary",
        headers={"X-Tenant-ID": str(tenant_a.id)},
    )
    assert summary.status_code == 200
    s = summary.json()
    assert s["total_invoices"] == 3
    assert s["total_outstanding_amount"] == "3500.50"
    assert s["total_overdue_amount"] == "1500.50"
    assert s["overdue_invoice_count"] == 1


def test_missing_required_column_rejected(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-02: Missing required CSV column returns 422 with clear message."""
    csv_data = "invoice_number,customer_name,amount\nINV-1,Acme,100.00\n"
    resp = client.post(
        "/api/v1/invoices/import",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        files=_csv_file(csv_data),
    )
    assert resp.status_code == 422
    assert "Missing required CSV columns" in resp.json()["detail"]


def test_invalid_rows_do_not_corrupt_valid_rows(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-03,04,05,08: Invalid rows report errors without blocking valid rows."""
    csv_data = (
        "invoice_number,customer_name,customer_email,amount,currency,issue_date,due_date\n"
        "INV-OK,Valid Co,valid@co.test,100.00,USD,2026-11-01,2026-12-01\n"
        "INV-BAD-AMT,Bad Amt,bad@co.test,not_a_number,USD,2026-11-01,2026-12-01\n"
        "INV-NEG,Neg Co,neg@co.test,-50.00,USD,2026-11-01,2026-12-01\n"
        "INV-BAD-DATE,Bad Date,date@co.test,100.00,USD,2026-99-99,2026-12-01\n"
    )
    resp = client.post(
        "/api/v1/invoices/import",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        files=_csv_file(csv_data),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["imported_count"] == 1
    assert body["error_count"] == 3
    assert len(body["errors"]) == 3


def test_reimport_is_idempotent_and_cross_tenant_isolated(
    client: TestClient, db_session: Session, tenant_a: Tenant, tenant_b: Tenant
) -> None:
    """TC-06,07,09,49: Re-importing skips duplicates and isolates tenants."""
    csv_data = (
        "invoice_number,customer_name,customer_email,amount,currency,issue_date,due_date\n"
        "INV-SHARED-1,Alpha Client,alpha@client.test,750.00,USD,2026-11-01,2026-12-01\n"
    )
    r1 = client.post(
        "/api/v1/invoices/import",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        files=_csv_file(csv_data),
    )
    assert r1.json()["imported_count"] == 1

    r2 = client.post(
        "/api/v1/invoices/import",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        files=_csv_file(csv_data),
    )
    assert r2.json()["imported_count"] == 0
    assert r2.json()["skipped_duplicate_count"] == 1

    # Tenant B imports same invoice_number independently
    r_b = client.post(
        "/api/v1/invoices/import",
        headers={"X-Tenant-ID": str(tenant_b.id)},
        files=_csv_file(csv_data),
    )
    assert r_b.json()["imported_count"] == 1

    list_a = client.get("/api/v1/invoices", headers={"X-Tenant-ID": str(tenant_a.id)}).json()
    list_b = client.get("/api/v1/invoices", headers={"X-Tenant-ID": str(tenant_b.id)}).json()
    assert list_a["total"] == 1
    assert list_b["total"] == 1
    assert list_a["items"][0]["id"] != list_b["items"][0]["id"]

    # Tenant B cannot fetch Tenant A's invoice detail
    inv_a_id = list_a["items"][0]["id"]
    forbidden_detail = client.get(
        f"/api/v1/invoices/{inv_a_id}",
        headers={"X-Tenant-ID": str(tenant_b.id)},
    )
    assert forbidden_detail.status_code == 404


def test_non_csv_upload_rejected(client: TestClient, db_session: Session, tenant_a: Tenant) -> None:
    """TC-52: Non-CSV file upload is rejected."""
    resp = client.post(
        "/api/v1/invoices/import",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert resp.status_code == 400
