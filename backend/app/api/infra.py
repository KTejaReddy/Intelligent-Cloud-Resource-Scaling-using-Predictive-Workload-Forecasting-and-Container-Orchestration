"""Infrastructure endpoints: clusters, nodes, namespaces."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, model_to_dict, paginate, require_permission
from app.core.database import get_db
from app.db.models import Cluster, Deployment, Namespace, Node, Pod, Service
from app.services.audit import record as audit_record
from app.services.simulator import cluster_aggregate_series, live_value, set_live

router = APIRouter(prefix="/api", tags=["infrastructure"])


# -------------------------------------------------------------------- clusters
@router.get("/clusters")
def list_clusters(
    search: str = "", provider: str = "", status: str = "", region: str = "",
    page: int = 1, page_size: int = 20, sort: str = "name",
    _: object = Depends(require_permission("clusters.view")), db: Session = Depends(get_db),
):
    q = db.query(Cluster)
    if search:
        q = q.filter(Cluster.name.ilike(f"%{search}%"))
    if provider:
        q = q.filter(Cluster.provider == provider)
    if status:
        q = q.filter(Cluster.status == status)
    if region:
        q = q.filter(Cluster.region.ilike(f"%{region}%"))
    order = {"name": Cluster.name, "-name": Cluster.name.desc(), "nodes": Cluster.node_count,
             "-nodes": Cluster.node_count.desc(), "cpu": Cluster.cpu_usage, "-cpu": Cluster.cpu_usage.desc(),
             "cost": Cluster.cost_monthly, "-cost": Cluster.cost_monthly.desc()}.get(sort, Cluster.name)
    items, meta = paginate(q, page, page_size, order)
    return {"items": [model_to_dict(c) for c in items], "meta": meta}


@router.get("/clusters/{cluster_id}")
def cluster_detail(cluster_id: int, _: object = Depends(require_permission("clusters.view")),
                   db: Session = Depends(get_db)):
    cluster = db.query(Cluster).get(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")
    nodes = db.query(Node).filter(Node.cluster_id == cluster_id).all()
    pods = db.query(Pod).filter(Pod.cluster_id == cluster_id).all()
    deps = db.query(Deployment).filter(Deployment.cluster_id == cluster_id).all()
    svcs = db.query(Service).filter(Service.cluster_id == cluster_id).all()
    data = model_to_dict(cluster)
    data["nodes"] = [model_to_dict(n) for n in nodes[:40]]
    data["node_count"] = len(nodes)
    data["pod_count"] = len(pods)
    data["deployment_count"] = len(deps)
    data["service_count"] = len(svcs)
    data["running_pods"] = sum(1 for p in pods if p.status == "Running")
    data["cpu_series"] = cluster_aggregate_series(cluster_id, "cpu", hours=24, points_per_hour=4)
    data["mem_series"] = cluster_aggregate_series(cluster_id, "mem", hours=24, points_per_hour=4)
    data["net_series"] = cluster_aggregate_series(cluster_id, "net_in", hours=24, points_per_hour=4)
    return data


@router.post("/clusters", status_code=201)
def create_cluster(body: dict, user=Depends(require_permission("clusters.manage")),
                   db: Session = Depends(get_db)):
    required = ["name", "provider", "region"]
    for f in required:
        if f not in body or not body[f]:
            raise HTTPException(status_code=422, detail=f"Missing field: {f}")
    cluster = Cluster(
        name=body["name"], provider=body["provider"], region=body["region"],
        version=body.get("version", "1.30.2"), status=body.get("status", "Healthy"),
        cpu_total=body.get("cpu_total", 0), mem_total=body.get("mem_total", 0),
        api_endpoint=body.get("api_endpoint"), labels=body.get("labels", {}),
    )
    db.add(cluster)
    db.commit()
    audit_record(db, user, "cluster.create", "cluster", cluster.id, {"name": cluster.name})
    return model_to_dict(cluster)


@router.patch("/clusters/{cluster_id}")
def update_cluster(cluster_id: int, body: dict, user=Depends(require_permission("clusters.manage")),
                   db: Session = Depends(get_db)):
    cluster = db.query(Cluster).get(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")
    for f in ("name", "provider", "region", "version", "status", "api_endpoint", "labels"):
        if f in body and body[f] is not None:
            setattr(cluster, f, body[f])
    db.commit()
    audit_record(db, user, "cluster.update", "cluster", cluster_id, {"changes": body})
    return model_to_dict(cluster)


@router.delete("/clusters/{cluster_id}")
def delete_cluster(cluster_id: int, user=Depends(require_permission("clusters.manage")),
                   db: Session = Depends(get_db)):
    cluster = db.query(Cluster).get(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")
    db.query(Pod).filter(Pod.cluster_id == cluster_id).delete(synchronize_session=False)
    db.query(Node).filter(Node.cluster_id == cluster_id).delete(synchronize_session=False)
    db.query(Deployment).filter(Deployment.cluster_id == cluster_id).delete(synchronize_session=False)
    db.delete(cluster)
    db.commit()
    audit_record(db, user, "cluster.delete", "cluster", cluster_id, {"name": cluster.name})
    return {"ok": True}


@router.get("/clusters/{cluster_id}/topology")
def cluster_topology(cluster_id: int, _: object = Depends(require_permission("clusters.view")),
                     db: Session = Depends(get_db)):
    cluster = db.query(Cluster).get(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")
    nodes = db.query(Node).filter(Node.cluster_id == cluster_id).all()
    pods = db.query(Pod).filter(Pod.cluster_id == cluster_id).all()
    return {
        "cluster": model_to_dict(cluster),
        "nodes": [{"id": n.id, "name": n.name, "status": n.status, "cpu": n.cpu_usage,
                   "mem": n.mem_usage, "pods": sum(1 for p in pods if p.node_id == n.id),
                   "instance_type": n.instance_type} for n in nodes],
        "pods": [{"id": p.id, "name": p.name, "status": p.status, "node_id": p.node_id,
                  "namespace": p.namespace_id, "cpu": p.cpu_usage, "mem": p.mem_usage} for p in pods],
    }


# ----------------------------------------------------------------------- nodes
@router.get("/nodes")
def list_nodes(
    cluster_id: int | None = None, status: str = "", search: str = "", provider: str = "",
    page: int = 1, page_size: int = 20, sort: str = "name",
    _: object = Depends(require_permission("nodes.view")), db: Session = Depends(get_db),
):
    q = db.query(Node)
    if cluster_id:
        q = q.filter(Node.cluster_id == cluster_id)
    if status:
        q = q.filter(Node.status == status)
    if search:
        q = q.filter(Node.name.ilike(f"%{search}%"))
    if provider:
        q = q.filter(Node.provider == provider)
    order = {"name": Node.name, "cpu": Node.cpu_usage, "-cpu": Node.cpu_usage.desc(),
             "mem": Node.mem_usage, "-mem": Node.mem_usage.desc(),
             "cost": Node.cost_monthly, "-cost": Node.cost_monthly.desc()}.get(sort, Node.name)
    items, meta = paginate(q, page, page_size, order)
    out = []
    for n in items:
        d = model_to_dict(n)
        d["pod_count"] = db.query(Pod).filter(Pod.node_id == n.id).count()
        d["live_status"] = live_value("node", n.id, "status", n.status)
        out.append(d)
    return {"items": out, "meta": meta}


@router.get("/nodes/{node_id}")
def node_detail(node_id: int, _: object = Depends(require_permission("nodes.view")),
                db: Session = Depends(get_db)):
    node = db.query(Node).get(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    pods = db.query(Pod).filter(Pod.node_id == node_id).all()
    from app.services.simulator import get_metric_series

    data = model_to_dict(node)
    data["pods"] = [model_to_dict(p) for p in pods[:50]]
    data["cpu_series"] = get_metric_series("node", node_id, "cpu", node.cpu_usage, hours=24, points_per_hour=4)
    data["mem_series"] = get_metric_series("node", node_id, "mem", node.mem_usage, hours=24, points_per_hour=4)
    data["net_series"] = get_metric_series("node", node_id, "net_in", node.net_in, hours=24, points_per_hour=4)
    return data


@router.patch("/nodes/{node_id}")
def update_node(node_id: int, body: dict, user=Depends(require_permission("nodes.manage")),
                db: Session = Depends(get_db)):
    node = db.query(Node).get(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    for f in ("labels", "taints"):
        if f in body:
            setattr(node, f, body[f])
    db.commit()
    audit_record(db, user, "node.update", "node", node_id, {"changes": body})
    return model_to_dict(node)


@router.post("/nodes/{node_id}/cordon")
def cordon_node(node_id: int, cordon: bool = True, user=Depends(require_permission("nodes.manage")),
                db: Session = Depends(get_db)):
    node = db.query(Node).get(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    node.cordoned = cordon
    node.status = "SchedulingDisabled" if cordon else "Ready"
    db.commit()
    audit_record(db, user, "node.cordon" if cordon else "node.uncordon", "node", node_id, {"node": node.name})
    return model_to_dict(node)


@router.post("/nodes/{node_id}/drain")
def drain_node(node_id: int, user=Depends(require_permission("nodes.manage")),
               db: Session = Depends(get_db)):
    node = db.query(Node).get(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    pods = db.query(Pod).filter(Pod.node_id == node_id, Pod.status == "Running").all()
    rescheduled = 0
    alt = db.query(Node).filter(Node.cluster_id == node.cluster_id,
                                Node.status == "Ready", Node.id != node_id).first()
    for p in pods:
        p.status = "Running"
        p.node_id = alt.id if alt else p.node_id
        rescheduled += 1
    node.cordoned = True
    node.status = "SchedulingDisabled"
    db.commit()
    audit_record(db, user, "node.drain", "node", node_id, {"pods_rescheduled": rescheduled})
    return {"ok": True, "pods_rescheduled": rescheduled}


# ------------------------------------------------------------------ namespaces
@router.get("/namespaces")
def list_namespaces(cluster_id: int | None = None, search: str = "",
                    _: object = Depends(require_permission("namespaces.view")),
                    db: Session = Depends(get_db)):
    q = db.query(Namespace)
    if cluster_id:
        q = q.filter(Namespace.cluster_id == cluster_id)
    if search:
        q = q.filter(Namespace.name.ilike(f"%{search}%"))
    items = q.order_by(Namespace.cluster_id, Namespace.name).all()
    out = []
    for ns in items:
        d = model_to_dict(ns)
        d["cluster_name"] = db.query(Cluster.name).filter(Cluster.id == ns.cluster_id).scalar()
        d["pods"] = db.query(Pod).filter(Pod.namespace_id == ns.id).count()
        d["deployments"] = db.query(Deployment).filter(Deployment.namespace_id == ns.id).count()
        d["services"] = db.query(Service).filter(Service.namespace_id == ns.id).count()
        out.append(d)
    return {"items": out}


@router.post("/namespaces", status_code=201)
def create_namespace(body: dict, user=Depends(require_permission("namespaces.manage")),
                     db: Session = Depends(get_db)):
    existing = db.query(Namespace).filter(Namespace.cluster_id == body.get("cluster_id"),
                                          Namespace.name == body.get("name")).first()
    if existing:
        raise HTTPException(status_code=409, detail="Namespace already exists in cluster")
    ns = Namespace(cluster_id=body.get("cluster_id"), name=body.get("name"),
                   labels=body.get("labels", {}))
    db.add(ns)
    db.commit()
    audit_record(db, user, "namespace.create", "namespace", ns.id, {"name": ns.name})
    return model_to_dict(ns)


@router.delete("/namespaces/{namespace_id}")
def delete_namespace(namespace_id: int, user=Depends(require_permission("namespaces.manage")),
                     db: Session = Depends(get_db)):
    ns = db.query(Namespace).get(namespace_id)
    if not ns:
        raise HTTPException(status_code=404, detail="Namespace not found")
    db.query(Pod).filter(Pod.namespace_id == namespace_id).delete(synchronize_session=False)
    db.delete(ns)
    db.commit()
    audit_record(db, user, "namespace.delete", "namespace", namespace_id, {"name": ns.name})
    return {"ok": True}
