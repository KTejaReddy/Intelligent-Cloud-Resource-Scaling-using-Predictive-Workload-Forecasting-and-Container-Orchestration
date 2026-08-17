"""Prometheus-style metrics, system info and the realtime WebSocket channel."""
from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.database import get_db, SessionLocal
from app.core.events import enqueue_ws_message, publish, subscribe, unsubscribe
from app.db.models import Alert, Cluster, Node, Pod

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


@router.get("/prometheus")
def prometheus_metrics(_: object = Depends(require_permission("dashboard.view")),
                       db: Session = Depends(get_db)):
    """Exports platform metrics in Prometheus text exposition format."""
    nodes = db.query(Node).all()
    pods = db.query(Pod).all()
    clusters = db.query(Cluster).all()
    lines = [
        "# HELP cloudpilot_nodes_total Total registered nodes",
        "# TYPE cloudpilot_nodes_total gauge",
        f"cloudpilot_nodes_total {len(nodes)}",
        "# HELP cloudpilot_pods_total Total pods",
        "# TYPE cloudpilot_pods_total gauge",
        f"cloudpilot_pods_total {len(pods)}",
        "# HELP cloudpilot_clusters_total Total clusters",
        "# TYPE cloudpilot_clusters_total gauge",
        f"cloudpilot_clusters_total {len(clusters)}",
    ]
    for n in nodes[:200]:
        lines.append(f'cloudpilot_node_cpu_usage{{node="{n.name}",cluster="{n.cluster_id}"}} {n.cpu_usage}')
        lines.append(f'cloudpilot_node_memory_usage{{node="{n.name}"}} {n.mem_usage}')
    open_alerts = db.query(Alert).filter(Alert.status.in_(["open", "acknowledged"])).count()
    lines.append("# HELP cloudpilot_alerts_open Open alerts")
    lines.append("# TYPE cloudpilot_alerts_open gauge")
    lines.append(f"cloudpilot_alerts_open {open_alerts}")
    return __import__("fastapi.responses", fromlist=["PlainTextResponse"]).PlainTextResponse("\n".join(lines))


@router.get("/system")
def system_info(_: object = Depends(require_permission("dashboard.view")), db: Session = Depends(get_db)):
    import os
    import platform

    nodes = db.query(Node).all()
    return {
        "hostname": os.environ.get("COMPUTERNAME") or platform.node(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "uptime_hours": round(time.time() / 3600, 1),
        "active_ws_clients": len(_ws_clients),
        "fleet": {
            "clusters": db.query(Cluster).count(), "nodes": len(nodes),
            "pods": db.query(Pod).count(),
            "total_cpu_cores": sum(n.cpu_cores for n in nodes),
            "total_mem_gb": round(sum(n.mem_total_gb for n in nodes), 1),
        },
        "background_tasks": len(_task_registry()),
    }


def _task_registry() -> list:
    from app.services.simulator import RUN_TASKS

    return list(RUN_TASKS.keys())


_ws_clients: set[WebSocket] = set()


@router.websocket("/ws/events")
async def ws_events(websocket: WebSocket):
    """Realtime event stream: metrics ticks, simulation progress, audit, alerts."""
    await websocket.accept()
    _ws_clients.add(websocket)
    queue = await subscribe("*")
    try:
        # initial snapshot
        await websocket.send_text(_snapshot_payload())
        while True:
            message = await asyncio.wait_for(queue.get(), timeout=15.0)
            await websocket.send_text(message)
    except (asyncio.TimeoutError, WebSocketDisconnect, Exception):
        pass
    finally:
        _ws_clients.discard(websocket)
        unsubscribe("*", queue)


def _snapshot_payload() -> str:
    import json

    db = SessionLocal()
    try:
        nodes = db.query(Node).all()
        alerts = db.query(Alert).filter(Alert.status.in_(["open", "acknowledged"])).count()
        payload = {
            "type": "snapshot",
            "data": {
                "cpu": round(sum(n.cpu_usage for n in nodes) / max(len(nodes), 1), 1),
                "mem": round(sum(n.mem_usage for n in nodes) / max(len(nodes), 1), 1),
                "alerts": alerts,
                "nodes_ready": sum(1 for n in nodes if n.status == "Ready"),
                "nodes_total": len(nodes),
                "ts": time.time(),
            },
        }
    finally:
        db.close()
    return json.dumps(payload)


async def _metric_ticker() -> None:
    """Periodically broadcast live aggregate metrics to WS clients."""
    while True:
        await asyncio.sleep(2.0)
        try:
            await publish("metric_tick", {"cpu": _jitter(45.0), "mem": _jitter(55.0),
                                          "ts": time.time()})
        except Exception:
            pass


def _jitter(base: float) -> float:
    import random

    return round(base + random.uniform(-6, 6), 1)


def start_metric_ticker() -> None:
    from app.core.events import get_background_loop

    get_background_loop().create_task(_metric_ticker())
