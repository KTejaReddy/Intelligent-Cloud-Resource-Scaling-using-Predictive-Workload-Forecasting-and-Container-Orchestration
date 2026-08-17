"""Database models for the CloudPilot Intelligence Platform.

Enterprise schema covering identity, RBAC, multi-cluster infrastructure,
workloads, predictive scaling, forecasting, monitoring, cost and audit.
"""
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)

from app.core.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at = Column(DateTime, default=_now, nullable=False)


# ------------------------------------------------------------------ identity
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(128), nullable=False)
    role = Column(String(32), nullable=False, default="developer")
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_login = Column(DateTime, nullable=True)
    avatar_color = Column(String(16), default="#6366f1")
    preferences = Column(JSON, default=dict)


class ApiKey(Base, TimestampMixin):
    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    key_hash = Column(String(128), unique=True, nullable=False)
    prefix = Column(String(16), nullable=False)
    scopes = Column(JSON, default=list)
    last_used = Column(DateTime, nullable=True)
    revoked = Column(Boolean, default=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    username = Column(String(64), index=True, nullable=True)
    action = Column(String(64), index=True, nullable=False)
    resource = Column(String(64), nullable=False)
    resource_id = Column(String(128), nullable=True)
    details = Column(JSON, default=dict)
    ip = Column(String(64), nullable=True)
    severity = Column(String(16), default="info")
    created_at = Column(DateTime, default=_now, index=True, nullable=False)


# -------------------------------------------------------------- infrastructure
class Cluster(Base, TimestampMixin):
    __tablename__ = "clusters"

    id = Column(Integer, primary_key=True)
    name = Column(String(128), unique=True, nullable=False, index=True)
    provider = Column(String(32), nullable=False)          # aws | azure | gcp | digitalocean | oracle | openstack | onprem
    region = Column(String(64), nullable=False)
    version = Column(String(32), default="1.30.2")
    status = Column(String(24), default="Healthy", index=True)  # Healthy | Degraded | Unavailable
    node_count = Column(Integer, default=0)
    cpu_total = Column(Integer, default=0)                 # cores
    mem_total = Column(Float, default=0.0)                 # GB
    cpu_usage = Column(Float, default=0.0)                 # percent 0-100
    mem_usage = Column(Float, default=0.0)
    disk_usage = Column(Float, default=0.0)
    net_in = Column(Float, default=0.0)                    # MB/s
    net_out = Column(Float, default=0.0)
    cost_monthly = Column(Float, default=0.0)
    api_endpoint = Column(String(255), nullable=True)
    labels = Column(JSON, default=dict)
    last_heartbeat = Column(DateTime, default=_now)


class Namespace(Base, TimestampMixin):
    __tablename__ = "namespaces"
    __table_args__ = (Index("ix_namespace_cluster_name", "cluster_id", "name", unique=True),)

    id = Column(Integer, primary_key=True)
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    status = Column(String(24), default="Active")
    pod_count = Column(Integer, default=0)
    cpu_requests = Column(Float, default=0.0)              # cores
    mem_requests = Column(Float, default=0.0)              # GB
    labels = Column(JSON, default=dict)


class Node(Base, TimestampMixin):
    __tablename__ = "nodes"

    id = Column(Integer, primary_key=True)
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    provider = Column(String(32), nullable=False)
    instance_type = Column(String(64), nullable=False)
    region = Column(String(64), nullable=False)
    zone = Column(String(64), nullable=True)
    cpu_cores = Column(Integer, nullable=False)
    mem_total_gb = Column(Float, nullable=False)
    status = Column(String(24), default="Ready", index=True)
    cpu_usage = Column(Float, default=0.0)
    mem_usage = Column(Float, default=0.0)
    disk_usage = Column(Float, default=0.0)
    net_in = Column(Float, default=0.0)
    net_out = Column(Float, default=0.0)
    kubelet_version = Column(String(32), nullable=True)
    os_image = Column(String(128), nullable=True)
    cost_monthly = Column(Float, default=0.0)
    cordoned = Column(Boolean, default=False)
    taints = Column(JSON, default=list)
    labels = Column(JSON, default=dict)


# ------------------------------------------------------------------ workloads
class Pod(Base, TimestampMixin):
    __tablename__ = "pods"

    id = Column(Integer, primary_key=True)
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=False, index=True)
    namespace_id = Column(Integer, ForeignKey("namespaces.id"), nullable=False, index=True)
    node_id = Column(Integer, ForeignKey("nodes.id"), nullable=True, index=True)
    deployment_id = Column(Integer, ForeignKey("deployments.id"), nullable=True, index=True)
    name = Column(String(160), nullable=False)
    image = Column(String(255), nullable=False)
    status = Column(String(32), default="Running", index=True)
    phase = Column(String(24), default="Running")
    restarts = Column(Integer, default=0)
    qos = Column(String(16), default="Burstable")           # Guaranteed | Burstable | BestEffort
    cpu_usage = Column(Float, default=0.0)                 # millicores
    mem_usage = Column(Float, default=0.0)                 # MB
    cpu_requests = Column(Float, default=0.0)
    mem_requests = Column(Float, default=0.0)
    cpu_limits = Column(Float, default=0.0)
    mem_limits = Column(Float, default=0.0)
    started_at = Column(DateTime, nullable=True)
    ip = Column(String(64), nullable=True)


