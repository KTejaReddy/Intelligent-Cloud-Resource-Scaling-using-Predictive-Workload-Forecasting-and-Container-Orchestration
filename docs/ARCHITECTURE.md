# Architecture Guide

## 1. System overview

CloudPilot is a **modular enterprise cloud intelligence platform** built as a
monorepo with two deployable units plus ML, simulation and orchestration
engines embedded in the backend service.

```
frontend/   React 18 + TypeScript + Vite + TailwindCSS + Recharts + Framer Motion
backend/    FastAPI + SQLAlchemy + NumPy (ML engine) + WebSockets
deploy/     docker-compose, Kubernetes manifests, NGINX config
docs/       full project documentation
```

## 2. Architectural principles

| Principle | Implementation |
|---|---|
| Service Layer | Business logic lives in `app/services/` (scaling, cost, audit, simulator) |
| Repository Pattern | SQLAlchemy models + `paginate()` helpers centralize data access |
| Module Registry | `app/ml/models.py` exposes `MODEL_REGISTRY` — add a model by subclassing `BaseModel` |
| Event Bus | `app/core/events.py` — typed pub/sub with WebSocket fan-out; Redis-swappable |
| Dependency Injection | FastAPI `Depends()` for DB sessions, auth, RBAC, rate limiting |
| Plugin Architecture | Model registry, integration registry, simulation scenario registry |
| Notification Engine | Event bus → WS stream → in-app live activity feed |

## 3. Module map (backend)

| Module | Responsibility | Key files |
|---|---|---|
| Core | config, security (JWT/Fernet), RBAC, events, DB | `core/*` |
| ML Engine | 7 forecasting models from scratch + evaluation | `ml/models.py`, `ml/engine.py` |
| Simulator | deterministic metric series, live state overlay, chaos drills | `services/simulator.py` |
| Scaling Engine | ensemble forecast → replica recommendation + apply | `services/scaling.py` |
| Cost Engine | spend model, waste, savings recommendations | `services/cost.py` |
| Audit | immutable action trail | `services/audit.py` |
| API layer | 17 routers, RBAC-gated | `api/*` |

## 4. Data flow — predictive scaling

```
Telemetry (seed + live overlay)
        │
        ▼
generate_workload_series(key, hours, kind)   ← deterministic, seasonal, spiky
        │
        ▼
ensemble_forecast(series, models=[ma, arima, prophet])   ← inverse-RMSE weighting
        │
        ▼
recommendation_for_deployment()
   needed = ceil( p95_demand_mc / (cpu_requests × target_util) )
   → direction, confidence, reasoning, expected usage
        │
        ▼
POST /api/scaling/apply  →  ScalingEvent + audit + DB commit
        │
        ▼
Dashboard / WS stream updates in real time
```

## 5. ML design

All models are implemented from first principles on NumPy (zero heavy
dependencies → trivially portable, great for a B.Tech project):

- **Naive** — last value baseline
- **MovingAverage** — rolling 12-point mean
- **LinearRegression** — least-squares polynomial trend
- **ARIMA(2,1,0)** — AR fit on first-differenced series via `lstsq`
- **ProphetLite** — trend + Fourier daily/weekly seasonality (Prophet's core idea)
- **LSTM** — 8-unit recurrent network, BPTT, normalized targets, recursive forecasting
- **XGBoostLite** — gradient-boosted regression stumps with gain-based feature importance

Evaluation uses a **walk-forward holdout**: fit on `series[:-test]`, predict the
test window, score RMSE / MAE / MAPE. Confidence = `1 − rmse/40` clamped.
Prediction intervals widen as `z · σ · √t`.

## 6. Realtime

- `/api/metrics/ws/events` — snapshot + metric ticks + simulation progress + audit events
- Metric ticker broadcasts aggregate CPU/mem every 2s
- Frontend `useSocket()` auto-reconnects with backoff
- Event bus uses a dedicated background asyncio loop so sync endpoints can publish safely

## 7. Security

- **JWT (HS256)** with role claim; middleware validates every request
- **RBAC matrix** — 6 roles × 44 permissions (`core/permissions.py`)
- **Field encryption** — API keys stored Fernet-encrypted
- **Password hashing** — PBKDF2-HMAC-SHA256 (120k iterations, per-user salt)
- **Rate limiting** — sliding window per client IP
- **Audit trail** — every mutating action recorded with user/IP/details
