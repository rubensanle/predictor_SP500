"""Contrastes estadísticos para comparar modelos con datos solapados y autocorrelados.

- Diebold-Mariano con varianza HAC (Newey-West, retardo >= h-1) sobre diferencias de pérdida.
- Clark-West para modelos anidados frente a la media histórica (regresión).
- Bootstrap por bloques móviles para intervalos de confianza de diferencias de métricas.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
from scipy import stats


def newey_west_var(x: np.ndarray, lag: int) -> float:
    """Varianza de largo plazo de la media de x (Newey-West, kernel de Bartlett)."""
    x = np.asarray(x, float) - np.mean(x)
    n = len(x)
    gamma0 = np.dot(x, x) / n
    var = gamma0
    for k in range(1, min(lag, n - 1) + 1):
        w = 1 - k / (lag + 1)
        var += 2 * w * np.dot(x[k:], x[:-k]) / n
    return max(var, 1e-18) / n


def diebold_mariano(loss_a: np.ndarray, loss_b: np.ndarray, horizon: int) -> dict[str, float]:
    """H0: igual pérdida esperada. d = loss_a - loss_b; d < 0 => A mejor que B.

    Devuelve estadístico (con corrección de Harvey-Leybourne-Newbold) y p-valor bilateral.
    """
    a, b = np.asarray(loss_a, float), np.asarray(loss_b, float)
    m = ~(np.isnan(a) | np.isnan(b))
    d = a[m] - b[m]
    n = len(d)
    if n < 30:
        return {"dm_stat": np.nan, "p_value": np.nan, "mean_diff": float(np.mean(d)) if n else np.nan, "n": n}
    lag = max(horizon - 1, int(np.floor(4 * (n / 100) ** (2 / 9))))
    var = newey_west_var(d, lag)
    dm = np.mean(d) / np.sqrt(var)
    hln = np.sqrt((n + 1 - 2 * horizon + horizon * (horizon - 1) / n) / n) if n > 2 * horizon else 1.0
    dm_adj = dm * hln
    p = 2 * (1 - stats.t.cdf(abs(dm_adj), df=n - 1))
    return {"dm_stat": float(dm_adj), "p_value": float(p), "mean_diff": float(np.mean(d)), "n": int(n), "lag": lag}


def clark_west(y: np.ndarray, pred_bench: np.ndarray, pred_model: np.ndarray, horizon: int) -> dict[str, float]:
    """Contraste de Clark-West (2007): H0 el modelo no mejora a la referencia anidada. Unilateral."""
    y, b, m_ = (np.asarray(v, float) for v in (y, pred_bench, pred_model))
    mask = ~(np.isnan(y) | np.isnan(b) | np.isnan(m_))
    y, b, m_ = y[mask], b[mask], m_[mask]
    f = (y - b) ** 2 - ((y - m_) ** 2 - (b - m_) ** 2)
    n = len(f)
    if n < 30:
        return {"cw_stat": np.nan, "p_value": np.nan, "n": n}
    lag = max(horizon - 1, int(np.floor(4 * (n / 100) ** (2 / 9))))
    stat = np.mean(f) / np.sqrt(newey_west_var(f, lag))
    return {"cw_stat": float(stat), "p_value": float(1 - stats.norm.cdf(stat)), "n": int(n)}


def block_bootstrap_ci(metric_fn: Callable[[np.ndarray], float], n: int, block: int, n_boot: int = 1000,
                       seed: int = 42, alpha: float = 0.05) -> tuple[float, float]:
    """IC por bootstrap de bloques móviles. `metric_fn(indices)` calcula la métrica sobre una remuestra."""
    rng = np.random.default_rng(seed)
    block = max(1, min(block, n))
    n_blocks = int(np.ceil(n / block))
    vals = []
    for _ in range(n_boot):
        starts = rng.integers(0, n - block + 1, size=n_blocks)
        idx = (starts[:, None] + np.arange(block)[None, :]).ravel()[:n]
        try:
            v = metric_fn(idx)
        except ValueError:
            continue
        if v is not None and not np.isnan(v):
            vals.append(v)
    if not vals:
        return (np.nan, np.nan)
    return (float(np.quantile(vals, alpha / 2)), float(np.quantile(vals, 1 - alpha / 2)))
