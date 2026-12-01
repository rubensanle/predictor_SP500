"""Calibración de probabilidades (Platt/sigmoide e isotónica).

El calibrador de cada año se entrena EXCLUSIVAMENTE con predicciones fuera de muestra anteriores
cuyo horizonte ya había vencido antes del inicio de ese año (no hay información futura).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

EPS = 1e-3


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


class Calibrator:
    def __init__(self, method: str = "none"):
        if method not in ("none", "sigmoid", "isotonic"):
            raise ValueError(f"Método de calibración desconocido: {method}")
        self.method = method
        self.model = None
        self.n_fit = 0

    def fit(self, p: np.ndarray, y: np.ndarray) -> "Calibrator":
        p, y = np.asarray(p, float), np.asarray(y, float)
        mask = ~(np.isnan(p) | np.isnan(y))
        p, y = p[mask], y[mask]
        self.n_fit = int(len(p))
        if self.method == "sigmoid":
            self.model = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(p).reshape(-1, 1), y.astype(int))
        elif self.method == "isotonic":
            self.model = IsotonicRegression(y_min=EPS, y_max=1 - EPS, out_of_bounds="clip").fit(p, y)
        return self

    def transform(self, p: np.ndarray) -> np.ndarray:
        p = np.asarray(p, float)
        if self.method == "none" or self.model is None:
            return np.clip(p, EPS, 1 - EPS)
        if self.method == "sigmoid":
            out = self.model.predict_proba(_logit(p).reshape(-1, 1))[:, 1]
        else:
            out = self.model.predict(p)
        return np.clip(out, EPS, 1 - EPS)


def walk_forward_calibrate(oos: pd.DataFrame, method: str, min_samples: int = 750) -> pd.Series:
    """Aplica calibración walk-forward a predicciones OOS (columnas pred, y, end_date, fold).

    Para el año Y se ajusta el calibrador con las filas con end_date < inicio(Y). Si no hay al menos
    `min_samples`, se deja la probabilidad sin calibrar (y se registra como 'none').
    """
    out = pd.Series(np.nan, index=oos.index, name=f"pred_cal_{method}")
    for fold in sorted(oos["fold"].unique()):
        mask = (oos["fold"] == fold).values
        start = oos.index[mask].min()
        hist = oos[(oos["end_date"] < start) & oos["y"].notna() & oos["pred"].notna()]
        if method == "none" or len(hist) < min_samples:
            out[mask] = np.clip(oos.loc[mask, "pred"].values, EPS, 1 - EPS)
            continue
        cal = Calibrator(method).fit(hist["pred"].values, hist["y"].values)
        out[mask] = cal.transform(oos.loc[mask, "pred"].values)
    return out
