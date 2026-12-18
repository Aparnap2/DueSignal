"""Pydantic schemas for promises, disputes, follow-up tasks, drafts, and audit events."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import (
    DisputeCategory,
    DisputeStatus,
    DraftApprovalStatus,
    FollowUpTaskStatus,
    PromiseStatus,
)


class PromiseCreateRequest(BaseModel):
    """Request to create or confirm a payment promise."""

    invoice_id: uuid.UUID
    promised_date: date
    email_message_id: uuid.UUID | None = None
    promised_amount: Decimal | None = Field(default=None, gt=Decimal("0"))
    notes: str | None = None
    confirm: bool = True
    allow_past_date: bool = False


class PromiseResponse(BaseModel):
    """Payment promise representation."""

    id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str
    promised_date: date
    promised_amount: Decimal | None = None
    status: PromiseStatus
    is_past_due_promise: bool
    notes: str | None = None
    confirmed_at: datetime | None = None
    created_at: datetime


class DisputeCreateRequest(BaseModel):
    """Request to open an invoice dispute."""

    invoice_id: uuid.UUID
    category: DisputeCategory
    description: str = Field(min_length=3)
    email_message_id: uuid.UUID | None = None


class DisputeResolveRequest(BaseModel):
    """Request to resolve an open dispute."""

    resolution_notes: str = Field(min_length=3)


class DisputeResponse(BaseModel):
    """Dispute representation."""

    id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str
    category: DisputeCategory
    description: str
    status: DisputeStatus
    resolution_notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class FollowUpTaskItem(BaseModel):
    """Operational follow-up task item."""

    id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str
    action_type: str
    reason: str
    due_at: datetime
    status: FollowUpTaskStatus
    created_at: datetime


class DraftGenerateRequest(BaseModel):
    """Optional overrides when generating a follow-up email draft."""

    custom_notes: str | None = None


class DraftApproveRequest(BaseModel):
    """Optional edited subject/body when approving a draft."""

    subject: str | None = None
    body: str | None = None


class DraftRejectRequest(BaseModel):
    """Rejection reason for an email draft."""

    reason: str = Field(min_length=3)


class EmailDraftResponse(BaseModel):
    """Email draft representation with approval state."""

    id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str
    recipient_email: str
    subject: str
    body: str
    approval_status: DraftApprovalStatus
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    simulated_sent_at: datetime | None = None
    created_at: datetime


class AuditEventItem(BaseModel):
    """Append-only audit event representation."""

    id: uuid.UUID
    actor_id: uuid.UUID | None
    entity_type: str
    entity_id: str
    action: str
    metadata: dict[str, object]
    created_at: datetime
