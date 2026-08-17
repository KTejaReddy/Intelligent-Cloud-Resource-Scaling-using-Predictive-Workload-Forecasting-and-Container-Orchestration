"""CloudPilot Intelligence Platform — FastAPI application entrypoint.

Wires together: lifespan (db init + seed + background tasks), CORS,
security middleware (rate limiting + request audit), all module routers,
WebSocket streaming and Prometheus export.
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    ai_models,
    alerts,
    analytics,
    audit,
    auth,
    cost,
    dashboard,
    forecast,
    infra,
    integrations,
    logs,
    metrics,
    scaling,
    settings as settings_router,
    simulation,
    workloads,
)
from app.core.config import settings
from app.core.database import SessionLocal, engine, init_db
from app.core.security import rate_limit_ok

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger("cloudpilot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        from app.db.seed import seed_if_empty

        if seed_if_empty(db):
            logger.info("Database seeded with enterprise mock fleet")
        else:
            logger.info("Database already populated")
    finally:
        db.close()
    metrics.start_metric_ticker()
    logger.info(f"{settings.APP_NAME} v{settings.VERSION} started")
    yield
    logger.info("Shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="Intelligent Cloud Resource Scaling using Predictive Workload Forecasting "
                "and Container Orchestration — enterprise cloud intelligence platform.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    """Rate limiting + latency tracking."""
    client = request.client.host if request.client else "unknown"
    if not rate_limit_ok(client):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    start = time.time()
    response = await call_next(request)
    response.headers["X-Process-Time-Ms"] = f"{round((time.time() - start) * 1000, 1)}"
    return response


# ------------------------------------------------------------------- routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(infra.router)
app.include_router(workloads.router)
app.include_router(scaling.router)
app.include_router(forecast.router)
app.include_router(ai_models.router)
app.include_router(analytics.router)
app.include_router(cost.router)
app.include_router(alerts.router)
app.include_router(logs.router)
app.include_router(simulation.router)
app.include_router(audit.router)
app.include_router(integrations.router)
app.include_router(settings_router.router)
app.include_router(metrics.router)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "operational",
        "docs": "/docs",
        "health": "/api/dashboard/health",
        "prometheus": "/api/metrics/prometheus",
    }


@app.get("/api/info")
def api_info():
    routes = sorted({f"{r.path} [{','.join(sorted(r.methods or []))}]" for r in app.routes if hasattr(r, "methods")})
    return {"name": settings.APP_NAME, "version": settings.VERSION, "endpoints": routes}


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error", "path": request.url.path})
