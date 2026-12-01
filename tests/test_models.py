"""Tests de baselines, entrenamiento, predicción, persistencia de modelos y reproducibilidad."""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
import pytest

from src.baselines.baselines import ZeroBaseline
from src.explainability.explain import global_importance, local_contributions, top_factors
from src.models.factory import ModelAdapter

FEATS = ["ret_5d", "ret_20d", "rv_20", "dist_sma50", "vix_level", "y10y", "sector_pct_above_sma50"]


@pytest.fixture(scope="module")
def xy(synthetic_dataset):
    d = synthetic_dataset.dropna(subset=["up_5"]).iloc[300:]
    return d[FEATS], d["up_5"], d["ret_5"]


def test_zero_baseline():
    X = pd.DataFrame({"a": [1, 2, 3]})
    assert (ZeroBaseline("clf").predict(X) == 0.5).all()
    assert (ZeroBaseline("reg").predict(X) == 0.0).all()


@pytest.mark.parametrize("name,params", [("logistic", {"C": 0.1}), ("xgboost", {"n_estimators": 20, "max_depth": 2}),
                                         ("lightgbm", {"n_estimators": 20, "num_leaves": 4})])
def test_classifiers_train_predict_reproducible(xy, name, params, tmp_path):
    X, y, _ = xy
    m1 = ModelAdapter(name, "clf", params, seed=7, n_jobs=1).fit(X, y)
    m2 = ModelAdapter(name, "clf", params, seed=7, n_jobs=1).fit(X, y)
    p1, p2 = m1.predict(X.tail(50)), m2.predict(X.tail(50))
    assert np.all((p1 >= 0) & (p1 <= 1))
    np.testing.assert_allclose(p1, p2)  # misma semilla y datos -> mismas predicciones
    f = tmp_path / "m.joblib"
    joblib.dump(m1, f)
    np.testing.assert_allclose(joblib.load(f).predict(X.tail(50)), p1)  # persistencia


@pytest.mark.parametrize("name,params", [("linear", {"alpha": 10}), ("xgboost", {"n_estimators": 20}),
                                         ("lightgbm", {"n_estimators": 20, "num_leaves": 4})])
def test_regressors(xy, name, params):
    X, _, r = xy
    m = ModelAdapter(name, "reg", params, seed=1, n_jobs=1).fit(X, r)
    pred = m.predict(X.tail(10))
    assert pred.shape == (10,) and np.isfinite(pred).all()


def test_linear_handles_all_nan_feature(xy):
    X, y, _ = xy
    X = X.copy()
    X["empty"] = np.nan
    m = ModelAdapter("logistic", "clf", {"C": 0.1}).fit(X, y)
    assert np.isfinite(m.predict(X.tail(5))).all()


@pytest.mark.parametrize("name", ["xgboost", "logistic"])
def test_explanations(xy, name):
    X, y, _ = xy
    m = ModelAdapter(name, "clf", {"n_estimators": 20} if name == "xgboost" else {"C": 0.1}, n_jobs=1).fit(X, y)
    contrib = local_contributions(m, X.tail(20))
    assert contrib.shape == (20, len(FEATS))
    gi = global_importance(m, X.tail(200))
    assert gi and abs(sum(g["share"] for g in gi) - 1) < 1e-6
    tf = top_factors(m, X.tail(1), k=3)
    assert len(tf) <= 3 and all(f["direction"] in ("al alza", "a la baja") for f in tf)
