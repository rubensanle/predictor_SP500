"""Tests de validación temporal: pliegues, purgado/embargo y walk-forward."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.validation.splits import Fold, assert_no_overlap, train_test_indices, yearly_folds
from src.validation.walkforward import run_walk_forward


def test_yearly_folds_cover_and_disjoint():
    idx = pd.bdate_range("1999-06-01", "2003-03-31")
    folds = yearly_folds(idx, "2000-01-01")
    assert [f.label for f in folds] == ["2000", "2001", "2002", "2003"]
    for a, b in zip(folds, folds[1:]):
        assert a.test_end < b.test_start


@pytest.mark.parametrize("h", [1, 5, 20, 60])
def test_purge_and_embargo(h):
    idx = pd.bdate_range("1995-01-02", "2002-12-31")
    fold = Fold(pd.Timestamp("2001-01-01"), pd.Timestamp("2001-12-31"))
    tr, te = train_test_indices(idx, fold, h, embargo=5)
    assert tr.max() + h + 5 < te.min()
    assert_no_overlap(idx, tr, te, h)
    # Las fechas de fin de objetivo de entrenamiento son anteriores al test
    assert idx[tr.max() + h] < idx[te.min()]


def test_assert_no_overlap_detects_leak():
    idx = pd.bdate_range("2000-01-03", periods=100)
    with pytest.raises(AssertionError):
        assert_no_overlap(idx, np.arange(0, 60), np.arange(60, 100), horizon=5)


def test_walk_forward_only_uses_past(synthetic_dataset, monkeypatch):
    import src.validation.walkforward as wf

    cfg = {"validation": {"train_start": "1996-01-01", "embargo_sessions": 5, "min_train_sessions": 300},
           "project": {"seed": 42}}
    monkeypatch.setattr(wf, "get_config", lambda: cfg)
    folds = yearly_folds(synthetic_dataset.index, "2000-01-01", "2002-12-31")
    feats = ["ret_5d", "rv_20", "dist_sma50", "vix_level"]
    oos = run_walk_forward(synthetic_dataset, feats, 20, "clf", "logistic", {"C": 0.1}, folds, fold_jobs=1)
    assert set(oos["fold"]) == {"2000", "2001", "2002"}
    for fold, g in oos.groupby("fold"):
        start = g.index.min()
        te = pd.Timestamp(g["train_end"].iloc[0])
        pos_te = synthetic_dataset.index.get_loc(te)
        pos_start = synthetic_dataset.index.get_loc(start)
        assert pos_te + 20 + 5 < pos_start
    assert oos["pred"].between(0, 1).all()


def test_walk_forward_reproducible(synthetic_dataset, monkeypatch):
    """Misma configuración y datos -> exactamente las mismas predicciones (semillas fijas)."""
    import src.validation.walkforward as wf
    from src.utils.io import dataframe_hash

    cfg = {"validation": {"train_start": "1996-01-01", "embargo_sessions": 5, "min_train_sessions": 300},
           "project": {"seed": 42, "model_n_jobs": 2}}
    monkeypatch.setattr(wf, "get_config", lambda: cfg)
    folds = yearly_folds(synthetic_dataset.index, "2001-01-01", "2002-12-31")
    feats = ["ret_5d", "rv_20", "dist_sma50", "vix_level", "y10y"]
    params = {"n_estimators": 30, "max_depth": 2, "subsample": 0.8, "colsample_bytree": 0.7}
    # El paralelismo entre pliegues no altera el resultado; el nº de hilos por modelo se fija en la config.
    a = run_walk_forward(synthetic_dataset, feats, 5, "clf", "xgboost", params, folds, fold_jobs=2, model_jobs=2)
    b = run_walk_forward(synthetic_dataset, feats, 5, "clf", "xgboost", params, folds, fold_jobs=1, model_jobs=2)
    np.testing.assert_array_equal(a["pred"].values, b["pred"].values)
    assert dataframe_hash(synthetic_dataset) == dataframe_hash(synthetic_dataset.copy())
