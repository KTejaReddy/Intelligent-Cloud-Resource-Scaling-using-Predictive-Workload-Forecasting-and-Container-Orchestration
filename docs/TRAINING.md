# ML Training Guide

## Model zoo

| Model | Class | Type | From-scratch technique |
|---|---|---|---|
| Naive | `NaiveModel` | baseline | last value |
| Moving Average | `MovingAverageModel` | statistical | rolling 12-window |
| Linear Regression | `LinearRegressionModel` | statistical | `lstsq` polynomial trend |
| ARIMA(2,1,0) | `ARIMAModel` | statistical | AR on differenced series |
| Prophet | `ProphetLiteModel` | statistical | trend + Fourier daily/weekly |
| LSTM | `LSTM` | deep | BPTT, hidden=8, window=12 |
| XGBoost | `XGBoostLiteModel` | GBM | gradient-boosted stumps |

All models share the interface:

```python
model = build_model("lstm", horizon=24)
model.fit(series)                    # np.ndarray of shape (n,)
pred  = model.predict(24)            # point forecast
upper, lower = model.confidence(24)  # ~80% interval
loss  = model.loss_curve()           # per-iteration training loss
```

Adding a **new model** = subclass `BaseModel` + register in `MODEL_REGISTRY`.
The UI, evaluation and ensemble pick it up automatically (plugin architecture).

## Synthetic workload data

`generate_workload_series()` produces realistic enterprise telemetry:

```
series = daily_seasonality(±amp) + weekly_seasonality(±0.35·amp)
       + linear_trend + gaussian_noise + random_traffic_spikes(1.6–2.4×)
```

Deterministic per `key` (entity id + metric) — the same chart renders on every
refresh while remaining statistically rich. Targets: `cpu, memory, requests,
latency, queue, network, pods`.

## Evaluation protocol

Walk-forward holdout in `evaluate_models()`:

1. Split `series[:-test_points]` (train) vs `series[-test_points:]` (actual)
2. Fit each model on train only
3. Predict the held-out window
4. Score **RMSE, MAE, MAPE**; rank by RMSE
5. `confidence = clamp(1 − rmse/40, 0, 0.99)`

## Using the training APIs

```bash
# Compare all models on the CPU workload
GET /api/ai/compare?target=cpu

# Train a model asynchronously (background task on the event loop)
POST /api/ai/train  { "model": "lstm", "target": "cpu", "epochs": 120 }

# Poll status (loss curves + metrics stream back)
GET /api/ai/models

# Deploy a trained model to serve forecasts
POST /api/ai/deploy/lstm
```

## Hyperparameters (defaults)

| Model | knobs |
|---|---|
| LSTM | `hidden=8, window=12, epochs=60, lr=0.05` |
| XGBoost | `estimators=90, lr=0.09, lags=12` |
| ARIMA | `p=2` |
| MovingAverage | `window=12` |
| Ensemble | inverse-RMSE weights over `[moving_average, arima, prophet]` (fast path) or 5-model full path |

## Practical notes

- The **fast path** (scaling recommendations) omits LSTM/XGBoost to stay
  sub-second; the full path powers the Forecast Center.
- LSTM trains on z-scored data and rescales outputs — always stable.
- XGBoostLite exposes `importance` (gain-based) → feature importance chart.
- Swap in `prophet`/`statsmodels`/`torch` for a paper-quality comparison — the
  `BaseModel` contract makes it a drop-in change.
