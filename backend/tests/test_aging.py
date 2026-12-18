"""Unit tests for the deterministic aging engine (Test Cases 10-18)."""

from datetime import date, timedelta
from decimal import Decimal

from app.models.enums import AgingBucket, InvoiceStatus
from app.services.aging.service import compute_invoice_aging


def test_invoice_due_today_is_not_overdue() -> None:
    """TC-10: Invoice due today is CURRENT with 0 overdue days."""
    today = date(2026, 12, 18)
    res = compute_invoice_aging(due_date=today, status=InvoiceStatus.OPEN, business_date=today)
    assert res.overdue_days == 0
    assert res.aging_bucket == AgingBucket.CURRENT
    assert res.effective_status == InvoiceStatus.OPEN
    assert res.routine_reminder_eligible is False


def test_invoice_due_yesterday_is_one_day_overdue() -> None:
    """TC-11: Invoice due yesterday is 1 day overdue in 1_30 bucket."""
    today = date(2026, 12, 18)
    res = compute_invoice_aging(
        due_date=today - timedelta(days=1), status=InvoiceStatus.OPEN, business_date=today
    )
    assert res.overdue_days == 1
    assert res.aging_bucket == AgingBucket.DAYS_1_30
    assert res.effective_status == InvoiceStatus.OVERDUE
    assert res.routine_reminder_eligible is True


def test_invoice_30_day_boundary() -> None:
    """TC-12: Invoice 30 days overdue stays in 1_30 bucket."""
    today = date(2026, 12, 18)
    res = compute_invoice_aging(
        due_date=today - timedelta(days=30), status=InvoiceStatus.OPEN, business_date=today
    )
    assert res.overdue_days == 30
    assert res.aging_bucket == AgingBucket.DAYS_1_30


def test_invoice_31_day_boundary() -> None:
    """TC-13: Invoice 31 days overdue enters 31_60 bucket."""
    today = date(2026, 12, 18)
    res = compute_invoice_aging(
        due_date=today - timedelta(days=31), status=InvoiceStatus.OPEN, business_date=today
    )
    assert res.overdue_days == 31
    assert res.aging_bucket == AgingBucket.DAYS_31_60


def test_invoice_60_and_61_day_boundary() -> None:
    """TC-14: Invoice at 60-day boundary is 31_60, 61-day is 61_90."""
    today = date(2026, 12, 18)
    res_60 = compute_invoice_aging(
        due_date=today - timedelta(days=60), status=InvoiceStatus.OPEN, business_date=today
    )
    res_61 = compute_invoice_aging(
        due_date=today - timedelta(days=61), status=InvoiceStatus.OPEN, business_date=today
    )
    assert res_60.aging_bucket == AgingBucket.DAYS_31_60
    assert res_61.aging_bucket == AgingBucket.DAYS_61_90


def test_invoice_90_and_91_day_boundary() -> None:
    """TC-15: Invoice at 90-day boundary is 61_90, 91-day is 90_PLUS."""
    today = date(2026, 12, 18)
    res_90 = compute_invoice_aging(
        due_date=today - timedelta(days=90), status=InvoiceStatus.OPEN, business_date=today
    )
    res_91 = compute_invoice_aging(
        due_date=today - timedelta(days=91), status=InvoiceStatus.OPEN, business_date=today
    )
    assert res_90.aging_bucket == AgingBucket.DAYS_61_90
    assert res_91.aging_bucket == AgingBucket.DAYS_90_PLUS


def test_paid_invoice_excluded_from_overdue() -> None:
    """TC-16: Paid invoices have 0 overdue days and are not reminder-eligible."""
    today = date(2026, 12, 18)
    res = compute_invoice_aging(
        due_date=today - timedelta(days=45), status=InvoiceStatus.PAID, business_date=today
    )
    assert res.overdue_days == 0
    assert res.aging_bucket == AgingBucket.PAID_OR_CLOSED
    assert res.routine_reminder_eligible is False


def test_disputed_invoice_visible_but_not_reminder_eligible() -> None:
    """TC-17: Disputed invoices keep aging bucket but routine_reminder_eligible is False."""
    today = date(2026, 12, 18)
    res = compute_invoice_aging(
        due_date=today - timedelta(days=45), status=InvoiceStatus.DISPUTED, business_date=today
    )
    assert res.overdue_days == 45
    assert res.aging_bucket == AgingBucket.DAYS_31_60
    assert res.effective_status == InvoiceStatus.DISPUTED
    assert res.routine_reminder_eligible is False


def test_decimal_minor_units_precision() -> None:
    """TC-18: Minor-unit conversion preserves exact Decimal arithmetic."""
    from datetime import date as dt

    from app.models.core import Invoice

    inv = Invoice(
        invoice_number="INV-DEC",
        amount_minor=123456,
        currency="USD",
        issue_date=dt(2026, 11, 1),
        due_date=dt(2026, 12, 1),
    )
    assert inv.amount_decimal == Decimal("1234.56")
