"""Centralized log aggregation endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import paginate, require_permission
from app.core.database import get_db
from app.db.models import Cluster, LogEntry

router = APIRouter(prefix="/api/logs", tags=["logs"])


@router.get("")
def list_logs(
    level: str = "", source: str = "", search: str = "", cluster_id: int | None = None,
    page: int = 1, page_size: int = 30,
    _: object = Depends(require_permission("logs.view")), db: Session = Depends(get_db),
):
    q = db.query(LogEntry)
    if level:
        q = q.filter(LogEntry.level == level)
    if source:
        q = q.filter(LogEntry.source == source)
    if cluster_id:
        q = q.filter(LogEntry.cluster_id == cluster_id)
    if search:
        q = q.filter(or_(LogEntry.message.ilike(f"%{search}%"),
                         LogEntry.source.ilike(f"%{search}%")))
    items, meta = paginate(q, page, page_size, LogEntry.timestamp.desc())
    out = []
    for e in items:
        out.append({
            "id": e.id, "level": e.level, "source": e.source, "message": e.message,
            "details": e.details, "cluster_id": e.cluster_id,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
        })
    return {"items": out, "meta": meta}


@router.get("/sources")
def log_sources(_: object = Depends(require_permission("logs.view")), db: Session = Depends(get_db)):
    from collections import Counter

    src = Counter(s for (s,) in db.query(LogEntry.source).all())
    lvl = Counter(l for (l,) in db.query(LogEntry.level).all())
    return {
        "sources": [{"name": k, "value": v} for k, v in src.most_common()],
        "levels": [{"name": k, "value": v} for k, v in lvl.most_common()],
    }


@router.get("/stream")
def stream_recent(limit: int = 200, _: object = Depends(require_permission("logs.view")),
                  db: Session = Depends(get_db)):
    rows = db.query(LogEntry).order_by(LogEntry.timestamp.desc()).limit(limit).all()
    return {"items": [
        {"t": e.timestamp.isoformat() if e.timestamp else None, "level": e.level,
         "source": e.source, "message": e.message}
        for e in rows
    ]}
