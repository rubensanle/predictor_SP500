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
