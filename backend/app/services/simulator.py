"""Simulation engine & live data layer.

Design:
  - ``LIVE`` is an in-memory overlay of mutations produced by active
    simulations (cpu multipliers, status flips, traffic volumes). Every
    read path consults it so dashboards reflect "live" events without
    rewriting the database.
  - ``get_metric_series`` generates deterministic, realistic time series
    (diurnal + weekly seasonality, trend, noise, spikes) seeded by the
    entity id + metric so charts are stable across refreshes.
  - Simulation scenarios run as asyncio tasks: they mutate LIVE, write
    alerts / scaling events / audit rows, publish progress events over
    WebSocket and auto-recover after a delay.
"""
from __future__ import annotations

import asyncio
import random
import time as _time
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.core.events import publish
from app.db.models import Alert, Cluster, Deployment, Node, Pod, ScalingEvent, SimulationRun, User
from app.ml.engine import generate_workload_series

# ------------------------------------------------------------------- live state
LIVE: dict[str, dict[str, Any]] = {}
RUN_TASKS: dict[int, asyncio.Task] = {}

SCOPE_KEY = {"cluster": "cl", "node": "nd", "pod": "pd", "deployment": "dp", "container": "ct"}


def live_get(scope: str, obj_id: int) -> dict[str, Any] | None:
    entry = LIVE.get(f"{SCOPE_KEY[scope]}:{obj_id}")
    if not entry:
        return None
    if entry.get("until") and _time.time() > entry["until"]:
        LIVE.pop(f"{SCOPE_KEY[scope]}:{obj_id}", None)
        return None
    return entry


def live_value(scope: str, obj_id: int, field: str, default: Any) -> Any:
    entry = live_get(scope, obj_id)
    return entry.get(field, default) if entry else default


def set_live(scope: str, obj_id: int, updates: dict[str, Any], ttl: float = 120.0) -> None:
    key = f"{SCOPE_KEY[scope]}:{obj_id}"
    entry = LIVE.get(key) or {}
    entry.update(updates)
    entry["until"] = _time.time() + ttl
    LIVE[key] = entry


# ------------------------------------------------------------------ time series
def _series_arrays(seed_key: str, kind: str, hours: int, points_per_hour: int,
                   base: float) -> np.ndarray:
    return generate_workload_series(
        seed_key, hours=hours, points_per_hour=points_per_hour,
        base=base, amp=max(base * 0.45, 4.0), trend=0.01, kind=kind,
    )


def get_metric_series(scope: str, obj_id: int, metric: str, base: float,
                      hours: int = 24, points_per_hour: int = 1,
                      spike: float | None = None) -> list[dict]:
    """Deterministic series for an entity+metric, overlaying live multipliers."""
    kind = "network" if metric in ("net_in", "net_out") else metric
    arr = _series_arrays(f"{SCOPE_KEY[scope]}:{obj_id}:{metric}", kind, hours, points_per_hour, base)
    entry = live_get(scope, obj_id)
    if entry and spike is None:
        if metric in ("cpu_usage", "cpu", "net_in", "net_out") and entry.get("cpu_mult"):
            arr = arr * entry["cpu_mult"]
        if metric in ("mem_usage", "memory") and entry.get("mem_mult"):
            arr = arr * entry["mem_mult"]
    if spike is not None:
        arr[-6:] = arr[-6:] * spike
    arr = np.clip(arr, 0.5, 99.5 if metric not in ("net_in", "net_out") else 9999)
    now = _time.time()
    step = 3600.0 / max(points_per_hour, 1)
    n = len(arr)
    return [
        {"t": now - (n - 1 - i) * step, "value": round(float(v), 2)}
        for i, v in enumerate(arr)
    ]


