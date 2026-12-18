"""Email ingestion, classification, matching, and manual review queue endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import RequestContext, get_request_context, require_roles
from app.core.database import get_db
from app.models.core import Classification, EmailMessage, Invoice, InvoiceEmailLink
from app.models.enums import EmailCategory, UserRole
from app.schemas.emails import (
    ClassificationOutput,
    EmailClassificationResponse,
    EmailIngestRequest,
    EmailIngestResponse,
    EmailManualMatchRequest,
    EmailManualMatchResponse,
    EmailReviewItem,
    EmailReviewQueueResponse,
)
from app.services.audit.service import record_audit_event
from app.services.classification.service import classify_email_message
from app.services.matching.service import manually_match_email, match_email_to_invoice

router = APIRouter(prefix="/emails", tags=["emails"])


@router.post("/ingest", response_model=EmailIngestResponse)
def ingest_email(
    payload: EmailIngestRequest,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
) -> EmailIngestResponse:
    """Idempotently ingest a customer email message scoped to the tenant."""
    existing = db.scalar(
        select(EmailMessage).where(
            EmailMessage.tenant_id == ctx.tenant_id,
            EmailMessage.provider_message_id == payload.provider_message_id,
        )
    )
    if existing is not None:
        return EmailIngestResponse(
            id=existing.id,
            provider_message_id=existing.provider_message_id,
            deduplicated=True,
            review_status=existing.review_status,
        )

    email = EmailMessage(
        tenant_id=ctx.tenant_id,
        provider_message_id=payload.provider_message_id,
        sender=payload.sender.lower().strip(),
        subject=payload.subject.strip(),
        body=payload.body,
        received_at=payload.received_at,
        review_status="PENDING_REVIEW",
    )
    db.add(email)
    db.flush()

    record_audit_event(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        entity_type="email_message",
        entity_id=str(email.id),
        action="email.ingested",
        metadata={"provider_message_id": email.provider_message_id, "sender": email.sender},
    )
    db.commit()

    return EmailIngestResponse(
        id=email.id,
        provider_message_id=email.provider_message_id,
        deduplicated=False,
        review_status=email.review_status,
    )


@router.get("/review-queue", response_model=EmailReviewQueueResponse)
def get_review_queue(
    include_matched: bool = Query(default=False),
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
) -> EmailReviewQueueResponse:
    """Return emails awaiting manual review (unmatched, ambiguous, or uncertain)."""
    stmt = (
        select(EmailMessage)
        .where(EmailMessage.tenant_id == ctx.tenant_id)
        .order_by(EmailMessage.received_at.desc())
    )
    if not include_matched:
        stmt = stmt.where(EmailMessage.review_status == "PENDING_REVIEW")

    emails = list(db.scalars(stmt).all())
    items: list[EmailReviewItem] = []

    for email in emails:
        latest_cls = db.scalar(
            select(Classification)
            .where(
                Classification.tenant_id == ctx.tenant_id,
                Classification.email_message_id == email.id,
            )
            .order_by(Classification.created_at.desc())
        )
        cls_out = (
            ClassificationOutput(
                category=EmailCategory(latest_cls.category),
                confidence=latest_cls.confidence,
                invoice_reference=latest_cls.invoice_reference,
                payment_date=latest_cls.payment_date,
                amount_mentioned=latest_cls.amount_mentioned,
                currency=latest_cls.currency,
                evidence=list(latest_cls.evidence or []),
                requires_human_review=latest_cls.requires_human_review,
            )
            if latest_cls is not None
            else None
        )

        link = db.scalar(
            select(InvoiceEmailLink).where(
                InvoiceEmailLink.tenant_id == ctx.tenant_id,
                InvoiceEmailLink.email_message_id == email.id,
            )
        )
        linked_inv = db.get(Invoice, link.invoice_id) if link is not None else None

        items.append(
            EmailReviewItem(
                id=email.id,
                provider_message_id=email.provider_message_id,
                sender=email.sender,
                subject=email.subject,
                body=email.body,
                received_at=email.received_at,
                review_status=email.review_status,
                classification=cls_out,
                linked_invoice_id=linked_inv.id if linked_inv else None,
                linked_invoice_number=linked_inv.invoice_number if linked_inv else None,
            )
        )

    return EmailReviewQueueResponse(items=items, total=len(items))


@router.post("/{email_id}/classify", response_model=EmailClassificationResponse)
def classify_email_endpoint(
    email_id: uuid.UUID,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
) -> EmailClassificationResponse:
    """Classify an ingested email and attempt deterministic invoice matching."""
    email = db.scalar(
        select(EmailMessage).where(
            EmailMessage.id == email_id,
            EmailMessage.tenant_id == ctx.tenant_id,
        )
    )
    if email is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found")

    cls_output, validation_error = classify_email_message(db, email=email, actor_id=ctx.user_id)
    match_outcome = match_email_to_invoice(
        db,
        email=email,
        extracted_reference=cls_output.invoice_reference,
        requires_human_review=cls_output.requires_human_review,
    )
    db.commit()

    return EmailClassificationResponse(
        email_id=email.id,
        classification=cls_output,
        validation_error=validation_error,
        matched_invoice_id=match_outcome.matched_invoice.id
        if match_outcome.matched_invoice
        else None,
        matched_invoice_number=(
            match_outcome.matched_invoice.invoice_number if match_outcome.matched_invoice else None
        ),
        match_status=match_outcome.match_status,
        review_status=email.review_status,
    )


@router.post("/{email_id}/match", response_model=EmailManualMatchResponse)
def manual_match_endpoint(
    email_id: uuid.UUID,
    payload: EmailManualMatchRequest,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
) -> EmailManualMatchResponse:
    """Manually link an email to a tenant-owned invoice."""
    email = db.scalar(
        select(EmailMessage).where(
            EmailMessage.id == email_id,
            EmailMessage.tenant_id == ctx.tenant_id,
        )
    )
    if email is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found")

    invoice = db.scalar(
        select(Invoice).where(
            Invoice.id == payload.invoice_id,
            Invoice.tenant_id == ctx.tenant_id,
        )
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    link = manually_match_email(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        email=email,
        invoice=invoice,
    )
    db.commit()

    return EmailManualMatchResponse(
        email_id=email.id,
        invoice_id=invoice.id,
        invoice_number=invoice.invoice_number,
        match_method=link.match_method,
        confirmed_by_human=link.confirmed_by_human,
        review_status=email.review_status,
    )
