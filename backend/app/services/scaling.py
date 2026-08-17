"""Predictive auto-scaling engine.

Forecasts workload demand for each deployment (CPU/memory) using the ML
ensemble and computes proactive replica recommendations:

    needed = ceil( forecast_p95_demand_mc / (per_pod_capacity_mc) )

where per_pod_capacity = cpu_requests * target_utilization. The engine
produces a confidence score (model agreement + forecast skill), a plain
English reasoning string and the expected resource usage after scaling.
"""
from __future__ import annotations

import math
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Deployment, ScalingEvent, User
from app.ml.engine import ensemble_forecast, generate_workload_series
from app.ml.models import build_model
from app.services.audit import record as audit_record

_TARGETS = {
    "cpu": {"base": 45.0, "amp": 20.0},
    "memory": {"base": 55.0, "amp": 18.0},
}

# Deployment-level decisions use a fast, low-latency ensemble (LSTM/GBM are
# showcased in the Forecast Center; the scaling path must stay sub-second).
FAST_COMPARE = ["moving_average", "arima", "prophet"]

_FC_CACHE: dict[tuple[int, str], tuple[float, dict[str, Any]]] = {}
_FC_TTL = 300.0  # seconds (matches settings.forecast_refresh_minutes)


def _cached_forecast(dep_id: int, metric: str) -> dict[str, Any]:
    import time as _t

    key = (dep_id, metric)
    now = _t.time()
    cached = _FC_CACHE.get(key)
    if cached and now - cached[0] < _FC_TTL:
        return cached[1]
    series = generate_workload_series(f"dep:{dep_id}:{metric}", hours=168, kind=metric,
                                      base=_TARGETS[metric]["base"], amp=_TARGETS[metric]["amp"])
    ens = ensemble_forecast(series, horizon=24, models=FAST_COMPARE)
    result = {
        "forecast": ens["forecast"],
        "p95": _p95(ens["forecast"]),
        "confidence": ens.get("confidence", 0.7),
        "model": ens.get("model", "ensemble"),
        "weights": ens.get("weights", {}),
        "max": max(ens["forecast"]),
    }
    _FC_CACHE[key] = (now, result)
    return result


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(math.ceil(0.95 * len(s)) - 1))
    return s[max(0, idx)]


def current_utilization(db: Session, dep: Deployment) -> tuple[float, float]:
    """Aggregate current CPU/mem utilization % across the deployment's pods."""
    from app.db.models import Pod

    pods = db.query(Pod).filter(Pod.deployment_id == dep.id).all()
    if not pods:
        return 30.0, 40.0
    cpu_util = sum(p.cpu_usage for p in pods) / max(sum(p.cpu_requests for p in pods), 1) * 100.0
    mem_util = sum(p.mem_usage for p in pods) / max(sum(p.mem_requests for p in pods), 1) * 100.0
    return min(99.0, cpu_util), min(99.0, mem_util)


def _forecast_utilization(dep: Deployment, metric: str) -> dict[str, Any]:
    """Cached ensemble forecast of utilization % for a deployment (next 24h)."""
    return _cached_forecast(dep.id, metric)


def recommendation_for_deployment(db: Session, dep: Deployment) -> dict[str, Any]:
    """Compute a predictive scaling recommendation for a single deployment."""
    cpu_util, mem_util = current_utilization(db, dep)
    cpu_fc = _forecast_utilization(dep, "cpu")
    mem_fc = _forecast_utilization(dep, "memory")

    target = dep.target_cpu / 100.0
    per_pod_capacity_mc = max(dep.cpu_requests, 1) * target
    # total requested millicores across replicas
    total_requested_mc = dep.replicas * dep.cpu_requests
    # projected demand in millicores: utilization% * total requested
    projected_demand_mc = (cpu_fc["p95"] / 100.0) * total_requested_mc
    needed = max(1, math.ceil(projected_demand_mc / per_pod_capacity_mc))

    direction = "scale_up" if needed > dep.replicas else ("scale_down" if needed < dep.replicas else "hold")
    confidence = cpu_fc["confidence"]

    if direction == "scale_up":
        reason = (
            f"Ensemble forecast projects CPU P95 at {cpu_fc['p95']:.0f}% (mem {mem_fc['p95']:.0f}%) "
            f"within 24h. Demand of {projected_demand_mc:.0f}m cores exceeds capacity of "
            f"{dep.replicas} × {dep.cpu_requests:.0f}m at {dep.target_cpu:.0f}% target. "
            f"Scaling to {needed} replicas provides headroom for the predicted peak."
        )
    elif direction == "scale_down":
        reason = (
            f"Forecast shows sustained low utilization (CPU P95 {cpu_fc['p95']:.0f}%) for the next "
            f"24h. {dep.replicas} replicas can be reduced to {needed} without SLO risk, "
            f"recovering ~${_pod_cost(dep) * (dep.replicas - needed):.2f}/mo."
        )
    else:
        reason = f"Current capacity matches the forecast envelope (CPU P95 {cpu_fc['p95']:.0f}%). No action recommended."

    expected_usage = {
        "timeline": [
            {"t": i * 3600, "cpu": round(v, 1)}
            for i, v in enumerate(cpu_fc["forecast"][:24])
        ],
        "projected_peak_pct": round(cpu_fc["p95"], 1),
        "post_scale_cpu_pct": round(max(5.0, cpu_fc["p95"] / max(needed / dep.replicas, 0.2)), 1) if direction == "scale_up" else round(cpu_fc["p95"], 1),
    }

    return {
        "deployment_id": dep.id,
        "deployment": dep.name,
        "cluster_id": dep.cluster_id,
        "namespace_id": dep.namespace_id,
        "replicas": dep.replicas,
        "recommended_replicas": needed,
        "direction": direction,
        "confidence": round(confidence, 3),
        "reason": reason,
        "cpu_util": round(cpu_util, 1),
        "mem_util": round(mem_util, 1),
        "cpu_forecast_p95": round(cpu_fc["p95"], 1),
        "mem_forecast_p95": round(mem_fc["p95"], 1),
        "model": "ensemble",
        "expected_usage": expected_usage,
        "target_cpu": dep.target_cpu,
        "min_replicas": dep.min_replicas,
        "max_replicas": dep.max_replicas,
        "scaling_enabled": dep.scaling_enabled,
    }


