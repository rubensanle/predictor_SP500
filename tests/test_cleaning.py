"""Tests de limpieza y validaciones de calidad."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.preprocessing import clean
from src.preprocessing import quality as q
from src.utils.market_calendar import sessions


def _series(n=400, start="2020-01-02"):
    idx = sessions(start, "2027-06-01")[:n]
    close = 100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, n)))
    return pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close}, index=idx)


def test_incomplete_session_removed_and_extremes_kept(monkeypatch):
    monkeypatch.setattr(q, "raw_duplicates", lambda p, s: (0, 0))
    df = _series()
    df.iloc[300, df.columns.get_loc("close")] *= 1.5  # salto extremo: se marca, no se elimina
    last_session = df.index[-2]
    out, rep = clean._clean_market_series("yahoo", "GSPC", df, last_session, sigma=8)
    assert out.index.max() == last_session
    assert rep["removed"]["incomplete_or_future_session"] == 1
    assert rep["extreme_moves_flagged"] >= 1
    assert df.index[300] in out.index


def test_ohlc_inconsistency_and_nonpositive(monkeypatch):
    monkeypatch.setattr(q, "raw_duplicates", lambda p, s: (0, 0))
    df = _series(50)
    df.iloc[10, df.columns.get_loc("high")] = df.iloc[10]["close"] * 0.5
    df.iloc[20, df.columns.get_loc("close")] = -5.0
    out, rep = clean._clean_market_series("yahoo", "OIL", df, df.index[-1], sigma=8)
    assert np.isnan(out.iloc[10]["high"]) and np.isnan(out.iloc[10]["low"])
    assert rep["non_positive_rows"] == 1
    assert df.index[20] not in out.index  # cierre NaN -> fila eliminada y registrada
    assert rep["removed"]["missing_close"] == 1


def test_align_ffill_limit():
    idx = sessions("2024-01-02", "2024-02-15")
    s = pd.Series([1.0, 2.0], index=[idx[0], idx[1]])
    aligned, rep = clean._align(idx, s, limit=3)
    assert aligned.iloc[4] == 2.0 and np.isnan(aligned.iloc[5])
    assert rep["ffilled"] == 3


def test_quality_helpers():
    s = pd.Series([1, 1, 1, 1, 1, 2, 3, 3], dtype=float)
    assert q.stale_runs(s, 5) == 1
    years = pd.date_range("2000-01-01", "2005-12-31", freq="B")
    lvl = pd.Series(5.0, index=years)
    lvl[lvl.index.year >= 2003] = 50.0  # rendimiento x10
    assert "2003" in q.unit_breaks(lvl)
    near_zero = pd.Series(0.05, index=years)
    near_zero[near_zero.index.year >= 2003] = 1.0
    assert q.unit_breaks(near_zero) == []  # niveles ~0 no se interpretan como cambio de unidades
    df = _series(100)
    gaps = q.calendar_gaps(df.drop(df.index[[5, 6]]))
    assert gaps["missing_sessions"] == 2 and gaps["non_session_dates"] == 0
    inv = q.invalid_dates(pd.DataFrame(index=pd.to_datetime(["2024-01-06", "2099-01-01"])))
    assert inv["weekend_dates"] == 1 and inv["future_dates"] == 1
