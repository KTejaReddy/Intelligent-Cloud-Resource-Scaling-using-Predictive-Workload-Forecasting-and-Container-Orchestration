"""Deterministic enterprise-scale mock data generator.

Generates a realistic multi-cloud fleet:
  20+ clusters, 500+ nodes, 5000+ pods, 10000+ containers, deployments,
  services, scaling events, alerts, forecasts, cost reports, audit & logs.

All values are seeded (rng = random.Random(42)) so every boot reproduces
the same fleet, while the runtime simulator adds live dynamics on top.
"""
from __future__ import annotations

import random
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.core.security import encrypt_value, hash_password
from app.db.models import (
    Alert,
    ApiKey,
    AuditLog,
    Cluster,
    Container,
    CostReport,
    Deployment,
    Forecast,
    Integration,
    LogEntry,
    Namespace,
    Node,
    Notification,
    Pod,
    ScalingEvent,
    Service,
    Setting,
    SimulationRun,
    User,
)

rng = random.Random(42)

# ------------------------------------------------------------------ constants
PROVIDERS = {
    "aws": ["us-east-1", "us-west-2", "eu-west-1", "ap-south-1", "ap-southeast-1"],
    "azure": ["eastus", "westeurope", "southeastasia", "centralindia"],
    "gcp": ["us-central1", "europe-west1", "asia-south1", "us-east4"],
    "digitalocean": ["nyc1", "sfo3", "blr1", "fra1"],
    "oracle": ["us-ashburn-1", "eu-frankfurt-1", "ap-mumbai-1"],
    "openstack": ["region-a", "region-b"],
    "onprem": ["dc-1", "dc-2"],
}

INSTANCE_TYPES: dict[str, list[tuple]] = {
    "aws": [
        ("t3.medium", 2, 4, 0.0416), ("t3.large", 2, 8, 0.0832), ("m5.large", 2, 8, 0.096),
        ("m5.xlarge", 4, 16, 0.192), ("c5.xlarge", 4, 8, 0.17), ("r5.xlarge", 4, 32, 0.228),
        ("m5.2xlarge", 8, 32, 0.384), ("r5.2xlarge", 8, 64, 0.456),
    ],
    "azure": [
        ("Standard_B2s", 2, 4, 0.0416), ("Standard_D2s_v3", 2, 8, 0.096),
        ("Standard_D4s_v3", 4, 16, 0.192), ("Standard_E4s_v3", 4, 32, 0.252),
        ("Standard_D8s_v3", 8, 32, 0.384), ("Standard_E8s_v3", 8, 64, 0.504),
    ],
    "gcp": [
        ("e2-medium", 2, 4, 0.0416), ("e2-standard-2", 2, 8, 0.085),
        ("e2-standard-4", 4, 16, 0.170), ("n2-standard-4", 4, 16, 0.190),
        ("n2-standard-8", 8, 32, 0.380), ("n2-highmem-8", 8, 64, 0.526),
    ],
    "digitalocean": [
        ("s-2vcpu-4gb", 2, 4, 0.0455), ("s-2vcpu-8gb", 2, 8, 0.086),
        ("s-4vcpu-8gb", 4, 8, 0.144), ("s-8vcpu-16gb", 8, 16, 0.288),
    ],
    "oracle": [
        ("VM.Standard.E2.1.Micro", 1, 1, 0.01), ("VM.Standard.E4.Flex", 2, 8, 0.07),
        ("VM.Standard.E4.Flex.4", 4, 16, 0.14), ("VM.Standard.E4.Flex.8", 8, 32, 0.28),
    ],
    "openstack": [
        ("m1.medium", 2, 4, 0.035), ("m1.large", 4, 8, 0.07), ("m1.xlarge", 8, 16, 0.14),
    ],
    "onprem": [
        ("baremetal-16c", 16, 64, 0.045), ("baremetal-32c", 32, 128, 0.085),
    ],
}

NAMESPACE_POOL = [
    "default", "kube-system", "kube-public", "kube-node-lease", "prod", "staging",
    "dev", "platform", "observability", "data", "ingress", "payments", "analytics",
    "ml", "ai", "cicd", "storage", "security", "ecommerce", "iot",
]

SERVICES_POOL = [
    "api-gateway", "auth-service", "user-service", "payment-service", "order-service",
    "inventory-service", "cart-service", "notification-service", "email-service",
    "search-service", "recommendation-engine", "billing-service", "reporting-service",
    "analytics-pipeline", "stream-ingestor", "cache-service", "db-proxy",
    "file-processor", "video-encoder", "ml-inference", "model-trainer",
    "feature-store", "event-bus", "config-server", "discovery-service",
    "rate-limiter", "captcha-service", "sms-gateway", "webhook-relay", "chat-service",
]