def cluster_aggregate_series(cluster_id: int, metric: str, hours: int = 24,
                             points_per_hour: int = 4) -> list[dict]:
    rng = np.random.default_rng(abs(hash(f"agg:{cluster_id}:{metric}")) % (2 ** 31))
    kind = "network" if metric in ("net_in", "net_out") else metric
    base = rng.uniform(30, 70) if metric not in ("net_in", "net_out") else rng.uniform(40, 200)
    arr = generate_workload_series(f"agg:{cluster_id}:{metric}", hours=hours,
                                   points_per_hour=points_per_hour, base=base,
                                   amp=base * 0.35, kind=kind)
    entry = live_get("cluster", cluster_id)
    if entry and entry.get("cpu_mult") and metric in ("cpu_usage", "cpu", "net_in"):
        arr = arr * entry["cpu_mult"]
    arr = np.clip(arr, 0.5, 99.5 if metric not in ("net_in", "net_out") else 9999)
    now = _time.time()
    step = 3600.0 / max(points_per_hour, 1)
    n = len(arr)
    return [{"t": now - (n - 1 - i) * step, "value": round(float(v), 2)} for i, v in enumerate(arr)]


# ------------------------------------------------------------- scenario registry
SCENARIOS = {
    "traffic_spike": {
        "label": "Traffic Spike",
        "description": "Simulates a sudden traffic surge (e.g. flash sale / launch) that drives CPU, network and request volume up 3-5x, triggering predictive scale-out.",
        "params": [
            {"key": "amplitude", "label": "Amplitude (x)", "type": "number", "default": 3.0, "min": 1.5, "max": 8},
            {"key": "duration_min", "label": "Duration (min)", "type": "number", "default": 4, "min": 1, "max": 15},
        ],
    },
    "cpu_spike": {
        "label": "CPU Spike",
        "description": "Drives CPU utilization of a target workload toward saturation to test predictive thresholds and HPA backoff.",
        "params": [
            {"key": "amplitude", "label": "CPU multiplier", "type": "number", "default": 4.0, "min": 2, "max": 10},
            {"key": "duration_min", "label": "Duration (min)", "type": "number", "default": 3, "min": 1, "max": 10},
        ],
    },
    "memory_leak": {
        "label": "Memory Leak",
        "description": "Simulates a container memory leak that drives utilization toward OOMKill and triggers pod restarts.",
        "params": [{"key": "duration_min", "label": "Duration (min)", "type": "number", "default": 5, "min": 2, "max": 12}],
    },
    "node_failure": {
        "label": "Node Failure",
        "description": "Marks nodes NotReady, evicts their pods and validates rescheduling + alert fan-out.",
        "params": [{"key": "nodes", "label": "Nodes affected", "type": "number", "default": 2, "min": 1, "max": 6}],
    },
    "pod_crash": {
        "label": "Pod Crash Loop",
        "description": "Forces pods into CrashLoopBackOff to test restart policies and error detection.",
        "params": [{"key": "pods", "label": "Pods affected", "type": "number", "default": 5, "min": 1, "max": 20}],
    },
    "container_failure": {
        "label": "Container Failure",
        "description": "Kills a container inside running pods to verify health-check failover.",
        "params": [{"key": "pods", "label": "Pods affected", "type": "number", "default": 4, "min": 1, "max": 15}],
    },
    "ddos": {
        "label": "DDoS / Network Flood",
        "description": "Simulates volumetric network flooding, latency degradation and rate-limiter engagement.",
        "params": [{"key": "amplitude", "label": "Traffic multiplier", "type": "number", "default": 12, "min": 5, "max": 50},
                   {"key": "duration_min", "label": "Duration (min)", "type": "number", "default": 3, "min": 1, "max": 10}],
    },
    "cluster_failure": {
        "label": "Cluster Failure",
        "description": "Marks an entire cluster unavailable to validate failover, DR and incident response flows.",
        "params": [{"key": "duration_min", "label": "Duration (min)", "type": "number", "default": 3, "min": 1, "max": 10}],
    },
    "scaling_delay": {
        "label": "Scaling Delay",
        "description": "Simulates slow node provisioning that delays scale-out, producing capacity warnings.",
        "params": [{"key": "delay_min", "label": "Delay (min)", "type": "number", "default": 4, "min": 1, "max": 12}],
    },
    "auto_recovery": {
        "label": "Auto Recovery",
        "description": "Combined failure + automated recovery drill: pods crash, then the platform self-heals.",
        "params": [{"key": "duration_min", "label": "Duration (min)", "type": "number", "default": 4, "min": 2, "max": 10}],
    },
}


