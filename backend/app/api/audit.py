"""Audit trail endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import paginate, require_permission
from app.core.database import get_db
from app.db.models import AuditLog

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit(
    action: str = "", username: str = "", resource: str = "", search: str = "",
    severity: str = "", page: int = 1, page_size: int = 25,
    _: object = Depends(require_permission("audit.view")), db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    if username:
        q = q.filter(AuditLog.username == username)
    if resource:
        q = q.filter(AuditLog.resource == resource)
    if severity:
        q = q.filter(AuditLog.severity == severity)
    if search:
        q = q.filter(or_(AuditLog.action.ilike(f"%{search}%"),
                         AuditLog.details.cast(str).ilike(f"%{search}%")))
    items, meta = paginate(q, page, page_size, AuditLog.created_at.desc())
    return {"items": [
        {"id": e.id, "user_id": e.user_id, "username": e.username, "action": e.action,
         "resource": e.resource, "resource_id": e.resource_id, "details": e.details,
         "ip": e.ip, "severity": e.severity,
         "created_at": e.created_at.isoformat() if e.created_at else None}
        for e in items
    ], "meta": meta}


@router.get("/stats")
def audit_stats(_: object = Depends(require_permission("audit.view")), db: Session = Depends(get_db)):
    from collections import Counter

    by_action = Counter(a for (a,) in db.query(AuditLog.action).all())
    by_user = Counter(u for (u,) in db.query(AuditLog.username).all())
    total = db.query(AuditLog).count()
    return {
        "total": total,
        "by_action": [{"name": k, "value": v} for k, v in by_action.most_common(12)],
        "by_user": [{"name": k, "value": v} for k, v in by_user.most_common(10)],
        "last_24h": sum(1 for e in db.query(AuditLog).filter(
            AuditLog.created_at >= _hours_ago(24)).all()),
    }


def _hours_ago(hours: int):
    from datetime import datetime, timedelta, timezone

    return datetime.now(timezone.utc) - timedelta(hours=hours)