IMAGES = {
    "api-gateway": "envoyproxy/envoy:v1.30.0",
    "auth-service": "cloudpilot/auth-service:3.2.1",
    "user-service": "cloudpilot/user-service:2.8.0",
    "payment-service": "cloudpilot/payment-service:4.1.5",
    "order-service": "cloudpilot/order-service:3.9.2",
    "inventory-service": "cloudpilot/inventory-service:1.7.4",
    "notification-service": "cloudpilot/notification-service:2.2.0",
    "recommendation-engine": "cloudpilot/recommendation:0.9.8",
    "analytics-pipeline": "cloudpilot/analytics:1.4.3",
    "stream-ingestor": "cloudpilot/ingestor:2.0.1",
    "ml-inference": "cloudpilot/ml-inference:1.12.0",
    "event-bus": "cloudpilot/event-bus:5.0.0",
    "redis": "redis:7.2-alpine",
    "postgres": "postgres:16-alpine",
    "nginx": "nginx:1.27-alpine",
}

ALERT_TEMPLATES = [
    ("High CPU utilization on {resource}", "CPU utilization exceeded 85% for 15 consecutive minutes on {resource}.", "cpu", "high"),
    ("High memory utilization on {resource}", "Memory usage exceeded 90% on {resource}; OOM risk detected.", "memory", "high"),
    ("Node {resource} is NotReady", "Kubelet heartbeat missing for 5 minutes. Node {resource} moved to NotReady.", "node", "critical"),
    ("Pod {resource} is CrashLoopBackOff", "Container restarting repeatedly in pod {resource}. Last 10 restarts within 20 minutes.", "pod", "high"),
    ("Scaling action failed for {resource}", "Predictive scaling action for {resource} could not be applied. HPA backoff active.", "scaling", "critical"),
    ("Disk pressure on node {resource}", "Node {resource} disk usage exceeded 85%. Pods at risk of eviction.", "disk", "high"),
    ("Network outage detected on {resource}", "Packet loss above 20% on network path to {resource}.", "network", "critical"),
    ("Prediction confidence degraded for {resource}", "Ensemble forecast confidence dropped below 60% for {resource}.", "prediction", "medium"),
    ("Latency SLO breach on {resource}", "P95 latency above 500ms for {resource} in the last hour.", "latency", "medium"),
    ("Cost anomaly detected in {resource}", "Projected monthly spend for {resource} is 18% above budget.", "cost", "medium"),
    ("Unusual login activity for user {resource}", "Multiple failed login attempts detected for user {resource}.", "security", "high"),
    ("Certificate expiring for {resource}", "TLS certificate for {resource} expires within 7 days.", "security", "medium"),
]

LOG_TEMPLATES = [
    ("kubelet", "Successfully synced pod {pod}"),
    ("kubelet", "Container {pod} started"),
    ("kubelet", "Failed to pull image \"{img}\": connection refused"),
    ("kube-apiserver", "PATCH /api/v1/namespaces/{ns}/pods/{pod} (200)"),
    ("kube-apiserver", "authentication failed for user {user}"),
    ("scheduler", "Successfully assigned {pod} to {node}"),
    ("scheduler", "0/8 nodes are available: 2 Insufficient cpu, 3 node(s) had taint"),
    ("container-runtime", "Started container {pod} with command [/bin/sh -c \"node app.js\"]"),
    ("container-runtime", "Container {pod} exited with code 137 (OOMKilled)"),
    ("cloud-controller", "Ensured load balancer service {svc}"),
    ("ingress-nginx", "10.0.2.15 - - [GET] /api/v2/orders 200 12ms"),
    ("coredns", "[INFO] plugin/reload: Running configuration"),
    ("prometheus", "ts=... msg=\"Scrape failed\" target=http://{pod}:8080/metrics err=\"connection refused\""),
    ("cloudpilot", "Forecast job completed for {deployment} (model=prophet, rmse=4.21)"),
    ("cloudpilot", "Scaling decision: {deployment} 4 -> 6 replicas (confidence 0.87)"),
]

INTEGRATIONS = [
    ("AWS Cloud", "cloud", "aws", "https://console.aws.amazon.com", "☁️"),
    ("Microsoft Azure", "cloud", "azure", "https://portal.azure.com", "🔷"),
    ("Google Cloud", "cloud", "gcp", "https://console.cloud.google.com", "🟢"),
    ("DigitalOcean", "cloud", "digitalocean", "https://cloud.digitalocean.com", "🌊"),
    ("Oracle Cloud", "cloud", "oracle", "https://cloud.oracle.com", "🟥"),
    ("OpenStack", "cloud", "openstack", "https://horizon.example.com", "☁️"),
    ("Kubernetes API", "kubernetes", "kubernetes", "https://api.k8s.example.com", "⎈"),
    ("Docker Engine", "kubernetes", "docker", "unix:///var/run/docker.sock", "🐳"),
    ("Helm", "kubernetes", "helm", "https://artifacthub.io", "⛑️"),
    ("Prometheus", "monitoring", "prometheus", "http://prometheus:9090", "📊"),
    ("Grafana", "monitoring", "grafana", "https://grafana.example.com", "📈"),
    ("Node Exporter", "monitoring", "node_exporter", "http://node-exporter:9100", "🖥️"),
    ("GitHub", "ci_cd", "github", "https://github.com", "🐙"),
    ("GitLab", "ci_cd", "gitlab", "https://gitlab.com", "🦊"),
    ("Jenkins", "ci_cd", "jenkins", "https://jenkins.example.com", "👷"),
    ("Terraform", "iac", "terraform", "https://registry.terraform.io", "🏗️"),
    ("Ansible", "iac", "ansible", "https://ansible.example.com", "🔧"),
    ("Slack", "communication", "slack", "https://slack.com", "💬"),
    ("Discord", "communication", "discord", "https://discord.com", "🎮"),
    ("Microsoft Teams", "communication", "teams", "https://teams.microsoft.com", "💼"),
    ("Generic Webhook", "webhook", "webhook", "https://hooks.example.com/cloudpilot", "🔗"),
    ("OpenAI", "ai", "openai", "https://api.openai.com", "🤖"),
    ("Google Gemini", "ai", "gemini", "https://generativelanguage.googleapis.com", "✨"),
    ("Groq", "ai", "groq", "https://api.groq.com", "⚡"),
    ("DeepSeek", "ai", "deepseek", "https://api.deepseek.com", "🧠"),
    ("OpenRouter", "ai", "openrouter", "https://openrouter.ai", "🛰️"),
    ("Ollama", "ai", "ollama", "http://localhost:11434", "🦙"),
]