def scenario_list() -> list[dict]:
    return [{"key": k, **v} for k, v in SCENARIOS.items()]


def _alert(db: Session, title: str, desc: str, severity: str, kind: str,
           cluster_id: int, resource: str) -> None:
    db.add(Alert(title=title, description=desc, severity=severity, kind=kind,
                 status="open", source="simulation", cluster_id=cluster_id,
                 resource_name=resource, events=[{"status": "created", "at": datetime.now(timezone.utc).isoformat()}]))
    db.commit()


def _scaling(db: Session, cluster_id: int, resource: str, direction: str,
             fr: int, to: int, reason: str, confidence: float, model: str) -> None:
    db.add(ScalingEvent(cluster_id=cluster_id, resource_type="deployment", resource_name=resource,
                        direction=direction, from_replicas=fr, to_replicas=to, reason=reason,
                        trigger="simulation", model=model, confidence=confidence, status="completed"))
    db.commit()


async def _run_scenario(run_id: int, db_factory: Any, params: dict[str, Any]) -> None:
    """Execute a simulation scenario with progress updates and auto-recovery.

    The run row is re-loaded from this task's own session so progress/status
    mutations persist (objects created in the request session are detached).
    """
    db: Session = db_factory()
    run = db.query(SimulationRun).get(run_id)
    if run is None:
        db.close()
        return
    scenario = run.scenario
    try:
        cluster = db.query(Cluster).get(params.get("cluster_id") or 1)
        if cluster is None:
            cluster = db.query(Cluster).first()
        cluster_id = cluster.id
        amp = float(params.get("amplitude", 3.0))
        duration = float(params.get("duration_min", 4))

        def _progress(p: float, note: str = "") -> None:
            run.progress = p
            run.results = {**run.results, "note": note}
            db.commit()
            try:
                import asyncio as _a

                _a.get_running_loop().create_task(publish("simulation", {
                    "run_id": run.id, "scenario": scenario, "progress": p, "note": note}))
            except Exception:
                pass

        db.refresh(run)

        if scenario == "traffic_spike":
            deps = db.query(Deployment).filter(Deployment.cluster_id == cluster_id,
                                               Deployment.scaling_enabled == True).limit(6).all()  # noqa: E712
            total_scaled = 0
            _progress(5, "Analyzing baseline demand…")
            await asyncio.sleep(0.6)
            for i, dep in enumerate(deps):
                set_live("deployment", dep.id, {"cpu_mult": amp}, ttl=duration * 60)
                set_live("cluster", cluster_id, {"cpu_mult": 1.0 + amp * 0.25}, ttl=duration * 60)
                _progress(10 + i * 8, f"Surge hitting {dep.name}…")
                await asyncio.sleep(0.5)
            _alert(db, f"Traffic surge on {cluster.name}", f"Inbound traffic {amp}x baseline; predictive scaling engaged.",
                   "high", "network", cluster_id, cluster.name)
            _progress(50, "Predictive engine forecasting demand…")
            await asyncio.sleep(1.0)
            for i, dep in enumerate(deps):
                new_rep = min(dep.max_replicas, dep.replicas + 3)
                _scaling(db, cluster_id, dep.name, "scale_up", dep.replicas, new_rep,
                         f"Predicted demand {amp}x baseline from traffic spike; proactive scale out.",
                         round(0.82 + 0.1 * (i % 2), 2), "ensemble")
                total_scaled += new_rep - dep.replicas
                dep.replicas = new_rep
                dep.ready = new_rep
                dep.available = new_rep
                db.commit()
                _progress(55 + i * 7, f"Scaling {dep.name} → {new_rep} replicas…")
                await asyncio.sleep(0.4)
            await asyncio.sleep(duration * 0.4)
            _progress(92, "Traffic normalizing; cooling down…")
            await asyncio.sleep(1.2)
            run.results = {"pods_scaled": total_scaled, "alerts_raised": 1, "deployments": len(deps)}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Simulation complete")

        elif scenario == "cpu_spike":
            deps = db.query(Deployment).filter(Deployment.cluster_id == cluster_id).limit(4).all()
            _progress(10, "Saturating CPU on target workloads…")
            for i, dep in enumerate(deps):
                set_live("deployment", dep.id, {"cpu_mult": amp}, ttl=duration * 60)
                await asyncio.sleep(0.4)
                _progress(20 + i * 15, f"CPU on {dep.name} at {min(99, int(40 * amp))}%…")
            _alert(db, f"CPU saturation on {cluster.name}", "Sustained CPU utilization above 90%; HPA backoff may engage.",
                   "high", "cpu", cluster_id, cluster.name)
            await asyncio.sleep(duration * 0.5)
            _scaling(db, cluster_id, deps[0].name, "scale_up", deps[0].replicas, deps[0].replicas + 2,
                     "CPU forecast above target utilization.", 0.9, "prophet")
            _progress(90, "Scaling engaged; recovering…")
            await asyncio.sleep(1.0)
            run.results = {"deployments": len(deps), "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Simulation complete")

        elif scenario == "memory_leak":
            pods = db.query(Pod).filter(Pod.cluster_id == cluster_id,
                                        Pod.status == "Running").limit(8).all()
            _progress(10, "Injecting memory leak into containers…")
            for i, pod in enumerate(pods):
                set_live("pod", pod.id, {"mem_mult": 3.2}, ttl=duration * 60)
                _progress(15 + i * 8, f"Memory climbing on {pod.name.split('-')[0]}…")
                await asyncio.sleep(0.5)
            _alert(db, f"OOM risk on {cluster.name}", "Multiple containers above 92% memory; OOMKill imminent.",
                   "critical", "memory", cluster_id, cluster.name)
            await asyncio.sleep(1.2)
            for i, pod in enumerate(pods):
                pod.status = "CrashLoopBackOff"
                pod.restarts = pod.restarts + 1
                db.commit()
                _progress(60 + i * 5, f"{pod.name.split('-')[0]} OOMKilled, restarting…")
                await asyncio.sleep(0.3)
            await asyncio.sleep(1.0)
            run.results = {"pods_oom": len(pods), "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "OOM event recovered via restart policy")

        elif scenario == "node_failure":
            nodes = db.query(Node).filter(Node.cluster_id == cluster_id,
                                          Node.status == "Ready").limit(int(params.get("nodes", 2))).all()
            _progress(10, "Marking nodes NotReady…")
            for i, node in enumerate(nodes):
                node.status = "NotReady"
                db.commit()
                set_live("node", node.id, {"status": "NotReady"}, ttl=duration * 60)
                pods = db.query(Pod).filter(Pod.node_id == node.id).all()
                for p in pods:
                    p.status = "Pending"
                    p.phase = "Pending"
                    set_live("pod", p.id, {"status": "Pending"}, ttl=duration * 60)
                db.commit()
                _progress(20 + i * 15, f"{node.name} lost; {len(pods)} pods pending reschedule…")
                _alert(db, f"Node failure: {node.name}", f"Kubelet heartbeat lost. {len(pods)} pods pending.",
                       "critical", "node", cluster_id, node.name)
                await asyncio.sleep(0.7)
            _progress(70, "Rescheduling pods to healthy nodes…")
            await asyncio.sleep(1.2)
            rescheduled = 0
            for node in nodes:
                pods = db.query(Pod).filter(Pod.node_id == node.id).all()
                for p in pods:
                    p.status = "Running"
                    p.phase = "Running"
                    p.node_id = db.query(Node).filter(Node.cluster_id == cluster_id,
                                                      Node.status == "Ready").first().id
                    rescheduled += 1
                node.status = "Ready"
                db.commit()
            _progress(95, "Auto-recovery: nodes back, pods rescheduled…")
            run.results = {"nodes_evicted": len(nodes), "pods_rescheduled": rescheduled, "alerts_raised": len(nodes)}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Simulation complete")

        elif scenario == "pod_crash":
            pods = db.query(Pod).filter(Pod.cluster_id == cluster_id,
                                        Pod.status == "Running").limit(int(params.get("pods", 5))).all()
            _progress(10, "Forcing pod crash loops…")
            for i, pod in enumerate(pods):
                pod.status = "CrashLoopBackOff"
                pod.restarts += 2
                db.commit()
                set_live("pod", pod.id, {"status": "CrashLoopBackOff"}, ttl=duration * 60)
                _progress(15 + i * 12, f"{pod.name} CrashLoopBackOff (restarts {pod.restarts})…")
                await asyncio.sleep(0.5)
            _alert(db, "Multiple CrashLoopBackOff pods", f"{len(pods)} pods restarting repeatedly in {cluster.name}.",
                   "high", "pod", cluster_id, cluster.name)
            await asyncio.sleep(duration * 0.5)
            for pod in pods:
                pod.status = "Running"
                db.commit()
            _progress(95, "Restart policy stabilized pods…")
            run.results = {"pods_crashed": len(pods), "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Simulation complete")

        elif scenario == "container_failure":
            pods = db.query(Pod).filter(Pod.cluster_id == cluster_id,
                                        Pod.status == "Running").limit(int(params.get("pods", 4))).all()
            _progress(10, "Killing primary containers…")
            for i, pod in enumerate(pods):
                pod.status = "Running"
                pod.restarts += 1
                db.commit()
                set_live("pod", pod.id, {"container_down": True}, ttl=duration * 60)
                _progress(20 + i * 15, f"Container killed in {pod.name}…")
                await asyncio.sleep(0.5)
            _alert(db, "Container health-check failure", "Liveness probes failing; containers restarting.",
                   "medium", "pod", cluster_id, cluster.name)
            await asyncio.sleep(duration * 0.6)
            run.results = {"containers_restarted": len(pods), "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Health checks recovered containers")

        elif scenario == "ddos":
            _progress(10, "Starting volumetric flood…")
            set_live("cluster", cluster_id, {"cpu_mult": amp * 0.6, "net_mult": amp}, ttl=duration * 60)
            for i in range(4):
                _progress(20 + i * 12, f"Throughput {int(200 * amp)} Mbps…")
                await asyncio.sleep(0.6)
            _alert(db, f"Possible DDoS on {cluster.name}", f"Inbound traffic at {amp}x baseline; rate limiters engaged.",
                   "critical", "network", cluster_id, cluster.name)
            await asyncio.sleep(duration * 0.6)
            run.results = {"peak_throughput_mbps": int(200 * amp), "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Flood mitigated; traffic normalized")

        elif scenario == "cluster_failure":
            _progress(10, "Cutting cluster control plane…")
            cluster.status = "Unavailable"
            db.commit()
            set_live("cluster", cluster_id, {"status": "Unavailable", "cpu_mult": 0.1}, ttl=duration * 60)
            nodes = db.query(Node).filter(Node.cluster_id == cluster_id).all()
            for node in nodes:
                node.status = "NotReady"
                db.commit()
            _alert(db, f"Cluster {cluster.name} unavailable", "Control plane unreachable; failover triggered.",
                   "critical", "network", cluster_id, cluster.name)
            _progress(40, "Failover: routing traffic to DR cluster…")
            await asyncio.sleep(duration * 0.7)
            _progress(75, "Recovering cluster…")
            await asyncio.sleep(1.0)
            cluster.status = "Healthy"
            db.commit()
            for node in nodes:
                node.status = "Ready"
                db.commit()
            run.results = {"failover_time_s": 18, "nodes_affected": len(nodes), "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Cluster recovered — DR validated")

        elif scenario == "scaling_delay":
            deps = db.query(Deployment).filter(Deployment.cluster_id == cluster_id).limit(3).all()
            _progress(15, "Simulating slow node provisioning…")
            set_live("cluster", cluster_id, {"cpu_mult": 1.6}, ttl=duration * 60)
            _alert(db, "Scale-out delayed: pending capacity", "Node provisioning taking longer than expected; replicas queued.",
                   "medium", "scaling", cluster_id, cluster.name)
            await asyncio.sleep(duration * 0.5)
            _progress(55, "New nodes joining…")
            for i, dep in enumerate(deps):
                _scaling(db, cluster_id, dep.name, "scale_up", dep.replicas, dep.replicas + 1,
                         "Delayed provisioning compensated by predictive buffer.", 0.78, "lstm")
                await asyncio.sleep(0.5)
                _progress(60 + i * 12, f"Compensating {dep.name}…")
            await asyncio.sleep(0.8)
            run.results = {"delay_min": duration, "deployments": len(deps), "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Capacity restored")

        elif scenario == "auto_recovery":
            pods = db.query(Pod).filter(Pod.cluster_id == cluster_id,
                                        Pod.status == "Running").limit(6).all()
            _progress(10, "Injecting multi-failure…")
            for i, pod in enumerate(pods):
                pod.status = "CrashLoopBackOff"
                db.commit()
                await asyncio.sleep(0.3)
            _alert(db, "Automated recovery drill started", "Self-healing pipeline validating restart & reschedule.",
                   "medium", "pod", cluster_id, cluster.name)
            _progress(40, "Self-healing: restarting containers…")
            await asyncio.sleep(duration * 0.6)
            for pod in pods:
                pod.status = "Running"
                pod.phase = "Running"
                db.commit()
            _progress(90, "All workloads healthy again…")
            run.results = {"pods_recovered": len(pods), "recovery_time_s": 22, "alerts_raised": 1}
            run.status = "completed"
            run.finished_at = datetime.now(timezone.utc)
            _progress(100, "Auto recovery validated")

        run.progress = 100
        db.commit()
    except Exception as exc:  # pragma: no cover
        db.rollback()
        run.status = "failed"
        run.results = {**run.results, "error": str(exc)}
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        try:
            loop = asyncio.get_event_loop()
            loop.create_task(publish("simulation", {"run_id": run.id, "scenario": scenario, "progress": -1, "error": str(exc)}))
        except Exception:
            pass
    finally:
        db.close()


def start_scenario(db: Session, user: User | None, scenario: str,
                   params: dict[str, Any]) -> SimulationRun:
    """Persist and launch a simulation scenario."""
    meta = SCENARIOS.get(scenario)
    if meta is None:
        raise KeyError(f"Unknown scenario: {scenario}")
    run = SimulationRun(
        scenario=scenario,
        label=f"{meta['label']} drill ({params.get('cluster_name', 'cluster')})",
        params=params,
        status="running",
        progress=0.0,
        results={},
        created_by=user.username if user else "system",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    from app.core.database import SessionLocal
    from app.core.events import get_background_loop

    task = get_background_loop().create_task(_run_scenario(run.id, SessionLocal, params))
    RUN_TASKS[run.id] = task
    return run


def stop_scenario(db: Session, run_id: int) -> None:
    task = RUN_TASKS.pop(run_id, None)
    if task:
        task.cancel()
    run = db.query(SimulationRun).get(run_id)
    if run:
        run.status = "stopped"
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
