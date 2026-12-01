"""Tests de targets y features."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features import engineering as fe
from src.targets.targets import forward_return, make_targets


def test_forward_return_and_zero_convention():
    close = pd.Series([100.0, 101.0, 101.0, 99.0, 100.0], index=pd.date_range("2024-01-01", periods=5))
    r1 = forward_return(close, 1)
    assert r1.iloc[0] == pytest.approx(0.01) and np.isnan(r1.iloc[-1])
    t = make_targets(close, [1, 2])
    assert t["up_1"].iloc[1] == 0.0  # retorno exactamente 0 -> clase "no sube"
    assert t["up_1"].iloc[0] == 1.0 and t["up_1"].iloc[2] == 0.0
    assert t["up_2"].isna().sum() == 2 and t["ret_2"].isna().sum() == 2
    assert t["end_date_2"].iloc[0] == close.index[2]
    with pytest.raises(ValueError):
        forward_return(close, 0)


def test_basic_feature_values(synthetic_panel, synthetic_dataset):
    c = synthetic_panel["GSPC_close"]
    d = synthetic_dataset
    t = d.index[300]
    assert d.loc[t, "ret_5d"] == pytest.approx(np.log(c.loc[t] / c.shift(5).loc[t]))
    assert d.loc[t, "dist_sma20"] == pytest.approx(c.loc[t] / c.rolling(20).mean().loc[t] - 1)
    rsi = d["rsi_14"].dropna()
    assert rsi.between(0, 100).all()
    assert d["pos_52w"].dropna().between(0, 1).all()


def test_calendar_features():
    idx = pd.DatetimeIndex(pd.to_datetime(["2024-03-11", "2024-03-15", "2024-03-18", "2024-03-28",
                                           "2024-07-03", "2024-11-27"]))
    f = fe.calendar_features(idx)
    assert f.loc["2024-03-15", "opex_week"] == 1.0  # tercer viernes de marzo 2024
    assert f.loc["2024-03-18", "opex_week"] == 0.0
    assert f.loc["2024-03-28", "sessions_to_month_end"] == 0  # 29-mar-2024 Viernes Santo: 28 es la última sesión
    assert f.loc["2024-07-03", "pre_holiday"] == 1.0  # víspera del 4 de julio
    assert f.loc["2024-11-27", "pre_holiday"] == 1.0  # víspera de Acción de Gracias


def test_fomc_features():
    idx = pd.DatetimeIndex(pd.to_datetime(["2024-01-29", "2024-01-30", "2024-01-31", "2024-02-01"]))
    meetings = pd.DatetimeIndex(pd.to_datetime(["2023-12-13", "2024-01-31", "2024-03-20"]))
    f = fe.fomc_features(idx, meetings)
    assert list(f["sessions_to_fomc"].iloc[:3]) == [2, 1, 34]  # feb-2024: 20 sesiones + 14 de marzo
    assert f.loc["2024-02-01", "sessions_since_fomc"] == 1


def test_features_catalog_complete(synthetic_dataset):
    from src.features.build import feature_columns
    from src.features.catalog import catalog
    cat = catalog()
    missing = [c for c in feature_columns(synthetic_dataset) if c not in cat]
    assert not missing, f"Variables sin documentar: {missing}"
