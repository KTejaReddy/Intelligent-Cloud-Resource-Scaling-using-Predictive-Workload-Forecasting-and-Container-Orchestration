"""Workload endpoints: pods, containers, deployments, services."""
from __future__ import annotations

import random
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, model_to_dict, paginate, require_permission
from app.core.database import get_db
from app.db.models import Cluster, Container, Deployment, Namespace, Node as NodeRef, Pod, Service
from app.services.audit import record as audit_record
from app.services.simulator import live_value

router = APIRouter(prefix="/api", tags=["workloads"])


# ------------------------------------------------------------------------ pods
@router.get("/pods")
def list_pods(
    cluster_id: int | None = None, namespace_id: int | None = None, node_id: int | None = None,
    deployment_id: int | None = None, status: str = "", search: str = "",
    page: int = 1, page_size: int = 25, sort: str = "-created_at",
    _: object = Depends(require_permission("pods.view")), db: Session = Depends(get_db),
):
    q = db.query(Pod)
    if cluster_id:
        q = q.filter(Pod.cluster_id == cluster_id)
    if namespace_id:
        q = q.filter(Pod.namespace_id == namespace_id)
    if node_id:
        q = q.filter(Pod.node_id == node_id)
    if deployment_id:
        q = q.filter(Pod.deployment_id == deployment_id)
    if status:
        q = q.filter(Pod.status == status)
    if search:
        q = q.filter(Pod.name.ilike(f"%{search}%"))
    order = {
        "-created_at": Pod.created_at.desc(), "cpu": Pod.cpu_usage, "-cpu": Pod.cpu_usage.desc(),
        "mem": Pod.mem_usage, "-mem": Pod.mem_usage.desc(), "name": Pod.name, "status": Pod.status,
    }.get(sort, Pod.created_at.desc())
    items, meta = paginate(q, page, page_size, order)
    out = []
    for p in items:
        d = model_to_dict(p)
        d["namespace"] = db.query(Namespace.name).filter(Namespace.id == p.namespace_id).scalar()
        d["node"] = _node_name(p.node_id, db)
        d["live_status"] = live_value("pod", p.id, "status", p.status)
        out.append(d)
    return {"items": out, "meta": meta}


def _node_name(node_id, db) -> str | None:
    if node_id is None:
        return None
    return db.query(NodeRef.name).filter(NodeRef.id == node_id).scalar()


@router.get("/pods/{pod_id}")
def pod_detail(pod_id: int, _: object = Depends(require_permission("pods.view")),
               db: Session = Depends(get_db)):
    pod = db.query(Pod).get(pod_id)
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    containers = db.query(Container).filter(Container.pod_id == pod_id).all()
    from app.services.simulator import get_metric_series

    data = model_to_dict(pod)
    data["containers"] = [model_to_dict(c) for c in containers]
    data["cpu_series"] = get_metric_series("pod", pod_id, "cpu", pod.cpu_usage, hours=24, points_per_hour=4)
    data["mem_series"] = get_metric_series("pod", pod_id, "mem", pod.mem_usage, hours=24, points_per_hour=4)
    data["events"] = [
        {"at": pod.created_at.isoformat(), "type": "Scheduled", "message": f"Successfully assigned to node"},
        {"at": pod.started_at.isoformat() if pod.started_at else None, "type": "Started",
         "message": f"Container started (restarts: {pod.restarts})"},
    ]
    return data


@router.post("/pods/{pod_id}/restart")
def restart_pod(pod_id: int, user=Depends(require_permission("pods.manage")),
                db: Session = Depends(get_db)):
    pod = db.query(Pod).get(pod_id)
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    pod.restarts += 1
    pod.status = "Running"
    pod.phase = "Running"
    db.commit()
    audit_record(db, user, "pod.restart", "pod", pod_id, {"pod": pod.name})
    return {"ok": True, "restarts": pod.restarts}


@router.post("/pods/{pod_id}/logs")
def pod_logs(pod_id: int, lines: int = 100, _: object = Depends(require_permission("logs.view")),
             db: Session = Depends(get_db)):
    pod = db.query(Pod).get(pod_id)
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    rng = random.Random(pod_id)
    levels = ["INFO", "INFO", "INFO", "WARN", "ERROR"]
    msgs = [
        "request completed in {}ms".format(rng.randint(2, 900)),
        "cache miss for key user:{}".format(rng.randint(1, 99999)),
        "retrying connection to postgres (attempt {})".format(rng.randint(1, 4)),
        "health check passed",
        "garbage collection finished, freed {}MB".format(rng.randint(1, 512)),
        "received request {} from 10.244.{}".format(rng.randint(1000, 99999), rng.randint(0, 6)),
        "slow query detected (>500ms)",
        "container OOM risk: memory at 91%",
    ]
    return [
        {"t": i * 0.8, "level": rng.choice(levels), "message": rng.choice(msgs)}
        for i in range(min(lines, 200))
    ]


