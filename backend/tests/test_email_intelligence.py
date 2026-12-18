"""Tests for email ingestion, classification, matching, and tenant isolation (TC-19..33, 50)."""

import uuid
from datetime import UTC, date, datetime

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import AuditEvent, Customer, EmailMessage, Invoice, Tenant
from app.models.enums import EmailCategory, InvoiceStatus
from app.services.classification.service import classify_email_message


class _BadJsonProvider:
    model_version = "bad-json-test"

    def classify_email(self, *, sender: str, subject: str, body: str) -> str:
        return "{not valid json!!!"


class _MissingFieldsProvider:
    model_version = "missing-fields-test"

    def classify_email(self, *, sender: str, subject: str, body: str) -> str:
        return '{"confidence": 0.9}'  # missing category


class _UnsupportedDateProvider:
    model_version = "hallucinated-date-test"

    def classify_email(self, *, sender: str, subject: str, body: str) -> str:
        return (
            '{"category": "PROMISE_TO_PAY", "confidence": 0.95, '
            '"invoice_reference": "INV-2001", "payment_date": "2027-01-15", '
            '"evidence": ["We will pay soon"], "requires_human_review": false}'
        )


def _seed_invoice(
    db: Session, tenant: Tenant, inv_number: str = "INV-2001", email: str = "ap@client.test"
) -> Invoice:
    cust = db.scalar(
        select(Customer).where(Customer.tenant_id == tenant.id, Customer.email == email)
    )
    if cust is None:
        cust = Customer(tenant_id=tenant.id, name="Client Co", email=email)
        db.add(cust)
        db.flush()
    inv = Invoice(
        tenant_id=tenant.id,
        customer_id=cust.id,
        invoice_number=inv_number,
        amount_minor=250000,
        currency="USD",
        issue_date=date(2026, 11, 1),
        due_date=date(2026, 12, 1),
        status=InvoiceStatus.OPEN.value,
    )
    db.add(inv)
    db.commit()
    return inv


