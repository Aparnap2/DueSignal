"""Operational dashboard summary endpoint."""

from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import RequestContext, get_request_context
from app.core.clock import Clock
from app.core.database import get_db
from app.core.dependencies import get_clock
from app.models.core import (
    Dispute,
    EmailDraft,
    EmailMessage,
    FollowUpTask,
    Invoice,
    PaymentPromise,
)
from app.models.enums import (
    AgingBucket,
    DisputeStatus,
    DraftApprovalStatus,
    FollowUpTaskStatus,
    InvoiceStatus,
    PromiseStatus,
)
from app.schemas.invoices import AgingBucketSummary, DashboardSummaryResponse
from app.services.aging.service import compute_invoice_aging

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> DashboardSummaryResponse:
    """Compute deterministic receivables summary and operational queue counts."""
    business_date = clock.today_business()
    invoices = list(db.scalars(select(Invoice).where(Invoice.tenant_id == ctx.tenant_id)).all())

    bucket_totals: dict[AgingBucket, Decimal] = {b: Decimal("0.00") for b in AgingBucket}
    bucket_counts: dict[AgingBucket, int] = {b: 0 for b in AgingBucket}

    total_outstanding = Decimal("0.00")
    total_overdue = Decimal("0.00")
    overdue_count = 0
    disputed_count = 0

    for inv in invoices:
        aging = compute_invoice_aging(
            due_date=inv.due_date,
            status=inv.status,
            business_date=business_date,
        )
        amt = inv.amount_decimal
        bucket_totals[aging.aging_bucket] += amt
        bucket_counts[aging.aging_bucket] += 1

        if aging.effective_status not in {InvoiceStatus.PAID, InvoiceStatus.CLOSED}:
            total_outstanding += amt
        if aging.overdue_days > 0:
            total_overdue += amt
            overdue_count += 1
        if aging.effective_status == InvoiceStatus.DISPUTED:
            disputed_count += 1

    open_promises_count = (
        db.scalar(
            select(func.count(PaymentPromise.id)).where(
                PaymentPromise.tenant_id == ctx.tenant_id,
                PaymentPromise.status.in_(
                    [PromiseStatus.UNCONFIRMED.value, PromiseStatus.CONFIRMED.value]
                ),
            )
        )
        or 0
    )

    pending_email_review_count = (
        db.scalar(
            select(func.count(EmailMessage.id)).where(
                EmailMessage.tenant_id == ctx.tenant_id,
                EmailMessage.review_status == "PENDING_REVIEW",
            )
        )
        or 0
    )

    pending_tasks_count = (
        db.scalar(
            select(func.count(FollowUpTask.id)).where(
                FollowUpTask.tenant_id == ctx.tenant_id,
                FollowUpTask.status == FollowUpTaskStatus.PENDING.value,
            )
        )
        or 0
    )

    pending_draft_approvals_count = (
        db.scalar(
            select(func.count(EmailDraft.id)).where(
                EmailDraft.tenant_id == ctx.tenant_id,
                EmailDraft.approval_status == DraftApprovalStatus.PENDING_APPROVAL.value,
            )
        )
        or 0
    )

    # Also count open disputes from Dispute table if any
    open_disputes_records = (
        db.scalar(
            select(func.count(Dispute.id)).where(
                Dispute.tenant_id == ctx.tenant_id,
                Dispute.status != DisputeStatus.RESOLVED.value,
            )
        )
        or 0
    )

    ordered_buckets = [
        AgingBucket.CURRENT,
        AgingBucket.DAYS_1_30,
        AgingBucket.DAYS_31_60,
        AgingBucket.DAYS_61_90,
        AgingBucket.DAYS_90_PLUS,
        AgingBucket.PAID_OR_CLOSED,
    ]

    return DashboardSummaryResponse(
        business_date=business_date,
        total_invoices=len(invoices),
        total_outstanding_amount=total_outstanding.quantize(Decimal("0.01")),
        total_overdue_amount=total_overdue.quantize(Decimal("0.01")),
        overdue_invoice_count=overdue_count,
        disputed_invoice_count=max(disputed_count, int(open_disputes_records)),
        open_promises_count=int(open_promises_count),
        pending_email_review_count=int(pending_email_review_count),
        pending_tasks_count=int(pending_tasks_count),
        pending_draft_approvals_count=int(pending_draft_approvals_count),
        aging_buckets=[
            AgingBucketSummary(
                bucket=b,
                count=bucket_counts[b],
                total_amount=bucket_totals[b].quantize(Decimal("0.01")),
            )
            for b in ordered_buckets
        ],
    )