@router.delete("/pods/{pod_id}")
def delete_pod(pod_id: int, user=Depends(require_permission("pods.manage")),
               db: Session = Depends(get_db)):
    pod = db.query(Pod).get(pod_id)
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    db.query(Container).filter(Container.pod_id == pod_id).delete(synchronize_session=False)
    db.delete(pod)
    db.commit()
    audit_record(db, user, "pod.delete", "pod", pod_id)
    return {"ok": True}


# ------------------------------------------------------------------ containers
@router.get("/containers")
def list_containers(
    pod_id: int | None = None, status: str = "", health: str = "", search: str = "",
    page: int = 1, page_size: int = 25,
    _: object = Depends(require_permission("containers.view")), db: Session = Depends(get_db),
):
    q = db.query(Container)
    if pod_id:
        q = q.filter(Container.pod_id == pod_id)
    if status:
        q = q.filter(Container.status == status)
    if health:
        q = q.filter(Container.health == health)
    if search:
        q = q.filter(Container.image.ilike(f"%{search}%"))
    items, meta = paginate(q, page, page_size, Container.id)
    out = []
    for c in items:
        d = model_to_dict(c)
        pod = db.query(Pod).get(c.pod_id)
        d["pod_name"] = pod.name if pod else None
        d["cluster_id"] = pod.cluster_id if pod else None
        out.append(d)
    return {"items": out, "meta": meta}


@router.get("/containers/stats")
def container_stats(_: object = Depends(require_permission("containers.view")),
                    db: Session = Depends(get_db)):
    from collections import Counter

    statuses = Counter(s for (s,) in db.query(Container.status).all())
    health = Counter(h for (h,) in db.query(Container.health).all())
    return {"status": [{"name": k, "value": v} for k, v in statuses.most_common()],
            "health": [{"name": k, "value": v} for k, v in health.most_common()]}


# --------------------------------------------------------------- deployments
@router.get("/deployments")
def list_deployments(
    cluster_id: int | None = None, namespace_id: int | None = None, status: str = "",
    search: str = "", page: int = 1, page_size: int = 25, sort: str = "name",
    _: object = Depends(require_permission("deployments.view")), db: Session = Depends(get_db),
):
    q = db.query(Deployment)
    if cluster_id:
        q = q.filter(Deployment.cluster_id == cluster_id)
    if namespace_id:
        q = q.filter(Deployment.namespace_id == namespace_id)
    if status:
        q = q.filter(Deployment.status == status)
    if search:
        q = q.filter(Deployment.name.ilike(f"%{search}%"))
    order = {"name": Deployment.name, "replicas": Deployment.replicas,
             "-replicas": Deployment.replicas.desc(),
             "ready": Deployment.ready, "status": Deployment.status}.get(sort, Deployment.name)
    items, meta = paginate(q, page, page_size, order)
    out = []
    for d in items:
        row = model_to_dict(d)
        row["namespace"] = db.query(Namespace.name).filter(Namespace.id == d.namespace_id).scalar()
        row["cluster"] = db.query(Cluster.name).filter(Cluster.id == d.cluster_id).scalar()
        row["cpu_util"] = round(_deployment_cpu_util(db, d.id), 1)
        out.append(row)
    return {"items": out, "meta": meta}


def _deployment_cpu_util(db: Session, deployment_id: int) -> float:
    pods = db.query(Pod).filter(Pod.deployment_id == deployment_id).all()
    if not pods:
        return 0.0
    used = sum(p.cpu_usage for p in pods)
    req = sum(p.cpu_requests for p in pods)
    return min(100.0, used / max(req, 1) * 100.0)


class DeploymentCreate(BaseModel):
    name: str
    cluster_id: int
    namespace_id: int
    image: str
    replicas: int = 1
    cpu_requests: float = 250
    mem_requests: float = 512
    min_replicas: int = 1
    max_replicas: int = 10
    target_cpu: float = 65


