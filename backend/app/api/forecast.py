"""Workload forecasting endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, model_to_dict, require_permission
from app.core.database import get_db
from app.db.models import Forecast
from app.ml.engine import (
    DEFAULT_COMPARE,
    TARGET_UNITS,
    ensemble_forecast,
    evaluate_models,
    forecast_records,
    generate_workload_series,
    model_info_list,
    peak_analysis,
    run_forecast,
    series_to_records,
)
from app.services.audit import record as audit_record

router = APIRouter(prefix="/api/forecast", tags=["forecast"])

TARGET_BASES = {
    "cpu": (50.0, 20.0), "memory": (55.0, 18.0), "requests": (140.0, 60.0),
    "latency": (80.0, 35.0), "queue": (60.0, 30.0), "network": (120.0, 60.0), "pods": (35.0, 12.0),
}


def _target_series(target: str, seed: str = "forecast", hours: int = 336):
    base, amp = TARGET_BASES.get(target, (50.0, 20.0))
    return generate_workload_series(seed, hours=hours, kind=target, base=base, amp=amp)


@router.get("/series")
def get_series(target: str = "cpu", hours: int = 168, granularity: int = 1,
               _: object = Depends(require_permission("forecast.view"))):
    arr = _target_series(target, seed=f"fc:{target}", hours=hours)
    step = max(1, int(hours * granularity // max(len(arr), 1)))
    return {"target": target, "unit": TARGET_UNITS.get(target, "%"),
            "points": series_to_records(arr[::max(1, len(arr) // (hours * granularity))], hours)}


@router.get("/run")
def run(target: str = "cpu", horizon: int = 24, models: str = "ensemble",
        user=Depends(require_permission("forecast.run")), db: Session = Depends(get_db)):
    """Run model comparison / single-model forecast on a workload target."""
    if target not in TARGET_BASES:
        raise HTTPException(status_code=422, detail=f"Unknown target. Use one of {list(TARGET_BASES)}")
    horizon = min(max(6, horizon), 168)
    series = _target_series(target, seed=f"fc:{target}")

    if models == "ensemble":
        ens = ensemble_forecast(series, horizon=horizon, models=DEFAULT_COMPARE)
        evals = evaluate_models(series, test_points=min(48, len(series) // 6), models=DEFAULT_COMPARE)
        result = {
            "target": target, "unit": TARGET_UNITS.get(target, "%"), "horizon": horizon,
            "model": "ensemble", "display": ens["display"], "color": ens["color"],
            "confidence": ens["confidence"], "weights": ens["weights"],
            "models": evals,
            "historical": series_to_records(series[-min(horizon * 4, len(series)):],
                                             hours=min(horizon * 4, len(series))),
            "forecast_points": forecast_records(ens, hours=horizon, start_ts=_now()),
            "peak": peak_analysis(series),
            "metrics": ens.get("metrics"),
        }
    else:
        model_list = [m.strip() for m in models.split(",") if m.strip()]
        evals = evaluate_models(series, test_points=min(48, len(series) // 6), models=model_list)
        runs = [run_forecast(series, m, horizon=horizon) for m in model_list]
        result = {
            "target": target, "unit": TARGET_UNITS.get(target, "%"), "horizon": horizon,
            "model": models, "models": evals,
            "runs": runs,
            "historical": series_to_records(series[-horizon * 4:], hours=min(horizon * 4, len(series))),
            "forecast_points": forecast_records(runs[0], hours=horizon, start_ts=_now()) if runs else [],
            "peak": peak_analysis(series),
        }

    audit_record(db, user, "forecast.run", "forecast", f"{target}:{models}",
                 {"horizon": horizon, "models": models}, commit=False)
    db.commit()
    return result


@router.get("/history")
def history(limit: int = 20, _: object = Depends(require_permission("forecast.view")),
            db: Session = Depends(get_db)):
    rows = db.query(Forecast).order_by(Forecast.created_at.desc()).limit(limit).all()
    return {"items": [model_to_dict(f) for f in rows]}


@router.get("/models")
def models():
    return {"items": model_info_list()}


@router.get("/peaks")
def peaks(target: str = "cpu", hours: int = 336,
          _: object = Depends(require_permission("forecast.view"))):
    series = _target_series(target, seed=f"fc:{target}", hours=hours)
    return peak_analysis(series)


def _now() -> float:
    import time

    return time.time()
