"""Deterministic invoice aging engine."""

from dataclasses import dataclass
from datetime import date

from app.models.enums import AgingBucket, InvoiceStatus


@dataclass(frozen=True)
class AgingResult:
    """Deterministic aging evaluation for an invoice."""

    overdue_days: int
    aging_bucket: AgingBucket
    effective_status: InvoiceStatus
    routine_reminder_eligible: bool


def compute_invoice_aging(
    *,
    due_date: date,
    status: str,
    business_date: date,
) -> AgingResult:
    """Compute overdue days, aging bucket, and reminder eligibility deterministically.

    Rules:
    - PAID and CLOSED invoices are never overdue and never eligible for reminders.
    - DISPUTED invoices retain their overdue days and bucket for visibility,
      but routine_reminder_eligible is always False.
    - An invoice due today (business_date == due_date) has 0 overdue days (CURRENT).
    - Buckets: CURRENT (<=0), 1_30 (1..30), 31_60 (31..60), 61_90 (61..90), 90_PLUS (>90).
    """
    inv_status = InvoiceStatus(status)

    if inv_status in {InvoiceStatus.PAID, InvoiceStatus.CLOSED}:
        return AgingResult(
            overdue_days=0,
            aging_bucket=AgingBucket.PAID_OR_CLOSED,
            effective_status=inv_status,
            routine_reminder_eligible=False,
        )

    delta_days = (business_date - due_date).days
    overdue_days = max(0, delta_days)

    if overdue_days == 0:
        bucket = AgingBucket.CURRENT
    elif overdue_days <= 30:
        bucket = AgingBucket.DAYS_1_30
    elif overdue_days <= 60:
        bucket = AgingBucket.DAYS_31_60
    elif overdue_days <= 90:
        bucket = AgingBucket.DAYS_61_90
    else:
        bucket = AgingBucket.DAYS_90_PLUS

    if inv_status == InvoiceStatus.DISPUTED:
        return AgingResult(
            overdue_days=overdue_days,
            aging_bucket=bucket,
            effective_status=InvoiceStatus.DISPUTED,
            routine_reminder_eligible=False,
        )

    effective_status = InvoiceStatus.OVERDUE if overdue_days > 0 else InvoiceStatus.OPEN
    return AgingResult(
        overdue_days=overdue_days,
        aging_bucket=bucket,
        effective_status=effective_status,
        routine_reminder_eligible=overdue_days > 0,
    )
