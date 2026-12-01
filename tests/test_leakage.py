"""Tests de ausencia de fuga de información futura (leakage / look-ahead bias)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.baselines.baselines import historical_mean_predictions
from src.features.build import compute_features, feature_columns


def test_features_unchanged_when_future_is_modified(synthetic_panel):
    """Si se altera TODO el futuro posterior a T, las variables hasta T deben ser idénticas."""
    T = synthetic_panel.index[1500]
    full = compute_features(synthetic_panel)
    tampered = synthetic_panel.copy()
    future = tampered.index > T
    rng = np.random.default_rng(123)
    tampered.loc[future] = tampered.loc[future] * rng.uniform(0.5, 1.5, size=tampered.loc[future].shape)
    alt = compute_features(tampered)
    cols = feature_columns(full)
    a, b = full.loc[:T, cols], alt.loc[:T, cols]
    pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-12)


def test_features_equal_when_computed_on_truncated_history(synthetic_panel):
    T = synthetic_panel.index[2000]
    full = compute_features(synthetic_panel)
    trunc = compute_features(synthetic_panel.loc[:T])
    cols = [c for c in feature_columns(full)]
    pd.testing.assert_frame_equal(full.loc[:T, cols], trunc.loc[:T, cols], check_exact=False, rtol=1e-10)


def test_targets_are_not_features(synthetic_dataset):
    cols = set(feature_columns(synthetic_dataset))
    forbidden = {f"{p}_{h}" for p in ("ret", "up", "end_date") for h in (1, 5, 20, 60)} | {"close"}
    assert not cols & forbidden


def test_historical_mean_uses_only_matured_targets():
    idx = pd.date_range("2000-01-01", periods=400, freq="B")
    y = pd.Series(0.0, index=idx)
    y.iloc[300:] = 1000.0  # valores futuros enormes
    h = 20
    pred = historical_mean_predictions(y, h, min_obs=10)
    # En t, solo se conocen objetivos hasta la fila t-h: hasta la posición 300+h-1 la media debe ser 0.
    assert (pred.iloc[: 300 + h].dropna() == 0).all()
    assert pred.iloc[300 + h] > 0


def test_macro_point_in_time(monkeypatch, tmp_path):
    """Una observación macro solo es utilizable desde la sesión SIGUIENTE a su primera publicación."""
    from src.preprocessing import clean
    from src.utils.market_calendar import sessions

    obs = pd.DataFrame({"value": [3.5, 3.6, 3.7],
                        "realtime_start": pd.to_datetime(["2024-02-02", "2024-03-08", "2024-04-05"])},
                       index=pd.to_datetime(["2024-01-01", "2024-02-01", "2024-03-01"]))
    obs.index.name = "date"
    p = tmp_path / "fred" / "UNRATE.parquet"
    p.parent.mkdir(parents=True)
    obs.to_parquet(p)
    monkeypatch.setattr(clean, "interim_path", lambda prov, sid: tmp_path / prov / f"{sid}.parquet")
    monkeypatch.setattr(clean, "get_sources", lambda: {"fred": {"series": {
        "UNRATE": {"mode": "alfred", "frequency": "monthly"}}}})
    idx = sessions("2024-01-02", "2024-04-30")
    macro, rep = clean._macro_pit(idx)
    lvl = macro["UNRATE_level"]
    assert np.isnan(lvl.loc["2024-02-02"])          # día de publicación: aún no utilizable
    assert lvl.loc["2024-02-05"] == 3.5             # sesión siguiente
    assert lvl.loc["2024-03-08"] == 3.5 and lvl.loc["2024-03-11"] == 3.6
    assert rep["UNRATE"]["status"] == "ok"
