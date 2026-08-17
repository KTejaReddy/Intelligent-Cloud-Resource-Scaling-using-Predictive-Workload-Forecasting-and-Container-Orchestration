"""Role-based access control: role definitions and permission matrix.

Roles map to real-world personas:
  cloud_admin  - full platform control (platform owner)
  devops       - deployment & pipeline engineering
  sre          - reliability, alerting, on-call
  developer    - application owner (view workloads, self-service)
  ops_manager  - operations leadership, cost & reporting
  researcher   - ML/forecasting experimentation (read-only + lab)
"""
from typing import Any

ROLES: dict[str, str] = {
    "cloud_admin": "Cloud Administrator",
    "devops": "DevOps Engineer",
    "sre": "Site Reliability Engineer",
    "developer": "Developer",
    "ops_manager": "Operations Manager",
    "researcher": "Researcher",
}

ROLE_WEIGHT: dict[str, int] = {
    "developer": 1,
    "researcher": 1,
    "sre": 2,
    "ops_manager": 2,
    "devops": 3,
    "cloud_admin": 4,
}

ALL = "__all__"

# permission -> allowed roles ("__all__" = every authenticated role)
PERMISSIONS: dict[str, list[str]] = {
    # Dashboard & analytics
    "dashboard.view": ALL,
    "analytics.view": ALL,
    "infrastructure.view": ALL,
    # Workloads (view for all, write for engineers)
    "clusters.view": ALL,
    "clusters.manage": ["cloud_admin", "devops"],
    "nodes.view": ALL,
    "nodes.manage": ["cloud_admin", "devops", "sre"],
    "namespaces.view": ALL,
    "namespaces.manage": ["cloud_admin", "devops"],
    "pods.view": ALL,
    "pods.manage": ["cloud_admin", "devops", "sre"],
    "containers.view": ALL,
    "containers.manage": ["cloud_admin", "devops", "sre"],
    "deployments.view": ALL,
    "deployments.manage": ["cloud_admin", "devops", "sre"],
    "services.view": ALL,
    "services.manage": ["cloud_admin", "devops"],
    "logs.view": ALL,
    # Predictive scaling & forecasting
    "scaling.view": ALL,
    "scaling.manage": ["cloud_admin", "devops", "sre"],
    "scaling.apply": ["cloud_admin", "devops", "sre"],
    "forecast.view": ALL,
    "forecast.run": ALL,
    "ai.models.view": ALL,
    "ai.models.train": ["cloud_admin", "devops", "sre", "researcher"],
    "ai.models.deploy": ["cloud_admin", "devops"],
    # Cost
    "cost.view": ALL,
    "cost.manage": ["cloud_admin", "ops_manager", "devops"],
    # Alerts
    "alerts.view": ALL,
    "alerts.manage": ["cloud_admin", "devops", "sre", "ops_manager"],
    "alerts.resolve": ["cloud_admin", "devops", "sre", "ops_manager"],
    "alerts.assign": ["cloud_admin", "devops", "sre", "ops_manager"],
    "alerts.escalate": ["cloud_admin", "devops", "sre", "ops_manager"],
    # Simulation lab
    "simulation.view": ALL,
    "simulation.run": ["cloud_admin", "devops", "sre", "researcher"],
    # Audit
    "audit.view": ["cloud_admin", "ops_manager", "sre"],
    # Integrations
    "integrations.view": ["cloud_admin", "devops", "sre"],
    "integrations.manage": ["cloud_admin", "devops"],
    # Settings & administration
    "settings.view": ALL,
    "settings.manage": ["cloud_admin", "ops_manager"],
    "users.manage": ["cloud_admin"],
    "users.view": ["cloud_admin", "ops_manager"],
}

# User-facing grouping used by the frontend to render permission chips
PERMISSION_GROUPS: dict[str, str] = {
    "dashboard.view": "Dashboard",
    "analytics.view": "Analytics",
    "infrastructure.view": "Infrastructure",
    "clusters.view": "Clusters",
    "clusters.manage": "Clusters",
    "nodes.view": "Nodes",
    "nodes.manage": "Nodes",
    "namespaces.view": "Namespaces",
    "namespaces.manage": "Namespaces",
    "pods.view": "Pods",
    "pods.manage": "Pods",
    "containers.view": "Containers",
    "containers.manage": "Containers",
    "deployments.view": "Deployments",
    "deployments.manage": "Deployments",
    "services.view": "Services",
    "services.manage": "Services",
    "logs.view": "Logs",
    "scaling.view": "Auto Scaling",
    "scaling.manage": "Auto Scaling",
    "scaling.apply": "Auto Scaling",
    "forecast.view": "Forecasting",
    "forecast.run": "Forecasting",
    "ai.models.view": "AI Models",
    "ai.models.train": "AI Models",
    "ai.models.deploy": "AI Models",
    "cost.view": "Cost Optimization",
    "cost.manage": "Cost Optimization",
    "alerts.view": "Alerts",
    "alerts.manage": "Alerts",
    "alerts.resolve": "Alerts",
    "alerts.assign": "Alerts",
    "alerts.escalate": "Alerts",
    "simulation.view": "Simulation Lab",
    "simulation.run": "Simulation Lab",
    "audit.view": "Audit",
    "integrations.view": "Integrations",
    "integrations.manage": "Integrations",
    "settings.view": "Settings",
    "settings.manage": "Settings",
    "users.view": "Users",
    "users.manage": "Users",
}


def permissions_for_role(role: str) -> list[str]:
    """Resolve the effective permission list for a role."""
    result: list[str] = []
    for perm, allowed in PERMISSIONS.items():
        if allowed is ALL or role in allowed:
            result.append(perm)
    return result


def role_has_permission(role: str, permission: str) -> bool:
    allowed = PERMISSIONS.get(permission)
    if allowed is None:
        return False
    return allowed is ALL or role in allowed


def role_dashboard(role: str) -> str:
    """Each role gets a tailored landing dashboard variant."""
    mapping = {
        "cloud_admin": "overview",
        "devops": "deployments",
        "sre": "reliability",
        "developer": "workloads",
        "ops_manager": "cost",
        "researcher": "forecast",
    }
    return mapping.get(role, "overview")


def merge_permissions(role: str) -> dict[str, Any]:
    perms = permissions_for_role(role)
    return {
        "role": role,
        "role_label": ROLES.get(role, role),
        "permissions": perms,
        "dashboard": role_dashboard(role),
        "weight": ROLE_WEIGHT.get(role, 1),
    }
