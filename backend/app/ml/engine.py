"""Forecasting engine: synthetic workload series, training, evaluation, ensembling."""
from __future__ import annotations

import numpy as np

from app.ml.models import (
    DEFAULT_COMPARE,
    FAST_MODELS,
    MODEL_BY_NAME,
    BaseModel,
    build_model,
)

SEASON_PERIODS = {
    "cpu": 24.0,
    "memory": 24.0,
    "requests": 24.0,
    "latency": 24.0,
    "queue": 24.0,
    "network": 24.0,
    "pods": 24.0,
}

TARGET_UNITS = {
    "cpu": "%",
    "memory": "%",
    "requests": "req/s",
    "latency": "ms",
    "queue": "items",
    "network": "MB/s",
    "pods": "pods",
}


def _seed_int(key: str) -> int:
    return abs(hash(key)) % (2 ** 31)


def generate_workload_series(
    key: str,
    hours: int = 336,
    points_per_hour: int = 1,
    base: float = 45.0,
    amp: float = 22.0,
    trend: float = 0.012,
    kind: str = "cpu",
    noise_scale: float = 0.10,
) -> np.ndarray:
    """Deterministic, realistic workload: diurnal + weekly seasonality + trend + spikes."""
    rng = np.random.default_rng(_seed_int(f"{key}:{kind}:{hours}"))
    n = hours * points_per_hour
    t = np.arange(n)
    p = float(points_per_hour)
    period = SEASON_PERIODS.get(kind, 24.0)

    daily = amp * (0.55 + 0.45 * np.sin(2 * np.pi * t / (period * p) - 1.6))
    weekly = amp * 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * t / (168.0 * p) + 0.8))
    trend_part = trend * t * amp * 0.05
    noise = rng.normal(0, max(amp * noise_scale, 0.5), n)

    series = base + daily + weekly + trend_part + noise

    # occasional traffic spikes (1-3 days every ~2 weeks)
    spike_days = rng.integers(0, max(hours // 48, 1), size=3)
    for sd in spike_days:
        start = int(sd * 48 * p)
        length = int(rng.integers(4, 10) * p)
        if start + length < n:
            series[start:start + length] *= rng.uniform(1.6, 2.4)

    # slow start for warmup
    warm = int(12 * p)
    series[:warm] *= np.linspace(0.4, 1.0, warm) if warm else 1.0
    series = np.clip(series, 2.0, 97.0)
    return series


def series_to_records(series: np.ndarray, hours: int, points_per_hour: int = 1,
                      start_ts: float | None = None) -> list[dict]:
    import time as _time

    now = start_ts or _time.time()
    n = len(series)
    step = 3600.0 / max(points_per_hour, 1)
    return [
        {"t": now - (n - 1 - i) * step, "value": round(float(v), 2)}
        for i, v in enumerate(series)
    ]


# ----------------------------------------------------------------- evaluation
def evaluate_models(
    series: np.ndarray,
    test_points: int = 48,
    models: list[str] | None = None,
) -> list[dict]:
    """Walk-forward style holdout evaluation: fit on train, predict test window."""
    models = models or DEFAULT_COMPARE
    results: list[dict] = []
    train = series[:-test_points]
    actual = series[-test_points:]

    for name in models:
        try:
            model = build_model(name, horizon=test_points)
            model.fit(train)
            pred = model.predict(test_points)
            metrics = model.metrics(actual, pred)
            results.append({
                "model": name,
                "display": model.display,
                "color": model.color,
                "metrics": metrics,
                "loss": model.loss_curve()[-8:],
            })
        except Exception as exc:  # pragma: no cover
            results.append({"model": name, "display": name, "color": "#64748b",
                            "metrics": {"rmse": None, "mae": None, "mape": None},
                            "error": str(exc)})

    # ranking by RMSE
    ranked = [r for r in results if r.get("metrics", {}).get("rmse") is not None]
    ranked.sort(key=lambda r: r["metrics"]["rmse"])
    for rank, r in enumerate(ranked, start=1):
        r["rank"] = rank
        r["confidence"] = round(max(0.0, min(0.99, 1.0 - r["metrics"]["rmse"] / 40.0)), 3)
    return results


def run_forecast(
    series: np.ndarray,
    model_name: str,
    horizon: int = 24,
) -> dict:
    """Fit a single model on the full series and produce a forecast + intervals."""
    model = build_model(model_name, horizon=horizon)
    model.fit(series)
    pred = model.predict(horizon)
    upper, lower = model.confidence(horizon)
    # in-sample evaluation for context
    metrics = None
    if len(series) > 48:
        metrics = evaluate_models(series, test_points=min(48, len(series) // 4),
                                  models=[model_name])[0].get("metrics")
    return {
        "model": model.name,
        "display": model.display,
        "color": model.color,
        "horizon": horizon,
        "forecast": [round(float(v), 2) for v in pred],
        "upper": [round(float(v), 2) for v in upper],
        "lower": [round(float(v), 2) for v in lower],
        "metrics": metrics or {"rmse": None, "mae": None, "mape": None},
        "loss": model.loss_curve(),
        "needs_training": model.needs_training,
    }


def forecast_records(
    forecast: dict,
    hours: int,
    points_per_hour: int = 1,
    start_ts: float | None = None,
) -> list[dict]:
    import time as _time

    now = start_ts or _time.time()
    horizon = forecast["horizon"]
    step = 3600.0 / max(points_per_hour, 1)
    base = now
    out: list[dict] = []
    for i in range(horizon):
        out.append({
            "t": base + i * step,
            "value": forecast["forecast"][i],
            "upper": forecast["upper"][i],
            "lower": forecast["lower"][i],
        })
    return out


def ensemble_forecast(series: np.ndarray, horizon: int = 24, models: list[str] | None = None) -> dict:
    """Weighted ensemble: weight models by inverse RMSE from holdout evaluation."""
    models = models or DEFAULT_COMPARE
    results = evaluate_models(series, test_points=min(48, max(12, len(series) // 6)), models=models)
    weights: dict[str, float] = {}
    total = 0.0
    for r in results:
        rmse = r.get("metrics", {}).get("rmse")
        if rmse:
            w = 1.0 / max(rmse, 1e-6)
            weights[r["model"]] = w
            total += w
    if not total:
        weights = {m: 1.0 for m in models}
        total = float(len(models))

    ensemble: list[float] = []
    for name, w in weights.items():
        try:
            m = build_model(name, horizon=horizon)
            m.fit(series)
            pred = m.predict(horizon)
            ensemble.append(pred * (w / total))
        except Exception:
            continue
    if not ensemble:
        pred = np.full(horizon, float(series[-1]))
        std = np.ones(horizon) * (np.std(np.diff(series)) or 1.0)
    else:
        pred = np.sum(np.array(ensemble), axis=0)
        if len(ensemble) > 1:
            std = np.std(np.array(ensemble), axis=0)
        else:
            std = np.ones(horizon) * (np.std(np.diff(series)) or 1.0)

    z = 1.28  # ~80% interval
    width = std * z * np.sqrt(np.arange(1, horizon + 1))
    confidence = float(np.mean([r.get("confidence", 0.0) for r in results]))
    return {
        "model": "ensemble",
        "display": "Ensemble (weighted)",
        "color": "#818cf8",
        "horizon": horizon,
        "forecast": [round(float(v), 2) for v in pred],
        "upper": [round(float(v), 2) for v in pred + width],
        "lower": [round(float(v), 2) for v in pred - width],
        "confidence": round(confidence, 3),
        "weights": {k: round(v, 3) for k, v in weights.items()},
        "models": [r["model"] for r in results],
        "metrics": {"rmse": min((r.get("metrics", {}).get("rmse") or 999) for r in results) if results else None},
    }


def peak_analysis(series: np.ndarray, points_per_hour: int = 1) -> dict:
    """Identify peak hours, sustained load and recommended buffers."""
    n = len(series)
    p = points_per_hour
    hourly = series.reshape(-1, p).mean(axis=1) if p > 1 else series
    hours = np.arange(len(hourly)) % 24
    by_hour: dict[int, float] = {}
    for h, v in zip(hours, hourly):
        by_hour[int(h)] = by_hour.get(int(h), []) + [float(v)]
    avg_by_hour = {h: float(np.mean(v)) for h, v in by_hour.items()}
    peak_hour = max(avg_by_hour, key=avg_by_hour.get)
    p95 = float(np.percentile(series, 95))
    mean = float(np.mean(series))
    return {
        "peak_hour": int(peak_hour),
        "peak_value": round(avg_by_hour[peak_hour], 2),
        "avg_by_hour": [{"hour": h, "value": round(avg_by_hour.get(h, 0), 2)} for h in range(24)],
        "p95": round(p95, 2),
        "mean": round(mean, 2),
        "p95_over_mean": round(p95 / max(mean, 1e-6), 2),
        "recommendation": (
            f"Provision for {round(p95, 1)}{TARGET_UNITS.get('cpu', '%')} sustained "
            f"load (P95) — reserve a {round(max(0, p95 / 0.7 - mean), 1)} buffer over the mean."
        ),
    }


def model_info_list() -> list[dict]:
    out = []
    for name, cls in MODEL_BY_NAME.items():
        out.append({
            "name": name,
            "display": cls.display,
            "description": cls.description,
            "color": cls.color,
            "needs_training": cls.needs_training,
            "fast": name in FAST_MODELS,
        })
    return out
