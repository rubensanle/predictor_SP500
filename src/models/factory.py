"""Fábrica de modelos con interfaz homogénea: fit(X, y) / predict(X) -> np.ndarray.

predict devuelve P(subida) en clasificación y retorno esperado en regresión, de modo que la
interfaz de la aplicación no depende del algoritmo (contrato de predicción estable).
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from src.baselines.baselines import ZeroBaseline, make_linear

MODEL_NAMES = {"clf": ["zero", "hist_mean", "logistic", "xgboost", "lightgbm"],
               "reg": ["zero", "hist_mean", "linear", "xgboost", "lightgbm"]}
BASELINES = {"zero", "hist_mean", "hist_mean_long", "logistic", "linear"}
LINEAR = {"logistic", "linear"}
GBM = {"xgboost", "lightgbm"}


class ModelAdapter:
    """Envuelve un estimador de sklearn/xgboost/lightgbm con una API única."""

    def __init__(self, name: str, task: str, params: dict | None = None, seed: int = 42, n_jobs: int = 8):
        self.name, self.task, self.params, self.seed, self.n_jobs = name, task, dict(params or {}), seed, n_jobs
        self.model = self._build()
        self.feature_names: list[str] = []

    def _build(self):
        p = dict(self.params)
        if self.name == "zero":
            return ZeroBaseline(self.task)
        from src.models import zoo
        if self.name in zoo.ZOO_NAMES:
            return zoo.build(self.name, self.task, p, self.seed, self.n_jobs)
        if self.name in LINEAR:
            return make_linear(self.task, p, self.seed)
        if self.name == "xgboost":
            import xgboost as xgb
            common = dict(random_state=self.seed, n_jobs=self.n_jobs, verbosity=0)
            if self.task == "clf":
                return xgb.XGBClassifier(objective="binary:logistic", eval_metric="logloss", **common, **p)
            return xgb.XGBRegressor(objective="reg:squarederror", **common, **p)
        if self.name == "lightgbm":
            import lightgbm as lgb
            common = dict(random_state=self.seed, n_jobs=self.n_jobs, verbose=-1, deterministic=True,
                          force_row_wise=True)
            if self.task == "clf":
                return lgb.LGBMClassifier(objective="binary", **common, **p)
            return lgb.LGBMRegressor(objective="regression", **common, **p)
        raise ValueError(f"Modelo desconocido: {self.name}")

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "ModelAdapter":
        self.feature_names = list(X.columns)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if self.task == "clf" and self.name != "zero":
                self.model.fit(X, y.astype(int))
            else:
                self.model.fit(X, y)
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X = X[self.feature_names] if self.feature_names else X
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if self.name == "zero":
                return self.model.predict(X)
            if self.task == "clf":
                return self.model.predict_proba(X)[:, 1]
            return np.asarray(self.model.predict(X), dtype=float)
