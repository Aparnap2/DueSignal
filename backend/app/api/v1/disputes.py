"""Dispute management API endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import RequestContext, get_request_context, require_roles
from app.core.clock import Clock
from app.core.database import get_db
from app.core.dependencies import get_clock
from app.models.core import Dispute, Invoice
from app.models.enums import DisputeCategory, DisputeStatus, UserRole
from app.schemas.workflows import DisputeCreateRequest, DisputeResolveRequest, DisputeResponse
from app.services.disputes.service import create_dispute, resolve_dispute

router = APIRouter(prefix="/disputes", tags=["disputes"])


def _to_response(dispute: Dispute, invoice_number: str) -> DisputeResponse:
    return DisputeResponse(
        id=dispute.id,
        invoice_id=dispute.invoice_id,
        invoice_number=invoice_number,
        category=DisputeCategory(dispute.category),
        description=dispute.description,
        status=DisputeStatus(dispute.status),
        resolution_notes=dispute.resolution_notes,
        resolved_at=dispute.resolved_at,
        created_at=dispute.created_at,
    )


@router.get("", response_model=list[DisputeResponse])
def list_disputes(
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
) -> list[DisputeResponse]:
    """List tenant-scoped disputes."""
    rows = db.execute(
        select(Dispute, Invoice.invoice_number)
        .join(Invoice, Dispute.invoice_id == Invoice.id)
        .where(Dispute.tenant_id == ctx.tenant_id)
        .order_by(Dispute.created_at.desc())
    ).all()
    return [_to_response(d, inv_num) for d, inv_num in rows]


@router.post("", response_model=DisputeResponse)
def create_dispute_endpoint(
    payload: DisputeCreateRequest,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> DisputeResponse:
    """Open a dispute on an invoice, pausing routine reminders."""
    invoice = db.scalar(
        select(Invoice).where(
            Invoice.id == payload.invoice_id,
            Invoice.tenant_id == ctx.tenant_id,
        )
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    dispute = create_dispute(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        invoice=invoice,
        category=payload.category,
        description=payload.description,
        email_message_id=payload.email_message_id,
        clock=clock,
    )
    db.commit()
    db.refresh(dispute)
    return _to_response(dispute, invoice.invoice_number)


@router.post("/{dispute_id}/resolve", response_model=DisputeResponse)
def resolve_dispute_endpoint(
    dispute_id: uuid.UUID,
    payload: DisputeResolveRequest,
    ctx: RequestContext = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> DisputeResponse:
    """Resolve an open dispute and recalculate invoice eligibility."""
    dispute = db.scalar(
        select(Dispute).where(
            Dispute.id == dispute_id,
            Dispute.tenant_id == ctx.tenant_id,
        )
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    invoice = db.get(Invoice, dispute.invoice_id)
    assert invoice is not None

    resolve_dispute(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        dispute=dispute,
        invoice=invoice,
        resolution_notes=payload.resolution_notes,
        clock=clock,
    )
    db.commit()
    db.refresh(dispute)
    return _to_response(dispute, invoice.invoice_number)
