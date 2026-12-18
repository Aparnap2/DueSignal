"""Email delivery adapter interface and simulated V1 implementation."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from fastapi import HTTPException, status

from app.core.clock import Clock
from app.models.core import EmailDraft
from app.models.enums import DraftApprovalStatus


@dataclass(frozen=True)
class DeliveryReceipt:
    """Result of delivering an approved email draft."""

    provider: str
    recipient_email: str
    delivered_at: datetime
    simulated: bool


class EmailDeliveryAdapter(Protocol):
    """Transport interface so a real Gmail adapter can be added in Phase 6."""

    def deliver(self, *, draft: EmailDraft, clock: Clock) -> DeliveryReceipt:
        """Deliver an approved email draft."""
        ...


class SimulatedEmailDeliveryAdapter:
    """V1 simulated delivery adapter that never sends real outbound emails."""

    def deliver(self, *, draft: EmailDraft, clock: Clock) -> DeliveryReceipt:
        """Simulate sending an approved draft; reject unapproved, rejected, or already-sent."""
        if draft.approval_status == DraftApprovalStatus.SENT_SIMULATED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Draft has already been simulated as sent",
            )
        if draft.approval_status != DraftApprovalStatus.APPROVED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Draft cannot be sent in status '{draft.approval_status}'",
            )

        now_utc = clock.now_utc()
        draft.approval_status = DraftApprovalStatus.SENT_SIMULATED.value
        draft.simulated_sent_at = now_utc

        return DeliveryReceipt(
            provider="simulated",
            recipient_email=draft.recipient_email,
            delivered_at=now_utc,
            simulated=True,
        )
