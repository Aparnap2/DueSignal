"""Deterministic invoice matching service (never auto-confirms on sender alone)."""

import re
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import EmailMessage, Invoice, InvoiceEmailLink
from app.services.audit.service import record_audit_event

_INV_REF_RE = re.compile(r"\b(INV-\d{3,10})\b", re.IGNORECASE)


@dataclass(frozen=True)
class MatchOutcome:
    """Result of attempting to match an email to a tenant invoice."""

    matched_invoice: Invoice | None
    match_status: str  # MATCHED | AMBIGUOUS | UNMATCHED


def match_email_to_invoice(
    db: Session,
    *,
    email: EmailMessage,
    extracted_reference: str | None = None,
    requires_human_review: bool = False,
) -> MatchOutcome:
    """Match an email to an invoice using explicit invoice identifiers.

    Rules:
    - Conflicting invoice identifiers -> AMBIGUOUS, route to PENDING_REVIEW.
    - No invoice identifier -> UNMATCHED (even if sender matches a customer), PENDING_REVIEW.
    - Single exact invoice identifier in tenant -> create link with EXACT_INVOICE_REF.
    """
    raw_refs = _INV_REF_RE.findall(f"{email.subject} {email.body}")
    unique_refs = list(dict.fromkeys(r.upper() for r in raw_refs))
    if extracted_reference and extracted_reference.upper() not in unique_refs:
        unique_refs.append(extracted_reference.upper())

    if len(unique_refs) > 1:
        email.review_status = "PENDING_REVIEW"
        return MatchOutcome(matched_invoice=None, match_status="AMBIGUOUS")

    if len(unique_refs) == 0:
        email.review_status = "PENDING_REVIEW"
        return MatchOutcome(matched_invoice=None, match_status="UNMATCHED")

    ref = unique_refs[0]
    invoice = db.scalar(
        select(Invoice).where(
            Invoice.tenant_id == email.tenant_id,
            Invoice.invoice_number == ref,
        )
    )
    if invoice is None:
        email.review_status = "PENDING_REVIEW"
        return MatchOutcome(matched_invoice=None, match_status="UNMATCHED")

    existing_link = db.scalar(
        select(InvoiceEmailLink).where(
            InvoiceEmailLink.invoice_id == invoice.id,
            InvoiceEmailLink.email_message_id == email.id,
        )
    )
    if existing_link is None:
        db.add(
            InvoiceEmailLink(
                tenant_id=email.tenant_id,
                invoice_id=invoice.id,
                email_message_id=email.id,
                match_method="EXACT_INVOICE_REF",
                confidence=Decimal("0.9500"),
                confirmed_by_human=False,
            )
        )

    email.review_status = "PENDING_REVIEW" if requires_human_review else "MATCHED"
    return MatchOutcome(matched_invoice=invoice, match_status="MATCHED")


def manually_match_email(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID,
    email: EmailMessage,
    invoice: Invoice,
) -> InvoiceEmailLink:
    """Explicitly link an email to an invoice by a human operator with audit logging."""
    existing = db.scalar(
        select(InvoiceEmailLink).where(
            InvoiceEmailLink.invoice_id == invoice.id,
            InvoiceEmailLink.email_message_id == email.id,
        )
    )
    if existing is None:
        link = InvoiceEmailLink(
            tenant_id=tenant_id,
            invoice_id=invoice.id,
            email_message_id=email.id,
            match_method="MANUAL",
            confidence=Decimal("1.0000"),
            confirmed_by_human=True,
        )
        db.add(link)
    else:
        existing.match_method = "MANUAL"
        existing.confidence = Decimal("1.0000")
        existing.confirmed_by_human = True
        link = existing

    email.review_status = "MATCHED"

    record_audit_event(
        db,
        tenant_id=tenant_id,
        actor_id=actor_id,
        entity_type="email_message",
        entity_id=str(email.id),
        action="email.manually_matched",
        metadata={
            "invoice_id": str(invoice.id),
            "invoice_number": invoice.invoice_number,
        },
    )
    return link
