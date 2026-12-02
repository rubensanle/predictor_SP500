"""Tests de la ronda 5: modelos nuevos, calibradores, calendario de la ventana futura, mezcla online y fiabilidad."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.calibration.calibrators import Calibrator, walk_forward_calibrate
from src.evaluation.metrics import (brier_decomposition, calibration_slope_intercept, evidence_table,
                                    threshold_metrics, wilson_interval)
from src.features import engineering as fe
from src.models.factory import ModelAdapter


@pytest.fixture()
def xy():
    rng = np.random.default_rng(1)
    n = 2000
    X = pd.DataFrame(rng.normal(size=(n, 4)), columns=list("abcd"))
    X["cell"] = rng.integers(0, 3, n).astype(float)
    y = pd.Series((0.8 * X["a"] + rng.normal(size=n) > 0).astype(int))
    return X, y


@pytest.mark.parametrize("name,params", [("cellrate", {"k": 50}), ("regime_logit", {"C": 0.1, "min_obs": 200}),
                                         ("enet", {"C": 0.1}), ("spline", {"C": 0.01}),
                                         ("rf", {"n_estimators": 30, "min_samples_leaf": 50}),
                                         ("extratrees", {"n_estimators": 30, "min_samples_leaf": 50}),
                                         ("mlp", {"hidden": [8], "alpha": 1.0, "max_iter": 50})])
def test_zoo_models_produce_valid_probabilities(xy, name, params):
    X, y = xy
    cols = ["cell", "a", "b", "c", "d"] if name in ("cellrate", "regime_logit") else ["a", "b", "c", "d"]
    m = ModelAdapter(name, "clf", params).fit(X[cols], y)
    p = m.predict(X[cols])
    assert p.shape == (len(X),) and np.all((p > 0) & (p < 1))
    r = ModelAdapter(name, "reg", params if name != "enet" else {"alpha": 0.01, "l1_ratio": 0.5}).fit(
        X[cols], y.astype(float))
    assert np.isfinite(r.predict(X[cols])).all()


def test_cellrate_shrinks_to_global_mean():
    X = pd.DataFrame({"cell": [0.0] * 10 + [1.0] * 990})
    y = pd.Series([1] * 10 + [0] * 495 + [1] * 495)
    strong = ModelAdapter("cellrate", "clf", {"k": 1e6}).fit(X, y).predict(pd.DataFrame({"cell": [0.0]}))[0]
    weak = ModelAdapter("cellrate", "clf", {"k": 0.0}).fit(X, y).predict(pd.DataFrame({"cell": [0.0]}))[0]
    assert abs(strong - y.mean()) < 1e-3 and weak > 0.99


@pytest.mark.parametrize("method", ["temperature", "shrink"])
def test_new_calibrators_fix_overconfidence(method):
    rng = np.random.default_rng(0)
    true_p = rng.uniform(0.4, 0.7, 5000)
    y = (rng.uniform(size=5000) < true_p).astype(int)
    z = np.log(true_p / (1 - true_p)) * 4  # sobreconfiado: logit multiplicado por 4
    p = 1 / (1 + np.exp(-z))
    cal = Calibrator(method).fit(p, y)
    q = cal.transform(p)
    ll = lambda pp: -np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp))  # noqa: E731
    assert ll(q) < ll(p)
    assert np.std(q) < np.std(p)


def test_shrink_calibrator_with_no_signal_returns_base_rate():
    rng = np.random.default_rng(3)
    p = rng.uniform(0.2, 0.9, 4000)
    y = (rng.uniform(size=4000) < 0.6).astype(int)  # p no informa nada
    q = Calibrator("shrink").fit(p, y).transform(p)
    assert np.std(q) < 0.02 and abs(q.mean() - y.mean()) < 0.02


def test_walk_forward_calibration_new_methods_use_only_past():
    idx = pd.bdate_range("2000-01-03", periods=3000)
    rng = np.random.default_rng(5)
    oos = pd.DataFrame({"pred": rng.uniform(0.3, 0.8, 3000), "y": rng.integers(0, 2, 3000).astype(float),
                        "end_date": idx + pd.Timedelta(days=7), "fold": idx.year.astype(str)}, index=idx)
    a = walk_forward_calibrate(oos, "temperature", 500)
    fut = oos.copy()
    fut.loc[fut.index.year >= 2008, "y"] = 1.0 - fut.loc[fut.index.year >= 2008, "y"]
    b = walk_forward_calibrate(fut, "temperature", 500)
    m = oos.index.year < 2008
    np.testing.assert_allclose(a[m], b[m])


def test_calendar_window_counts_turn_of_month_days():
    idx = pd.DatetimeIndex(pd.bdate_range("2024-01-02", "2024-03-29"))
    from src.utils.market_calendar import sessions
    idx = sessions("2024-01-02", "2024-03-28")
    f = fe.calendar_window_features(idx, None, horizons_=(5,))
    # El 2024-01-26 (viernes) las 5 sesiones siguientes son 29, 30, 31 ene y 1, 2 feb: 31 ene (última) + 1-2 feb.
    assert f.loc["2024-01-26", "tom_days_w5"] == 3
    # Mitad de mes: ninguna sesión de cambio de mes en la ventana.
    assert f.loc["2024-02-12", "tom_days_w5"] == 0
    assert f["fomc_w5"].isna().all()


def test_hmm_features_are_point_in_time(synthetic_panel):
    T = synthetic_panel.index[2000]
    full = fe.hmm_features(synthetic_panel)
    trunc = fe.hmm_features(synthetic_panel.loc[:T])
    pd.testing.assert_frame_equal(full.loc[:T], trunc.loc[:T])
    assert full["hmm_p_highvol"].dropna().between(0, 1).all()


def test_online_mixture_uses_only_matured_outcomes_and_tracks_best_expert():
    from src.models.blocke import online_mixture
    idx = pd.bdate_range("2000-01-03", periods=1500)
    rng = np.random.default_rng(7)
    true_p = np.where(np.arange(1500) % 2 == 0, 0.8, 0.3)
    y = pd.Series((rng.uniform(size=1500) < true_p).astype(float), index=idx)
    preds = pd.DataFrame({"hist_mean": 0.55, "good": true_p, "bad": 1 - true_p}, index=idx)
    end = pd.Series(idx + pd.Timedelta(days=7), index=idx)
    pm, w = online_mixture(preds, y, end, "clf", 5, 1.0, 0, 0.5, "hist_mean")
    assert w.iloc[0]["hist_mean"] == pytest.approx(0.5)
    assert w.iloc[-1]["good"] > 0.9
    # Cambiar resultados futuros no altera los pesos pasados.
    y2 = y.copy()
    y2.iloc[1000:] = 1 - y2.iloc[1000:]
    _, w2 = online_mixture(preds, y2, end, "clf", 5, 1.0, 0, 0.5, "hist_mean")
    pd.testing.assert_frame_equal(w.iloc[:1000], w2.iloc[:1000])


def test_reliability_metrics():
    rng = np.random.default_rng(11)
    p = rng.uniform(0.3, 0.8, 4000)
    y = (rng.uniform(size=4000) < p).astype(float)
    d = brier_decomposition(p, y)
    brier = np.mean((p - y) ** 2)
    assert abs(d["reliability"] - d["resolution"] + d["uncertainty"] - brier) < 0.01
    s = calibration_slope_intercept(p, y)
    assert 0.7 < s["slope"] < 1.3
    lo, hi = wilson_interval(60, 100)
    assert lo < 0.6 < hi
    t = evidence_table(p, y, horizon=20)
    assert np.allclose(t["n_eff"], np.maximum(t["n"] / 20, 1.0), atol=0.051)
    tm = threshold_metrics(p, y, 0.5)
    assert 0 <= tm["f1"] <= 1 and -1 <= tm["mcc"] <= 1


def test_mondrian_aci_reaches_target_coverage():
    from src.evaluation.reliability import mondrian_aci
    idx = pd.bdate_range("2000-01-03", periods=4000)
    rng = np.random.default_rng(2)
    regime = pd.Series(np.repeat([0.0, 2.0], 2000), index=idx)
    sigma = np.where(regime == 2.0, 2.0, 1.0)
    y = pd.Series(rng.normal(size=4000) * sigma, index=idx)
    q_lo, q_hi = pd.Series(-1.2816, index=idx), pd.Series(1.2816, index=idx)  # infracubre el régimen alto
    end = pd.Series(idx + pd.Timedelta(days=1), index=idx)
    lo, hi = mondrian_aci(q_lo, q_hi, y, end, regime, gamma=0.02)
    late = idx >= idx[3000]
    cov = ((y >= lo) & (y <= hi))[late].mean()
    assert abs(cov - 0.8) < 0.05


def test_catboost_classifier_starts_from_base_rate():
    """Con pocas iteraciones, CatBoost no debe quedar sesgado hacia 0,5 (boost_from_average)."""
    rng = np.random.default_rng(4)
    X = pd.DataFrame(rng.normal(size=(3000, 4)), columns=list("abcd"))
    y = pd.Series((rng.uniform(size=3000) < 0.65).astype(int))
    p = ModelAdapter("catboost", "clf", {"depth": 1, "iterations": 100, "learning_rate": 0.01,
                                          "l2_leaf_reg": 100, "rsm": 0.2}).fit(X, y).predict(X)
    assert abs(p.mean() - y.mean()) < 0.01