AUDIT_ACTIONS = [
    ("user.login", "auth"), ("user.logout", "auth"), ("user.create", "iam"),
    ("cluster.create", "infrastructure"), ("cluster.update", "infrastructure"),
    ("node.cordon", "infrastructure"), ("node.uncordon", "infrastructure"), ("node.drain", "infrastructure"),
    ("pod.create", "workload"), ("pod.delete", "workload"), ("pod.restart", "workload"),
    ("deployment.create", "workload"), ("deployment.scale", "workload"), ("deployment.update", "workload"),
    ("deployment.rollout_restart", "workload"), ("scaling.policy.update", "autoscaling"),
    ("scaling.apply", "autoscaling"), ("forecast.run", "forecasting"),
    ("ai.train", "machine_learning"), ("alert.assign", "alerts"), ("alert.resolve", "alerts"),
    ("alert.escalate", "alerts"), ("simulation.run", "simulation"),
    ("integration.test", "integrations"), ("integration.create", "integrations"),
    ("settings.update", "settings"), ("api_key.create", "iam"), ("cost.report.generate", "cost"),
]


def _dt(days_ago: float = 0, hours_ago: float = 0) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days_ago, hours=hours_ago)


# ------------------------------------------------------------------------ seed
def seed_if_empty(db: Session) -> bool:
    """Seed the database once. Returns True if seeding was performed."""
    if db.query(User).count() > 0:
        return False
    _seed(db)
    return True


