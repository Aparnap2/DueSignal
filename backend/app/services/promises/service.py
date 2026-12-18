"""Payment promise workflow service."""

import uuid
from datetime import UTC, datetime, time
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.models.core import FollowUpTask, Invoice, PaymentPromise
from app.models.enums import FollowUpTaskStatus, PromiseStatus
from app.services.audit.service import record_audit_event


def create_payment_promise(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID,
    invoice: Invoice,
    promised_date: datetime | object,
    email_message_id: uuid.UUID | None,
    promised_amount: Decimal | None,
    notes: str | None,
    confirm: bool,
    allow_past_date: bool,
    clock: Clock,
) -> PaymentPromise:
    """Create a payment promise (and follow-up task if confirmed).

    Never modifies Invoice.status to PAID.
    Explicitly handles promised_date in the past.
    """
    from datetime import date as date_type

    if not isinstance(promised_date, date_type):
        raise ValueError("promised_date must be a date")

    business_date = clock.today_business()
    is_past = promised_date < business_date

    if is_past and not allow_past_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Promised date {promised_date.isoformat()} is in the past",
        )

    amount_minor = int(promised_amount.quantize(Decimal("0.01")) * 100) if promised_amount else None
    now_utc = clock.now_utc()

    if confirm:
        promise_status = PromiseStatus.BROKEN.value if is_past else PromiseStatus.CONFIRMED.value
        confirmed_at: datetime | None = now_utc
    else:
        promise_status = PromiseStatus.UNCONFIRMED.value
        confirmed_at = None

    promise = PaymentPromise(
        tenant_id=tenant_id,
        invoice_id=invoice.id,
        email_message_id=email_message_id,
        promised_date=promised_date,
        promised_amount_minor=amount_minor,
        status=promise_status,
        notes=notes,
        confirmed_at=confirmed_at,
        created_at=now_utc,
    )
    db.add(promise)
    db.flush()

    if confirm:
        due_dt = now_utc if is_past else datetime.combine(promised_date, time(17, 0), tzinfo=UTC)
        action_type = "FOLLOW_UP_BROKEN_PROMISE" if is_past else "VERIFY_PROMISE"
        reason = (
            f"Promise date {promised_date.isoformat()} is past due for {invoice.invoice_number}"
            if is_past
            else f"Verify customer payment promised for {promised_date.isoformat()}"
        )
        db.add(
            FollowUpTask(
                tenant_id=tenant_id,
                invoice_id=invoice.id,
                action_type=action_type,
                reason=reason,
                due_at=due_dt,
                status=FollowUpTaskStatus.PENDING.value,
                created_at=now_utc,
            )
        )

    record_audit_event(
        db,
        tenant_id=tenant_id,
        actor_id=actor_id,
        entity_type="payment_promise",
        entity_id=str(promise.id),
        action="promise.created_confirmed" if confirm else "promise.created_unconfirmed",
        metadata={
            "invoice_id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
            "promised_date": promised_date.isoformat(),
            "status": promise_status,
        },
        created_at=now_utc,
    )
    return promise
