"""Deterministic next-action and follow-up eligibility rules engine."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Dispute, Invoice, PaymentPromise
from app.models.enums import DisputeStatus, InvoiceStatus, PromiseStatus
from app.services.aging.service import compute_invoice_aging


@dataclass(frozen=True)
class FollowUpEligibility:
    """Deterministic decision on whether an invoice can receive a routine reminder."""

    eligible: bool
    recommended_action: str
    reason: str


def evaluate_follow_up_eligibility(
    db: Session,
    *,
    invoice: Invoice,
    business_date: date,
) -> FollowUpEligibility:
    """Determine if an invoice is eligible for a routine follow-up reminder."""
    if invoice.status in {InvoiceStatus.PAID.value, InvoiceStatus.CLOSED.value}:
        return FollowUpEligibility(
            eligible=False,
            recommended_action="NONE",
            reason=f"Invoice is {invoice.status}",
        )

    open_dispute = db.scalar(
        select(Dispute).where(
            Dispute.tenant_id == invoice.tenant_id,
            Dispute.invoice_id == invoice.id,
            Dispute.status != DisputeStatus.RESOLVED.value,
        )
    )
    if invoice.status == InvoiceStatus.DISPUTED.value or open_dispute is not None:
        return FollowUpEligibility(
            eligible=False,
            recommended_action="RESOLVE_DISPUTE",
            reason="Open dispute pauses routine reminder recommendations",
        )

    active_promise = db.scalar(
        select(PaymentPromise).where(
            PaymentPromise.tenant_id == invoice.tenant_id,
            PaymentPromise.invoice_id == invoice.id,
            PaymentPromise.status == PromiseStatus.CONFIRMED.value,
            PaymentPromise.promised_date >= business_date,
        )
    )
    if active_promise is not None:
        return FollowUpEligibility(
            eligible=False,
            recommended_action="WAIT_FOR_PROMISE",
            reason=f"Active payment promise until {active_promise.promised_date.isoformat()}",
        )

    aging = compute_invoice_aging(
        due_date=invoice.due_date,
        status=invoice.status,
        business_date=business_date,
    )
    if not aging.routine_reminder_eligible:
        return FollowUpEligibility(
            eligible=False,
            recommended_action="MONITOR",
            reason="Invoice is not yet overdue",
        )

    return FollowUpEligibility(
        eligible=True,
        recommended_action="SEND_REMINDER",
        reason=f"Invoice is {aging.overdue_days} days overdue ({aging.aging_bucket.value})",
    )
