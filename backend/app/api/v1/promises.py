"""Payment promise API endpoints."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import RequestContext, get_request_context, require_roles
from app.core.clock import Clock
from app.core.database import get_db
from app.core.dependencies import get_clock
from app.models.core import FollowUpTask, Invoice, PaymentPromise
from app.models.enums import FollowUpTaskStatus, PromiseStatus, UserRole
from app.schemas.workflows import PromiseCreateRequest, PromiseResponse
from app.services.audit.service import record_audit_event
from app.services.promises.service import create_payment_promise

router = APIRouter(prefix="/promises", tags=["promises"])


def _to_response(promise: PaymentPromise, invoice_number: str, clock: Clock) -> PromiseResponse:
    business_date = clock.today_business()
    amt = (
        (Decimal(promise.promised_amount_minor) / Decimal(100)).quantize(Decimal("0.01"))
        if promise.promised_amount_minor is not None
        else None
    )
    return PromiseResponse(
        id=promise.id,
        invoice_id=promise.invoice_id,
        invoice_number=invoice_number,
        promised_date=promise.promised_date,
        promised_amount=amt,
        status=PromiseStatus(promise.status),
        is_past_due_promise=promise.promised_date < business_date,
        notes=promise.notes,
        confirmed_at=promise.confirmed_at,
        created_at=promise.created_at,
    )


@router.get("", response_model=list[PromiseResponse])
def list_promises(
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> list[PromiseResponse]:
    """List tenant-scoped payment promises."""
    rows = db.execute(
        select(PaymentPromise, Invoice.invoice_number)
        .join(Invoice, PaymentPromise.invoice_id == Invoice.id)
        .where(PaymentPromise.tenant_id == ctx.tenant_id)
        .order_by(PaymentPromise.promised_date.asc())
    ).all()
    return [_to_response(p, inv_num, clock) for p, inv_num in rows]


@router.post("", response_model=PromiseResponse)
def create_promise_endpoint(
    payload: PromiseCreateRequest,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> PromiseResponse:
    """Create (and optionally confirm) a payment promise for an invoice."""
    invoice = db.scalar(
        select(Invoice).where(
            Invoice.id == payload.invoice_id,
            Invoice.tenant_id == ctx.tenant_id,
        )
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    promise = create_payment_promise(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        invoice=invoice,
        promised_date=payload.promised_date,
        email_message_id=payload.email_message_id,
        promised_amount=payload.promised_amount,
        notes=payload.notes,
        confirm=payload.confirm,
        allow_past_date=payload.allow_past_date,
        clock=clock,
    )
    db.commit()
    db.refresh(promise)
    return _to_response(promise, invoice.invoice_number, clock)


@router.post("/{promise_id}/confirm", response_model=PromiseResponse)
def confirm_promise_endpoint(
    promise_id: uuid.UUID,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> PromiseResponse:
    """Confirm an unconfirmed payment promise and create a verification task."""
    promise = db.scalar(
        select(PaymentPromise).where(
            PaymentPromise.id == promise_id,
            PaymentPromise.tenant_id == ctx.tenant_id,
        )
    )
    if promise is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Promise not found")

    invoice = db.get(Invoice, promise.invoice_id)
    assert invoice is not None

    if promise.status == PromiseStatus.UNCONFIRMED.value:
        now_utc = clock.now_utc()
        promise.status = PromiseStatus.CONFIRMED.value
        promise.confirmed_at = now_utc
        db.add(
            FollowUpTask(
                tenant_id=ctx.tenant_id,
                invoice_id=invoice.id,
                action_type="VERIFY_PROMISE",
                reason=f"Verify customer payment promised for {promise.promised_date.isoformat()}",
                due_at=now_utc,
                status=FollowUpTaskStatus.PENDING.value,
                created_at=now_utc,
            )
        )
        record_audit_event(
            db,
            tenant_id=ctx.tenant_id,
            actor_id=ctx.user_id,
            entity_type="payment_promise",
            entity_id=str(promise.id),
            action="promise.confirmed",
            metadata={"invoice_id": str(invoice.id)},
            created_at=now_utc,
        )
        db.commit()
        db.refresh(promise)

    return _to_response(promise, invoice.invoice_number, clock)
