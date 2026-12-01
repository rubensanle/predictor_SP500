"""Tests de calibración, métricas y contrastes estadísticos."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import log_loss, roc_auc_score

from src.calibration.calibrators import Calibrator, walk_forward_calibrate
from src.evaluation.metrics import classification_metrics, expected_calibration_error, regression_metrics
from src.evaluation.stats_tests import block_bootstrap_ci, clark_west, diebold_mariano


def _miscalibrated(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    true_p = rng.uniform(0.3, 0.7, n)
    y = (rng.uniform(size=n) < true_p).astype(float)
    raw = np.clip(0.5 + 2.0 * (true_p - 0.5), 0.01, 0.99)  # sobreconfiado
    return raw, y, true_p


@pytest.mark.parametrize("method", ["sigmoid", "isotonic"])
def test_calibrator_improves_overconfident(method):
    raw, y, _ = _miscalibrated()
    cal = Calibrator(method).fit(raw[:2000], y[:2000])
    out = cal.transform(raw[2000:])
    assert log_loss(y[2000:], out) < log_loss(y[2000:], raw[2000:])
    assert expected_calibration_error(out, y[2000:]) < expected_calibration_error(raw[2000:], y[2000:])
    assert out.min() > 0 and out.max() < 1


def test_walk_forward_calibration_uses_only_past():
    raw, y, _ = _miscalibrated(3000)
    idx = pd.bdate_range("2000-01-03", periods=3000)
    oos = pd.DataFrame({"pred": raw, "y": y, "end_date": idx + pd.Timedelta(days=7),
                        "fold": idx.year.astype(str)}, index=idx)
    out = walk_forward_calibrate(oos, "isotonic", min_samples=500)
    first_year = oos["fold"] == "2000"
    # Primer año: no hay historia suficiente -> sin calibrar (solo recortado)
    np.testing.assert_allclose(out[first_year], np.clip(raw[first_year.values], 1e-3, 1 - 1e-3))
    # Si se altera el futuro, la calibración del pasado no cambia
    oos2 = oos.copy()
    oos2.loc[oos2.index.year >= 2008, "y"] = 1 - oos2.loc[oos2.index.year >= 2008, "y"]
    out2 = walk_forward_calibrate(oos2, "isotonic", min_samples=500)
    mask = oos.index.year <= 2008
    np.testing.assert_allclose(out[mask], out2[mask])


def test_classification_metrics_match_sklearn():
    raw, y, _ = _miscalibrated(1000)
    m = classification_metrics(raw, y)
    assert m["roc_auc"] == pytest.approx(roc_auc_score(y, raw))
    assert m["log_loss"] == pytest.approx(log_loss(y, np.clip(raw, 1e-3, 1 - 1e-3)))
    assert 0 <= m["accuracy"] <= 1 and m["n"] == 1000


def test_ece_perfect_calibration_small():
    rng = np.random.default_rng(3)
    p = rng.uniform(0, 1, 200000)
    y = (rng.uniform(size=p.size) < p).astype(float)
    assert expected_calibration_error(p, y) < 0.01


def test_regression_metrics_r2():
    y = np.array([0.01, -0.02, 0.03, 0.0])
    m = regression_metrics(y, y, bench_hist=np.zeros(4))
    assert m["rmse"] == 0 and m["r2_oos_vs_zero"] == 1 and m["r2_oos_vs_hist_mean"] == 1


def test_dm_and_clark_west():
    rng = np.random.default_rng(5)
    a = rng.normal(1.0, 1, 2000)
    same = diebold_mariano(a, a + rng.normal(0, 0.01, 2000), horizon=1)
    assert same["p_value"] > 0.01
    better = diebold_mariano(a - 0.5, a, horizon=5)
    assert better["mean_diff"] < 0 and better["p_value"] < 0.01
    y = rng.normal(0, 1, 3000)
    signal = y * 0.3 + rng.normal(0, 1, 3000) * 0.1
    cw = clark_west(y, np.zeros_like(y), signal, horizon=1)
    assert cw["p_value"] < 0.01


def test_block_bootstrap_ci_contains_estimate():
    rng = np.random.default_rng(9)
    x = rng.normal(0.5, 1, 1500)
    lo, hi = block_bootstrap_ci(lambda idx: x[idx].mean(), len(x), block=20, n_boot=300)
    assert lo < x.mean() < hi
