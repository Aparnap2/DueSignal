"""Email classification service with strict schema and business-rule validation."""

import json
import uuid
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models.core import Classification, EmailMessage
from app.models.enums import EmailCategory
from app.schemas.emails import ClassificationOutput
from app.services.audit.service import record_audit_event
from app.services.classification.provider import (
    DeterministicMockClassifierProvider,
    LLMClassifierProvider,
)

CONFIDENCE_REVIEW_THRESHOLD = Decimal("0.80")


def classify_email_message(
    db: Session,
    *,
    email: EmailMessage,
    actor_id: uuid.UUID | None,
    provider: LLMClassifierProvider | None = None,
) -> tuple[ClassificationOutput, str | None]:
    """Classify an email message, validate schema + rules, and persist Classification.

    Never updates Invoice.status. Any JSON/schema error safely falls back to UNCERTAIN
    with requires_human_review=True.
    """
    active_provider = provider or DeterministicMockClassifierProvider()
    raw_json = active_provider.classify_email(
        sender=email.sender,
        subject=email.subject,
        body=email.body,
    )

    validation_error: str | None = None
    try:
        parsed = json.loads(raw_json)
        if not isinstance(parsed, dict):
            raise ValueError("Classifier output must be a JSON object")
        output = ClassificationOutput.model_validate(parsed)
    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        validation_error = str(exc)
        output = ClassificationOutput(
            category=EmailCategory.UNCERTAIN,
            confidence=Decimal("0.00"),
            invoice_reference=None,
            payment_date=None,
            amount_mentioned=None,
            currency=None,
            evidence=[f"Validation failure: {validation_error[:200]}"],
            requires_human_review=True,
        )

    # Deterministic business-rule guardrails on AI output
    requires_review = output.requires_human_review
    if output.category == EmailCategory.UNCERTAIN:
        requires_review = True
    if output.confidence < CONFIDENCE_REVIEW_THRESHOLD:
        requires_review = True
    if output.payment_date is not None and output.payment_date.isoformat() not in email.body:
        # Unsupported/ungrounded date cannot be trusted without human review
        requires_review = True

    validated_output = output.model_copy(update={"requires_human_review": requires_review})

    record = Classification(
        tenant_id=email.tenant_id,
        email_message_id=email.id,
        category=validated_output.category.value,
        confidence=validated_output.confidence,
        invoice_reference=validated_output.invoice_reference,
        payment_date=validated_output.payment_date,
        amount_mentioned=validated_output.amount_mentioned,
        currency=validated_output.currency,
        evidence=validated_output.evidence,
        requires_human_review=validated_output.requires_human_review,
        model_version=active_provider.model_version,
    )
    db.add(record)

    if validated_output.requires_human_review:
        email.review_status = "PENDING_REVIEW"

    record_audit_event(
        db,
        tenant_id=email.tenant_id,
        actor_id=actor_id,
        entity_type="email_message",
        entity_id=str(email.id),
        action="email.classified",
        metadata={
            "category": validated_output.category.value,
            "confidence": str(validated_output.confidence),
            "requires_human_review": validated_output.requires_human_review,
            "validation_error": validation_error,
            "model_version": active_provider.model_version,
        },
    )
    return validated_output, validation_error
