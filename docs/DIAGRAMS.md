# Architecture & Sequence Diagrams

## System context

```mermaid
flowchart LR
    U[Engineer / SRE / Admin] -->|HTTPS + WSS| F[React Console]
    F -->|REST /api| B[FastAPI Backend]
    F <-->|WebSocket events| B
    B --> M[(SQLite / PostgreSQL)]
    B --> ML[ML Engine: LSTM · Prophet · ARIMA · XGBoost · Ensemble]
    B --> S[Simulator: chaos drills + live overlay]
    B --> C[Cost & Scaling Engines]
    B --> P[/Prometheus /metrics export/]
```

## Predictive scaling sequence

```mermaid
sequenceDiagram
    participant UI as Console
    participant API as FastAPI
    participant ML as ML Engine
    participant DB as Database
    participant WS as WebSocket

    UI->>API: GET /api/scaling/recommendations
    API->>ML: ensemble_forecast(series, fast-models)
    ML->>ML: fit MA/ARIMA/Prophet → weight by inverse RMSE
    ML-->>API: forecast P95 + confidence + intervals
    API->>DB: read deployment policy (min/max/target)
    API-->>UI: recommendation {direction, replicas, reason, confidence}
    UI->>API: POST /api/scaling/apply {deployment_id, replicas}
    API->>DB: update replicas + insert ScalingEvent
    API->>DB: audit_record(scaling.apply)
    API-->>UI: {ok, from, to}
    API--)WS: publish(scaling event)
    WS--)UI: live feed + dashboard refresh
```

## Chaos drill (Simulation Lab) sequence

```mermaid
sequenceDiagram
    participant UI as Console
    participant API as API
    participant BG as Background Loop
    participant LIVE as Live State
    participant WS as WebSocket

    UI->>API: POST /api/simulation/run {scenario, params}
    API->>BG: create_task(_run_scenario)
    BG->>LIVE: inject cpu_mult / status flips / traffic
    BG->>DB: alerts + scaling events + progress
    loop every step
        BG--)WS: publish(simulation {progress, note})
        WS--)UI: progress bar updates live
    end
    BG->>LIVE: auto-recover (TTL expiry)
    BG->>DB: run.status = completed
```

## Module dependency graph

```mermaid
flowchart TD
    CORE[core: config · security · rbac · events · db]
    ML[ml: models + engine]
    SVC[services: simulator · scaling · cost · audit]
    API[api: 17 routers]
    UI[frontend]

    SVC --> CORE
    SVC --> ML
    API --> CORE
    API --> SVC
    UI -->|REST/WS| API
    ML -->|numpy only| CORE
```

## Deployment topology

```mermaid
flowchart LR
    INET[Internet] --> NX[NGINX :80]
    NX --> SPA[React static]
    NX -->|/api + WS| API[uvicorn :8000]
    API --> DB[(SQLite volume / PostgreSQL)]
    API --> TASKS[background tasks: ticker · drills · training]
```
