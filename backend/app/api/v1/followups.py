"""Follow-up tasks, draft generation, human approval, and simulated delivery endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.auth import RequestContext, get_request_context, require_roles
from app.core.clock import Clock
from app.core.database import get_db
from app.core.dependencies import get_clock
from app.models.core import EmailDraft, FollowUpTask, Invoice
from app.models.enums import DraftApprovalStatus, FollowUpTaskStatus, UserRole
from app.schemas.workflows import (
    DraftApproveRequest,
    DraftGenerateRequest,
    DraftRejectRequest,
    EmailDraftResponse,
    FollowUpTaskItem,
)
from app.services.audit.service import record_audit_event
from app.services.followups.delivery import SimulatedEmailDeliveryAdapter
from app.services.followups.drafts import generate_follow_up_draft

router = APIRouter(tags=["followups"])


def _draft_to_response(draft: EmailDraft, invoice_number: str) -> EmailDraftResponse:
    return EmailDraftResponse(
        id=draft.id,
        invoice_id=draft.invoice_id,
        invoice_number=invoice_number,
        recipient_email=draft.recipient_email,
        subject=draft.subject,
        body=draft.body,
        approval_status=DraftApprovalStatus(draft.approval_status),
        approved_at=draft.approved_at,
        rejection_reason=draft.rejection_reason,
        simulated_sent_at=draft.simulated_sent_at,
        created_at=draft.created_at,
    )


@router.get("/followups/tasks", response_model=list[FollowUpTaskItem])
def list_follow_up_tasks(
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
) -> list[FollowUpTaskItem]:
    """List tenant-scoped follow-up tasks."""
    rows = db.execute(
        select(FollowUpTask, Invoice.invoice_number)
        .join(Invoice, FollowUpTask.invoice_id == Invoice.id)
        .where(FollowUpTask.tenant_id == ctx.tenant_id)
        .order_by(FollowUpTask.due_at.asc())
    ).all()
    return [
        FollowUpTaskItem(
            id=t.id,
            invoice_id=t.invoice_id,
            invoice_number=inv_num,
            action_type=t.action_type,
            reason=t.reason,
            due_at=t.due_at,
            status=FollowUpTaskStatus(t.status),
            created_at=t.created_at,
        )
        for t, inv_num in rows
    ]


@router.get("/drafts", response_model=list[EmailDraftResponse])
def list_drafts(
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
) -> list[EmailDraftResponse]:
    """List tenant-scoped follow-up email drafts."""
    rows = db.execute(
        select(EmailDraft, Invoice.invoice_number)
        .join(Invoice, EmailDraft.invoice_id == Invoice.id)
        .where(EmailDraft.tenant_id == ctx.tenant_id)
        .order_by(EmailDraft.created_at.desc())
    ).all()
    return [_draft_to_response(d, inv_num) for d, inv_num in rows]


@router.post("/followups/{invoice_id}/draft", response_model=EmailDraftResponse)
def generate_draft_endpoint(
    invoice_id: uuid.UUID,
    payload: DraftGenerateRequest | None = None,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> EmailDraftResponse:
    """Generate a follow-up draft for an eligible invoice."""
    invoice = db.scalar(
        select(Invoice)
        .options(joinedload(Invoice.customer))
        .where(Invoice.id == invoice_id, Invoice.tenant_id == ctx.tenant_id)
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    draft = generate_follow_up_draft(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        invoice=invoice,
        customer=invoice.customer,
        custom_notes=payload.custom_notes if payload else None,
        clock=clock,
    )
    db.commit()
    db.refresh(draft)
    return _draft_to_response(draft, invoice.invoice_number)


@router.post("/drafts/{draft_id}/approve", response_model=EmailDraftResponse)
def approve_draft_endpoint(
    draft_id: uuid.UUID,
    payload: DraftApproveRequest | None = None,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> EmailDraftResponse:
    """Approve a pending email draft (optionally saving operator edits)."""
    draft = db.scalar(
        select(EmailDraft).where(
            EmailDraft.id == draft_id,
            EmailDraft.tenant_id == ctx.tenant_id,
        )
    )
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")

    if draft.approval_status != DraftApprovalStatus.PENDING_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve draft in status '{draft.approval_status}'",
        )

    if payload and payload.subject is not None:
        draft.subject = payload.subject.strip()
    if payload and payload.body is not None:
        draft.body = payload.body

    now_utc = clock.now_utc()
    draft.approval_status = DraftApprovalStatus.APPROVED.value
    draft.approved_by_id = ctx.user_id
    draft.approved_at = now_utc

    invoice = db.get(Invoice, draft.invoice_id)
    assert invoice is not None

    record_audit_event(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        entity_type="email_draft",
        entity_id=str(draft.id),
        action="draft.approved",
        metadata={"invoice_id": str(invoice.id), "invoice_number": invoice.invoice_number},
        created_at=now_utc,
    )
    db.commit()
    db.refresh(draft)
    return _draft_to_response(draft, invoice.invoice_number)


@router.post("/drafts/{draft_id}/reject", response_model=EmailDraftResponse)
def reject_draft_endpoint(
    draft_id: uuid.UUID,
    payload: DraftRejectRequest,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> EmailDraftResponse:
    """Reject a pending email draft with an audit reason."""
    draft = db.scalar(
        select(EmailDraft).where(
            EmailDraft.id == draft_id,
            EmailDraft.tenant_id == ctx.tenant_id,
        )
    )
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")

    if draft.approval_status != DraftApprovalStatus.PENDING_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject draft in status '{draft.approval_status}'",
        )

    now_utc = clock.now_utc()
    draft.approval_status = DraftApprovalStatus.REJECTED.value
    draft.rejection_reason = payload.reason

    invoice = db.get(Invoice, draft.invoice_id)
    assert invoice is not None

    record_audit_event(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        entity_type="email_draft",
        entity_id=str(draft.id),
        action="draft.rejected",
        metadata={"invoice_id": str(invoice.id), "reason": payload.reason},
        created_at=now_utc,
    )
    db.commit()
    db.refresh(draft)
    return _draft_to_response(draft, invoice.invoice_number)


@router.post("/drafts/{draft_id}/simulate-send", response_model=EmailDraftResponse)
def simulate_send_endpoint(
    draft_id: uuid.UUID,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> EmailDraftResponse:
    """Simulate delivery of an explicitly approved email draft."""
    draft = db.scalar(
        select(EmailDraft).where(
            EmailDraft.id == draft_id,
            EmailDraft.tenant_id == ctx.tenant_id,
        )
    )
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")

    adapter = SimulatedEmailDeliveryAdapter()
    receipt = adapter.deliver(draft=draft, clock=clock)

    invoice = db.get(Invoice, draft.invoice_id)
    assert invoice is not None

    record_audit_event(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        entity_type="email_draft",
        entity_id=str(draft.id),
        action="draft.simulated_sent",
        metadata={
            "invoice_id": str(invoice.id),
            "recipient_email": receipt.recipient_email,
            "provider": receipt.provider,
        },
        created_at=receipt.delivered_at,
    )
    db.commit()
    db.refresh(draft)
    return _draft_to_response(draft, invoice.invoice_number)
