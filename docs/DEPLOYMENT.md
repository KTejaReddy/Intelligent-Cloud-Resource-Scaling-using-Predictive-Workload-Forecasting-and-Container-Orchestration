# Deployment Guide

## Option A — Docker Compose (single host)

```bash
docker compose -f deploy/docker-compose.yml up --build -d
```

- Frontend (NGINX + SPA) on port **80**
- Backend API on port **8000**
- SQLite data persisted in the `cloudpilot_data` volume

Uncomment the Postgres + Redis services for production-grade persistence.
Set `CLOUDPILOT_DATABASE_URL=postgresql+psycopg://cloudpilot:…@postgres:5432/cloudpilot`.

## Option B — Kubernetes

```bash
kubectl apply -f deploy/k8s/cloudpilot.yaml
```

Creates the `cloudpilot` namespace with:
- backend Deployment (2 replicas) + Service + PVC + probes
- frontend Deployment (2 replicas) + Service
- Ingress (`cloudpilot.example.com` — change the host)
- Secrets for JWT/encryption keys

```bash
kubectl -n cloudpilot get all
kubectl -n cloudpilot port-forward svc/cloudpilot-frontend 8080:80
```

## Option C — Cloud providers

**Render / Railway (backend)**
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Mount a disk at the app dir for SQLite, or use a managed Postgres URL.

**Vercel / Netlify (frontend)**
- Build: `npm run build`, output `dist`
- Set `VITE_API_PROXY`/rewrite rules to the hosted API, or rely on relative
  `/api` paths behind a reverse proxy.

**NGINX as front-proxy**
```nginx
location / { try_files $uri $uri/ /index.html; }
location /api/ { proxy_pass http://127.0.0.1:8000; proxy_http_version 1.1;
                 proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection "upgrade"; }
```

## Production hardening checklist

- [ ] Generate strong `CLOUDPILOT_SECRET_KEY` / `CLOUDPILOT_ENCRYPTION_KEY`
- [ ] Switch to PostgreSQL (`DATABASE_URL`) and run Alembic migrations
- [ ] Terminate TLS at the ingress/proxy
- [ ] Rotate API keys; review `/api/audit` regularly
- [ ] Scale workers: `--workers 2-4`; add Redis pub/sub for multi-worker events
- [ ] Wire real Prometheus (`/api/metrics/prometheus`) + Grafana dashboards
- [ ] Point the Simulation Lab at a staging cluster, not production
