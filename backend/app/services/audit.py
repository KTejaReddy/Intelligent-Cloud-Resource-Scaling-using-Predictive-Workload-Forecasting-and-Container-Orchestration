"""Audit trail helper used across all mutating operations."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.events import publish
from app.db.models import AuditLog, User


def record(
    db: Session,
    user: User | None,
    action: str,
    resource: str,
    resource_id: str | int | None = None,
    details: dict | None = None,
    ip: str | None = None,
    severity: str = "info",
    commit: bool = True,
) -> AuditLog:
    entry = AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        action=action,
        resource=resource,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details or {},
        ip=ip,
        severity=severity,
    )
    db.add(entry)
    if commit:
        db.commit()
    try:
        from app.core.events import get_background_loop

        get_background_loop().create_task(
            publish("audit", {"action": action, "resource": resource, "username": entry.username})
        )
    except Exception:
        pass
    return entry
