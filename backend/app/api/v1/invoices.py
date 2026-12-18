"""Invoice import, listing, and detail API endpoints."""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.auth import RequestContext, get_request_context, require_roles
from app.core.clock import Clock
from app.core.database import get_db
from app.core.dependencies import get_clock
from app.models.core import (
    Dispute,
    EmailDraft,
    FollowUpTask,
    Invoice,
    InvoiceEmailLink,
    PaymentPromise,
)
from app.models.enums import AgingBucket, InvoiceStatus, UserRole
from app.schemas.invoices import (
    InvoiceDetailResponse,
    InvoiceImportResponse,
    InvoiceListItem,
    InvoiceListResponse,
)
from app.services.aging.service import compute_invoice_aging
from app.services.invoices.csv_import import import_invoices_csv

router = APIRouter(prefix="/invoices", tags=["invoices"])


def _to_list_item(invoice: Invoice, clock: Clock) -> InvoiceListItem:
    aging = compute_invoice_aging(
        due_date=invoice.due_date,
        status=invoice.status,
        business_date=clock.today_business(),
    )
    return InvoiceListItem(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        customer_id=invoice.customer_id,
        customer_name=invoice.customer.name,
        customer_email=invoice.customer.email,
        amount=invoice.amount_decimal,
        currency=invoice.currency,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        status=InvoiceStatus(invoice.status),
        effective_status=aging.effective_status,
        overdue_days=aging.overdue_days,
        aging_bucket=aging.aging_bucket,
        routine_reminder_eligible=aging.routine_reminder_eligible,
    )


@router.post("/import", response_model=InvoiceImportResponse)
async def import_invoices(
    file: UploadFile = File(...),
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
) -> InvoiceImportResponse:
    """Import invoices from a CSV file with row-level validation and idempotency."""
    raw_bytes = await file.read()
    return import_invoices_csv(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        filename=file.filename or "upload.csv",
        raw_bytes=raw_bytes,
    )


@router.get("", response_model=InvoiceListResponse)
def list_invoices(
    search: str | None = Query(default=None),
    status_filter: InvoiceStatus | None = Query(default=None, alias="status"),
    aging_bucket: AgingBucket | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> InvoiceListResponse:
    """List and filter tenant-scoped invoices with deterministic aging."""
    stmt = (
        select(Invoice)
        .options(joinedload(Invoice.customer))
        .where(Invoice.tenant_id == ctx.tenant_id)
        .order_by(Invoice.due_date.asc(), Invoice.invoice_number.asc())
    )
    invoices = list(db.scalars(stmt).all())

    items = [_to_list_item(inv, clock) for inv in invoices]

    if search:
        q = search.strip().lower()
        items = [
            item
            for item in items
            if q in item.invoice_number.lower()
            or q in item.customer_name.lower()
            or q in item.customer_email.lower()
        ]
    if status_filter is not None:
        items = [item for item in items if item.effective_status == status_filter]
    if aging_bucket is not None:
        items = [item for item in items if item.aging_bucket == aging_bucket]

    total = len(items)
    paged = items[offset : offset + limit]
    return InvoiceListResponse(items=paged, total=total, limit=limit, offset=offset)


@router.get("/{invoice_id}", response_model=InvoiceDetailResponse)
def get_invoice_detail(
    invoice_id: uuid.UUID,
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> InvoiceDetailResponse:
    """Retrieve tenant-scoped invoice detail and linked activity."""
    stmt = (
        select(Invoice)
        .options(joinedload(Invoice.customer))
        .where(Invoice.id == invoice_id, Invoice.tenant_id == ctx.tenant_id)
    )
    invoice = db.scalar(stmt)
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    base = _to_list_item(invoice, clock)

    links = list(
        db.scalars(
            select(InvoiceEmailLink).where(
                InvoiceEmailLink.tenant_id == ctx.tenant_id,
                InvoiceEmailLink.invoice_id == invoice.id,
            )
        ).all()
    )
    promises = list(
        db.scalars(
            select(PaymentPromise)
            .where(
                PaymentPromise.tenant_id == ctx.tenant_id,
                PaymentPromise.invoice_id == invoice.id,
            )
            .order_by(PaymentPromise.created_at.desc())
        ).all()
    )
    disputes = list(
        db.scalars(
            select(Dispute)
            .where(Dispute.tenant_id == ctx.tenant_id, Dispute.invoice_id == invoice.id)
            .order_by(Dispute.created_at.desc())
        ).all()
    )
    tasks = list(
        db.scalars(
            select(FollowUpTask)
            .where(FollowUpTask.tenant_id == ctx.tenant_id, FollowUpTask.invoice_id == invoice.id)
            .order_by(FollowUpTask.created_at.desc())
        ).all()
    )
    drafts = list(
        db.scalars(
            select(EmailDraft)
            .where(EmailDraft.tenant_id == ctx.tenant_id, EmailDraft.invoice_id == invoice.id)
            .order_by(EmailDraft.created_at.desc())
        ).all()
    )

    return InvoiceDetailResponse(
        **base.model_dump(),
        created_at=invoice.created_at,
        updated_at=invoice.updated_at,
        linked_emails=[
            {
                "id": str(link.id),
                "email_message_id": str(link.email_message_id),
                "match_method": link.match_method,
                "confidence": str(link.confidence),
                "confirmed_by_human": link.confirmed_by_human,
            }
            for link in links
        ],
        promises=[
            {
                "id": str(p.id),
                "promised_date": p.promised_date.isoformat(),
                "status": p.status,
                "notes": p.notes,
            }
            for p in promises
        ],
        disputes=[
            {
                "id": str(d.id),
                "category": d.category,
                "description": d.description,
                "status": d.status,
            }
            for d in disputes
        ],
        follow_up_tasks=[
            {
                "id": str(t.id),
                "action_type": t.action_type,
                "reason": t.reason,
                "due_at": t.due_at.isoformat(),
                "status": t.status,
            }
            for t in tasks
        ],
        drafts=[
            {
                "id": str(dr.id),
                "subject": dr.subject,
                "approval_status": dr.approval_status,
                "created_at": dr.created_at.isoformat(),
            }
            for dr in drafts
        ],
    )
