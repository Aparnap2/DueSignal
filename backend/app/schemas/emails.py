"""Pydantic schemas for email ingestion, classification, and invoice matching."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import EmailCategory


class EmailIngestRequest(BaseModel):
    """Payload for ingesting a synthetic or adapter-supplied customer email."""

    provider_message_id: str = Field(min_length=1, max_length=255)
    sender: str = Field(min_length=3, max_length=320)
    subject: str = Field(min_length=1, max_length=500)
    body: str = Field(min_length=1)
    received_at: datetime


class EmailIngestResponse(BaseModel):
    """Result of idempotent email ingestion."""

    id: uuid.UUID
    provider_message_id: str
    deduplicated: bool
    review_status: str


class ClassificationOutput(BaseModel):
    """Strict structured output contract for email classification."""

    category: EmailCategory
    confidence: Decimal = Field(ge=Decimal("0"), le=Decimal("1"))
    invoice_reference: str | None = None
    payment_date: date | None = None
    amount_mentioned: Decimal | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    evidence: list[str] = Field(default_factory=list)
    requires_human_review: bool = True

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, v: str | None) -> str | None:
        """Normalize currency code to uppercase."""
        return v.upper() if v is not None else None


class EmailClassificationResponse(BaseModel):
    """API response after classifying and attempting to match an email."""

    email_id: uuid.UUID
    classification: ClassificationOutput
    validation_error: str | None = None
    matched_invoice_id: uuid.UUID | None = None
    matched_invoice_number: str | None = None
    match_status: str
    review_status: str


class EmailManualMatchRequest(BaseModel):
    """Request to manually link an email to a specific invoice."""

    invoice_id: uuid.UUID


class EmailManualMatchResponse(BaseModel):
    """Response after manually linking an email to an invoice."""

    email_id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str
    match_method: str
    confirmed_by_human: bool
    review_status: str


class EmailReviewItem(BaseModel):
    """Item in the manual email review queue."""

    id: uuid.UUID
    provider_message_id: str
    sender: str
    subject: str
    body: str
    received_at: datetime
    review_status: str
    classification: ClassificationOutput | None = None
    linked_invoice_id: uuid.UUID | None = None
    linked_invoice_number: str | None = None


class EmailReviewQueueResponse(BaseModel):
    """Paginated manual review queue response."""

    items: list[EmailReviewItem]
    total: int