class Container(Base, TimestampMixin):
    __tablename__ = "containers"

    id = Column(Integer, primary_key=True)
    pod_id = Column(Integer, ForeignKey("pods.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    image = Column(String(255), nullable=False)
    status = Column(String(32), default="Running", index=True)
    health = Column(String(24), default="Healthy")
    restarts = Column(Integer, default=0)
    cpu_usage = Column(Float, default=0.0)
    mem_usage = Column(Float, default=0.0)
    cpu_limits = Column(Float, default=0.0)
    mem_limits = Column(Float, default=0.0)
    command = Column(String(255), nullable=True)
    ports = Column(JSON, default=list)


class Deployment(Base, TimestampMixin):
    __tablename__ = "deployments"

    id = Column(Integer, primary_key=True)
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=False, index=True)
    namespace_id = Column(Integer, ForeignKey("namespaces.id"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    image = Column(String(255), nullable=False)
    strategy = Column(String(24), default="RollingUpdate")
    replicas = Column(Integer, default=1)
    ready = Column(Integer, default=0)
    available = Column(Integer, default=0)
    updated = Column(Integer, default=0)
    status = Column(String(32), default="Available", index=True)
    cpu_requests = Column(Float, default=0.0)
    mem_requests = Column(Float, default=0.0)
    cpu_limits = Column(Float, default=0.0)
    mem_limits = Column(Float, default=0.0)
    min_replicas = Column(Integer, default=1)
    max_replicas = Column(Integer, default=10)
    target_cpu = Column(Float, default=65.0)
    target_mem = Column(Float, default=75.0)
    scaling_enabled = Column(Boolean, default=True)
    labels = Column(JSON, default=dict)


class Service(Base, TimestampMixin):
    __tablename__ = "services"

    id = Column(Integer, primary_key=True)
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=False, index=True)
    namespace_id = Column(Integer, ForeignKey("namespaces.id"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    kind = Column(String(24), default="ClusterIP")         # ClusterIP | NodePort | LoadBalancer
    cluster_ip = Column(String(64), nullable=True)
    external_ip = Column(String(128), nullable=True)
    ports = Column(JSON, default=list)
    selector = Column(JSON, default=dict)
    status = Column(String(24), default="Active")


# ------------------------------------------------------------------ operations
class ScalingEvent(Base, TimestampMixin):
    __tablename__ = "scaling_events"

    id = Column(Integer, primary_key=True)
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=True, index=True)
    namespace_id = Column(Integer, ForeignKey("namespaces.id"), nullable=True)
    resource_type = Column(String(32), nullable=False)     # deployment | node | hpa
    resource_name = Column(String(160), nullable=False)
    direction = Column(String(16), nullable=False)         # scale_up | scale_down
    from_replicas = Column(Integer, nullable=False)
    to_replicas = Column(Integer, nullable=False)
    reason = Column(Text, nullable=True)
    trigger = Column(String(32), default="predictive")     # predictive | threshold | manual | simulation
    model = Column(String(32), nullable=True)
    confidence = Column(Float, default=0.0)
    status = Column(String(24), default="completed", index=True)
    created_at = Column(DateTime, default=_now, index=True, nullable=False)


class Forecast(Base, TimestampMixin):
    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True)
    target_type = Column(String(32), nullable=False)       # cpu | memory | requests | latency | queue | network
    target_name = Column(String(160), nullable=False)
    model = Column(String(32), nullable=False)
    horizon = Column(Integer, default=24)
    points = Column(JSON, default=list)                    # [{t, value, upper, lower}]
    metrics = Column(JSON, default=dict)                   # {rmse, mae, mape}
    confidence = Column(Float, default=0.0)
    created_at = Column(DateTime, default=_now, index=True, nullable=False)


class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    severity = Column(String(16), default="medium", index=True)   # critical|high|medium|low
    kind = Column(String(32), default="custom", index=True)       # cpu|memory|node|pod|scaling|disk|network|prediction|cost|security
    status = Column(String(24), default="open", index=True)       # open|acknowledged|resolved|escalated
    source = Column(String(64), default="cloudpilot")
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=True, index=True)
    resource_name = Column(String(160), nullable=True)
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    assignee_name = Column(String(64), nullable=True)
    comments = Column(JSON, default=list)                # [{user, at, body}]
    events = Column(JSON, default=list)                  # lifecycle: created->acked->escalated->resolved
    resolved_at = Column(DateTime, nullable=True)
    meta = Column(JSON, default=dict)


class CostReport(Base):
    __tablename__ = "cost_reports"

    id = Column(Integer, primary_key=True)
    month = Column(String(16), index=True, nullable=False)
    total = Column(Float, default=0.0)
    compute = Column(Float, default=0.0)
    storage = Column(Float, default=0.0)
    network = Column(Float, default=0.0)
    services = Column(Float, default=0.0)
    idle_cost = Column(Float, default=0.0)
    savings = Column(JSON, default=dict)
    breakdown = Column(JSON, default=list)
    created_at = Column(DateTime, default=_now)


class Integration(Base, TimestampMixin):
    __tablename__ = "integrations"

    id = Column(Integer, primary_key=True)
    name = Column(String(128), nullable=False)
    category = Column(String(32), nullable=False)          # cloud|kubernetes|monitoring|ci_cd|iac|ai|communication|webhook
    type = Column(String(64), nullable=False)
    endpoint = Column(String(255), nullable=True)
    encrypted_config = Column(Text, nullable=True)         # Fernet-encrypted JSON (api keys)
    status = Column(String(24), default="disconnected")    # connected|disconnected|error
    latency_ms = Column(Float, nullable=True)
    last_checked = Column(DateTime, nullable=True)
    usage = Column(JSON, default=dict)
    enabled = Column(Boolean, default=True)
    logo = Column(String(16), default="🔌")


class Setting(Base):
    __tablename__ = "settings"

    key = Column(String(128), primary_key=True)
    value = Column(JSON, default=None)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class SimulationRun(Base, TimestampMixin):
    __tablename__ = "simulation_runs"

    id = Column(Integer, primary_key=True)
    scenario = Column(String(48), nullable=False, index=True)
    label = Column(String(160), nullable=False)
    params = Column(JSON, default=dict)
    status = Column(String(24), default="running")         # running|completed|stopped|failed
    progress = Column(Float, default=0.0)
    results = Column(JSON, default=dict)
    started_at = Column(DateTime, default=_now)
    finished_at = Column(DateTime, nullable=True)
    created_by = Column(String(64), nullable=True)


class LogEntry(Base):
    __tablename__ = "log_entries"

    id = Column(Integer, primary_key=True)
    level = Column(String(16), default="info", index=True)
    source = Column(String(64), default="kubelet", index=True)
    message = Column(Text, nullable=False)
    details = Column(JSON, default=dict)
    cluster_id = Column(Integer, ForeignKey("clusters.id"), nullable=True, index=True)
    timestamp = Column(DateTime, default=_now, index=True, nullable=False)


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=True)
    level = Column(String(16), default="info")
    kind = Column(String(32), default="system")
    read = Column(Boolean, default=False)
    link = Column(String(255), nullable=True)
