"""Modelos de referencia (baselines) obligatorios.

1. ZeroBaseline         : retorno esperado 0; P(subida) = 0.5 (ausencia de información).
2. HistoricalMean       : media histórica EXPANSIVA del objetivo usando solo información pasada.
                          En t se usan los objetivos ya vencidos (filas s con s + h <= t),
                          por lo que se actualiza cada día sin mirar al futuro.
3. Linear (Ridge)       : regresión lineal con regularización L2 sobre las mismas variables.
4. Logistic             : regresión logística L2 sobre las mismas variables.

Los modelos lineales imputan la mediana y estandarizan DENTRO de cada ventana de entrenamiento.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class ZeroBaseline:
    name = "zero"

    def __init__(self, task: str):
        self.task = task

    def fit(self, X, y):  # noqa: D401 - interfaz común
        return self

    def predict(self, X) -> np.ndarray:
        n = len(X)
        return np.full(n, 0.5) if self.task == "clf" else np.zeros(n)


def historical_mean_predictions(target: pd.Series, horizon: int, start: str | pd.Timestamp | None = None,
                                min_obs: int = 250) -> pd.Series:
    """Predicción de media expansiva en cada fecha t usando objetivos con fecha <= t - h.

    target.shift(h) en t es el objetivo de la fila t-h, cuyo horizonte vence exactamente en t:
    es la información más reciente conocida al cierre de t.
    """
    y = target.copy()
    if start is not None:
        y = y.where(y.index >= pd.Timestamp(start))
    known = y.shift(horizon)
    mean = known.expanding(min_periods=min_obs).mean()
    return mean


def make_linear(task: str, params: dict | None = None, seed: int = 42):
    params = params or {}
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    if task == "clf":
        model = LogisticRegression(C=params.get("C", 0.01), max_iter=2000, random_state=seed)
    else:
        model = Ridge(alpha=params.get("alpha", 100.0), random_state=seed)
    return Pipeline([("impute", imputer), ("scale", StandardScaler()), ("model", model)])
