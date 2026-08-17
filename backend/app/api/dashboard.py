"""Enterprise dashboard aggregation endpoints (role-aware)."""
from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, model_to_dict, require_permission
from app.core.database import get_db
from app.core.permissions import role_dashboard
from app.db.models import Alert, Cluster, Container, Deployment, Node, Pod, ScalingEvent
from app.ml.engine import generate_workload_series
from app.services.simulator import cluster_aggregate_series, live_value

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/overview")
def overview(user=Depends(get_current_user), db: Session = Depends(get_db)):
    clusters = db.query(Cluster).all()
    nodes = db.query(Node).all()
    pods = db.query(Pod).all()
    containers = db.query(Container).all()
    deployments = db.query(Deployment).all()

    statuses = Counter(n.status for n in nodes)
    pod_statuses = Counter(p.status for p in pods)
    alerts = db.query(Alert).filter(Alert.status.in_(["open", "acknowledged"])).all()
    scaling = db.query(ScalingEvent).order_by(ScalingEvent.created_at.desc()).limit(12).all()

    total_cpu_usage = sum(n.cpu_usage for n in nodes) / max(len(nodes), 1)
    total_mem_usage = sum(n.mem_usage for n in nodes) / max(len(nodes), 1)
    total_disk = sum(n.disk_usage for n in nodes) / max(len(nodes), 1)
    net_in = sum(n.net_in for n in nodes)
    net_out = sum(n.net_out for n in nodes)
    total_cost = sum(n.cost_monthly for n in nodes)
    running_pods = pod_statuses.get("Running", 0)
    failed_pods = pod_statuses.get("Error", 0) + pod_statuses.get("CrashLoopBackOff", 0) + pod_statuses.get("Failed", 0)

    critical = sum(1 for a in alerts if a.severity == "critical" and a.status != "resolved")
    high = sum(1 for a in alerts if a.severity == "high" and a.status != "resolved")

    # healthy cluster count
    healthy_clusters = sum(1 for c in clusters if c.status == "Healthy")
    unavailable = sum(1 for c in clusters if c.status == "Unavailable")

    return {
        "stats": {
            "clusters": len(clusters), "healthy_clusters": healthy_clusters,
            "unavailable_clusters": unavailable,
            "nodes": len(nodes), "ready_nodes": statuses.get("Ready", 0),
            "pods": len(pods), "running_pods": running_pods, "failed_pods": failed_pods,
            "containers": len(containers), "deployments": len(deployments),
            "cpu_usage": round(total_cpu_usage, 1), "mem_usage": round(total_mem_usage, 1),
            "disk_usage": round(total_disk, 1), "net_in": round(net_in, 1), "net_out": round(net_out, 1),
            "monthly_cost": round(total_cost * 1.31, 2),
            "open_alerts": len(alerts), "critical_alerts": critical, "high_alerts": high,
            "pod_health": round(running_pods / max(len(pods), 1) * 100, 1),
            "cluster_health": round(healthy_clusters / max(len(clusters), 1) * 100, 1),
            "system_health": round((statuses.get("Ready", 0) / max(len(nodes), 1)) * 100, 1),
        },
        "role_dashboard": role_dashboard(user.role),
        "recent_alerts": [
            {"id": a.id, "title": a.title, "severity": a.severity, "status": a.status,
             "kind": a.kind, "created_at": a.created_at.isoformat() if a.created_at else None}
            for a in alerts[:8]
        ],
        "recent_scaling": [
            {"id": e.id, "resource": e.resource_name, "direction": e.direction,
             "from": e.from_replicas, "to": e.to_replicas, "confidence": e.confidence,
             "model": e.model, "trigger": e.trigger,
             "created_at": e.created_at.isoformat() if e.created_at else None}
            for e in scaling
        ],
        "deployment_health": {
            "available": sum(1 for d in deployments if d.status == "Available"),
            "progressing": sum(1 for d in deployments if d.status == "Progressing"),
            "degraded": sum(1 for d in deployments if d.status == "Degraded"),
        },
        "pod_status_distribution": [
            {"name": k, "value": v} for k, v in pod_statuses.most_common()
        ],
        "node_status_distribution": [
            {"name": k, "value": v} for k, v in statuses.most_common()
        ],
        "provider_distribution": [
            {"name": p, "value": c}
            for p, c in Counter(n.provider for n in nodes).most_common()
        ],
    }


@router.get("/timeseries")
def timeseries(metric: str = "cpu", hours: int = 24, user=Depends(require_permission("dashboard.view")),
               db: Session = Depends(get_db)):
    """Aggregate platform-wide metric timeline."""
    base_map = {"cpu": 48.0, "mem": 55.0, "net": 120.0, "disk": 40.0}
    base = base_map.get(metric, 48.0)
    series = generate_workload_series("platform:global", hours=hours, points_per_hour=4,
                                      base=base, amp=base * 0.35, kind=("network" if metric == "net" else metric))
    from app.services.simulator import get_metric_series as _g
    # overlay live traffic spike if any cluster is under load
    live = db.query(Cluster).filter(Cluster.status == "Unavailable").count()
    return {
        "metric": metric, "hours": hours,
        "points": _g("cluster", 1, metric, base, hours=hours, points_per_hour=4) if live else
                  [
                      {"t": _ts(i, hours), "value": round(float(v), 2)}
                      for i, v in enumerate(series)
                  ],
    }


def _ts(i: int, hours: int) -> float:
    import time

    n = hours * 4
    return time.time() - (n - 1 - i) * 900.0


@router.get("/scaling-timeline")
def scaling_timeline(hours: int = 168, user=Depends(require_permission("dashboard.view")),
                     db: Session = Depends(get_db)):
    events = db.query(ScalingEvent).filter(ScalingEvent.created_at >= func.now() - text_interval(hours)) \
        .order_by(ScalingEvent.created_at).all()
    return [
        {"t": e.created_at.timestamp() * 1000 if e.created_at else 0,
         "direction": e.direction, "resource": e.resource_name,
         "from": e.from_replicas, "to": e.to_replicas, "model": e.model}
        for e in events
    ]


def text_interval(hours: int):
    from datetime import timedelta

    from sqlalchemy import text as _text

    return _text("datetime('now', '-%d hours')" % hours)


@router.get("/forecast-preview")
def forecast_preview(user=Depends(require_permission("forecast.view")), db: Session = Depends(get_db)):
    from app.ml.engine import DEFAULT_COMPARE, ensemble_forecast

    series = generate_workload_series("preview:cpu", hours=336, kind="cpu", base=50, amp=20)
    ens = ensemble_forecast(series, horizon=24, models=DEFAULT_COMPARE)
    import time

    now = time.time()
    return {
        "historical": [
            {"t": now - (len(series) - 1 - i) * 3600, "value": round(float(v), 2)}
            for i, v in enumerate(series[-72:])
        ],
        "forecast": [
            {"t": now + i * 3600, "value": ens["forecast"][i], "confidence": ens["confidence"]}
            for i in range(24)
        ],
        "confidence": ens["confidence"],
        "weights": ens.get("weights", {}),
        "peak": max(ens["forecast"]),
    }


@router.get("/cost-breakdown")
def cost_breakdown(user=Depends(require_permission("cost.view")), db: Session = Depends(get_db)):
    from app.services.cost import overview

    data = overview(db)
    return data["breakdown"]


@router.get("/health")
def health():
    from sqlalchemy import text as _text

    from app.core.database import engine

    try:
        with engine.connect() as conn:
            conn.execute(_text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {"status": "ok", "db": db_ok, "version": "1.0.0"}
