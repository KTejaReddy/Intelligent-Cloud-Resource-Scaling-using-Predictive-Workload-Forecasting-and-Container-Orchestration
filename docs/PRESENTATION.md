# Presentation & Demo Guide

## Slide outline (15–20 min)

1. **Problem** — reactive scaling diagram; spike → SLA breach → overspend
2. **Vision** — "predict before you scale"; platform capabilities
3. **Architecture** — layered diagram (frontend / API / ML / sim / DB)
4. **ML engine** — 7 models from scratch; walk-forward evaluation; confidence
5. **Predictive scaling flow** — forecast → recommendation → apply → audit
6. **Fleet management** — multi-cloud clusters, nodes, pods, containers
7. **Simulation Lab** — chaos drills, live WebSocket reactions
8. **Cost & FinOps** — waste detection, savings runway
9. **Security & governance** — JWT, RBAC, encryption, audit
10. **Demo (live)** — see below
11. **Results & limitations** — metrics, future work
12. **Q&A**

## Live demo script (6–8 min)

| # | Action | What to point out |
|---|---|---|
| 1 | Login as `admin` | role-aware sidebar, realtime badge |
| 2 | Dashboard | 20 clusters / 562 nodes / 6,000 pods / 11,710 containers; live CPU/mem charts |
| 3 | Forecast Center → **Run forecast** | historical vs forecast, confidence band, model RMSE table |
| 4 | Auto Scaling | open a recommendation → **Apply** → it appears in history + audit |
| 5 | AI Models → **Train LSTM** | loss curve, metrics update live |
| 6 | Simulation Lab → **Traffic spike** on a cluster | watch alerts fire + scaling events stream over WS |
| 7 | Infrastructure Map | pan/zoom topology, entity details |
| 8 | Cost Optimization | savings math, waste |
| 9 | Alert Center | assign → escalate → resolve → comment |
| 10 | Switch to `researcher` login | sidebar shrinks (RBAC proof) |

## Presenter tips
- Pre-warm: run Forecast Center + one AI training before the demo
- Mention **from-scratch NumPy ML** — it's the differentiator for a B.Tech project
- Emphasize **proactive vs reactive** with the scaling timeline
- Keep the Simulation Lab for the "wow" moment (live progress bar)
- Have `/docs` (Swagger) ready to show API surface

## Backup plan
- If the backend is slow to boot, keep it running beforehand
- If a model takes >3s, explain the training loop while it runs
- Screenshots in the report cover every page if live demo fails
