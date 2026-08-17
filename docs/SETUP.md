# Setup Guide

## Prerequisites

- Python **3.11+** (tested on 3.12)
- Node.js **20+**
- (Optional) Docker / Docker Compose
- (Optional) Git

## 1. Backend

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Configuration is via environment variables (prefix `CLOUDPILOT_`) — see
`.env.example`. Defaults work out of the box (SQLite at `./cloudpilot.db`).

**Run:**
```bash
uvicorn app.main:app --reload --port 8000
# or
python run.py
```

- API root: `http://localhost:8000/`
- Interactive docs (Swagger): `http://localhost:8000/docs`
- Prometheus export: `http://localhost:8000/api/metrics/prometheus`

> First boot seeds the enterprise fleet (~20s): 20 clusters, 500+ nodes,
> 6000 pods, 11k+ containers, deployments, alerts, forecasts, cost reports,
> audit logs and integrations. Seeding is idempotent.

## 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

- UI: `http://localhost:5173`
- The Vite dev server proxies `/api` (+ WebSocket) to `http://localhost:8000`.
  To use a different backend: `VITE_API_PROXY=http://localhost:8100 npm run dev`.

## 3. Demo accounts

| Username | Password | Role |
|---|---|---|
| `admin` | `Cloud@123` | Cloud Administrator |
| `devops` | `Cloud@123` | DevOps Engineer |
| `sre` | `Cloud@123` | Site Reliability Engineer |
| `developer` | `Cloud@123` | Developer |
| `opsmanager` | `Cloud@123` | Operations Manager |
| `researcher` | `Cloud@123` | Researcher |

## 4. Production build

```bash
cd frontend && npm run build      # outputs dist/ (typecheck + bundling)
cd backend  && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

## 5. Docker

```bash
docker compose -f deploy/docker-compose.yml up --build
```

## 6. Troubleshooting

| Symptom | Fix |
|---|---|
| Port 8000 busy | `uvicorn app.main:app --port 8100` + `VITE_API_PROXY=http://localhost:8100` |
| `email-validator` ImportError | `pip install "pydantic[email]"` |
| Frontend 401 loop | clear `localStorage` token / log in again |
| Slow first boot | expected — LSTM/XGBoost training runs during forecast operations |
