"""Dispute management workflow service."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.models.core import Dispute, Invoice
from app.models.enums import DisputeCategory, DisputeStatus, InvoiceStatus
from app.services.aging.service import compute_invoice_aging
from app.services.audit.service import record_audit_event


def create_dispute(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID,
    invoice: Invoice,
    category: DisputeCategory,
    description: str,
    email_message_id: uuid.UUID | None,
    clock: Clock,
) -> Dispute:
    """Open a dispute on an invoice and pause routine reminders."""
    now_utc = clock.now_utc()
    dispute = Dispute(
        tenant_id=tenant_id,
        invoice_id=invoice.id,
        email_message_id=email_message_id,
        category=category.value,
        description=description,
        status=DisputeStatus.OPEN.value,
        created_at=now_utc,
    )
    db.add(dispute)

    if invoice.status not in {InvoiceStatus.PAID.value, InvoiceStatus.CLOSED.value}:
        invoice.status = InvoiceStatus.DISPUTED.value

    db.flush()

    record_audit_event(
        db,
        tenant_id=tenant_id,
        actor_id=actor_id,
        entity_type="dispute",
        entity_id=str(dispute.id),
        action="dispute.opened",
        metadata={
            "invoice_id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "category": category.value,
        },
        created_at=now_utc,
    )
    return dispute


def resolve_dispute(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID,
    dispute: Dispute,
    invoice: Invoice,
    resolution_notes: str,
    clock: Clock,
) -> Dispute:
    """Resolve a dispute and restore invoice status based on deterministic aging."""
    now_utc = clock.now_utc()
    dispute.status = DisputeStatus.RESOLVED.value
    dispute.resolution_notes = resolution_notes
    dispute.resolved_at = now_utc

    remaining_open = (
        db.scalar(
            select(func.count(Dispute.id)).where(
                Dispute.tenant_id == tenant_id,
                Dispute.invoice_id == invoice.id,
                Dispute.id != dispute.id,
                Dispute.status != DisputeStatus.RESOLVED.value,
            )
        )
        or 0
    )

    if remaining_open == 0 and invoice.status == InvoiceStatus.DISPUTED.value:
        aging = compute_invoice_aging(
            due_date=invoice.due_date,
            status=InvoiceStatus.OPEN.value,
            business_date=clock.today_business(),
        )
        invoice.status = aging.effective_status.value

    record_audit_event(
        db,
        tenant_id=tenant_id,
        actor_id=actor_id,
        entity_type="dispute",
        entity_id=str(dispute.id),
        action="dispute.resolved",
        metadata={
            "invoice_id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "restored_invoice_status": invoice.status,
        },
        created_at=now_utc,
    )
    return dispute
