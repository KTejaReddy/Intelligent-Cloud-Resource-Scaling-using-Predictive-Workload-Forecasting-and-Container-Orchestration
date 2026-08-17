"""Machine Learning forecasting models, implemented from scratch on NumPy.

Provides a pluggable model registry with a common fit/predict contract:

    fit(series: np.ndarray) -> self
    predict(horizon: int) -> np.ndarray        # point forecast
    confidence(horizon) -> (upper, lower)      # widening interval
    loss_curve() -> list[float]                # training loss per iteration

Implemented models (all "from scratch" so the platform has zero heavy
dependencies beyond NumPy):
  - Naive                      baseline (last value)
  - MovingAverage              rolling mean
  - LinearRegression           least-squares polynomial trend
  - ARIMA                      AR(p) on differenced series (ARIMA(p,1,0))
  - ProphetLite                trend + Fourier daily/weekly seasonality
  - LSTM                       tiny recurrent network trained with BPTT
  - XGBoostLite                gradient-boosted regression stumps
"""
from __future__ import annotations

import numpy as np


# --------------------------------------------------------------------------- utils
def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x))))


def _mae(x: np.ndarray) -> float:
    return float(np.mean(np.abs(x)))


def _mape(actual: np.ndarray, pred: np.ndarray) -> float:
    denom = np.abs(actual) + 1e-9
    return float(np.mean(np.abs((actual - pred) / denom)) * 100.0)


