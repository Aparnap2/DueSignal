"""Tests for promises, disputes, follow-ups, approval gates, and auditability."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import AuditEvent, Customer, FollowUpTask, Invoice, Tenant
from app.models.enums import DisputeCategory, DraftApprovalStatus, InvoiceStatus


def _create_overdue_invoice(
    db: Session, tenant: Tenant, inv_num: str = "INV-5001", status: str = InvoiceStatus.OPEN.value
) -> Invoice:
    cust = db.scalar(
        select(Customer).where(
            Customer.tenant_id == tenant.id, Customer.email == "ap@vanguard.test"
        )
    )
    if cust is None:
        cust = Customer(tenant_id=tenant.id, name="Vanguard Agency", email="ap@vanguard.test")
        db.add(cust)
        db.flush()
    inv = Invoice(
        tenant_id=tenant.id,
        customer_id=cust.id,
        invoice_number=inv_num,
        amount_minor=420000,
        currency="USD",
        issue_date=date(2026, 10, 1),
        due_date=date(2026, 11, 1),
        status=status,
    )
    db.add(inv)
    db.commit()
    return inv


def test_promise_lifecycle_and_past_date_handling(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-34..36, 39: Confirmed promise creates task; unconfirmed does not."""
    inv = _create_overdue_invoice(db_session, tenant_a)
    headers = {"X-Tenant-ID": str(tenant_a.id)}

    # Unconfirmed promise does not create a task
    r_unconf = client.post(
        "/api/v1/promises",
        headers=headers,
        json={
            "invoice_id": str(inv.id),
            "promised_date": "2026-12-28",
            "confirm": False,
        },
    )
    assert r_unconf.status_code == 200
    assert r_unconf.json()["status"] == "UNCONFIRMED"
    assert db_session.scalar(select(FollowUpTask).where(FollowUpTask.invoice_id == inv.id)) is None

    # Past date rejected unless allow_past_date=True
    r_past = client.post(
        "/api/v1/promises",
        headers=headers,
        json={
            "invoice_id": str(inv.id),
            "promised_date": (date(2026, 12, 18) - timedelta(days=5)).isoformat(),
            "confirm": True,
        },
    )
    assert r_past.status_code == 422

    # Confirmed future promise creates task and does NOT mark invoice PAID
    r_conf = client.post(
        "/api/v1/promises",
        headers=headers,
        json={
            "invoice_id": str(inv.id),
            "promised_date": "2026-12-28",
            "confirm": True,
        },
    )
    assert r_conf.status_code == 200
    assert r_conf.json()["status"] == "CONFIRMED"
    task = db_session.scalar(select(FollowUpTask).where(FollowUpTask.invoice_id == inv.id))
    assert task is not None
    assert task.action_type == "VERIFY_PROMISE"

    db_session.refresh(inv)
    assert inv.status != InvoiceStatus.PAID.value


def test_dispute_pauses_reminders_and_resolution_restores_eligibility(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-37, TC-38, TC-42: Open dispute blocks draft generation; resolving restores eligibility."""
    inv = _create_overdue_invoice(db_session, tenant_a, "INV-5002")
    headers = {"X-Tenant-ID": str(tenant_a.id)}

    disp = client.post(
        "/api/v1/disputes",
        headers=headers,
        json={
            "invoice_id": str(inv.id),
            "category": DisputeCategory.AMOUNT_MISMATCH.value,
            "description": "Customer says hours billed were 10 instead of 12.",
        },
    )
    assert disp.status_code == 200
    dispute_id = disp.json()["id"]

    # Disputed invoice cannot receive a routine reminder draft
    blocked = client.post(f"/api/v1/followups/{inv.id}/draft", headers=headers)
    assert blocked.status_code == 409

    # Resolve dispute
    res = client.post(
        f"/api/v1/disputes/{dispute_id}/resolve",
        headers=headers,
        json={"resolution_notes": "Verified timesheet and confirmed invoice is valid."},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"

    # Now overdue invoice is eligible for draft again
    draft = client.post(f"/api/v1/followups/{inv.id}/draft", headers=headers)
    assert draft.status_code == 200
    assert draft.json()["approval_status"] == DraftApprovalStatus.PENDING_APPROVAL.value


def test_draft_approval_gates_simulated_delivery_and_rbac(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-41, 43..48, 51, 55: Approval gates, RBAC, and immutable audit trail."""
    paid_inv = _create_overdue_invoice(
        db_session, tenant_a, "INV-PAID", status=InvoiceStatus.PAID.value
    )
    overdue_inv = _create_overdue_invoice(db_session, tenant_a, "INV-OVERDUE")
    headers = {"X-Tenant-ID": str(tenant_a.id), "X-User-Role": "operator"}
    viewer_headers = {"X-Tenant-ID": str(tenant_a.id), "X-User-Role": "viewer"}

    # Paid invoice cannot receive reminder
    assert client.post(f"/api/v1/followups/{paid_inv.id}/draft", headers=headers).status_code == 409

    # Generate draft
    draft_resp = client.post(f"/api/v1/followups/{overdue_inv.id}/draft", headers=headers)
    assert draft_resp.status_code == 200
    draft_id = draft_resp.json()["id"]

    # Cannot simulate send before approval
    assert (
        client.post(f"/api/v1/drafts/{draft_id}/simulate-send", headers=headers).status_code == 409
    )

    # Viewer cannot approve draft (TC-51)
    assert (
        client.post(f"/api/v1/drafts/{draft_id}/approve", headers=viewer_headers).status_code == 403
    )

    # Approve draft
    app_resp = client.post(f"/api/v1/drafts/{draft_id}/approve", headers=headers)
    assert app_resp.status_code == 200
    assert app_resp.json()["approval_status"] == DraftApprovalStatus.APPROVED.value

    # Simulate send
    send_resp = client.post(f"/api/v1/drafts/{draft_id}/simulate-send", headers=headers)
    assert send_resp.status_code == 200
    assert send_resp.json()["approval_status"] == DraftApprovalStatus.SENT_SIMULATED.value

    # Repeated simulated send is explicitly rejected (TC-48)
    assert (
        client.post(f"/api/v1/drafts/{draft_id}/simulate-send", headers=headers).status_code == 409
    )

    # Rejected draft cannot be sent (TC-45)
    draft2_id = client.post(f"/api/v1/followups/{overdue_inv.id}/draft", headers=headers).json()[
        "id"
    ]
    rej_resp = client.post(
        f"/api/v1/drafts/{draft2_id}/reject",
        headers=headers,
        json={"reason": "Tone too firm for VIP client"},
    )
    assert rej_resp.status_code == 200
    assert (
        client.post(f"/api/v1/drafts/{draft2_id}/simulate-send", headers=headers).status_code == 409
    )

    # Audit events exist and cannot be mutated via API (TC-46, 47, 55)
    audits = client.get("/api/v1/audit-events", headers=headers).json()
    actions = {a["action"] for a in audits}
    assert {
        "draft.generated",
        "draft.approved",
        "draft.simulated_sent",
        "draft.rejected",
    } <= actions
    assert client.delete(
        f"/api/v1/audit-events/{audits[0]['id']}", headers=headers
    ).status_code in {404, 405}
    assert (
        db_session.scalar(select(AuditEvent).where(AuditEvent.action == "draft.simulated_sent"))
        is not None
    )
