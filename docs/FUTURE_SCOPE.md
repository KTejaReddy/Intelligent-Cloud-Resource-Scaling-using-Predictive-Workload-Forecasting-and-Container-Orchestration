# Future Scope & Roadmap

## Near-term (weeks)
- **Real telemetry agents** — a lightweight agent that scrapes real Docker/
  Kubernetes metrics (psutil + k8s client) and streams them into the existing
  simulator contract, so dashboards switch from synthetic to live seamlessly.
- **PostgreSQL + Alembic** — production schema migrations (already supported
  via `DATABASE_URL`; add `alembic` autogenerate workflow).
- **Redis event bus** — replace the in-process bus with Redis pub/sub so
  multi-worker deployments fan out events consistently (interface unchanged).

## Mid-term (months)
- **LLM incident copilot** — feed alert context + related audit events to an LLM
  (OpenAI/Gemini/Groq — already modelled as integrations) for root-cause
  hypotheses and runbook suggestions.
- **Multi-tenant SaaS** — organizations, projects, per-tenant RBAC + billing.
- **Online/streaming retraining** — incremental model updates on new telemetry
  (exponential forgetting, drift detection via PSI).
- **Spot instance pre-emption prediction** — model spot-price volatility to
  advise when to shift workloads.
- **Anomaly detection** — auto-flag novel traffic patterns beyond threshold alerts.
- **Grafana/Prometheus native** — emit richer metric families and ship
  pre-built dashboards.

## Longer-term
- **GitOps integration** — apply scaling decisions as PRs to a config repo
  (Terraform/Flux), with approval workflows.
- **Cost anomaly & budget forecasting** — ML on spend series with alerting.
- **Global topology across cloud accounts** — service mesh (Istio) telemetry
  into the Infrastructure Map for dependency-aware scaling.
- **Mobile/Slack ops** — approve scaling actions from chat.

## Contribution ideas
- Add a model to `MODEL_REGISTRY` (e.g., SARIMA or a Transformer) — UI/eval/ensemble auto-integrate.
- Add a chaos scenario to `SCENARIOS` (e.g., certificate expiry, DNS outage).
- Add a provider adapter to `INTEGRATIONS` with a real `test_connection()`.
