"""Métricas de evaluación de clasificación, regresión y calibración."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, precision_score, recall_score, roc_auc_score

EPS = 1e-3


def expected_calibration_error(p: np.ndarray, y: np.ndarray, n_bins: int = 10) -> float:
    """ECE con bins de igual anchura: media ponderada de |frecuencia observada - probabilidad media|."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    bins = np.clip((p * n_bins).astype(int), 0, n_bins - 1)
    ece = 0.0
    for b in range(n_bins):
        m = bins == b
        if m.any():
            ece += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(ece)


def reliability_table(p: np.ndarray, y: np.ndarray, n_bins: int = 10) -> pd.DataFrame:
    p, y = np.asarray(p, float), np.asarray(y, float)
    edges = np.linspace(0, 1, n_bins + 1)
    bins = np.clip((p * n_bins).astype(int), 0, n_bins - 1)
    rows = []
    for b in range(n_bins):
        m = bins == b
        rows.append({"bin_low": edges[b], "bin_high": edges[b + 1], "n": int(m.sum()),
                     "mean_pred": float(p[m].mean()) if m.any() else np.nan,
                     "obs_freq": float(y[m].mean()) if m.any() else np.nan})
    return pd.DataFrame(rows)


def classification_metrics(p: np.ndarray, y: np.ndarray) -> dict[str, float]:
    p, y = np.asarray(p, float), np.asarray(y, float)
    m = ~(np.isnan(p) | np.isnan(y))
    p, y = np.clip(p[m], EPS, 1 - EPS), y[m].astype(int)
    if len(y) == 0:
        return {}
    pred = (p > 0.5).astype(int)
    out = {
        "n": int(len(y)),
        "base_rate": float(y.mean()),
        "accuracy": float((pred == y).mean()),
        "brier": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "ece": expected_calibration_error(p, y),
        "mean_pred": float(p.mean()),
        "pct_pred_up": float(pred.mean()),
    }
    out["roc_auc"] = float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 and np.unique(p).size > 1 else 0.5
    return out


def regression_metrics(pred: np.ndarray, y: np.ndarray, bench_hist: np.ndarray | None = None) -> dict[str, float]:
    """MAE, RMSE, R² fuera de muestra frente a cero y frente a la media histórica (Campbell-Thompson)."""
    pred, y = np.asarray(pred, float), np.asarray(y, float)
    m = ~(np.isnan(pred) | np.isnan(y))
    if bench_hist is not None:
        bench_hist = np.asarray(bench_hist, float)
        m &= ~np.isnan(bench_hist)
    pred, y = pred[m], y[m]
    if len(y) == 0:
        return {}
    err = y - pred
    sse = float(np.sum(err ** 2))
    out = {"n": int(len(y)), "mae": float(np.mean(np.abs(err))), "rmse": float(np.sqrt(np.mean(err ** 2))),
           "r2_oos_vs_zero": float(1 - sse / np.sum(y ** 2)),
           "directional_accuracy": float(np.mean(np.sign(pred) == np.sign(y))),
           "mean_pred": float(pred.mean())}
    if bench_hist is not None:
        b = bench_hist[m]
        out["r2_oos_vs_hist_mean"] = float(1 - sse / np.sum((y - b) ** 2))
    return out


# ---------------------------------------------------------------------------------------------
# Ronda 5: diagnósticos de fiabilidad de las probabilidades
# ---------------------------------------------------------------------------------------------

def brier_decomposition(p: np.ndarray, y: np.ndarray, n_bins: int = 10) -> dict[str, float]:
    """Descomposición de Murphy: Brier ≈ fiabilidad − resolución + incertidumbre.

    - fiabilidad (menor es mejor): distancia media entre probabilidad y frecuencia observada por bin.
    - resolución (mayor es mejor): cuánto se separan las frecuencias por bin de la tasa base (información útil).
    - incertidumbre: p̄(1 − p̄) de la muestra (no depende del modelo).
    """
    p, y = np.asarray(p, float), np.asarray(y, float)
    bins = np.clip((p * n_bins).astype(int), 0, n_bins - 1)
    ybar = y.mean()
    rel = res = 0.0
    for b in range(n_bins):
        m = bins == b
        if m.any():
            w = m.mean()
            rel += w * (p[m].mean() - y[m].mean()) ** 2
            res += w * (y[m].mean() - ybar) ** 2
    return {"reliability": float(rel), "resolution": float(res), "uncertainty": float(ybar * (1 - ybar))}


def calibration_slope_intercept(p: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """Recalibración logística y ~ a + b·logit(p). b < 1 ⇒ sobreconfianza (probabilidades demasiado extremas);
    b > 1 ⇒ infraconfianza; a ≠ 0 ⇒ sesgo. Con predicciones casi constantes b no está definido (NaN)."""
    import statsmodels.api as sm
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    z = np.log(p / (1 - p))
    if np.std(z) < 1e-6:
        return {"slope": float("nan"), "intercept": float("nan")}
    try:
        res = sm.GLM(y, sm.add_constant(z), family=sm.families.Binomial()).fit()
        return {"slope": float(res.params[1]), "intercept": float(res.params[0])}
    except Exception:  # noqa: BLE001
        return {"slope": float("nan"), "intercept": float("nan")}


def threshold_metrics(p: np.ndarray, y: np.ndarray, threshold) -> dict[str, float]:
    """Métricas de clasificación a un umbral (escalar o vector, p. ej. la tasa base de cada fecha)."""
    from sklearn.metrics import balanced_accuracy_score, f1_score, matthews_corrcoef
    p, y = np.asarray(p, float), np.asarray(y, int)
    pred = (p > np.asarray(threshold, float)).astype(int)
    return {"accuracy": float((pred == y).mean()),
            "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)),
            "f1": float(f1_score(y, pred, zero_division=0)),
            "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
            "mcc": float(matthews_corrcoef(y, pred)) if len(np.unique(pred)) > 1 else 0.0,
            "pct_pred_up": float(pred.mean())}


def wilson_interval(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (float("nan"), float("nan"))
    ph = k / n
    den = 1 + z ** 2 / n
    c = (ph + z ** 2 / (2 * n)) / den
    half = z * np.sqrt(ph * (1 - ph) / n + z ** 2 / (4 * n ** 2)) / den
    return (float(c - half), float(c + half))


def evidence_table(p: np.ndarray, y: np.ndarray, horizon: int, edges: np.ndarray | None = None) -> pd.DataFrame:
    """'Cuando el sistema dijo ~X %, ¿cuántas veces subió?' con IC de Wilson sobre el tamaño EFECTIVO n/h
    (las ventanas de h sesiones se solapan, así que n observaciones diarias valen ~n/h independientes)."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    edges = np.arange(0.0, 1.0001, 0.05) if edges is None else edges
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi) if hi < 1 else (p >= lo) & (p <= hi)
        n = int(m.sum())
        if n == 0:
            continue
        n_eff = max(n / horizon, 1.0)
        freq = float(y[m].mean())
        lo_ci, hi_ci = wilson_interval(freq * n_eff, n_eff)
        rows.append({"p_low": float(lo), "p_high": float(hi), "n": n, "n_eff": round(n_eff, 1),
                     "mean_pred": float(p[m].mean()), "obs_freq": freq, "ci_low": lo_ci, "ci_high": hi_ci})
    return pd.DataFrame(rows)
