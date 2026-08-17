# ER Diagram & Database Schema

> Rendered natively on GitHub (mermaid). See `docs/DIAGRAMS.md` for architecture/sequence diagrams.

```mermaid
erDiagram
    USERS ||--o{ API_KEYS : owns
    USERS ||--o{ AUDIT_LOGS : performs
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ ALERTS : assigned

    CLUSTERS ||--o{ NAMESPACES : contains
    CLUSTERS ||--o{ NODES : contains
    CLUSTERS ||--o{ DEPLOYMENTS : hosts
    CLUSTERS ||--o{ SERVICES : hosts
    CLUSTERS ||--o{ SCALING_EVENTS : emits
    CLUSTERS ||--o{ ALERTS : sourced
    CLUSTERS ||--o{ LOG_ENTRIES : generates

    NAMESPACES ||--o{ PODS : contains
    NAMESPACES ||--o{ DEPLOYMENTS : contains
    NAMESPACES ||--o{ SERVICES : contains

    NODES ||--o{ PODS : schedules

    DEPLOYMENTS ||--o{ PODS : manages

    PODS ||--o{ CONTAINERS : runs

    FORECASTS }o--|| TARGET : models
    COST_REPORTS ||--o{ CLUSTERS : summarizes
    SIMULATION_RUNS ||--o{ CLUSTERS : targets

    USERS {
        int id PK
        string username UK
        string email UK
        string full_name
        string role
        string hashed_password
        boolean is_active
        datetime last_login
        json preferences
    }
    CLUSTERS {
        int id PK
        string name UK
        string provider
        string region
        string version
        string status
        int node_count
        int cpu_total
        float mem_total
        float cpu_usage
        float cost_monthly
        string api_endpoint
        json labels
    }
    NODES {
        int id PK
        int cluster_id FK
        string name
        string instance_type
        int cpu_cores
        float mem_total_gb
        string status
        float cpu_usage
        float mem_usage
        float cost_monthly
        boolean cordoned
        json taints
    }
    PODS {
        int id PK
        int cluster_id FK
        int namespace_id FK
        int node_id FK
        int deployment_id FK
        string name
        string image
        string status
        string phase
        int restarts
        string qos
        float cpu_usage
        float mem_usage
        float cpu_requests
        float mem_requests
    }
    CONTAINERS {
        int id PK
        int pod_id FK
        string name
        string image
        string status
        string health
        int restarts
        float cpu_usage
        float mem_usage
    }
    DEPLOYMENTS {
        int id PK
        int cluster_id FK
        int namespace_id FK
        string name
        string image
        int replicas
        int ready
        string status
        int min_replicas
        int max_replicas
        float target_cpu
        boolean scaling_enabled
    }
    SCALING_EVENTS {
        int id PK
        int cluster_id FK
        string resource_name
        string direction
        int from_replicas
        int to_replicas
        string trigger
        string model
        float confidence
        string status
    }
    ALERTS {
        int id PK
        string title
        string severity
        string kind
        string status
        int cluster_id FK
        int assignee_id FK
        json comments
        json events
        datetime resolved_at
    }
    AUDIT_LOGS {
        int id PK
        int user_id FK
        string action
        string resource
        string resource_id
        json details
        string ip
    }
    FORECASTS {
        int id PK
        string target_type
        string target_name
        string model
        int horizon
        json points
        json metrics
        float confidence
    }
    INTEGRATIONS {
        int id PK
        string name
        string category
        string type
        string encrypted_config
        string status
        float latency_ms
    }
    SIMULATION_RUNS {
        int id PK
        string scenario
        string label
        string status
        float progress
        json results
    }
    LOG_ENTRIES {
        int id PK
        string level
        string source
        string message
        datetime timestamp
    }
    COST_REPORTS {
        int id PK
        string month
        float total
        float compute
        float storage
        float network
        float idle_cost
        json savings
        json breakdown
    }
```

## Design notes

- **SQLite (dev)** / **PostgreSQL (prod)** via a single `DATABASE_URL`
- JSON columns for flexible payloads (labels, comments, forecasts, configs)
- Indexed hot paths: `status`, `created_at`, foreign keys, unique name pairs
- `TimestampsMixin` + `_now()` UTC convention; `onupdate` for settings
- API keys store only a SHA-256 hash; integration secrets are Fernet-encrypted