@router.post("/deployments", status_code=201)
def create_deployment(body: DeploymentCreate, user=Depends(require_permission("deployments.manage")),
                      db: Session = Depends(get_db)):
    dep = Deployment(name=body.name, cluster_id=body.cluster_id, namespace_id=body.namespace_id,
                     image=body.image, replicas=body.replicas, ready=body.replicas,
                     available=body.replicas, updated=body.replicas, status="Available",
                     cpu_requests=body.cpu_requests, mem_requests=body.mem_requests,
                     cpu_limits=body.cpu_requests * 2, mem_limits=body.mem_requests * 2,
                     min_replicas=body.min_replicas, max_replicas=body.max_replicas,
                     target_cpu=body.target_cpu, labels={"app": body.name})
    db.add(dep)
    db.commit()
    audit_record(db, user, "deployment.create", "deployment", dep.id, {"name": dep.name})
    return model_to_dict(dep)


@router.patch("/deployments/{deployment_id}")
def update_deployment(deployment_id: int, body: dict,
                      user=Depends(require_permission("deployments.manage")),
                      db: Session = Depends(get_db)):
    dep = db.query(Deployment).get(deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    for f in ("image", "strategy", "cpu_requests", "mem_requests", "cpu_limits", "mem_limits",
              "min_replicas", "max_replicas", "target_cpu", "target_mem", "scaling_enabled"):
        if f in body and body[f] is not None:
            setattr(dep, f, body[f])
    db.commit()
    audit_record(db, user, "deployment.update", "deployment", deployment_id, {"changes": body})
    return model_to_dict(dep)


@router.post("/deployments/{deployment_id}/scale")
def scale_deployment(deployment_id: int, body: dict,
                     user=Depends(require_permission("scaling.apply")),
                     db: Session = Depends(get_db)):
    from app.services.scaling import apply_scaling

    replicas = int(body.get("replicas"))
    try:
        result = apply_scaling(db, user, deployment_id, replicas,
                               reason=body.get("reason"), manual=body.get("manual", True))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return result


@router.post("/deployments/{deployment_id}/rollout-restart")
def rollout_restart(deployment_id: int, user=Depends(require_permission("deployments.manage")),
                    db: Session = Depends(get_db)):
    dep = db.query(Deployment).get(deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    db.query(Pod).filter(Pod.deployment_id == deployment_id).update(
        {"status": "Running", "restarts": Pod.restarts + 1}, synchronize_session=False)
    db.commit()
    audit_record(db, user, "deployment.rollout_restart", "deployment", deployment_id)
    return {"ok": True, "message": f"Rollout restart triggered for {dep.name}"}


@router.delete("/deployments/{deployment_id}")
def delete_deployment(deployment_id: int, user=Depends(require_permission("deployments.manage")),
                      db: Session = Depends(get_db)):
    dep = db.query(Deployment).get(deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    db.query(Pod).filter(Pod.deployment_id == deployment_id).delete(synchronize_session=False)
    db.delete(dep)
    db.commit()
    audit_record(db, user, "deployment.delete", "deployment", deployment_id)
    return {"ok": True}


# ------------------------------------------------------------------- services
@router.get("/services")
def list_services(cluster_id: int | None = None, namespace_id: int | None = None,
                  kind: str = "", search: str = "",
                  _: object = Depends(require_permission("services.view")),
                  db: Session = Depends(get_db)):
    q = db.query(Service)
    if cluster_id:
        q = q.filter(Service.cluster_id == cluster_id)
    if namespace_id:
        q = q.filter(Service.namespace_id == namespace_id)
    if kind:
        q = q.filter(Service.kind == kind)
    if search:
        q = q.filter(Service.name.ilike(f"%{search}%"))
    items = q.order_by(Service.name).limit(500).all()
    out = []
    for s in items:
        d = model_to_dict(s)
        d["namespace"] = db.query(Namespace.name).filter(Namespace.id == s.namespace_id).scalar()
        out.append(d)
    return {"items": out}


@router.post("/services", status_code=201)
def create_service(body: dict, user=Depends(require_permission("services.manage")),
                   db: Session = Depends(get_db)):
    svc = Service(name=body["name"], cluster_id=body["cluster_id"], namespace_id=body["namespace_id"],
                  kind=body.get("kind", "ClusterIP"), ports=body.get("ports", []),
                  selector=body.get("selector", {}))
    db.add(svc)
    db.commit()
    audit_record(db, user, "service.create", "service", svc.id, {"name": svc.name})
    return model_to_dict(svc)


@router.delete("/services/{service_id}")
def delete_service(service_id: int, user=Depends(require_permission("services.manage")),
                   db: Session = Depends(get_db)):
    svc = db.query(Service).get(service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    db.delete(svc)
    db.commit()
    audit_record(db, user, "service.delete", "service", service_id)
    return {"ok": True}
