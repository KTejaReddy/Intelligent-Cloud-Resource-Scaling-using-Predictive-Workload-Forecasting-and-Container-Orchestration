# Project Explanation (report-ready)

## Title
**Intelligent Cloud Resource Scaling using Predictive Workload Forecasting and Container Orchestration**

## Problem statement
Traditional auto-scaling (Kubernetes HPA, AWS target-tracking) is **reactive**:
it waits for CPU/memory to breach a threshold, then adds capacity. Consequences:

- traffic spikes cause latency/SLA violations before the scale-out completes
- over-provisioning to avoid this wastes 10–30% of cloud spend
- no visibility into *future* demand → poor capacity planning
- operational complexity grows across multi-cloud fleets

## Proposed solution
CloudPilot is a **predictive cloud intelligence platform** that:

1. **Forecasts** workload demand with an ensemble of ML time-series models
   (LSTM, Prophet-style Fourier seasonality, ARIMA, gradient-boosted trees,
   moving average, linear trend) — implemented from scratch on NumPy.
2. **Recommends and applies** proactive replica scaling with a confidence
   score, plain-English reasoning and expected post-scale utilization.
3. **Orchestrates and observes** multi-cloud Kubernetes: clusters, nodes,
   pods, containers, deployments, namespaces, services — with rich health,
   utilization and log telemetry.
4. **Optimizes cost** — idle/waste detection, rightsizing, spot and reserved
   instance recommendations, monthly reporting.
5. **Validates resilience** in a Simulation Lab — traffic spikes, node
   failure, memory leaks, DDoS — streamed live, with auto-recovery.
6. **Governs everything** — JWT + role-based access (6 roles), encrypted
   secrets, full audit trail, rate limiting.

## Key design decisions
- **From-scratch ML** → zero heavy dependencies, trivially reproducible,
  every algorithm explainable for the report and viva.
- **Deterministic synthetic telemetry** → consistent, realistic enterprise
  datasets (20+ clusters, 500+ nodes, 6000 pods, 11k+ containers) with
  diurnal/weekly seasonality and traffic spikes.
- **Layered architecture** → repository pattern, service layer, module
  registry, event bus, plugin model. Swap SQLite→PostgreSQL or the event bus
  →Redis with no API changes.
- **Proactive over reactive** → recommendations use forecast P95 vs target
  utilization, so capacity exists *before* the spike arrives.

## Quantified outcomes (demo dataset)
- 78 open alerts triaged via SOC workflow; 20 critical
- Predictive share of scaling actions + predictive trigger tracking
- $89.7k/mo projected spend with identified waste and savings runway
- Model benchmarks: RMSE/MAE/MAPE per model, ensemble confidence 80–95%

## Modules → requirements mapping
| Requirement | Module |
|---|---|
| Cloud Dashboard | `Dashboard` — fleet stats, live charts, feeds |
| Kubernetes Cluster Manager | `Clusters`, `ClusterDetail`, `Nodes`, `Namespaces` |
| Container Orchestrator | `Pods`, `Deployments`, `Containers`, `Services` |
| Predictive Auto Scaling | `AutoScaling` |
| Workload Forecasting | `ForecastCenter` |
| AI Forecast Center | `AIModels` |
| Resource/Cost Optimizer | `CostOptimization` |
| Infrastructure Analytics | `Analytics` |
| Cloud Monitoring | `Logs`, `Analytics`, Prometheus export |
| Alert Center | `Alerts` |
| Simulation Lab | `SimulationLab` |
| Audit Logs | `AuditLogs` |
| API Integrations | `Integrations` |
| Settings | `Settings` |
| RBAC + Security | JWT, permission matrix, encryption, rate limits |

## How to present it
Walk the **predictive loop**: Forecast Center (show ensemble beating naive) →
Auto Scaling (apply a recommendation) → Simulation Lab (traffic spike) →
Dashboard (watch replicas + alerts react in realtime) → Cost Optimization
(show the savings math) → Audit (show the trail left behind).
