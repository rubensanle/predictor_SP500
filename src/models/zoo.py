"""Ronda 5: batería ampliada de modelos con la interfaz de sklearn (fit / predict_proba / predict).

Se integran en `factory.ModelAdapter` y por tanto en el walk-forward único (`run_walk_forward`).

Modelos:
  - cellrate        : frecuencia (o media) del objetivo por celda de régimen con contracción bayesiana hacia la
                      media global: p_c = (Σ y_c + k·p̄) / (n_c + k). Tasa base condicionada, sin parámetros libres
                      salvo k.
  - regime_logit    : regresión logística/Ridge especializada por régimen (un modelo por celda, con respaldo global
                      si la celda tiene pocas observaciones).
  - enet            : logística L1 (Lasso) y regresión ElasticNet (L1 + L2): selección automática de variables.
  - spline          : GAM aditivo aproximado: B-splines por variable + penalización L2 (logística/Ridge).
  - rf, extratrees  : Random Forest y Extra Trees.
  - catboost        : CatBoost (árboles simétricos, ordered boosting).
  - mlp             : perceptrón multicapa (sklearn), regularización L2, sin parada temprana aleatoria.
  - gru             : red recurrente GRU (PyTorch) sobre ventanas de los últimos L días de varios canales
                      (columnas `seq_<canal>_l<k>` que construye `blocke.add_round5_columns`).

Todos imputan y escalan DENTRO de la ventana de entrenamiento cuando lo necesitan.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge, ElasticNet
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

ZOO_NAMES = {"cellrate", "regime_logit", "enet", "spline", "rf", "extratrees", "catboost", "mlp", "gru"}


class CellRate:
    """Frecuencia/media del objetivo por celda (primera columna de X) con contracción hacia la media global."""

    def __init__(self, task: str, k: float = 500.0):
        self.task, self.k = task, float(k)

    def fit(self, X, y):
        cell = np.asarray(X)[:, 0]
        y = np.asarray(y, float)
        m = ~np.isnan(cell)
        self.global_ = float(np.mean(y))
        df = pd.DataFrame({"c": cell[m], "y": y[m]})
        g = df.groupby("c")["y"].agg(["sum", "count"])
        self.table_ = ((g["sum"] + self.k * self.global_) / (g["count"] + self.k)).to_dict()
        return self

    def _pred(self, X):
        cell = np.asarray(X)[:, 0]
        return np.array([self.table_.get(c, self.global_) if not np.isnan(c) else self.global_ for c in cell])

    def predict_proba(self, X):
        p = np.clip(self._pred(X), 1e-4, 1 - 1e-4)
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return self._pred(X)


def _linear(task: str, C: float = 0.01, alpha: float = 100.0, seed: int = 42):
    model = (LogisticRegression(C=C, max_iter=2000, random_state=seed) if task == "clf"
             else Ridge(alpha=alpha, random_state=seed))
    return Pipeline([("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                     ("scale", StandardScaler()), ("model", model)])


class RegimeLogit:
    """Un modelo lineal por régimen (primera columna de X); el resto de columnas son las variables."""

    def __init__(self, task: str, C: float = 0.01, alpha: float = 100.0, min_obs: int = 750, seed: int = 42):
        self.task, self.C, self.alpha, self.min_obs, self.seed = task, C, alpha, int(min_obs), seed

    def fit(self, X, y):
        X = np.asarray(X, float)
        y = np.asarray(y)
        cell, Z = X[:, 0], X[:, 1:]
        self.global_ = _linear(self.task, self.C, self.alpha, self.seed).fit(Z, y)
        self.models_ = {}
        for c in np.unique(cell[~np.isnan(cell)]):
            m = cell == c
            if m.sum() >= self.min_obs and (self.task == "reg" or len(np.unique(y[m])) == 2):
                self.models_[c] = _linear(self.task, self.C, self.alpha, self.seed).fit(Z[m], y[m])
        return self

    def _apply(self, X, fn):
        X = np.asarray(X, float)
        cell, Z = X[:, 0], X[:, 1:]
        out = fn(self.global_, Z)
        for c, mdl in self.models_.items():
            m = cell == c
            if m.any():
                out[m] = fn(mdl, Z[m])
        return out

    def predict_proba(self, X):
        p = self._apply(X, lambda mdl, Z: mdl.predict_proba(Z)[:, 1])
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return self._apply(X, lambda mdl, Z: mdl.predict(Z))


def _enet(task: str, C: float = 0.01, l1_ratio: float = 0.5, alpha: float = 0.001, seed: int = 42):
    if task == "clf":
        # Logística L1 (Lasso) con liblinear: selección de variables rápida (saga con ElasticNet era ~50x más lento).
        # intercept_scaling alto: liblinear penaliza también el término independiente; así no se contrae a p = 0,5.
        model = LogisticRegression(C=C, l1_ratio=1.0, solver="liblinear", intercept_scaling=1000.0, max_iter=2000,
                                   random_state=seed)
    else:
        model = ElasticNet(alpha=alpha, l1_ratio=l1_ratio, max_iter=5000, random_state=seed)
    return Pipeline([("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                     ("scale", StandardScaler()), ("model", model)])


def _spline(task: str, C: float = 0.001, alpha: float = 1000.0, n_knots: int = 5, seed: int = 42):
    model = (LogisticRegression(C=C, max_iter=3000, random_state=seed) if task == "clf"
             else Ridge(alpha=alpha, random_state=seed))
    return Pipeline([("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                     ("scale", StandardScaler()),
                     ("spline", SplineTransformer(n_knots=int(n_knots), degree=3, knots="quantile",
                                                  extrapolation="constant")),
                     ("model", model)])


class _Imputed:
    """Envuelve un estimador que no admite NaN (RF, ExtraTrees, MLP) con imputación por mediana."""

    def __init__(self, est, scale: bool = False):
        steps = [("impute", SimpleImputer(strategy="median", keep_empty_features=True))]
        if scale:
            steps.append(("scale", StandardScaler()))
        steps.append(("model", est))
        self.pipe = Pipeline(steps)

    def fit(self, X, y):
        self.pipe.fit(X, y)
        return self

    def predict_proba(self, X):
        return self.pipe.predict_proba(X)

    def predict(self, X):
        return self.pipe.predict(X)


class GRUModel:
    """GRU pequeña sobre secuencias. X contiene columnas `seq_<canal>_l<k>` (k = 0 es el día t)."""

    def __init__(self, task: str, hidden: int = 16, lr: float = 3e-3, weight_decay: float = 1e-3,
                 epochs: int = 15, dropout: float = 0.2, batch: int = 256, seed: int = 42, n_jobs: int = 4):
        self.task, self.hidden, self.lr, self.wd = task, int(hidden), float(lr), float(weight_decay)
        self.epochs, self.dropout, self.batch, self.seed, self.n_jobs = int(epochs), float(dropout), int(batch), seed, n_jobs

    def _tensor(self, X: pd.DataFrame) -> np.ndarray:
        cols = list(X.columns) if isinstance(X, pd.DataFrame) else self.cols_
        if not hasattr(self, "layout_"):
            pat = re.compile(r"^seq_(.+)_l(\d+)$")
            parsed = [pat.match(c) for c in cols]
            chans = sorted({m.group(1) for m in parsed if m})
            lags = sorted({int(m.group(2)) for m in parsed if m}, reverse=True)  # del más antiguo al más reciente
            self.layout_ = [[cols.index(f"seq_{ch}_l{lag}") for ch in chans] for lag in lags]
        arr = np.asarray(X, float)
        seq = np.stack([arr[:, idx] for idx in self.layout_], axis=1)  # (n, L, C)
        return seq

    def fit(self, X, y):
        import torch
        from torch import nn
        torch.manual_seed(self.seed)
        torch.set_num_threads(self.n_jobs)
        self.cols_ = list(X.columns)
        seq = self._tensor(X)
        n, L, C = seq.shape
        flat = seq.reshape(-1, C)
        self.mu_ = np.nanmean(flat, axis=0)
        self.sd_ = np.nanstd(flat, axis=0) + 1e-8
        seq = np.nan_to_num((seq - self.mu_) / self.sd_)
        yv = np.asarray(y, float)
        if self.task == "reg":
            self.ymu_, self.ysd_ = float(yv.mean()), float(yv.std() + 1e-12)
            yv = (yv - self.ymu_) / self.ysd_

        class Net(nn.Module):
            def __init__(s, c, h, d):
                super().__init__()
                s.gru = nn.GRU(c, h, batch_first=True)
                s.drop = nn.Dropout(d)
                s.out = nn.Linear(h, 1)

            def forward(s, x):
                _, hN = s.gru(x)
                return s.out(s.drop(hN[-1])).squeeze(-1)

        self.net_ = Net(C, self.hidden, self.dropout)
        opt = torch.optim.AdamW(self.net_.parameters(), lr=self.lr, weight_decay=self.wd)
        lossf = nn.BCEWithLogitsLoss() if self.task == "clf" else nn.MSELoss()
        if self.task == "clf":  # sesgo inicial = log-odds de la tasa base (arranca en el baseline)
            pbar = float(np.clip(yv.mean(), 1e-3, 1 - 1e-3))
            with torch.no_grad():
                self.net_.out.bias.fill_(np.log(pbar / (1 - pbar)))
        Xt = torch.tensor(seq, dtype=torch.float32)
        yt = torch.tensor(yv, dtype=torch.float32)
        g = torch.Generator().manual_seed(self.seed)
        self.net_.train()
        for _ in range(self.epochs):
            perm = torch.randperm(n, generator=g)
            for i in range(0, n, self.batch):
                b = perm[i:i + self.batch]
                opt.zero_grad()
                loss = lossf(self.net_(Xt[b]), yt[b])
                loss.backward()
                opt.step()
        self.net_.eval()
        return self

    def _raw(self, X):
        import torch
        seq = np.nan_to_num((self._tensor(X) - self.mu_) / self.sd_)
        with torch.no_grad():
            return self.net_(torch.tensor(seq, dtype=torch.float32)).numpy().astype(float)

    def predict_proba(self, X):
        p = 1 / (1 + np.exp(-self._raw(X)))
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return self._raw(X) * self.ysd_ + self.ymu_


def build(name: str, task: str, params: dict, seed: int, n_jobs: int):
    p = dict(params)
    if name == "cellrate":
        return CellRate(task, **p)
    if name == "regime_logit":
        return RegimeLogit(task, seed=seed, **p)
    if name == "enet":
        return _enet(task, seed=seed, **p)
    if name == "spline":
        return _spline(task, seed=seed, **p)
    if name in ("rf", "extratrees"):
        from sklearn.ensemble import (ExtraTreesClassifier, ExtraTreesRegressor, RandomForestClassifier,
                                      RandomForestRegressor)
        cls = {("rf", "clf"): RandomForestClassifier, ("rf", "reg"): RandomForestRegressor,
               ("extratrees", "clf"): ExtraTreesClassifier, ("extratrees", "reg"): ExtraTreesRegressor}[(name, task)]
        return _Imputed(cls(random_state=seed, n_jobs=n_jobs, **p))
    if name == "catboost":
        from catboost import CatBoostClassifier, CatBoostRegressor
        common = dict(random_seed=seed, thread_count=n_jobs, verbose=False, allow_writing_files=False)
        # boost_from_average: con Logloss CatBoost parte por defecto de p = 0,5 y con pocas iteraciones no llega a
        # la tasa base (sesgo hacia 0,5). Se fuerza a partir de la frecuencia de entrenamiento, como XGBoost/LightGBM.
        return (CatBoostClassifier(loss_function="Logloss", boost_from_average=True, **common, **p) if task == "clf"
                else CatBoostRegressor(loss_function="RMSE", **common, **p))
    if name == "mlp":
        from sklearn.neural_network import MLPClassifier, MLPRegressor
        hidden = tuple(p.pop("hidden", (32,)))
        cls = MLPClassifier if task == "clf" else MLPRegressor
        return _Imputed(cls(hidden_layer_sizes=hidden, random_state=seed, early_stopping=False, **p), scale=True)
    if name == "gru":
        return GRUModel(task, seed=seed, n_jobs=n_jobs, **p)
    raise ValueError(f"Modelo desconocido: {name}")
