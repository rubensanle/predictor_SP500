"""Calibración de probabilidades (Platt/sigmoide, isotónica, temperature scaling y contracción a la tasa base).

- temperature: p' = σ(logit(p) / T), un único parámetro (corrige la sobre/infraconfianza sin desplazar el centro).
- shrink:      p' = σ(w·logit(p) + (1 - w)·logit(p̄)), w ∈ [0, 1] y p̄ la frecuencia del conjunto de calibración:
               contrae hacia la tasa base cuanto menos información aporte el modelo (w = 0 ⇒ tasa base).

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
        if method not in ("none", "sigmoid", "isotonic", "temperature", "shrink"):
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
        elif self.method in ("temperature", "shrink"):
            from scipy.optimize import minimize_scalar
            z = _logit(p)
            pbar = float(np.clip(y.mean(), EPS, 1 - EPS))
            zb = np.log(pbar / (1 - pbar))

            def nll(par):
                zz = z / par if self.method == "temperature" else par * z + (1 - par) * zb
                q = np.clip(1 / (1 + np.exp(-zz)), EPS, 1 - EPS)
                return -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))

            bounds = (0.05, 20.0) if self.method == "temperature" else (0.0, 1.0)
            par = float(minimize_scalar(nll, bounds=bounds, method="bounded").x)
            self.model = {"par": par, "zb": zb}
        return self

    def transform(self, p: np.ndarray) -> np.ndarray:
        p = np.asarray(p, float)
        if self.method == "none" or self.model is None:
            return np.clip(p, EPS, 1 - EPS)
        if self.method == "sigmoid":
            out = self.model.predict_proba(_logit(p).reshape(-1, 1))[:, 1]
        elif self.method == "temperature":
            out = 1 / (1 + np.exp(-_logit(p) / self.model["par"]))
        elif self.method == "shrink":
            w = self.model["par"]
            out = 1 / (1 + np.exp(-(w * _logit(p) + (1 - w) * self.model["zb"])))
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