def test_duplicate_provider_message_id_is_idempotent(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-19: Duplicate provider_message_id does not create a second EmailMessage."""
    payload = {
        "provider_message_id": "msg-001",
        "sender": "ap@client.test",
        "subject": "Re: INV-2001",
        "body": "We expect to pay on 2026-12-28.",
        "received_at": datetime(2026, 12, 18, 12, 0, tzinfo=UTC).isoformat(),
    }
    r1 = client.post(
        "/api/v1/emails/ingest", headers={"X-Tenant-ID": str(tenant_a.id)}, json=payload
    )
    r2 = client.post(
        "/api/v1/emails/ingest", headers={"X-Tenant-ID": str(tenant_a.id)}, json=payload
    )
    assert r1.status_code == 200 and r1.json()["deduplicated"] is False
    assert r2.status_code == 200 and r2.json()["deduplicated"] is True
    assert r1.json()["id"] == r2.json()["id"]


def test_classify_promise_dispute_and_missing_invoice(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-20, TC-21, TC-22, TC-29: Classify promise, dispute, and missing invoice & match."""
    _seed_invoice(db_session, tenant_a, "INV-2001")
    _seed_invoice(db_session, tenant_a, "INV-2002")
    _seed_invoice(db_session, tenant_a, "INV-2003")

    cases = [
        (
            "msg-p",
            "Re: INV-2001",
            "We expect to pay INV-2001 on 2026-12-28.",
            EmailCategory.PROMISE_TO_PAY.value,
            "INV-2001",
        ),
        (
            "msg-d",
            "INV-2002 dispute",
            "We dispute INV-2002 because of an incorrect amount of $500.00.",
            EmailCategory.AMOUNT_DISPUTE.value,
            "INV-2002",
        ),
        (
            "msg-m",
            "INV-2003",
            "We never received INV-2003, please resend invoice.",
            EmailCategory.INVOICE_NOT_RECEIVED.value,
            "INV-2003",
        ),
    ]
    for msg_id, subj, body, expected_cat, expected_inv in cases:
        ing = client.post(
            "/api/v1/emails/ingest",
            headers={"X-Tenant-ID": str(tenant_a.id)},
            json={
                "provider_message_id": msg_id,
                "sender": "ap@client.test",
                "subject": subj,
                "body": body,
                "received_at": datetime(2026, 12, 18, 12, 0, tzinfo=UTC).isoformat(),
            },
        ).json()
        cls_resp = client.post(
            f"/api/v1/emails/{ing['id']}/classify",
            headers={"X-Tenant-ID": str(tenant_a.id)},
        )
        assert cls_resp.status_code == 200
        data = cls_resp.json()
        assert data["classification"]["category"] == expected_cat
        assert data["matched_invoice_number"] == expected_inv


def test_ambiguous_and_sender_only_enter_manual_review(
    client: TestClient, db_session: Session, tenant_a: Tenant
) -> None:
    """TC-23, TC-30, TC-31, TC-32: Conflicting refs or sender-only go to review queue."""
    _seed_invoice(db_session, tenant_a, "INV-3001", email="multi@client.test")
    _seed_invoice(db_session, tenant_a, "INV-3002", email="multi@client.test")

    # Conflicting invoice refs
    ing1 = client.post(
        "/api/v1/emails/ingest",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        json={
            "provider_message_id": "msg-conflict",
            "sender": "multi@client.test",
            "subject": "INV-3001 and INV-3002",
            "body": "We will pay INV-3001 and maybe INV-3002 next week.",
            "received_at": datetime(2026, 12, 18, 12, 0, tzinfo=UTC).isoformat(),
        },
    ).json()
    c1 = client.post(
        f"/api/v1/emails/{ing1['id']}/classify",
        headers={"X-Tenant-ID": str(tenant_a.id)},
    ).json()
    assert c1["match_status"] == "AMBIGUOUS"
    assert c1["review_status"] == "PENDING_REVIEW"

    # Sender-only (no invoice ref)
    ing2 = client.post(
        "/api/v1/emails/ingest",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        json={
            "provider_message_id": "msg-sender-only",
            "sender": "multi@client.test",
            "subject": "Payment update",
            "body": "We already paid our invoice yesterday.",
            "received_at": datetime(2026, 12, 18, 12, 0, tzinfo=UTC).isoformat(),
        },
    ).json()
    c2 = client.post(
        f"/api/v1/emails/{ing2['id']}/classify",
        headers={"X-Tenant-ID": str(tenant_a.id)},
    ).json()
    assert c2["match_status"] == "UNMATCHED"
    assert c2["review_status"] == "PENDING_REVIEW"


def test_invalid_llm_outputs_and_unsupported_dates_handled_safely(
    db_session: Session, tenant_a: Tenant
) -> None:
    """TC-24..27: Bad JSON, missing fields, unsupported dates never crash or mark PAID."""
    inv = _seed_invoice(db_session, tenant_a, "INV-2001")

    for idx, provider in enumerate(
        [_BadJsonProvider(), _MissingFieldsProvider(), _UnsupportedDateProvider()]
    ):
        email = EmailMessage(
            tenant_id=tenant_a.id,
            provider_message_id=f"bad-{idx}",
            sender="ap@client.test",
            subject="Re: INV-2001",
            body="We will pay soon.",
            received_at=datetime(2026, 12, 18, 12, 0, tzinfo=UTC),
        )
        db_session.add(email)
        db_session.flush()

        output, err = classify_email_message(
            db_session,
            email=email,
            actor_id=uuid.uuid4(),
            provider=provider,  # type: ignore[arg-type]
        )
        assert output.requires_human_review is True
        if idx < 2:
            assert output.category == EmailCategory.UNCERTAIN
            assert err is not None
        db_session.refresh(inv)
        assert inv.status == InvoiceStatus.OPEN.value


def test_manual_match_audited_and_tenant_isolated(
    client: TestClient, db_session: Session, tenant_a: Tenant, tenant_b: Tenant
) -> None:
    """TC-33, TC-50: Manual match writes AuditEvent; Tenant B cannot access Tenant A emails."""
    inv = _seed_invoice(db_session, tenant_a, "INV-4001")
    ing = client.post(
        "/api/v1/emails/ingest",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        json={
            "provider_message_id": "msg-manual",
            "sender": "ap@client.test",
            "subject": "Payment",
            "body": "Sending wire today.",
            "received_at": datetime(2026, 12, 18, 12, 0, tzinfo=UTC).isoformat(),
        },
    ).json()

    match_resp = client.post(
        f"/api/v1/emails/{ing['id']}/match",
        headers={"X-Tenant-ID": str(tenant_a.id)},
        json={"invoice_id": str(inv.id)},
    )
    assert match_resp.status_code == 200
    assert match_resp.json()["confirmed_by_human"] is True

    audit = db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.tenant_id == tenant_a.id,
            AuditEvent.action == "email.manually_matched",
        )
    )
    assert audit is not None

    # Tenant B cannot see Tenant A's review queue or classify Tenant A's email
    q_b = client.get(
        "/api/v1/emails/review-queue?include_matched=true",
        headers={"X-Tenant-ID": str(tenant_b.id)},
    ).json()
    assert q_b["total"] == 0

    cls_b = client.post(
        f"/api/v1/emails/{ing['id']}/classify",
        headers={"X-Tenant-ID": str(tenant_b.id)},
    )
    assert cls_b.status_code == 404