def _seed(db: Session) -> None:
    now = time.time()

    # ------------------------------------------------------------------ users
    user_specs = [
        ("admin", "admin@cloudpilot.io", "Aarav Sharma", "cloud_admin", "#6366f1"),
        ("devops", "devops@cloudpilot.io", "Priya Patel", "devops", "#0ea5e9"),
        ("sre", "sre@cloudpilot.io", "Rohan Mehta", "sre", "#f59e0b"),
        ("developer", "developer@cloudpilot.io", "Sara Khan", "developer", "#10b981"),
        ("opsmanager", "ops@cloudpilot.io", "Vikram Singh", "ops_manager", "#8b5cf6"),
        ("researcher", "researcher@cloudpilot.io", "Ananya Iyer", "researcher", "#ec4899"),
        ("observer", "observer@cloudpilot.io", "Nikhil Rao", "developer", "#64748b"),
    ]
    pw_hash = hash_password("Cloud@123")
    user_rows = [
        {"username": u, "email": e, "full_name": n, "role": r, "hashed_password": pw_hash,
         "avatar_color": c, "created_at": _dt(days_ago=90), "last_login": _dt(hours_ago=2)}
        for u, e, n, r, c in user_specs
    ]
    db.execute(insert(User), user_rows)
    db.commit()
    user_ids = {u: uid for u, uid in db.query(User.username, User.id).all()}

    db.execute(insert(ApiKey), [
        {"user_id": user_ids["admin"], "name": "CI/CD Deploy Key", "key_hash": "ck_" + "".join(rng.choices("0123456789abcdef", k=40)),
         "prefix": "ckp_live_", "scopes": ["deployments.manage", "scaling.apply"], "created_at": _dt(days_ago=40)},
        {"user_id": user_ids["devops"], "name": "Monitoring Scraper", "key_hash": "mk_" + "".join(rng.choices("0123456789abcdef", k=40)),
         "prefix": "ckp_live_", "scopes": ["metrics.read"], "created_at": _dt(days_ago=60)},
    ])

    # ------------------------------------------------------------- clusters
    cluster_rows = []
    envs = ["prod", "prod", "prod", "staging", "staging", "dev", "dev", "dr"]
    provider_pool = list(PROVIDERS.keys())
    cluster_meta: list[dict] = []
    for i in range(20):
        provider = provider_pool[i % len(provider_pool)]
        region = rng.choice(PROVIDERS[provider])
        env = envs[i % len(envs)]
        name = f"{env}-{provider}-{region.split('-')[0]}-{i + 1}"
        healthy = rng.random() > 0.15
        status = "Healthy" if healthy else (rng.choice(["Degraded", "Unavailable"]) if rng.random() > 0.5 else "Degraded")
        version = rng.choice(["1.30.2", "1.29.6", "1.28.10", "1.31.1"])
        cpu_total = rng.randint(48, 256)
        mem_total = round(cpu_total * rng.uniform(2.5, 4.5), 1)
        cluster_rows.append({
            "name": name, "provider": provider, "region": region, "version": version,
            "status": status, "node_count": 0, "cpu_total": cpu_total, "mem_total": mem_total,
            "cpu_usage": round(rng.uniform(25, 80), 1), "mem_usage": round(rng.uniform(30, 88), 1),
            "disk_usage": round(rng.uniform(20, 80), 1), "net_in": round(rng.uniform(5, 400), 1),
            "net_out": round(rng.uniform(5, 400), 1), "cost_monthly": 0.0,
            "api_endpoint": f"https://{name.replace('_', '-')}.k8s.cloudpilot.io",
            "labels": {"env": env, "team": rng.choice(["platform", "payments", "data", "ml", "ecommerce"])},
            "created_at": _dt(days_ago=rng.randint(30, 300)),
        })
        cluster_meta.append({"provider": provider, "region": region, "env": env, "status": status, "version": version})
    db.execute(insert(Cluster), cluster_rows)
    db.commit()
    cluster_ids = list(dict(db.query(Cluster.id, Cluster.name).order_by(Cluster.id).all()).keys())

    # ---------------------------------------------------------- namespaces
    ns_rows = []
    ns_map: dict[tuple[int, str], int] = {}
    for ci in cluster_ids:
        chosen = ["default", "kube-system"]
        extra = [n for n in NAMESPACE_POOL if n not in chosen and n != "kube-node-lease"]
        chosen += rng.sample(extra, rng.randint(3, 5))
        for ns_name in chosen:
            ns_rows.append({"cluster_id": ci, "name": ns_name, "status": "Active",
                            "pod_count": 0, "cpu_requests": 0.0, "mem_requests": 0.0,
                            "labels": {"team": rng.choice(["platform", "payments", "data"])},
                            "created_at": _dt(days_ago=200)})
    db.execute(insert(Namespace), ns_rows)
    db.commit()
    ns_map = {(n.cluster_id, n.name): n.id for n in db.query(Namespace).all()}

    # ----------------------------------------------------------------- nodes
    node_rows = []
    node_costs: dict[int, float] = {}
    node_meta: dict[int, dict] = {}
    for ci, meta in zip(cluster_ids, cluster_meta):
        provider = meta["provider"]
        count = rng.randint(22, 32)
        types = INSTANCE_TYPES[provider]
        for k in range(count):
            itype, cores, mem_gb, price = rng.choice(types)
            status = "Ready"
            r = rng.random()
            if r > 0.94:
                status = "NotReady"
            elif r > 0.88:
                status = "SchedulingDisabled"
            cpu_use = rng.uniform(8, 92)
            mem_use = min(95, cpu_use * rng.uniform(0.7, 1.25))
            cost = price * 730
            node_rows.append({
                "cluster_id": ci, "name": f"{provider}-{meta['region'].split('-')[0]}-node-{k + 1:03d}",
                "provider": provider, "instance_type": itype, "region": meta["region"],
                "zone": f"{meta['region']}-{rng.choice(['a', 'b', 'c'])}",
                "cpu_cores": cores, "mem_total_gb": mem_gb, "status": status,
                "cpu_usage": round(cpu_use, 1), "mem_usage": round(mem_use, 1),
                "disk_usage": round(rng.uniform(15, 85), 1), "net_in": round(rng.uniform(1, 60), 1),
                "net_out": round(rng.uniform(1, 60), 1), "kubelet_version": meta["version"],
                "os_image": rng.choice(["Ubuntu 22.04 LTS", "Ubuntu 24.04 LTS", "Debian 12", "COS 109"]),
                "cost_monthly": round(cost, 2), "cordoned": status == "SchedulingDisabled",
                "taints": [{"key": "node.kubernetes.io/unreachable", "effect": "NoExecute"}] if status == "NotReady" else [],
                "labels": {"node.kubernetes.io/instance-type": itype, "topology.kubernetes.io/zone": meta["region"]},
                "created_at": _dt(days_ago=rng.randint(10, 250)),
            })
            node_meta[len(node_rows) - 1] = {"cores": cores, "mem": mem_gb}
    db.execute(insert(Node), node_rows)
    db.commit()
    node_ids = [nid for nid, in db.query(Node.id).order_by(Node.id).all()]

    # ---------------------------------------------------------- deployments
    dep_rows = []
    dep_pool: list[tuple[int, str, str, int, int]] = []  # (idx_in_rows, name, image, ns_id, cluster_id)
    for ci, meta in zip(cluster_ids, cluster_meta):
        ns_for_cluster = [n.id for n in db.query(Namespace).filter(Namespace.cluster_id == ci).all()]
        count = rng.randint(30, 45)
        for k in range(count):
            svc = rng.choice(SERVICES_POOL)
            image = IMAGES.get(svc, f"cloudpilot/{svc}:{rng.randint(1, 9)}.{rng.randint(0, 9)}.{rng.randint(0, 9)}")
            ns_id = rng.choice(ns_for_cluster)
            replicas = rng.randint(2, 14)
            ready = replicas - (rng.randint(0, 2) if rng.random() > 0.92 else 0)
            status = "Available" if ready >= replicas else rng.choice(["Progressing", "Degraded", "Available"])
            cpu_req = rng.choice([100, 200, 250, 500, 1000, 1500, 2000])
            mem_req = rng.choice([128, 256, 512, 1024, 2048, 4096])
            row_idx = len(dep_rows)
            dep_rows.append({
                "cluster_id": ci, "namespace_id": ns_id, "name": f"{svc}-{ci % 10}",
                "image": image, "strategy": rng.choice(["RollingUpdate", "Recreate"]),
                "replicas": replicas, "ready": max(0, ready), "available": max(0, ready),
                "updated": replicas, "status": status,
                "cpu_requests": cpu_req, "mem_requests": mem_req,
                "cpu_limits": cpu_req * rng.choice([2, 3, 4]), "mem_limits": mem_req * rng.choice([2, 3, 4]),
                "min_replicas": rng.choice([1, 1, 1, 2, 2, 3]), "max_replicas": rng.randint(6, 24),
                "target_cpu": rng.choice([60, 65, 70, 75]), "target_mem": rng.choice([70, 75, 80, 85]),
                "scaling_enabled": rng.random() > 0.15,
                "labels": {"app": svc, "tier": rng.choice(["frontend", "backend", "data", "infra"])},
                "created_at": _dt(days_ago=rng.randint(3, 150)),
            })
    db.execute(insert(Deployment), dep_rows)
    db.commit()
    dep_ids = [did for did, in db.query(Deployment.id).order_by(Deployment.id).all()]

    # -------------------------------------------------------------- services
    svc_rows = []
    for ci in cluster_ids:
        ns_for_cluster = [n.id for n in db.query(Namespace).filter(Namespace.cluster_id == ci).all()]
        for k in range(rng.randint(16, 26)):
            svc_name = rng.choice(SERVICES_POOL) + f"-svc-{k}"
            kind = rng.choices(["ClusterIP", "ClusterIP", "ClusterIP", "NodePort", "LoadBalancer"], weights=[5, 5, 5, 2, 2])[0]
            svc_rows.append({
                "cluster_id": ci, "namespace_id": rng.choice(ns_for_cluster), "name": svc_name,
                "kind": kind, "cluster_ip": f"10.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(2, 254)}",
                "external_ip": f"203.0.113.{rng.randint(2, 254)}" if kind == "LoadBalancer" else None,
                "ports": [{"port": rng.choice([80, 443, 3000, 8080, 9090, 6379, 5432]),
                           "targetPort": rng.randint(1024, 65535), "protocol": "TCP"}],
                "selector": {"app": svc_name.rsplit("-", 2)[0]}, "status": "Active",
                "created_at": _dt(days_ago=rng.randint(5, 120)),
            })
    db.execute(insert(Service), svc_rows)

    # ---------------------------------------------------------------- pods
    pod_rows = []
    container_rows = []
    pod_meta: list[dict] = []
    # distribute pods per cluster
    for ci in cluster_ids:
        dep_idx_for_cluster = [i for i, d in enumerate(dep_rows) if d["cluster_id"] == ci]
        nodes_for_cluster = [n.id for n in db.query(Node).filter(Node.cluster_id == ci).all()]
        for di in dep_idx_for_cluster:
            dep = dep_rows[di]
            replicas = dep["replicas"]
            for rep in range(replicas):
                if len(pod_rows) >= 6000:
                    break
                node_id = rng.choice(nodes_for_cluster) if nodes_for_cluster else None
                r = rng.random()
                if r > 0.96:
                    status, phase = "CrashLoopBackOff", "Running"
                elif r > 0.93:
                    status, phase = "Pending", "Pending"
                elif r > 0.90:
                    status, phase = "Error", "Failed"
                else:
                    status, phase = "Running", "Running"
                restarts = rng.randint(0, 14) if status == "CrashLoopBackOff" else rng.choices([0, 0, 0, 1, 2, 3], weights=[60, 20, 10, 6, 3, 1])[0]
                cpu_usage = round(dep["cpu_requests"] * rng.uniform(0.12, 0.95), 1)
                mem_usage = round(dep["mem_requests"] * rng.uniform(0.2, 0.95), 1)
                pod_rows.append({
                    "cluster_id": ci, "namespace_id": dep["namespace_id"], "node_id": node_id,
                    "deployment_id": dep_ids[di], "name": f"{dep['name']}-{rng.randrange(16 ** 8):08x}-{rep}",
                    "image": dep["image"], "status": status, "phase": phase, "restarts": restarts,
                    "qos": rng.choices(["Burstable", "Guaranteed", "BestEffort"], weights=[55, 30, 15])[0],
                    "cpu_usage": cpu_usage, "mem_usage": mem_usage,
                    "cpu_requests": dep["cpu_requests"], "mem_requests": dep["mem_requests"],
                    "cpu_limits": dep["cpu_limits"], "mem_limits": dep["mem_limits"],
                    "started_at": _dt(hours_ago=rng.uniform(0.5, 720)), "ip": f"10.244.{rng.randint(0, 6)}.{rng.randint(2, 254)}",
                    "created_at": _dt(days_ago=rng.randint(0, 60)),
                })
                pod_meta.append({"dep_row": dep})
    db.execute(insert(Pod), pod_rows)
    db.commit()
    pod_ids = [pid for pid, in db.query(Pod.id).order_by(Pod.id).all()]

    # ----------------------------------------------------------- containers
    for i, pid in enumerate(pod_ids):
        dep = pod_meta[i]["dep_row"]
        n_containers = rng.choices([1, 2, 2, 3], weights=[15, 45, 30, 10])[0]
        for c in range(n_containers):
            cname = "app" if c == 0 else f"sidecar-{c}"
            r = rng.random()
            cstatus = "Running" if r > 0.93 else ("Waiting" if r > 0.88 else "Terminated")
            chealth = "Healthy" if cstatus == "Running" and rng.random() > 0.06 else "Unhealthy"
            container_rows.append({
                "pod_id": pid, "name": cname, "image": dep["image"],
                "status": cstatus, "health": chealth if cstatus == "Running" else "Unknown",
                "restarts": rng.choices([0, 0, 1, 2, 5], weights=[70, 20, 6, 3, 1])[0],
                "cpu_usage": round(dep["cpu_requests"] / n_containers * rng.uniform(0.1, 0.9), 1),
                "mem_usage": round(dep["mem_requests"] / n_containers * rng.uniform(0.2, 0.9), 1),
                "cpu_limits": dep["cpu_limits"] / n_containers, "mem_limits": dep["mem_limits"] / n_containers,
                "command": rng.choice(["/app/start", "node server.js", "/entrypoint.sh", "python app.py"]),
                "ports": [{"containerPort": rng.choice([8080, 3000, 5000, 9090, 5432])}],
                "created_at": _dt(days_ago=rng.randint(0, 60)),
            })
    db.execute(insert(Container), container_rows)
    db.commit()

    # ------------------------------------------------------------ scaling events
    scale_rows = []
    directions = ["scale_up", "scale_down"]
    for _ in range(260):
        di = rng.randrange(len(dep_rows))
        dep = dep_rows[di]
        direction = rng.choices(directions, weights=[55, 45])[0]
        fr = rng.randint(1, max(1, dep["replicas"] + 3))
        to = fr + rng.randint(1, 4) if direction == "scale_up" else max(1, fr - rng.randint(1, 4))
        model = rng.choice(["ensemble", "prophet", "lstm", "arima", "xgboost", "hpa"])
        scale_rows.append({
            "cluster_id": dep["cluster_id"], "namespace_id": dep["namespace_id"],
            "resource_type": "deployment", "resource_name": dep["name"],
            "direction": direction, "from_replicas": fr, "to_replicas": to,
            "reason": rng.choice([
                "Predicted CPU demand exceeds target utilization by 22% in the next 2h.",
                "Forecast P95 memory utilization projected at 88% — proactive scale up.",
                "Traffic spike predicted at 14:00 IST; provisioning buffer replicas.",
                "Load normalized; scaling down to match steady-state demand.",
                "Ensemble forecast indicates 3h of low utilization; reclaiming capacity.",
                "Prediction confidence 0.91; peak window approaching.",
            ]),
            "trigger": rng.choices(["predictive", "threshold", "manual", "simulation"], weights=[60, 20, 10, 10])[0],
            "model": model, "confidence": round(rng.uniform(0.62, 0.98), 2),
            "status": rng.choices(["completed", "completed", "completed", "failed", "pending"], weights=[70, 15, 10, 3, 2])[0],
            "created_at": _dt(days_ago=rng.uniform(0, 14)),
        })
    db.execute(insert(ScalingEvent), scale_rows)

    # --------------------------------------------------------------- alerts
    alert_rows = []
    statuses = ["open", "acknowledged", "resolved", "escalated"]
    assignees = list(user_ids.keys())
    for _ in range(150):
        title_t, desc_t, kind, sev = rng.choice(ALERT_TEMPLATES)
        resource = rng.choice([d["name"] for d in dep_rows[:80]] + [f"node-{i}" for i in range(1, 40)])
        st = rng.choices(statuses, weights=[30, 20, 40, 10])[0]
        assigned = rng.random() > 0.4
        assignee = rng.choice(assignees) if assigned else None
        alert_rows.append({
            "title": title_t.format(resource=resource), "description": desc_t.format(resource=resource),
            "severity": rng.choices(["critical", "high", "medium", "low"], weights=[15, 30, 35, 20])[0],
            "kind": kind, "status": st, "source": rng.choice(["cloudpilot", "prometheus", "kubelet", "grafana", "cloudwatch"]),
            "cluster_id": rng.choice(cluster_ids), "resource_name": resource,
            "assignee_id": user_ids[assignee] if assignee else None, "assignee_name": assignee,
            "comments": [] if rng.random() > 0.5 else [
                {"user": rng.choice(assignees), "at": _dt(hours_ago=rng.uniform(1, 20)).isoformat(),
                 "body": rng.choice(["Investigating now.", "Root cause: burst traffic from campaign.", "Redeployed with limits; monitoring."])}
            ],
            "events": [{"status": "created", "at": _dt(days_ago=rng.uniform(0, 6)).isoformat()}],
            "resolved_at": _dt(days_ago=rng.uniform(0, 4)) if st == "resolved" else None,
            "meta": {"source_id": f"al-{rng.randint(1000, 99999)}"},
            "created_at": _dt(days_ago=rng.uniform(0, 7)),
        })
    db.execute(insert(Alert), alert_rows)

    # ---------------------------------------------------------------- audit
    audit_rows = []
    usernames = [u for u, *_ in user_specs]
    for i in range(420):
        action, resource = rng.choice(AUDIT_ACTIONS)
        detail_obj = rng.choice([
            {"detail": "performed from 10.0.{}.{}".format(rng.randint(0, 4), rng.randint(2, 254))},
            {"changed": {"field": "replicas", "from": rng.randint(1, 5), "to": rng.randint(2, 10)}},
            {"result": rng.choice(["success", "success", "success", "failed"])},
            {"ip": f"103.21.{rng.randint(0, 255)}.{rng.randint(2, 254)}"},
        ])
        audit_rows.append({
            "user_id": user_ids[rng.choice(usernames)], "username": rng.choice(usernames),
            "action": action, "resource": resource, "resource_id": str(rng.randint(1, 500)),
            "details": detail_obj, "ip": f"10.0.{rng.randint(0, 4)}.{rng.randint(2, 254)}",
            "severity": "info", "created_at": _dt(days_ago=rng.uniform(0, 14)),
        })
    db.execute(insert(AuditLog), audit_rows)

    # ------------------------------------------------------------------ logs
    log_rows = []
    dep_names = [d["name"] for d in dep_rows]
    for i in range(1400):
        src, msg = rng.choice(LOG_TEMPLATES)
        level = rng.choices(["info", "info", "info", "warn", "error"], weights=[50, 30, 10, 7, 3])[0]
        formatted = msg.format(
            pod=rng.choice(dep_names[:200]) + "-xxxx", img=rng.choice(list(IMAGES.values())),
            ns=rng.choice(NAMESPACE_POOL), node=f"node-{rng.randint(1, 40)}",
            user=rng.choice(usernames), svc=rng.choice(SERVICES_POOL),
            deployment=rng.choice(dep_names[:120]),
        )
        log_rows.append({
            "level": level, "source": src, "message": formatted,
            "details": {"pid": rng.randint(1000, 99999)}, "cluster_id": rng.choice(cluster_ids),
            "timestamp": _dt(days_ago=rng.uniform(0, 1)),
        })
    db.execute(insert(LogEntry), log_rows)

    # ---------------------------------------------------------- cost reports
    report_rows = []
    months = ["2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07"]
    base_total = 184_000.0
    provider_labels = ["aws", "azure", "gcp", "digitalocean", "oracle", "openstack", "onprem"]
    for i, month in enumerate(months):
        total = base_total * (1 + i * 0.08) * rng.uniform(0.96, 1.04)
        compute = total * 0.58
        storage = total * 0.16
        network = total * 0.13
        services = total - compute - storage - network
        breakdown = [
            {"name": p, "value": round(total * rng.uniform(0.05, 0.4), 2)} for p in provider_labels
        ]
        scale = sum(b["value"] for b in breakdown)
        breakdown = [{"name": b["name"], "value": round(b["value"] * total / scale, 2)} for b in breakdown]
        report_rows.append({
            "month": month, "total": round(total, 2), "compute": round(compute, 2),
            "storage": round(storage, 2), "network": round(network, 2), "services": round(services, 2),
            "idle_cost": round(total * rng.uniform(0.08, 0.14), 2),
            "savings": {
                "rightsizing": round(total * 0.06, 2), "spot": round(total * 0.11, 2),
                "reserved": round(total * 0.09, 2), "total": round(total * 0.24, 2),
            },
            "breakdown": breakdown, "created_at": _dt(days_ago=(len(months) - i) * 30),
        })
    db.execute(insert(CostReport), report_rows)

    # ------------------------------------------------------------ integrations
    integ_rows = []
    for name, category, itype, endpoint, logo in INTEGRATIONS:
        connected = rng.random() > 0.3
        integ_rows.append({
            "name": name, "category": category, "type": itype, "endpoint": endpoint,
            "encrypted_config": encrypt_value('{"api_key":"sk-proj-' + "".join(rng.choices("0123456789abcdef", k=32)) + '"}'),
            "status": "connected" if connected else "disconnected",
            "latency_ms": round(rng.uniform(12, 420), 1) if connected else None,
            "last_checked": _dt(hours_ago=rng.uniform(0.1, 24)) if connected else None,
            "usage": {"requests_24h": rng.randint(50, 40000), "success_rate": round(rng.uniform(0.96, 1.0), 4)},
            "enabled": connected, "logo": logo, "created_at": _dt(days_ago=rng.randint(5, 90)),
        })
    db.execute(insert(Integration), integ_rows)

    # ------------------------------------------------------------ settings
    db.execute(insert(Setting), [
        {"key": "platform_name", "value": "CloudPilot", "updated_at": _dt(days_ago=1)},
        {"key": "cost_currency", "value": "USD", "updated_at": _dt(days_ago=1)},
        {"key": "forecast_refresh_minutes", "value": 15, "updated_at": _dt(days_ago=1)},
        {"key": "notification_level", "value": "high", "updated_at": _dt(days_ago=1)},
        {"key": "log_retention_days", "value": 30, "updated_at": _dt(days_ago=1)},
        {"key": "spot_enabled", "value": True, "updated_at": _dt(days_ago=1)},
        {"key": "reserved_percent", "value": 40, "updated_at": _dt(days_ago=1)},
        {"key": "alert_webhook", "value": "", "updated_at": _dt(days_ago=1)},
        {"key": "theme", "value": "dark", "updated_at": _dt(days_ago=1)},
        {"key": "scaling_grace_period", "value": 120, "updated_at": _dt(days_ago=1)},
    ])

    # ----------------------------------------------------------- simulation
    db.execute(insert(SimulationRun), [
        {"scenario": "traffic_spike", "label": "Flash-sale traffic spike (AWS prod)",
         "params": {"cluster": cluster_ids[0], "amplitude": 3.2}, "status": "completed",
         "progress": 100.0, "results": {"pods_scaled": 18, "alerts_raised": 4},
         "started_at": _dt(days_ago=2), "finished_at": _dt(days_ago=2) - timedelta(minutes=14),
         "created_by": "sre"},
        {"scenario": "node_failure", "label": "Node drain drill (GCP staging)",
         "params": {"cluster": cluster_ids[4], "nodes": 2}, "status": "completed",
         "progress": 100.0, "results": {"nodes_evicted": 2, "pods_rescheduled": 41},
         "started_at": _dt(days_ago=5), "finished_at": _dt(days_ago=5) - timedelta(minutes=9),
         "created_by": "devops"},
    ])

    # ----------------------------------------------------------- notifications
    db.execute(insert(Notification), [
        {"user_id": user_ids["admin"], "title": "Predictive scaling applied", 
         "body": "api-gateway-0 scaled 6 → 9 replicas (confidence 0.92).", "level": "info", "kind": "scaling"},
        {"user_id": user_ids["admin"], "title": "3 critical alerts open",
         "body": "Node failures detected in prod-aws cluster.", "level": "warning", "kind": "alert"},
        {"user_id": user_ids["admin"], "title": "LSTM model retrained",
         "body": "Training completed in 4.2s. Holdout RMSE improved 12%.", "level": "info", "kind": "ai"},
    ])

    # -------------------------------------------------------------- forecasts
    from app.ml.engine import generate_workload_series, run_forecast

    forecast_rows = []
    targets = [("cpu", "prod-aws-us-east-1-1"), ("cpu", "prod-gcp-us-central1-8"),
               ("memory", "prod-azure-eastus-3"), ("requests", "api-gateway"),
               ("latency", "payment-service"), ("queue", "stream-ingestor"),
               ("network", "prod-aws-us-west-2-5"), ("cpu", "staging-azure-centralindia-12")]
    for target_type, target_name in targets:
        series = generate_workload_series(target_name, hours=336, kind=target_type,
                                          base=50, amp=20)
        model = rng.choice(["prophet", "arima", "moving_average", "ensemble"])
        if model == "ensemble":
            from app.ml.engine import ensemble_forecast
            result = ensemble_forecast(series, horizon=24, models=["prophet", "arima", "moving_average"])
            points = [
                {"t": now + i * 3600, "value": v, "upper": v * 1.12, "lower": v * 0.88}
                for i, v in enumerate(result["forecast"])
            ]
            metrics = {"rmse": result["metrics"].get("rmse")}
        else:
            result = run_forecast(series, model, horizon=24)
            points = [
                {"t": now + i * 3600, "value": result["forecast"][i],
                 "upper": result["upper"][i], "lower": result["lower"][i]}
                for i in range(24)
            ]
            metrics = result["metrics"]
        forecast_rows.append({
            "target_type": target_type, "target_name": target_name, "model": model,
            "horizon": 24, "points": points, "metrics": metrics,
            "confidence": round(rng.uniform(0.72, 0.96), 2),
            "created_at": _dt(hours_ago=rng.uniform(1, 60)),
        })
    db.execute(insert(Forecast), forecast_rows)

    db.commit()

    # -------------------------------------------------- aggregate cluster stats
    from sqlalchemy import func

    cluster_node_stats = {
        cid: (float(cost or 0.0), int(count or 0))
        for cid, cost, count in db.query(Node.cluster_id, func.sum(Node.cost_monthly), func.count(Node.id))
        .group_by(Node.cluster_id).all()
    }
    for c in db.query(Cluster).all():
        cost, ncount = cluster_node_stats.get(c.id, (0.0, 0))
        c.cost_monthly = round(cost, 2)
        c.node_count = ncount
        c.last_heartbeat = _dt(hours_ago=0.02)
    for ns in db.query(Namespace).all():
        ns.pod_count = db.query(Pod).filter(Pod.namespace_id == ns.id).count()
    db.commit()
