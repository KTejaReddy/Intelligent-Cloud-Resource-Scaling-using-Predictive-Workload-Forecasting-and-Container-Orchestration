# Interview Questions (Cloud / DevOps / ML roles)

## Cloud & Kubernetes
1. Explain the difference between `kubectl cordon`, `drain` and `taint`.
2. How does a HorizontalPodAutoscaler work? What are its limits (reactive)?
3. Describe the pod lifecycle (Pending → Running → Succeeded/Failed/CrashLoopBackOff).
4. What are QoS classes (Guaranteed/Burstable/BestEffort) and how are they derived?
5. How would you schedule work across multiple cloud providers? (This project: unified Cluster model.)
6. What is a rolling update vs recreate strategy?
7. How do liveness vs readiness probes differ?
8. Explain pod eviction due to disk/memory pressure.

## ML / Forecasting
9. Walk through the math of a walk-forward evaluation.
10. Why does ARIMA need differencing for non-stationary series?
11. What is exploding gradient, and how did you avoid it (z-scoring, clip)?
12. How does gradient boosting differ from bagging?
13. Why an ensemble? How do you weight models?
14. What makes a time series non-stationary and why does it break linear models?
15. How do you judge whether a forecast is "good" (MAPE intuition)?

## Backend / Architecture
16. Why FastAPI? (async, Pydantic, OpenAPI, DI)
17. How does JWT auth work end-to-end? Token expiry & refresh.
18. Explain RBAC vs ABAC.
19. How would you scale the backend? (workers, Redis pub/sub, Postgres)
20. What is the repository pattern / service layer?
21. How do WebSockets keep dashboards live? Reconnect logic?
22. Rate limiting: sliding window vs token bucket.

## DevOps / SRE
23. How do you make a Docker image production-ready? (multi-stage, healthchecks, least-privilege)
24. Design a CI/CD pipeline for this project.
25. What metrics would you alert on? (RED/USE methods)
26. What's an SLO vs SLA vs SLI?
27. How do you run a chaos drill safely? (staging, blast radius, auto-recovery)

## Behavioral / project
28. Walk me through the hardest bug you fixed (e.g., detached SQLAlchemy objects
    in background tasks, or the LSTM gradient shape bug).
29. How would you prove this system saves money? (cost model + waste math)
30. What's the most important lesson from this project?

## STAR answers to rehearse
- **Situation**: reactive scaling missed a predicted flash-sale spike
- **Task**: build predictive scaling + fleet observability
- **Action**: from-scratch ML ensemble, event bus, simulation lab, RBAC, cost engine
- **Result**: 17/17 automated suites green; demo shows proactive scale + auto-recovery