class BaseModel:
    name = "base"
    display = "Base"
    color = "#94a3b8"
    description = ""
    needs_training = False

    def __init__(self, horizon: int = 24):
        self.horizon = horizon
        self.series: np.ndarray | None = None
        self._loss: list[float] = []
        self._resid_std = 1.0

    def fit(self, series: np.ndarray) -> "BaseModel":
        self.series = np.asarray(series, dtype=float)
        return self

    def predict(self, horizon: int | None = None) -> np.ndarray:
        raise NotImplementedError

    def confidence(self, horizon: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        h = horizon or self.horizon
        pred = self.predict(h)
        z = 1.28  # ~80% interval
        width = self._resid_std * z * np.sqrt(np.arange(1, h + 1))
        return pred + width, pred - width

    def loss_curve(self) -> list[float]:
        return list(self._loss)

    def metrics(self, actual: np.ndarray, pred: np.ndarray) -> dict:
        return {"rmse": round(_rms(actual - pred), 4), "mae": round(_mae(actual - pred), 4), "mape": round(_mape(actual, pred), 3)}


# --------------------------------------------------------------------------- naive
class NaiveModel(BaseModel):
    name = "naive"
    display = "Naive Baseline"
    color = "#94a3b8"
    description = "Repeats the last observed value. Baseline for all comparisons."

    def fit(self, series: np.ndarray) -> "NaiveModel":
        super().fit(series)
        resid = np.diff(series)
        self._resid_std = float(np.std(resid)) if resid.size else 1.0
        return self

    def predict(self, horizon: int | None = None) -> np.ndarray:
        h = horizon or self.horizon
        return np.full(h, self.series[-1])


# --------------------------------------------------------------------- moving avg
class MovingAverageModel(BaseModel):
    name = "moving_average"
    display = "Moving Average"
    color = "#38bdf8"
    description = "Rolling 12-point average; smooths noise, lags trends."

    def __init__(self, horizon: int = 24, window: int = 12):
        super().__init__(horizon)
        self.window = window

    def fit(self, series: np.ndarray) -> "MovingAverageModel":
        super().fit(series)
        preds = np.convolve(series, np.ones(self.window) / self.window, mode="valid")
        pad = self.window - 1
        resid = series[pad:] - preds
        self._resid_std = float(np.std(resid)) if resid.size else 1.0
        return self

    def predict(self, horizon: int | None = None) -> np.ndarray:
        h = horizon or self.horizon
        base = float(np.mean(self.series[-self.window:]))
        return np.full(h, base)


# ------------------------------------------------------------------ linear trend
class LinearRegressionModel(BaseModel):
    name = "linear"
    display = "Linear Regression"
    color = "#a78bfa"
    description = "Least-squares quadratic trend fit."

    def __init__(self, horizon: int = 24, degree: int = 2):
        super().__init__(horizon)
        self.degree = degree
        self.coeffs: np.ndarray | None = None

    def fit(self, series: np.ndarray) -> "LinearRegressionModel":
        super().fit(series)
        n = len(series)
        t = np.arange(n) / max(n, 1)
        X = np.vander(t, self.degree + 1, increasing=True)
        self.coeffs, *_ = np.linalg.lstsq(X, series, rcond=None)
        resid = series - X @ self.coeffs
        self._resid_std = float(np.std(resid))
        return self

    def predict(self, horizon: int | None = None) -> np.ndarray:
        h = horizon or self.horizon
        n = len(self.series)
        t = (np.arange(n, n + h)) / max(n, 1)
        X = np.vander(t, self.degree + 1, increasing=True)
        return X @ self.coeffs


# ------------------------------------------------------------------------ ARIMA
class ARIMAModel(BaseModel):
    """ARIMA(p,1,0): autoregression on the first-differenced series."""

    name = "arima"
    display = "ARIMA(2,1,0)"
    color = "#f472b6"
    description = "Autoregressive model on differenced data to capture persistence."

    def __init__(self, horizon: int = 24, p: int = 2):
        super().__init__(horizon)
        self.p = p
        self.coeffs: np.ndarray | None = None
        self.intercept = 0.0

    def fit(self, series: np.ndarray) -> "ARIMAModel":
        super().fit(series)
        d = np.diff(series)
        n = len(d)
        if n <= self.p:
            self.coeffs = np.zeros(self.p)
            self._resid_std = 1.0
            return self
        X = np.column_stack([d[self.p - 1 - j: n - 1 - j] for j in range(self.p)])
        X = np.column_stack([np.ones(len(X)), X])
        y = d[self.p:]
        sol, *_ = np.linalg.lstsq(X, y, rcond=None)
        self.intercept = float(sol[0])
        self.coeffs = sol[1:]
        resid = y - X @ sol
        self._resid_std = float(np.std(resid))
        return self

    def predict(self, horizon: int | None = None) -> np.ndarray:
        h = horizon or self.horizon
        if self.coeffs is None or len(self.series) <= self.p:
            return np.full(h, float(self.series[-1]))
        d = list(np.diff(self.series))
        level = float(self.series[-1])
        out: list[float] = []
        for _ in range(h):
            lagged = [d[-1 - j] for j in range(self.p)]
            nd = self.intercept + sum(c * lag for c, lag in zip(self.coeffs, lagged))
            d.append(nd)
            level += nd
            out.append(level)
        return np.array(out)


# -------------------------------------------------------------------- prophet
class ProphetLiteModel(BaseModel):
    """Trend + Fourier daily/weekly seasonality — Prophet's core idea, from scratch."""

    name = "prophet"
    display = "Prophet (Fourier)"
    color = "#fbbf24"
    description = "Decomposes trend + daily/weekly seasonality with Fourier terms."

    def __init__(self, horizon: int = 24, period: float = 24.0, weekly_period: float = 168.0):
        super().__init__(horizon)
        self.period = period
        self.weekly_period = weekly_period
        self.coeffs: np.ndarray | None = None

    def _design(self, t: np.ndarray) -> np.ndarray:
        return np.column_stack([
            np.ones_like(t),
            t,
            t ** 2,
            np.cos(2 * np.pi * t / self.period),
            np.sin(2 * np.pi * t / self.period),
            np.cos(2 * np.pi * t / (self.period / 2)),
            np.sin(2 * np.pi * t / (self.period / 2)),
            np.cos(2 * np.pi * t / self.weekly_period),
            np.sin(2 * np.pi * t / self.weekly_period),
        ])

    def fit(self, series: np.ndarray) -> "ProphetLiteModel":
        super().fit(series)
        t = np.arange(len(series))
        X = self._design(t)
        self.coeffs, *_ = np.linalg.lstsq(X, series, rcond=None)
        resid = series - X @ self.coeffs
        self._resid_std = float(np.std(resid))
        return self

    def predict(self, horizon: int | None = None) -> np.ndarray:
        h = horizon or self.horizon
        n = len(self.series)
        t = np.arange(n, n + h)
        return self._design(t) @ self.coeffs


# ------------------------------------------------------------------------ LSTM
class LSTM(BaseModel):
    """A tiny univariate LSTM trained with backpropagation through time."""

    name = "lstm"
    display = "LSTM Network"
    color = "#34d399"
    description = "Recurrent neural network trained on rolling windows (BPTT)."
    needs_training = True

    def __init__(self, horizon: int = 24, hidden: int = 8, window: int = 12, epochs: int = 60, lr: float = 0.05):
        super().__init__(horizon)
        self.hidden = hidden
        self.window = window
        self.epochs = epochs
        self.lr = lr
        self._params: dict[str, np.ndarray] | None = None
        self._mean = 0.0
        self._std = 1.0

    @staticmethod
    def _sig(x: np.ndarray) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

    def _init_params(self, in_dim: int) -> dict[str, np.ndarray]:
        rng = np.random.default_rng(7)

        def w(rows: int, cols: int) -> np.ndarray:
            return rng.uniform(-0.5, 0.5, (rows, cols)) * 2 / np.sqrt(cols)

        p: dict[str, np.ndarray] = {}
        for gate in ("i", "f", "o", "g"):
            p[f"W{gate}"] = w(self.hidden, in_dim)
            p[f"U{gate}"] = w(self.hidden, self.hidden)
            p[f"b{gate}"] = np.zeros(self.hidden)
        p["Wy"] = w(1, self.hidden)
        p["by"] = np.zeros(1)
        return p

    def _forward(self, x: np.ndarray, h: np.ndarray, c: np.ndarray, p: dict) -> tuple[np.ndarray, np.ndarray]:
        i = self._sig(p["Wi"] @ x + p["Ui"] @ h + p["bi"])
        f = self._sig(p["Wf"] @ x + p["Uf"] @ h + p["bf"])
        o = self._sig(p["Wo"] @ x + p["Uo"] @ h + p["bo"])
        g = np.tanh(p["Wg"] @ x + p["Ug"] @ h + p["bg"])
        c2 = f * c + i * g
        h2 = o * np.tanh(c2)
        return h2, c2

    def fit(self, series: np.ndarray) -> "LSTM":
        super().fit(series)
        y = np.asarray(series, dtype=float)
        self._mean = float(np.mean(y))
        self._std = float(np.std(y)) or 1.0
        z = (y - self._mean) / self._std
        n = len(z)
        if n < self.window + 4:
            self._resid_std = 1.0
            return self

        p = self._init_params(self.window)
        seq = n - self.window
        hh = self.hidden

        for epoch in range(self.epochs):
            grads = {k: np.zeros_like(v) for k, v in p.items()}
            h, c = np.zeros(hh), np.zeros(hh)
            prev_c, prev_h = np.zeros(hh), np.zeros(hh)
            states: list[dict] = []
            loss = 0.0

            # -------- forward pass
            for t in range(seq):
                x = z[t:t + self.window]
                target = z[t + self.window]
                i_pre = p["Wi"] @ x + p["Ui"] @ h + p["bi"]
                f_pre = p["Wf"] @ x + p["Uf"] @ h + p["bf"]
                o_pre = p["Wo"] @ x + p["Uo"] @ h + p["bo"]
                g_pre = p["Wg"] @ x + p["Ug"] @ h + p["bg"]
                i = self._sig(i_pre)
                f = self._sig(f_pre)
                o = self._sig(o_pre)
                g = np.tanh(g_pre)
                c = f * c + i * g
                h = o * np.tanh(c)
                pred = float(p["Wy"] @ h + p["by"])
                loss += (pred - target) ** 2
                states.append({"i_pre": i_pre, "f_pre": f_pre, "o_pre": o_pre, "g_pre": g_pre,
                               "i": i, "f": f, "o": o, "g": g, "c": c, "h": h, "x": x,
                               "target": target, "pred": pred, "c_prev": prev_c, "h_prev": prev_h})
                prev_c, prev_h = c, h

            # -------- backward pass (BPTT)
            dh_next = np.zeros(hh)
            dc_next = np.zeros(hh)
            for t in range(seq - 1, -1, -1):
                st = states[t]
                err = float(st["pred"] - st["target"])
                grads["Wy"] += 2 * err * st["h"]
                grads["by"] += 2 * err
                dh = p["Wy"][0] * (2 * err) + dh_next
                dc = dc_next + dh * st["o"] * (1 - np.tanh(st["c"]) ** 2)
                dg = dc * st["i"] * (1 - st["g"] ** 2)
                di = dc * st["g"] * st["i"] * (1 - st["i"])
                df = dc * st["c_prev"] * st["f"] * (1 - st["f"])
                do = dh * np.tanh(st["c"]) * st["o"] * (1 - st["o"])
                for gate, dpre in (("i", di), ("f", df), ("o", do), ("g", dg)):
                    grads[f"W{gate}"] += np.outer(dpre, st["x"])
                    grads[f"U{gate}"] += np.outer(dpre, st["h_prev"])
                    grads[f"b{gate}"] += dpre
                dh_next = p["Ui"].T @ di + p["Uf"].T @ df + p["Uo"].T @ do + p["Ug"].T @ dg
                dc_next = dc * st["f"]

            # -------- parameter update
            for k, v in p.items():
                p[k] -= self.lr * grads[k] / max(seq, 1)
            self._loss.append(float(loss / max(seq, 1)))

        self._params = p
        preds = self._predict_array(z)
        resid = z[self.window:] - preds
        self._resid_std = float(np.std(resid)) * self._std
        return self

    def _predict_array(self, z: np.ndarray) -> np.ndarray:
        p = self._params
        h, c = np.zeros(self.hidden), np.zeros(self.hidden)
        out: list[float] = []
        for t in range(len(z) - self.window):
            x = z[t:t + self.window]
            h, c = self._forward(x, h, c, p)
            out.append(float(p["Wy"] @ h + p["by"]))
        return np.array(out)

    def predict(self, horizon: int | None = None) -> np.ndarray:
        h = horizon or self.horizon
        if self._params is None or self.series is None or len(self.series) < self.window + 4:
            return np.full(h, float(self.series[-1]))
        z = (self.series - self._mean) / self._std
        p = self._params
        hvec, cvec = np.zeros(self.hidden), np.zeros(self.hidden)
        for t in range(len(z) - self.window):
            x = z[t:t + self.window]
            hvec, cvec = self._forward(x, hvec, cvec, p)
        window = list(z[-self.window:])
        out: list[float] = []
        for _ in range(h):
            x = np.array(window[-self.window:])
            hvec, cvec = self._forward(x, hvec, cvec, p)
            val = float(p["Wy"] @ hvec + p["by"])
            out.append(val)
            window.append(val)
        return np.array(out) * self._std + self._mean


# -------------------------------------------------------------------- xgboost
class _Stump:
    """Single regression stump (depth-1 tree) used by the booster."""

    def __init__(self) -> None:
        self.feat = 0
        self.thresh = 0.0
        self.left = 0.0
        self.right = 0.0
        self.gain = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> "_Stump":
        n, m = X.shape
        best = (-1.0, 0.0, 0.0, 0.0, 0)
        total_var = float(np.var(y) * n)
        for f in range(m):
            order = np.argsort(X[:, f])
            xs = X[order, f]
            ys = y[order]
            cum = np.cumsum(ys)
            cum2 = np.cumsum(ys ** 2)
            total = cum[-1]
            for i in range(1, n):
                if xs[i] == xs[i - 1]:
                    continue
                s_l = cum[i]
                s_r = total - s_l
                c_l = i
                c_r = n - i
                var_l = cum2[i] - (s_l ** 2) / c_l
                var_r = (cum2[-1] - cum2[i]) - (s_r ** 2) / c_r
                gain = total_var - (var_l + var_r)
                if gain > best[0]:
                    best = (gain, float((xs[i - 1] + xs[i]) / 2), s_l / c_l, s_r / c_r, f)
        self.gain, self.thresh, self.left, self.right, self.feat = best
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.where(X[:, self.feat] <= self.thresh, self.left, self.right)


class XGBoostLiteModel(BaseModel):
    """Gradient-boosted regression stumps with squared loss — XGBoost's core."""

    name = "xgboost"
    display = "XGBoost (GBM)"
    color = "#fb7185"
    description = "Gradient-boosted decision stumps over lag & calendar features."
    needs_training = True

    def __init__(self, horizon: int = 24, estimators: int = 90, lr: float = 0.09, lags: int = 12):
        super().__init__(horizon)
        self.estimators = estimators
        self.lr = lr
        self.lags = lags
        self.trees: list[_Stump] = []
        self.importance: dict[str, float] = {}
        self._mean = 0.0
        self._std = 1.0
        self._feat_names: list[str] = []

    def _features(self, z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        n = len(z)
        X = np.column_stack([z[i:n - self.lags + i] for i in range(self.lags)])
        Y = z[self.lags:]
        t = np.arange(n - self.lags)
        X = np.column_stack([X, t % 24, t % 168, t / max(n, 1)])
        return X, Y

    def fit(self, series: np.ndarray) -> "XGBoostLiteModel":
        super().fit(series)
        y = np.asarray(series, dtype=float)
        self._mean = float(np.mean(y))
        self._std = float(np.std(y)) or 1.0
        z = (y - self._mean) / self._std
        if len(z) < self.lags + 8:
            self._resid_std = 1.0
            return self
        X, Y = self._features(z)
        self._feat_names = [f"lag_{i + 1}" for i in range(self.lags)] + ["hour", "dayofweek", "trend"]
        pred = np.zeros_like(Y)
        gain_accum = np.zeros(X.shape[1])
        for it in range(self.estimators):
            resid = Y - pred
            stump = _Stump().fit(X, resid)
            if stump.gain <= 0:
                break
            self.trees.append(stump)
            pred += self.lr * stump.predict(X)
            gain_accum[stump.feat] += stump.gain
            if it % 10 == 0:
                self._loss.append(float(_rms(resid)))
        total = gain_accum.sum() or 1.0
        self.importance = {name: float(gain_accum[i] / total) for i, name in enumerate(self._feat_names)}
        train_pred = self._predict_from_features(X)
        resid = Y - train_pred
        self._resid_std = float(np.std(resid)) * self._std
        return self

    def _predict_from_features(self, X: np.ndarray) -> np.ndarray:
        pred = np.zeros(len(X))
        for tree in self.trees:
            pred += self.lr * tree.predict(X)
        return pred

    def predict(self, horizon: int | None = None) -> np.ndarray:
        h = horizon or self.horizon
        if not self.trees or self.series is None:
            return np.full(h, float(self.series[-1]))
        z = (self.series - self._mean) / self._std
        window = list(z[-self.lags:])
        out: list[float] = []
        n = len(self.series)
        t = n
        for _ in range(h):
            feat = np.array(window[-self.lags:] + [t % 24, t % 168, t / max(n, 1)])
            val = sum(self.lr * tree.predict(feat.reshape(1, -1))[0] for tree in self.trees)
            out.append(val)
            window.append(val)
            t += 1
        return np.array(out) * self._std + self._mean


# ---------------------------------------------------------------------- registry
MODEL_REGISTRY: list[type[BaseModel]] = [
    NaiveModel,
    MovingAverageModel,
    LinearRegressionModel,
    ARIMAModel,
    ProphetLiteModel,
    LSTM,
    XGBoostLiteModel,
]

MODEL_BY_NAME: dict[str, type[BaseModel]] = {m.name: m for m in MODEL_REGISTRY}

FAST_MODELS = ["naive", "moving_average", "linear", "arima", "prophet"]
SLOW_MODELS = ["lstm", "xgboost"]

DEFAULT_COMPARE = ["moving_average", "arima", "prophet", "lstm", "xgboost"]


def build_model(name: str, horizon: int = 24) -> BaseModel:
    cls = MODEL_BY_NAME.get(name)
    if cls is None:
        raise KeyError(f"Unknown model: {name}")
    return cls(horizon=horizon)
