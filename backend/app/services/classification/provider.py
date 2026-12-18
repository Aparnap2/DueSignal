"""LLM provider abstraction for bounded email classification and draft generation."""

import json
import re
from typing import Protocol


class LLMClassifierProvider(Protocol):
    """Provider interface returning raw JSON string for schema validation."""

    model_version: str

    def classify_email(self, *, sender: str, subject: str, body: str) -> str:
        """Classify an email and return a JSON string matching ClassificationOutput."""
        ...


_INV_PATTERN = re.compile(r"\b(INV-\d{3,10})\b", re.IGNORECASE)
_ISO_DATE_PATTERN = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_AMOUNT_PATTERN = re.compile(r"\$\s?([0-9][0-9,]*(?:\.[0-9]{2})?)")


class DeterministicMockClassifierProvider:
    """Deterministic offline classifier for synthetic fixtures, tests, and local demos."""

    model_version = "mock-deterministic-v1"

    def classify_email(self, *, sender: str, subject: str, body: str) -> str:
        """Produce deterministic structured classification JSON from email content."""
        combined = f"{subject}\n{body}".lower()
        inv_matches = list(
            dict.fromkeys(m.upper() for m in _INV_PATTERN.findall(f"{subject} {body}"))
        )
        invoice_ref = inv_matches[0] if len(inv_matches) == 1 else None

        date_match = _ISO_DATE_PATTERN.search(body)
        payment_date = date_match.group(1) if date_match else None

        amt_match = _AMOUNT_PATTERN.search(body)
        amount_mentioned = amt_match.group(1).replace(",", "") if amt_match else None

        first_line = body.strip().splitlines()[0][:180] if body.strip() else subject[:180]

        if any(
            k in combined for k in ("dispute", "incorrect amount", "overcharged", "wrong amount")
        ):
            category = "AMOUNT_DISPUTE"
            confidence = "0.92"
            requires_review = True
        elif any(
            k in combined
            for k in (
                "never received",
                "didn't receive",
                "did not receive",
                "resend invoice",
                "missing invoice",
            )
        ):
            category = "INVOICE_NOT_RECEIVED"
            confidence = "0.91"
            requires_review = len(inv_matches) != 1
        elif any(
            k in combined for k in ("po number", "purchase order", "need a po", "po required")
        ):
            category = "PO_REQUEST"
            confidence = "0.90"
            requires_review = True
        elif any(
            k in combined for k in ("partial payment", "paid half", "sent part", "installment")
        ):
            category = "PARTIAL_PAYMENT"
            confidence = "0.89"
            requires_review = True
        elif any(
            k in combined
            for k in ("already paid", "payment sent", "ach sent", "wire sent", "remitted")
        ):
            category = "PAYMENT_REPORTED"
            confidence = "0.90"
            requires_review = True
        elif any(
            k in combined
            for k in ("expect to pay", "will pay", "scheduled payment", "promise", "pay on ")
        ):
            category = "PROMISE_TO_PAY"
            confidence = "0.93"
            requires_review = payment_date is None or len(inv_matches) != 1
        elif any(k in combined for k in ("status of", "confirm receipt", "did you receive")):
            category = "PAYMENT_STATUS_QUERY"
            confidence = "0.86"
            requires_review = len(inv_matches) != 1
        elif any(k in combined for k in ("maybe", "not sure", "checking with", "looking into it")):
            category = "UNCERTAIN"
            confidence = "0.45"
            requires_review = True
        else:
            category = "OTHER"
            confidence = "0.60"
            requires_review = True

        if len(inv_matches) != 1:
            requires_review = True

        payload = {
            "category": category,
            "confidence": confidence,
            "invoice_reference": invoice_ref,
            "payment_date": payment_date,
            "amount_mentioned": amount_mentioned,
            "currency": "USD" if amount_mentioned else None,
            "evidence": [first_line] if first_line else [],
            "requires_human_review": requires_review,
        }
        return json.dumps(payload)
