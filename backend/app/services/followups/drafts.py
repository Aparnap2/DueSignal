"""Follow-up draft generation and human approval service."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.models.core import Customer, EmailDraft, Invoice
from app.models.enums import DraftApprovalStatus
from app.services.aging.service import compute_invoice_aging
from app.services.audit.service import record_audit_event
from app.services.followups.eligibility import evaluate_follow_up_eligibility


def generate_follow_up_draft(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID,
    invoice: Invoice,
    customer: Customer,
    custom_notes: str | None,
    clock: Clock,
) -> EmailDraft:
    """Generate a follow-up email draft for an eligible overdue invoice."""
    business_date = clock.today_business()
    eligibility = evaluate_follow_up_eligibility(db, invoice=invoice, business_date=business_date)
    if not eligibility.eligible:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invoice is not eligible for routine reminder: {eligibility.reason}",
        )

    aging = compute_invoice_aging(
        due_date=invoice.due_date,
        status=invoice.status,
        business_date=business_date,
    )

    subject = (
        f"Payment Reminder: Invoice {invoice.invoice_number} "
        f"({invoice.currency} {invoice.amount_decimal})"
    )
    notes_line = f"\n\nAdditional context: {custom_notes.strip()}" if custom_notes else ""
    body = (
        f"Hi {customer.name},\n\n"
        f"This is a friendly follow-up regarding invoice {invoice.invoice_number} "
        f"for {invoice.currency} {invoice.amount_decimal}, which was due on "
        f"{invoice.due_date.isoformat()} ({aging.overdue_days} days ago).\n\n"
        f"Could you please share an expected payment date or let us know if you need "
        f"a copy of the invoice or PO reference?{notes_line}\n\n"
        f"Thank you,\nAccounts Receivable Desk"
    )

    now_utc = clock.now_utc()
    draft = EmailDraft(
        tenant_id=tenant_id,
        invoice_id=invoice.id,
        recipient_email=customer.email,
        subject=subject,
        body=body,
        approval_status=DraftApprovalStatus.PENDING_APPROVAL.value,
        created_at=now_utc,
    )
    db.add(draft)
    db.flush()

    record_audit_event(
        db,
        tenant_id=tenant_id,
        actor_id=actor_id,
        entity_type="email_draft",
        entity_id=str(draft.id),
        action="draft.generated",
        metadata={
            "invoice_id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "overdue_days": aging.overdue_days,
        },
        created_at=now_utc,
    )
    return draft
