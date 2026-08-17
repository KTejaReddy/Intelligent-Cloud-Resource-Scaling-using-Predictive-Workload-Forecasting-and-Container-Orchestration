"""SOC-style Alert Center endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, model_to_dict, paginate, require_permission
from app.core.database import get_db
from app.db.models import Alert, Cluster, User
from app.services.audit import record as audit_record

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


class AlertCreate(BaseModel):
    title: str
    description: str | None = None
    severity: str = "medium"
    kind: str = "custom"
    cluster_id: int | None = None
    resource_name: str | None = None


class AlertUpdate(BaseModel):
    status: str | None = None
    severity: str | None = None
    assignee_id: int | None = None


class CommentIn(BaseModel):
    body: str


def _serialize(a: Alert, db: Session) -> dict:
    d = model_to_dict(a)
    d["cluster_name"] = db.query(Cluster.name).filter(Cluster.id == a.cluster_id).scalar() if a.cluster_id else None
    return d


@router.get("")
def list_alerts(
    severity: str = "", status: str = "", kind: str = "", search: str = "",
    cluster_id: int | None = None, page: int = 1, page_size: int = 20, sort: str = "-created_at",
    _: object = Depends(require_permission("alerts.view")), db: Session = Depends(get_db),
):
    q = db.query(Alert)
    if severity:
        q = q.filter(Alert.severity == severity)
    if status:
        q = q.filter(Alert.status == status)
    if kind:
        q = q.filter(Alert.kind == kind)
    if cluster_id:
        q = q.filter(Alert.cluster_id == cluster_id)
    if search:
        q = q.filter(Alert.title.ilike(f"%{search}%") | Alert.description.ilike(f"%{search}%"))
    order = {"-created_at": Alert.created_at.desc(), "severity": Alert.severity,
             "-severity": Alert.severity.desc(), "status": Alert.status}.get(sort, Alert.created_at.desc())
    items, meta = paginate(q, page, page_size, order)
    return {"items": [_serialize(a, db) for a in items], "meta": meta}


@router.get("/stats")
def alert_stats(_: object = Depends(require_permission("alerts.view")), db: Session = Depends(get_db)):
    from collections import Counter

    by_severity = Counter(s for (s,) in db.query(Alert.severity).all())
    by_status = Counter(s for (s,) in db.query(Alert.status).all())
    by_kind = Counter(k for (k,) in db.query(Alert.kind).all())
    return {
        "by_severity": [{"name": k, "value": v} for k, v in by_severity.most_common()],
        "by_status": [{"name": k, "value": v} for k, v in by_status.most_common()],
        "by_kind": [{"name": k, "value": v} for k, v in by_kind.most_common()],
        "open": by_status.get("open", 0),
        "critical": by_severity.get("critical", 0),
        "mt_response_min": 14,
    }


@router.post("", status_code=201)
def create_alert(body: AlertCreate, user=Depends(require_permission("alerts.manage")),
                 db: Session = Depends(get_db)):
    alert = Alert(title=body.title, description=body.description, severity=body.severity,
                  kind=body.kind, status="open", source="manual", cluster_id=body.cluster_id,
                  resource_name=body.resource_name,
                  events=[{"status": "created", "at": datetime.now(timezone.utc).isoformat()}])
    db.add(alert)
    db.commit()
    audit_record(db, user, "alert.create", "alert", alert.id, {"title": body.title})
    return _serialize(alert, db)


@router.patch("/{alert_id}")
def update_alert(alert_id: int, body: AlertUpdate, user=Depends(require_permission("alerts.manage")),
                 db: Session = Depends(get_db)):
    alert = db.query(Alert).get(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    if body.status:
        alert.status = body.status
        alert.events = (alert.events or []) + [{"status": body.status, "at": datetime.now(timezone.utc).isoformat()}]
        if body.status == "resolved":
            alert.resolved_at = datetime.now(timezone.utc)
    if body.severity:
        alert.severity = body.severity
    if body.assignee_id is not None:
        assignee = db.query(User).get(body.assignee_id)
        alert.assignee_id = body.assignee_id
        alert.assignee_name = assignee.username if assignee else None
    db.commit()
    audit_record(db, user, "alert.update", "alert", alert_id, {"changes": body.model_dump(exclude_none=True)})
    return _serialize(alert, db)


@router.post("/{alert_id}/assign")
def assign_alert(alert_id: int, body: dict, user=Depends(require_permission("alerts.assign")),
                 db: Session = Depends(get_db)):
    alert = db.query(Alert).get(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    assignee = db.query(User).get(body.get("assignee_id"))
    if not assignee:
        raise HTTPException(status_code=400, detail="Invalid assignee")
    alert.assignee_id = assignee.id
    alert.assignee_name = assignee.username
    if alert.status == "open":
        alert.status = "acknowledged"
    alert.events = (alert.events or []) + [{"status": f"assigned_to:{assignee.username}",
                                            "at": datetime.now(timezone.utc).isoformat()}]
    db.commit()
    audit_record(db, user, "alert.assign", "alert", alert_id, {"assignee": assignee.username})
    return _serialize(alert, db)


@router.post("/{alert_id}/resolve")
def resolve_alert(alert_id: int, user=Depends(require_permission("alerts.resolve")),
                  db: Session = Depends(get_db)):
    alert = db.query(Alert).get(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = "resolved"
    alert.resolved_at = datetime.now(timezone.utc)
    alert.events = (alert.events or []) + [{"status": "resolved", "at": datetime.now(timezone.utc).isoformat()}]
    db.commit()
    audit_record(db, user, "alert.resolve", "alert", alert_id)
    return _serialize(alert, db)


@router.post("/{alert_id}/escalate")
def escalate_alert(alert_id: int, body: dict, user=Depends(require_permission("alerts.escalate")),
                   db: Session = Depends(get_db)):
    alert = db.query(Alert).get(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = "escalated"
    alert.severity = "critical"
    alert.events = (alert.events or []) + [{"status": "escalated",
                                            "note": body.get("note", ""),
                                            "at": datetime.now(timezone.utc).isoformat()}]
    db.commit()
    audit_record(db, user, "alert.escalate", "alert", alert_id, {"note": body.get("note")})
    return _serialize(alert, db)


@router.post("/{alert_id}/comment")
def comment_alert(alert_id: int, body: CommentIn, user=Depends(require_permission("alerts.manage")),
                  db: Session = Depends(get_db)):
    alert = db.query(Alert).get(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.comments = (alert.comments or []) + [
        {"user": user.username, "at": datetime.now(timezone.utc).isoformat(), "body": body.body}
    ]
    db.commit()
    return _serialize(alert, db)


@router.get("/{alert_id}")
def get_alert(alert_id: int, _: object = Depends(require_permission("alerts.view")),
              db: Session = Depends(get_db)):
    alert = db.query(Alert).get(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return _serialize(alert, db)
