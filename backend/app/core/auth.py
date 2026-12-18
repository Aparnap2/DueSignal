"""Authentication, tenant isolation, and RBAC context dependencies."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.core import Tenant
from app.models.enums import UserRole

DEMO_TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000010")


@dataclass(frozen=True)
class RequestContext:
    """Validated tenant and actor context for the current request."""

    tenant_id: uuid.UUID
    user_id: uuid.UUID
    role: UserRole


def ensure_tenant_exists(
    db: Session, tenant_id: uuid.UUID, default_name: str = "Demo Agency"
) -> Tenant:
    """Fetch tenant by ID or create the demo tenant if in demo mode."""
    tenant = db.get(Tenant, tenant_id)
    if tenant is not None:
        return tenant
    settings = get_settings()
    if settings.auth_disabled_for_demo and tenant_id == DEMO_TENANT_ID:
        tenant = Tenant(id=DEMO_TENANT_ID, name=default_name)
        db.add(tenant)
        db.commit()
        db.refresh(tenant)
        return tenant
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")


def get_request_context(
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
    x_user_id: str | None = Header(default=None, alias="X-User-ID"),
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
) -> RequestContext:
    """Resolve and validate tenant ID and user role from headers or demo defaults."""
    settings = get_settings()

    if x_tenant_id is None:
        if not settings.auth_disabled_for_demo:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing X-Tenant-ID header",
            )
        tenant_id = DEMO_TENANT_ID
        ensure_tenant_exists(db, tenant_id)
    else:
        try:
            tenant_id = uuid.UUID(x_tenant_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-Tenant-ID UUID format",
            ) from exc
        ensure_tenant_exists(db, tenant_id)

    if x_user_id is None:
        user_id = DEMO_USER_ID
    else:
        try:
            user_id = uuid.UUID(x_user_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-User-ID UUID format",
            ) from exc

    raw_role = (x_user_role or UserRole.OPERATOR.value).lower()
    try:
        role = UserRole(raw_role)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Unsupported role: {raw_role}",
        ) from exc

    return RequestContext(tenant_id=tenant_id, user_id=user_id, role=role)


def require_roles(*allowed_roles: UserRole) -> Callable[[RequestContext], RequestContext]:
    """Dependency factory enforcing RBAC role membership."""

    def _checker(ctx: RequestContext = Depends(get_request_context)) -> RequestContext:
        if ctx.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role.value}' is not authorized for this action",
            )
        return ctx

    return _checker
