"""Domain enums for DueSignal."""

from enum import StrEnum


class UserRole(StrEnum):
    """Role-based access control roles."""

    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class InvoiceStatus(StrEnum):
    """Authoritative invoice payment/workflow statuses."""

    OPEN = "OPEN"
    OVERDUE = "OVERDUE"
    PAID = "PAID"
    DISPUTED = "DISPUTED"
    CLOSED = "CLOSED"


class AgingBucket(StrEnum):
    """Deterministic aging buckets."""

    CURRENT = "CURRENT"
    DAYS_1_30 = "1_30"
    DAYS_31_60 = "31_60"
    DAYS_61_90 = "61_90"
    DAYS_90_PLUS = "90_PLUS"
    PAID_OR_CLOSED = "PAID_OR_CLOSED"


class EmailCategory(StrEnum):
    """Bounded email classification categories."""

    PAYMENT_REPORTED = "PAYMENT_REPORTED"
    PROMISE_TO_PAY = "PROMISE_TO_PAY"
    INVOICE_NOT_RECEIVED = "INVOICE_NOT_RECEIVED"
    PO_REQUEST = "PO_REQUEST"
    AMOUNT_DISPUTE = "AMOUNT_DISPUTE"
    PARTIAL_PAYMENT = "PARTIAL_PAYMENT"
    PAYMENT_STATUS_QUERY = "PAYMENT_STATUS_QUERY"
    OTHER = "OTHER"
    UNCERTAIN = "UNCERTAIN"


class PromiseStatus(StrEnum):
    """Payment promise lifecycle statuses."""

    UNCONFIRMED = "UNCONFIRMED"
    CONFIRMED = "CONFIRMED"
    VERIFIED_PAID = "VERIFIED_PAID"
    BROKEN = "BROKEN"
    CANCELLED = "CANCELLED"


class DisputeCategory(StrEnum):
    """Dispute categories."""

    AMOUNT_MISMATCH = "AMOUNT_MISMATCH"
    MISSING_DOCUMENT = "MISSING_DOCUMENT"
    PO_REQUIRED = "PO_REQUIRED"
    SERVICE_ISSUE = "SERVICE_ISSUE"
    OTHER = "OTHER"


class DisputeStatus(StrEnum):
    """Dispute lifecycle statuses."""

    OPEN = "OPEN"
    IN_REVIEW = "IN_REVIEW"
    RESOLVED = "RESOLVED"


class FollowUpTaskStatus(StrEnum):
    """Follow-up task statuses."""

    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class DraftApprovalStatus(StrEnum):
    """Follow-up email draft approval states."""

    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SENT_SIMULATED = "SENT_SIMULATED"
