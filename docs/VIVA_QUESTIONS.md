# Viva Questions & Answers

## Core concepts

**Q1. What is predictive auto scaling and how is it different from HPA?**
HPA (reactive) triggers only *after* utilization crosses a threshold, so capacity
arrives late during spikes. Predictive scaling uses ML forecasts of *future*
demand to provision capacity *before* the spike, avoiding latency/SLA breaches
and reducing the over-provisioning buffer.

**Q2. Which forecasting models did you implement and why?**
Naive, Moving Average, Linear Regression, ARIMA(2,1,0), ProphetLite (trend +
Fourier seasonality), LSTM (BPTT), XGBoostLite (gradient-boosted stumps), plus
an inverse-RMSE weighted ensemble. Diversity matters: statistical models capture
seasonality, LSTM captures nonlinear sequences, boosting handles feature
interactions — and the ensemble smooths individual model weaknesses.

**Q3. How do you measure forecast quality?**
Walk-forward holdout: fit on `series[:-48]`, predict the last 48 points, score
RMSE (squared-error scale), MAE (absolute error), MAPE (percentage error), rank
models by RMSE, and derive confidence = 1 − RMSE/40 (clamped).

**Q4. Explain the LSTM you implemented.**
A 8-unit LSTM with input window 12. Each cell has input/forget/output gates and
a candidate cell update; I train it with backpropagation through time on
z-scored data, MSE loss, gradient descent lr=0.05, 60 epochs. Forecasting is
recursive: predicted values feed back as inputs.

**Q5. What is the confidence interval and how is it computed?**
An 80% interval per horizon step: `pred ± 1.28·σ·√t`. σ is the residual std of
the fitted model; the √t factor widens the band with horizon — uncertainty
grows the further we predict.

**Q6. How does the ensemble work?**
Each model is evaluated on the holdout; weights are `1/rmse` normalized so better
models contribute more. The final forecast is the weighted average, with
per-step std across models driving the confidence band.

**Q7. How do you generate the workload data?**
`generate_workload_series()` builds deterministic series per entity+metric:
daily sine seasonality + weekly component + linear trend + Gaussian noise +
random 1.6–2.4× traffic spikes. Deterministic seeding keeps charts consistent
across refreshes while staying statistically realistic.

## Architecture

**Q8. Why FastAPI + React, and not a monolithic stack?**
FastAPI gives async performance, auto OpenAPI docs, Pydantic validation and
dependency injection. React+TypeScript gives a componentized, type-safe console.
Separation of concerns lets each layer scale independently.

**Q9. How is RBAC implemented?**
A permission matrix maps 44 permissions to 6 roles. Every endpoint declares its
required permission via a `require_permission(...)` dependency; the JWT carries
the role; FastAPI enforces before the handler runs. The frontend hides sidebar
items the user can't access.

**Q10. How do you keep secrets secure?**
Passwords: PBKDF2-HMAC-SHA256 with per-user salt (120k iterations). API keys:
only SHA-256 hashes stored. Integration credentials: Fernet (AES) encrypted with
a key derived from the environment `CLOUDPILOT_ENCRYPTION_KEY`.

**Q11. How does the realtime stream work?**
A thread-safe event bus with a dedicated background asyncio loop. Background
tasks (simulations, training, metric ticker) publish typed events; the
WebSocket handler relays them to connected clients. Swappable with Redis pub/sub.

**Q12. Why a deterministic simulator instead of real infrastructure?**
It makes the project self-contained and reproducible — real clusters would
require credentials, cost money, and make demos fragile. The simulator
generates enterprise-scale, realistic telemetry and lets us safely demo failure
injection (chaos drills).

## Scaling & operations

**Q13. How do you compute the recommended replica count?**
`needed = ceil( forecast_p95_demand_millicores / (cpu_requests × target_util) )`.
Demand = p95 of the ensemble CPU forecast × current total requests. Bounds come
from the deployment's min/max replicas.

**Q14. What stops the platform from scaling itself into trouble?**
Guardrails: min/max replicas per deployment, target utilization policy,
grace period setting, and the forecast confidence score gates how aggressively
we act. Actions are audited and reversible.

**Q15. What does the Simulation Lab prove?**
That the platform detects failures (alerts), reacts (scaling events), streams
progress in real time, and auto-recovers — validating resilience without risking
production.

## FinOps & governance

**Q16. How is cost estimated?**
Each node carries an instance-type price; monthly cost = Σ node cost × 730h.
Idle nodes (<20% utilization) and under-utilized nodes (20–35%) feed waste and
rightsizing math; spot (55% of variable workload, ~12% off) and reserved
(60% of steady state, ~38% off) model the savings runway.

**Q17. What is an audit log and why is it important?**
An immutable record of who did what, when, from where. Required for compliance
(SOC2/ISO), incident forensics and accountability. Every mutating endpoint
writes one.

## Misc

**Q18. How would you deploy this to production?**
Docker Compose or Kubernetes (manifests included), PostgreSQL via
`DATABASE_URL`, Alembic migrations, TLS at the ingress, real secrets, multiple
uvicorn workers with Redis pub/sub, and real Prometheus scraping
(`/api/metrics/prometheus`).

**Q19. What are the limitations?**
Synthetic telemetry (not real cloud agents), single-node in-memory training for
very large series, SQLite default (PostgreSQL in prod), and the event bus being
in-process (Redis swap documented).

**Q20. What would you add next?**
Real Kubernetes/Docker API agents, live Prometheus scrape, LLM incident
copilot, multi-tenant SaaS, and online (streaming) model retraining.
