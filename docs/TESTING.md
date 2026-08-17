# Testing Guide

## Backend smoke suite

```bash
cd backend
.venv/Scripts/python -m tests.smoke_test     # Windows
.venv/bin/python -m tests.smoke_test         # macOS / Linux
```

Seeds a disposable fleet into `smoke_test.db`, boots the app via
`TestClient` (runs the real lifespan incl. seeding), then exercises
**17 suites**:

| Suite | Covers |
|---|---|
| auth & RBAC | login, me, users, roles, api-keys |
| dashboard aggregates | 20+/500+/5000+/10000+ scale asserts |
| infrastructure | cluster/node/namespace CRUD + topology |
| workloads | pods, containers, deployments scale/rollout, services |
| ML engine | all 7 models produce metrics; LSTM/XGBoost train cleanly |
| scaling engine | recommendations, policies, apply |
| forecasting | ensemble + per-model runs, history, peaks |
| AI model training | async train → metrics appear |
| analytics | performance/health/scaling-efficiency |
| cost optimization | overview/reports/recs/trend/generate |
| alert center | assign/escalate/resolve/comment lifecycle |
| logs & audit | filters, sources, stream, stats |
| integrations | test-connection, CRUD |
| settings & metrics | settings patch, Prometheus export, system |
| simulation lab | scenario list, run → progress, stop |
| RBAC enforcement | researcher 403s on admin-only endpoints |
| websocket stream | snapshot frame over WS |

Exit code 0 = all green. Runtime ≈ 60–70 s (includes LSTM/XGBoost fits).

## Frontend validation

```bash
cd frontend
npx tsc --noEmit          # strict typecheck
npm run build             # tsc -b && vite build (production bundle)
```

## CI

`.github/workflows/ci.yml` runs backend smoke tests, frontend typecheck +
build, and docker image builds on every push/PR.

## Manual E2E checklist

1. `uvicorn app.main:app --port 8000` + `npm run dev`
2. Login as each of the 6 roles → sidebar changes per permissions
3. Dashboard live charts update via WebSocket (realtime badge)
4. Forecast Center → run ensemble → compare tables + confidence band
5. AI Models → train LSTM → watch loss curve → deploy
6. Auto Scaling → apply a recommendation → appears in Scaling History + audit
7. Simulation Lab → traffic spike on a cluster → dashboard reacts, auto-recovers
8. Alert Center → assign/escalate/resolve + comments
9. Integrations → test connection (latency + status)
10. Settings → change password, create API key, use it via curl
