"""Append-only audit event service."""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.core import AuditEvent, utc_now


def record_audit_event(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    entity_type: str,
    entity_id: str,
    action: str,
    metadata: dict[str, object] | None = None,
    created_at: datetime | None = None,
) -> AuditEvent:
    """Append an immutable audit event to the current database session."""
    event = AuditEvent(
        tenant_id=tenant_id,
        actor_id=actor_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        metadata_json=metadata or {},
        created_at=created_at or utc_now(),
    )
    db.add(event)
    return event
