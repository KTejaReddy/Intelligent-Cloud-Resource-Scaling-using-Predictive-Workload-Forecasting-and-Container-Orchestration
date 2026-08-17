<div align="center">

# ◈ CloudPilot — Intelligent Cloud Resource Scaling Platform

**Predictive Workload Forecasting · Container Orchestration · Enterprise Cloud Intelligence**

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688) ![React](https://img.shields.io/badge/React-18-61DAFB) ![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6) ![Tailwind](https://img.shields.io/badge/Tailwind-3.4-06B6D4) ![Kubernetes](https://img.shields.io/badge/Kubernetes-ready-326CE5) ![License](https://img.shields.io/badge/License-MIT-yellow)

*Final Year B.Tech CSE Major Project — a production-grade alternative to CloudWatch, Datadog, Grafana Cloud & Kubernetes Dashboard*

</div>

---

## 🚀 What is CloudPilot?

Modern cloud platforms scale **reactively** — resources are added only *after* CPU/memory crosses a threshold, causing slow spike response, wasted spend and SLA violations. **CloudPilot** inverts this: it **forecasts workload demand with machine learning and scales proactively, before performance degrades.**

### The platform in one line
> Predict → Recommend → Scale → Observe → Optimize, across multi-cloud Kubernetes fleets.

### Capabilities at a glance

| Domain | What it does |
|---|---|
| 🔮 **Forecasting** | LSTM, Prophet, ARIMA, XGBoost, Moving Average & Linear models — implemented **from scratch in NumPy** — with RMSE/MAE/MAPE benchmarks & 80% confidence bands |
| 📈 **Predictive Auto Scaling** | Ensemble forecasts drive proactive replica recommendations with confidence scores, plain-English reasoning & expected resource usage |
| ☁️ **Multi-cloud K8s management** | 20+ clusters, 500+ nodes, 6000+ pods, 11k+ containers across AWS · Azure · GCP · DO · Oracle · OpenStack · on-prem |
| 🧪 **Simulation Lab** | Chaos drills (traffic spike, node failure, memory leak, DDoS…) streamed live over WebSocket with auto-recovery |
| 🚨 **SOC Alert Center** | Assign, escalate, resolve, comment, audit — full incident lifecycle |
| 💰 **Cost Optimization** | Waste detection, rightsizing / spot / reserved recommendations, savings runway |
| 🛡️ **Enterprise security** | JWT + RBAC (6 roles), encrypted API keys (Fernet), audit trail, rate limiting |

**Live fleet:** 20 clusters · 562 nodes · 6,000 pods · 11,710 containers · 775 deployments · $89.7k/mo · 78 open alerts (seeded deterministically).

---

## 🏗️ Architecture

```
┌──────────────────────────── Frontend (React 18 + Vite + Tailwind) ────────────────────────────┐
│ 21 routes · role-aware sidebar · Recharts · Framer Motion · TanStack Query · WebSocket live   │
└───────────────▲──────────────────────────────────────────────────┬──────────────────────────┘
                │ REST /api + WebSocket /api/metrics/ws/events     │
┌───────────────┴───────────────────── FastAPI ────────────────────┴──────────────────────────┐
│ Auth/RBAC · Dashboard · Clusters/Nodes/Pods/Deployments/Containers · Scaling · Forecasting  │
│ AI Models · Analytics · Cost · Alerts · Logs · Simulation · Audit · Integrations · Settings  │
│ Prometheus /metrics export · in-process Event Bus (Redis-swappable) · rate limiting          │
└───────┬──────────────────────┬──────────────────────┬───────────────────────┬───────────────┘
        ▼                      ▼                      ▼                       ▼
   ┌───────────┐        ┌───────────────┐      ┌──────────────┐       ┌──────────────┐
   │  ML Engine │        │  Simulator    │      │ Scaling/     │       │  SQLite/     │
   │ NumPy LSTM │        │ live overlay  │      │ Cost engines │       │ PostgreSQL   │
   │ Prophet/   │        │ chaos drills  │      │ + audit trail│       │ (SQLAlchemy) │
   │ ARIMA/XGB  │        │ metric series │      └──────────────┘       └──────────────┘
   └───────────┘        └───────────────┘
```

**Modules** are isolated (service layer + repository pattern + module registry + event bus), and the ML layer is **dependency-free beyond NumPy** — every model is implemented from first principles so the platform is fully self-contained.

---

## 🧪 Quick start (5 minutes)

```bash
# 1) Backend — http://localhost:8000  (docs at /docs)
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
# .venv/bin/pip install -r requirements.txt               # macOS/Linux
.venv/Scripts/python -m uvicorn app.main:app --port 8000
```

```bash
# 2) Frontend — http://localhost:5173
cd frontend
npm install
npm run dev
```

**Login:** any demo role · password `Cloud@123` — `admin` / `devops` / `sre` / `developer` / `opsmanager` / `researcher`

> The first backend boot seeds the enterprise fleet automatically (~20s).

### Or with Docker
```bash
docker compose -f deploy/docker-compose.yml up --build
# → UI on http://localhost, API on http://localhost:8000
```

### Run the test suite
```bash
cd backend && .venv/Scripts/python -m tests.smoke_test   # 17 suites, all endpoints + ML
cd frontend && npm run build                             # typecheck + production build
```

---

## 📚 Documentation

| Guide | Path |
|---|---|
| Architecture & design decisions | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Setup & configuration | [`docs/SETUP.md`](docs/SETUP.md) |
| Deployment (Docker/K8s/cloud) | [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) |
| REST API reference | [`docs/API.md`](docs/API.md) |
| ML training guide | [`docs/TRAINING.md`](docs/TRAINING.md) |
| Testing guide | [`docs/TESTING.md`](docs/TESTING.md) |
| ER diagram & database schema | [`docs/ER_DIAGRAM.md`](docs/ER_DIAGRAM.md) |
| Architecture & sequence diagrams | [`docs/DIAGRAMS.md`](docs/DIAGRAMS.md) |
| Folder structure | [`docs/FOLDER_STRUCTURE.md`](docs/FOLDER_STRUCTURE.md) |
| Project explanation (report-ready) | [`docs/PROJECT_EXPLANATION.md`](docs/PROJECT_EXPLANATION.md) |
| Presentation & demo guide | [`docs/PRESENTATION.md`](docs/PRESENTATION.md) |
| Viva questions & answers | [`docs/VIVA_QUESTIONS.md`](docs/VIVA_QUESTIONS.md) |
| Interview questions | [`docs/INTERVIEW_QUESTIONS.md`](docs/INTERVIEW_QUESTIONS.md) |
| Future scope & roadmap | [`docs/FUTURE_SCOPE.md`](docs/FUTURE_SCOPE.md) |

---

## 🔐 Demo roles (RBAC)

| Username | Role | Can do | Dashboard |
|---|---|---|---|
| `admin` | Cloud Administrator | everything | Platform Operations |
| `devops` | DevOps Engineer | deploy/scale/manage | Release Operations |
| `sre` | Site Reliability Engineer | alerts, nodes, scaling | Reliability Center |
| `developer` | Developer | view workloads/logs | My Workloads |
| `opsmanager` | Operations Manager | cost, settings, audit | Financial Operations |
| `researcher` | Researcher | train ML models | Forecasting Lab |

---

## 🛣️ Roadmap / Future scope

Prometheus/Grafana live scrape, Redis pub/sub event bus, PostgreSQL + Alembic migrations, real k8s agent (kubectl client), multi-tenant SaaS, LLM incident copilot. See [`docs/FUTURE_SCOPE.md`](docs/FUTURE_SCOPE.md).

---

*Built as a Final Year B.Tech CSE Major Project. All code, models and documentation are included in this repository.*
