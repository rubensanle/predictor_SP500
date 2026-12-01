"""Definición de los objetivos predictivos.

Para cada horizonte h (en sesiones bursátiles) y fecha t:

    R(t, h) = P(t + h) / P(t) - 1

donde P es el cierre del índice S&P 500 (^GSPC). Objetivos por horizonte:
  - ret_h : regresión del retorno acumulado futuro R(t, h).
  - up_h  : clasificación binaria; 1 si R(t, h) > 0, 0 si R(t, h) <= 0.

Retorno exactamente cero: se asigna a la clase 0 ("no sube"), de modo que
P(subida) = P(R > 0) y P(bajada) = 1 - P(subida) = P(R <= 0) suman siempre el 100 %.
Las últimas h filas no tienen objetivo (NaN): el futuro aún no se conoce.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def forward_return(close: pd.Series, h: int) -> pd.Series:
    if h <= 0:
        raise ValueError("El horizonte debe ser positivo")
    return close.shift(-h) / close - 1.0


def make_targets(close: pd.Series, horizons: list[int], zero_class: int = 0) -> pd.DataFrame:
    out = pd.DataFrame(index=close.index)
    dates = pd.Series(close.index, index=close.index)
    for h in horizons:
        r = forward_return(close, h)
        up = pd.Series(np.where(r > 0, 1.0, 0.0), index=close.index)
        if zero_class == 1:
            up[r == 0] = 1.0
        up[r.isna()] = np.nan
        out[f"ret_{h}"] = r
        out[f"up_{h}"] = up
        # Fecha de la sesión t+h: necesaria para el purgado y la evaluación de horizontes vencidos.
        out[f"end_date_{h}"] = dates.shift(-h)
    return out


def zero_return_stats(targets: pd.DataFrame, horizons: list[int]) -> dict[int, dict]:
    stats = {}
    for h in horizons:
        r = targets[f"ret_{h}"].dropna()
        stats[h] = {"n": int(len(r)), "n_zero": int((r == 0).sum()), "pct_up": round(float((r > 0).mean()), 4),
                    "mean": float(r.mean()), "std": float(r.std())}
    return stats
