"""Pydantic schemas for invoices, CSV imports, and dashboard summary."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.enums import AgingBucket, InvoiceStatus


class ImportRowError(BaseModel):
    """Row-level CSV validation error."""

    row_number: int
    invoice_number: str | None = None
    error: str


class InvoiceImportResponse(BaseModel):
    """Result summary for a CSV invoice import."""

    batch_id: uuid.UUID
    filename: str
    total_rows: int
    imported_count: int
    skipped_duplicate_count: int
    error_count: int
    errors: list[ImportRowError]


class CustomerSummary(BaseModel):
    """Compact customer representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    external_ref: str | None


class InvoiceListItem(BaseModel):
    """Invoice row returned in list and search endpoints."""

    id: uuid.UUID
    invoice_number: str
    customer_id: uuid.UUID
    customer_name: str
    customer_email: str
    amount: Decimal
    currency: str
    issue_date: date
    due_date: date
    status: InvoiceStatus
    effective_status: InvoiceStatus
    overdue_days: int
    aging_bucket: AgingBucket
    routine_reminder_eligible: bool


class InvoiceListResponse(BaseModel):
    """Paginated invoice list response."""

    items: list[InvoiceListItem]
    total: int
    limit: int
    offset: int


class InvoiceDetailResponse(InvoiceListItem):
    """Detailed invoice view including linked emails, promises, disputes, and tasks."""

    created_at: datetime
    updated_at: datetime
    linked_emails: list[dict[str, object]] = []
    promises: list[dict[str, object]] = []
    disputes: list[dict[str, object]] = []
    follow_up_tasks: list[dict[str, object]] = []
    drafts: list[dict[str, object]] = []


class AgingBucketSummary(BaseModel):
    """Count and total decimal amount for a single aging bucket."""

    bucket: AgingBucket
    count: int
    total_amount: Decimal


class DashboardSummaryResponse(BaseModel):
    """Operational summary metrics for the overview dashboard."""

    business_date: date
    total_invoices: int
    total_outstanding_amount: Decimal
    total_overdue_amount: Decimal
    overdue_invoice_count: int
    disputed_invoice_count: int
    open_promises_count: int
    pending_email_review_count: int
    pending_tasks_count: int
    pending_draft_approvals_count: int
    aging_buckets: list[AgingBucketSummary]
