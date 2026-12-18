"""Read-only append-only audit event history endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import RequestContext, get_request_context
from app.core.database import get_db
from app.models.core import AuditEvent
from app.schemas.workflows import AuditEventItem

router = APIRouter(prefix="/audit-events", tags=["audit"])


@router.get("", response_model=list[AuditEventItem])
def list_audit_events(
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    ctx: RequestContext = Depends(get_request_context),
    db: Session = Depends(get_db),
) -> list[AuditEventItem]:
    """List tenant-scoped append-only audit events in reverse chronological order."""
    stmt = (
        select(AuditEvent)
        .where(AuditEvent.tenant_id == ctx.tenant_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
    )
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)

    events = list(db.scalars(stmt).all())
    return [
        AuditEventItem(
            id=e.id,
            actor_id=e.actor_id,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            action=e.action,
            metadata=dict(e.metadata_json or {}),
            created_at=e.created_at,
        )
        for e in events
    ]
