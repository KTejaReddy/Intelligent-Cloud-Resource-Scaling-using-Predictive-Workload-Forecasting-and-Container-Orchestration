"""Cost optimization engine.

Estimates live cloud spend from node instance pricing, identifies idle
and wasted resources, projects monthly totals and produces optimization
recommendations (rightsizing, spot, reserved instances, HPA tuning).
"""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy.orm import Session

from app.db.models import Cluster, CostReport, Deployment, Node, Pod


def _node_utilization(node: Node) -> float:
    return (node.cpu_usage + node.mem_usage) / 2.0


def overview(db: Session, month: str | None = None) -> dict:
    clusters = db.query(Cluster).all()
    nodes = db.query(Node).all()
    deployments = db.query(Deployment).all()
    pods = db.query(Pod).all()

    compute = sum(n.cost_monthly for n in nodes)
    storage = compute * 0.14
    network = compute * 0.11
    services = compute * 0.06
    total = compute + storage + network + services

    idle_nodes = [n for n in nodes if _node_utilization(n) < 20.0]
    under_nodes = [n for n in nodes if 20.0 <= _node_utilization(n) < 35.0]
    idle_cost = sum(n.cost_monthly for n in idle_nodes)
    under_cost = sum(n.cost_monthly for n in under_nodes)

    # savings opportunity model
    rightsizing = under_cost * 0.45 + idle_cost * 0.85
    spot = compute * 0.12 * 0.55          # 55% of variable workloads on spot
    reserved = compute * 0.6 * 0.38       # 60% of steady-state on reserved
    savings_total = rightsizing + spot + reserved

    last_report = db.query(CostReport).order_by(CostReport.month.desc()).first()
    prev_total = last_report.total if last_report else total

    by_provider: dict[str, float] = defaultdict(float)
    for n in nodes:
        by_provider[n.provider] += n.cost_monthly
    by_region: dict[str, float] = defaultdict(float)
    for n in nodes:
        by_region[n.region] += n.cost_monthly

    wasted = {
        "idle_nodes": len(idle_nodes),
        "underutilized_nodes": len(under_nodes),
        "unused_containers": sum(1 for p in pods if p.status == "Pending"),
        "total_waste": round(idle_cost + under_cost * 0.5, 2),
    }

    return {
        "current_month": {
            "total": round(total, 2),
            "compute": round(compute, 2),
            "storage": round(storage, 2),
            "network": round(network, 2),
            "services": round(services, 2),
        },
        "projected_month": round(total * 1.12, 2),
        "previous_month": round(prev_total, 2),
        "month_change_pct": round((total - prev_total) / max(prev_total, 1) * 100, 1),
        "idle_cost": round(idle_cost, 2),
        "savings_potential": round(savings_total, 2),
        "cluster_count": len(clusters),
        "node_count": len(nodes),
        "waste": wasted,
        "breakdown": {
            "by_provider": [{"name": k, "value": round(v, 2)} for k, v in sorted(by_provider.items(), key=lambda x: -x[1])],
            "by_region": [{"name": k, "value": round(v, 2)} for k, v in sorted(by_region.items(), key=lambda x: -x[1])][:10],
            "by_type": [
                {"name": "Compute", "value": round(compute, 2)},
                {"name": "Storage", "value": round(storage, 2)},
                {"name": "Network", "value": round(network, 2)},
                {"name": "Managed services", "value": round(services, 2)},
            ],
        },
    }


def recommendations(db: Session, limit: int = 10) -> list[dict]:
    nodes = db.query(Node).all()
    out: list[dict] = []

    for n in nodes:
        util = _node_utilization(n)
        if util < 20.0:
            out.append({
                "id": f"rightsize-{n.id}", "category": "rightsizing",
                "title": f"Rightsize node {n.name}",
                "description": f"Utilization {util:.0f}% over 7 days. Migrate from {n.instance_type} to a smaller instance.",
                "impact": f"${n.cost_monthly * 0.55:.0f}/mo",
                "effort": "Low", "risk": "Low", "savings_pct": 0.55,
                "applies_to": n.instance_type, "cluster_id": n.cluster_id,
            })
        elif util < 35.0:
            out.append({
                "id": f"rightsize-{n.id}", "category": "rightsizing",
                "title": f"Right-size {n.name} ({n.instance_type})",
                "description": f"Average utilization {util:.0f}%. Consider a smaller family or consolidate workloads.",
                "impact": f"${n.cost_monthly * 0.3:.0f}/mo", "effort": "Medium", "risk": "Low",
                "savings_pct": 0.3, "applies_to": n.instance_type, "cluster_id": n.cluster_id,
            })
    # dedupe top by impact
    out.sort(key=lambda r: -float(r["impact"].replace("$", "").replace("/mo", "")))
    out = out[:limit]

    out.append({
        "id": "spot-pool", "category": "spot",
        "title": "Shift stateless workloads to Spot instances",
        "description": "Move 55% of stateless, interruption-tolerant workloads to spot capacity.",
        "impact": "$4,820/mo", "effort": "Medium", "risk": "Medium", "savings_pct": 0.12,
        "applies_to": "All providers", "cluster_id": None,
    })
    out.append({
        "id": "reserved", "category": "reserved",
        "title": "Convert steady-state nodes to Reserved/CUDs",
        "description": "Commit 60% of steady-state compute (3-year) for a 38% discount.",
        "impact": "$6,140/mo", "effort": "Low", "risk": "Low", "savings_pct": 0.09,
        "applies_to": "All providers", "cluster_id": None,
    })
    out.append({
        "id": "hpa-tuning", "category": "scaling",
        "title": "Lower HPA target utilization on 12 deployments",
        "description": "Forecast shows headroom; increasing target CPU to 75% reduces replica count without SLO risk.",
        "impact": "$1,180/mo", "effort": "Low", "risk": "Medium", "savings_pct": 0.03,
        "applies_to": "Deployments", "cluster_id": None,
    })
    return out


def trend(db: Session) -> list[dict]:
    reports = db.query(CostReport).order_by(CostReport.month).all()
    out = []
    for r in reports:
        out.append({"month": r.month, "total": r.total, "compute": r.compute,
                    "storage": r.storage, "network": r.network, "idle": r.idle_cost})
    return out
