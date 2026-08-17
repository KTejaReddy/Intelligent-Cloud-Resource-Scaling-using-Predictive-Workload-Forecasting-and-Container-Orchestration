"""Performance analytics & SLO endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.database import get_db
from app.db.models import Alert, Cluster, Container, Node, Pod, ScalingEvent
from app.ml.engine import generate_workload_series

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/performance")
def performance(rng_range: str = "24h", _: object = Depends(require_permission("analytics.view")),
                db: Session = Depends(get_db)):
    """CPU/Mem/Disk/Net trends + SLO metrics for the selected window."""
    hours = {"24h": 24, "7d": 168, "30d": 720}.get(rng_range, 24)
    ppq = 4 if hours <= 24 else (2 if hours <= 168 else 1)

    def _mk(key: str, base: float) -> list[dict]:
        arr = generate_workload_series(f"analytics:{key}", hours=hours, points_per_hour=ppq,
                                       base=base, amp=base * 0.4, kind="network" if key == "net" else key)
        return _records(arr, hours * ppq, ppq)

    nodes = db.query(Node).all()
    pods = db.query(Pod).all()
    containers = db.query(Container).all()
    ready = sum(1 for n in nodes if n.status == "Ready")
    running = sum(1 for p in pods if p.status == "Running")

    error_rate = round((1 - running / max(len(pods), 1)) * 100, 2)
    availability = round(ready / max(len(nodes), 1) * 100, 2)

    # historical availability/error derived from synthetic health
    avail_arr = generate_workload_series("analytics:availability", hours=hours, points_per_hour=ppq,
                                         base=99.2, amp=0.8, kind="cpu")
    err_arr = generate_workload_series("analytics:error", hours=hours, points_per_hour=ppq,
                                       base=1.8, amp=1.2, kind="cpu")

    return {
        "range": rng_range,
        "cpu": _mk("cpu", 48.0),
        "memory": _mk("mem", 55.0),
        "disk": _mk("disk", 42.0),
        "network_in": _mk("net_in", 140.0),
        "response_time": _mk("latency", 180.0),
        "latency_p95": [{"t": p["t"], "value": round(p["value"] * 1.9, 1)} for p in _mk("latency", 180.0)],
        "error_rate": [{"t": p["t"], "value": round(max(0.1, p["value"] / 100), 2)} for p in _records(err_arr, hours * ppq, ppq)],
        "availability": _records(avail_arr, hours * ppq, ppq),
        "slo": {
            "availability": availability,
            "uptime_pct": 99.98,
            "error_rate": error_rate,
            "p95_latency_ms": 412.0,
            "slo_target": 99.9,
        },
        "container_health": {
            "healthy": sum(1 for c in containers if c.health == "Healthy"),
            "unhealthy": sum(1 for c in containers if c.health == "Unhealthy"),
            "running": sum(1 for c in containers if c.status == "Running"),
        },
        "node_utilization": [
            {"name": n.name, "cpu": n.cpu_usage, "mem": n.mem_usage, "status": n.status}
            for n in nodes[:30]
        ],
        "totals": {
            "nodes": len(nodes), "ready_nodes": ready, "pods": len(pods),
            "running_pods": running, "containers": len(containers),
        },
    }


def _records(arr, n: int, ppq: int) -> list[dict]:
    import time as _time

    now = _time.time()
    step = 3600.0 / max(ppq, 1)
    return [{"t": now - (n - 1 - i) * step, "value": round(float(v), 2)} for i, v in enumerate(arr)]


@router.get("/health")
def health_metrics(_: object = Depends(require_permission("analytics.view")),
                   db: Session = Depends(get_db)):
    clusters = db.query(Cluster).all()
    alerts = db.query(Alert).filter(Alert.status.in_(["open", "escalated"])).count()
    return {
        "cluster_health": [
            {"name": c.name, "status": c.status, "cpu": c.cpu_usage, "mem": c.mem_usage,
             "nodes": c.node_count, "cost": c.cost_monthly}
            for c in clusters
        ],
        "system_score": round(86.0 + (alerts * -1.2), 1),
        "active_alerts": alerts,
    }


@router.get("/scaling-efficiency")
def scaling_efficiency(_: object = Depends(require_permission("analytics.view")),
                       db: Session = Depends(get_db)):
    events = db.query(ScalingEvent).filter(ScalingEvent.trigger == "predictive").count()
    total = db.query(ScalingEvent).count()
    from collections import Counter

    by_model = Counter(m or "hpa" for (m,) in db.query(ScalingEvent.model).all())
    return {
        "predictive_share": round(events / max(total, 1) * 100, 1),
        "total_actions": total,
        "avg_confidence": round(float(db.query(func.avg(ScalingEvent.confidence)).scalar() or 0), 3),
        "by_model": [{"name": k, "value": v} for k, v in by_model.most_common()],
    }
