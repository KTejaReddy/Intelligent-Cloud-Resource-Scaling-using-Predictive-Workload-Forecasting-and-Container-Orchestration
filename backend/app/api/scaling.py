"""Predictive auto-scaling endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, model_to_dict, paginate, require_permission
from app.core.database import get_db
from app.db.models import Cluster, Deployment, ScalingEvent
from app.services.audit import record as audit_record
from app.services.scaling import apply_scaling, recommendations, scaling_policies, update_policy

router = APIRouter(prefix="/api/scaling", tags=["scaling"])


class ApplyRequest(BaseModel):
    replicas: int
    reason: str | None = None
    manual: bool = True


@router.get("/recommendations")
def get_recommendations(cluster_id: int | None = None, limit: int = 12,
                        _: object = Depends(require_permission("scaling.view")),
                        db: Session = Depends(get_db)):
    return {"items": recommendations(db, cluster_id=cluster_id, limit=limit)}


@router.post("/apply")
def apply(body: ApplyRequest, deployment_id: int = Query(...),
          user=Depends(require_permission("scaling.apply")), db: Session = Depends(get_db)):
    try:
        result = apply_scaling(db, user, deployment_id, body.replicas,
                               reason=body.reason, manual=body.manual)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return result


@router.get("/events")
def list_events(
    cluster_id: int | None = None, direction: str = "", trigger: str = "", status: str = "",
    page: int = 1, page_size: int = 20,
    _: object = Depends(require_permission("scaling.view")), db: Session = Depends(get_db),
):
    q = db.query(ScalingEvent)
    if cluster_id:
        q = q.filter(ScalingEvent.cluster_id == cluster_id)
    if direction:
        q = q.filter(ScalingEvent.direction == direction)
    if trigger:
        q = q.filter(ScalingEvent.trigger == trigger)
    if status:
        q = q.filter(ScalingEvent.status == status)
    items, meta = paginate(q, page, page_size, ScalingEvent.created_at.desc())
    out = []
    for e in items:
        d = model_to_dict(e)
        d["cluster_name"] = db.query(Cluster.name).filter(Cluster.id == e.cluster_id).scalar() if e.cluster_id else None
        out.append(d)
    return {"items": out, "meta": meta}


@router.get("/stats")
def scaling_stats(_: object = Depends(require_permission("scaling.view")),
                  db: Session = Depends(get_db)):
    from collections import Counter

    from sqlalchemy import func

    total = db.query(ScalingEvent).count()
    ups = db.query(ScalingEvent).filter(ScalingEvent.direction == "scale_up").count()
    downs = db.query(ScalingEvent).filter(ScalingEvent.direction == "scale_down").count()
    by_model = Counter(m or "hpa" for (m,) in db.query(ScalingEvent.model).all())
    predictive = db.query(ScalingEvent).filter(ScalingEvent.trigger == "predictive").count()
    avg_conf = db.query(func.avg(ScalingEvent.confidence)).scalar() or 0.0
    return {
        "total": total, "scale_ups": ups, "scale_downs": downs,
        "predictive_share": round(predictive / max(total, 1) * 100, 1),
        "avg_confidence": round(float(avg_conf), 3),
        "by_model": [{"name": k, "value": v} for k, v in by_model.most_common()],
        "last_24h": db.query(ScalingEvent).filter(
            ScalingEvent.created_at >= _hours_ago(24)).count(),
    }


def _hours_ago(hours: int):
    from datetime import datetime, timedelta, timezone

    return datetime.now(timezone.utc) - timedelta(hours=hours)


@router.get("/policies")
def get_policies(cluster_id: int | None = None,
                 _: object = Depends(require_permission("scaling.view")),
                 db: Session = Depends(get_db)):
    return {"items": scaling_policies(db, cluster_id=cluster_id)}


@router.patch("/policies/{policy_id}")
def edit_policy(policy_id: int, body: dict,
                user=Depends(require_permission("scaling.manage")),
                db: Session = Depends(get_db)):
    try:
        return update_policy(db, user, policy_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
