"""Full end-to-end workflow test using synthetic fixtures."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.core import Tenant

FIXTURES_DIR = Path(__file__).resolve().parent.parent.parent / "fixtures"


def test_full_end_to_end_receivables_workflow(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """E2E: CSV import -> aging -> email -> promise -> draft -> approve -> send -> audit."""
    headers = {"X-Tenant-ID": str(tenant_a.id), "X-User-Role": "operator"}

    # 1. Upload synthetic 100-invoice CSV
    csv_bytes = (FIXTURES_DIR / "invoices" / "demo_invoices.csv").read_bytes()
    imp = client.post(
        "/api/v1/invoices/import",
        headers=headers,
        files={"file": ("demo_invoices.csv", csv_bytes, "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["imported_count"] == 100

    # 2. Inspect aging dashboard
    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["total_invoices"] == 100
    assert summary["overdue_invoice_count"] > 0
    assert summary["disputed_invoice_count"] >= 4

    # 3. Ingest synthetic emails (65 entries -> 63 unique, 2 duplicates)
    emails = json.loads((FIXTURES_DIR / "emails" / "demo_emails.json").read_text(encoding="utf-8"))
    dedup_count = 0
    ingested_ids: list[str] = []
    for e in emails:
        r = client.post("/api/v1/emails/ingest", headers=headers, json=e)
        assert r.status_code == 200
        if r.json()["deduplicated"]:
            dedup_count += 1
        else:
            ingested_ids.append(r.json()["id"])
    assert dedup_count == 2
    assert len(ingested_ids) == 63

    # 4. Classify first email and verify match
    cls_res = client.post(f"/api/v1/emails/{ingested_ids[0]}/classify", headers=headers)
    assert cls_res.status_code == 200
    assert cls_res.json()["matched_invoice_number"] is not None

    # 5. Find an eligible overdue invoice, generate draft, approve, simulate send
    inv_list = client.get("/api/v1/invoices?status=OVERDUE&limit=50", headers=headers).json()
    eligible_inv = next(i for i in inv_list["items"] if i["routine_reminder_eligible"])

    draft = client.post(f"/api/v1/followups/{eligible_inv['id']}/draft", headers=headers).json()
    approved = client.post(f"/api/v1/drafts/{draft['id']}/approve", headers=headers).json()
    assert approved["approval_status"] == "APPROVED"

    sent = client.post(f"/api/v1/drafts/{draft['id']}/simulate-send", headers=headers).json()
    assert sent["approval_status"] == "SENT_SIMULATED"

    # 6. Verify audit trail recorded all key events
    audits = client.get("/api/v1/audit-events", headers=headers).json()
    actions = {a["action"] for a in audits}
    assert {
        "invoices.csv_imported",
        "email.ingested",
        "email.classified",
        "draft.generated",
        "draft.approved",
        "draft.simulated_sent",
    } <= actions
