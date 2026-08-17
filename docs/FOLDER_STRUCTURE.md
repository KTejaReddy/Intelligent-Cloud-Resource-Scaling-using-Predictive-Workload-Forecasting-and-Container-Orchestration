# Folder Structure

```
.
├── backend/                          # FastAPI + ML engine
│   ├── app/
│   │   ├── main.py                   # app factory, lifespan, middleware, router wiring
│   │   ├── core/                     # cross-cutting infrastructure
│   │   │   ├── config.py             # pydantic-settings (CLOUDPILOT_* env)
│   │   │   ├── database.py           # engine/session/Base
│   │   │   ├── security.py           # PBKDF2, JWT, Fernet, rate limiting
│   │   │   ├── permissions.py        # RBAC matrix (6 roles × 44 perms)
│   │   │   └── events.py             # thread-safe event bus + background loop
│   │   ├── db/
│   │   │   ├── models.py             # 20 SQLAlchemy models
│   │   │   └── seed.py               # deterministic enterprise fleet generator
│   │   ├── ml/
│   │   │   ├── models.py             # 7 from-scratch forecast models
│   │   │   └── engine.py             # series gen, evaluation, ensemble, peaks
│   │   ├── services/                 # business logic layer
│   │   │   ├── simulator.py          # live overlay + 10 chaos scenarios
│   │   │   ├── scaling.py            # predictive replica sizing + apply
│   │   │   ├── cost.py               # spend/waste/savings model
│   │   │   └── audit.py              # audit trail writer
│   │   └── api/                      # 17 REST routers + WS + Prometheus
│   │       ├── deps.py               # auth/RBAC/pagination dependencies
│   │       ├── auth.py  dashboard.py  infra.py  workloads.py
│   │       ├── scaling.py  forecast.py  ai_models.py  analytics.py  cost.py
│   │       ├── alerts.py  logs.py  simulation.py  audit.py  integrations.py
│   │       ├── settings.py  metrics.py
│   ├── tests/smoke_test.py           # 17-suite end-to-end smoke test
│   ├── requirements.txt
│   ├── Dockerfile  .dockerignore  .env.example  run.py
│
├── frontend/                         # React 18 + Vite + Tailwind
│   ├── src/
│   │   ├── main.tsx  App.tsx         # entry + router (21 routes)
│   │   ├── index.css                 # theme tokens, utilities
│   │   ├── types.ts                  # API contract types
│   │   ├── lib/                      # api/auth/query/ws/toast/format
│   │   ├── components/
│   │   │   ├── ui.tsx                # design system (Button/Card/Modal/…)
│   │   │   ├── charts.tsx            # Recharts wrappers
│   │   │   ├── DataTable.tsx         # search/sort/paginate table
│   │   │   └── Shell.tsx             # sidebar + topbar + live clock
│   │   └── pages/                    # 21 pages
│   │       ├── Login  Dashboard  InfrastructureMap
│   │       ├── Clusters (+Detail)  Nodes (+Detail)  Pods  Deployments
│   │       ├── Containers  Namespaces  AutoScaling  ForecastCenter
│   │       ├── AIModels  CostOptimization  Analytics  Logs  Alerts
│   │       ├── SimulationLab  AuditLogs  Integrations  Settings
│   ├── package.json  tsconfig.json  vite.config.ts  tailwind.config.js
│   ├── Dockerfile  nginx.conf  .dockerignore
│
├── deploy/
│   ├── docker-compose.yml            # full-stack compose
│   └── k8s/cloudpilot.yaml           # namespace + deployments + svc + ingress
├── .github/workflows/ci.yml          # CI pipeline
├── docs/                             # 14 guides (see README)
└── README.md
```