def _pod_cost(dep: Deployment) -> float:
    """Rough monthly cost of a single replica (compute share)."""
    import random

    rng = random.Random(dep.id)
    return round(12 + dep.cpu_requests / 1000 * 18 + dep.mem_requests / 1024 * 2.2 + rng.uniform(0, 8), 2)


def recommendations(db: Session, cluster_id: int | None = None,
                    limit: int = 12) -> list[dict]:
    q = db.query(Deployment)
    if cluster_id:
        q = q.filter(Deployment.cluster_id == cluster_id)
    deps = q.filter(Deployment.scaling_enabled == True).limit(60).all()  # noqa: E712
    out = []
    for dep in deps:
        try:
            rec = recommendation_for_deployment(db, dep)
            if rec["direction"] != "hold":
                out.append(rec)
        except Exception:
            continue
        if len(out) >= limit:
            break
    out.sort(key=lambda r: r["confidence"], reverse=True)
    return out


def apply_scaling(db: Session, user: User, deployment_id: int,
                  replicas: int, reason: str | None = None, manual: bool = False) -> dict:
    """Apply a scaling action: update deployment + record scaling event + audit."""
    dep = db.query(Deployment).get(deployment_id)
    if dep is None:
        raise ValueError("Deployment not found")
    if replicas < dep.min_replicas or replicas > dep.max_replicas:
        raise ValueError(f"Replicas must be within [{dep.min_replicas}, {dep.max_replicas}]")

    fr = dep.replicas
    direction = "scale_up" if replicas > fr else ("scale_down" if replicas < fr else "hold")
    event = ScalingEvent(
        cluster_id=dep.cluster_id, namespace_id=dep.namespace_id,
        resource_type="deployment", resource_name=dep.name, direction=direction,
        from_replicas=fr, to_replicas=replicas,
        reason=reason or f"{'Manual' if manual else 'Predictive'} scaling to {replicas} replicas.",
        trigger="manual" if manual else "predictive", model="ensemble" if not manual else None,
        confidence=0.95 if manual else 0.85, status="completed",
    )
    db.add(event)
    dep.replicas = replicas
    dep.ready = replicas
    dep.available = replicas
    dep.updated = replicas
    db.commit()
    audit_record(db, user, "scaling.apply", "deployment", dep.id,
                 {"deployment": dep.name, "from": fr, "to": replicas, "manual": manual})
    return {"ok": True, "deployment": dep.name, "from": fr, "to": replicas, "direction": direction}


def scaling_policies(db: Session, cluster_id: int | None = None, limit: int = 50) -> list[dict]:
    q = db.query(Deployment)
    if cluster_id:
        q = q.filter(Deployment.cluster_id == cluster_id)
    deps = q.limit(limit).all()
    return [
        {
            "id": d.id, "deployment": d.name, "cluster_id": d.cluster_id,
            "min_replicas": d.min_replicas, "max_replicas": d.max_replicas,
            "target_cpu": d.target_cpu, "target_mem": d.target_mem,
            "scaling_enabled": d.scaling_enabled, "replicas": d.replicas,
        }
        for d in deps
    ]


def update_policy(db: Session, user: User, policy_id: int, payload: dict) -> dict:
    dep = db.query(Deployment).get(policy_id)
    if dep is None:
        raise ValueError("Policy not found")
    for field in ("min_replicas", "max_replicas", "target_cpu", "target_mem", "scaling_enabled"):
        if field in payload:
            setattr(dep, field, payload[field])
    db.commit()
    audit_record(db, user, "scaling.policy.update", "deployment", dep.id, {"policy": payload})
    return {"ok": True, "id": dep.id}


def forecast_demand(series: list[float], model_name: str, horizon: int) -> dict:
    m = build_model(model_name, horizon=horizon)
    m.fit(series)
    return {"model": model_name, "forecast": m.predict(horizon).tolist()}
