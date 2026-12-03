"""Ronda 9: P(subida) estructural, rango cuantílico y ausencia de información futura en los pliegues."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.research import r9


def _synthetic(start: str = "1953-01-02", end: str = "1985-12-31", seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    n = len(idx)
    lv = np.log(0.15) + 0.3 * np.sin(np.arange(n) / 400) + 0.05 * rng.standard_normal(n)
    d = pd.DataFrame(index=idx)
    for k, w in (("5", 0.4), ("20", 0.2), ("60", 0.1), ("250", 0.05)):
        d[f"log_rv_{k}"] = lv + w * rng.standard_normal(n)
    sig = np.exp(lv) * np.sqrt(60 / 252)
    d["logvol_60"] = lv + 0.1 * rng.standard_normal(n)
    d["ret_60"] = 0.02 + sig * rng.standard_normal(n)
    d["crash_60"] = (d["ret_60"] < -0.10).astype(float)
    d["up_60"] = (d["ret_60"] > 0).astype(float)
    for c in ("logvol_60", "ret_60", "crash_60", "up_60"):
        d.iloc[-60:, d.columns.get_loc(c)] = np.nan  # objetivos aún no vencidos
    d["end_date_60"] = pd.Series(idx, index=idx).shift(-60)
    d["y3m"] = np.where(idx >= pd.Timestamp("1960-01-01"), 4.0 + np.sin(np.arange(n) / 900), np.nan)
    d["y3m_ff"] = d["y3m"].ffill()
    return d


def test_structural_prob_is_strict_and_matches_base_rate_with_constant_sigma():
    u = np.array([-1.0, 0.0, 0.0, 1.0])
    assert np.allclose(r9.structural_prob(u, np.array([0.0, -0.5, 1.0])), [0.25, 0.75, 0.0])
    rng = np.random.default_rng(0)
    r = 0.01 + 0.05 * rng.standard_normal(2000)
    s = np.full(2000, 0.07)
    p, _ = r9.up_fold("drift", r, s, np.full(3, 0.07))
    assert np.allclose(p, np.mean(r > 0))  # con σ̂ constante es la frecuencia de subidas del pliegue


def test_quantile_range_covers_80pct_in_sample_and_widens_with_sigma():
    rng = np.random.default_rng(1)
    s = np.exp(np.log(0.07) + 0.4 * rng.standard_normal(4000))
    r = 0.01 + s * rng.standard_normal(4000)
    lo, hi, info = r9.range_fold("qr_all", r, s, s)
    assert abs(np.mean((r >= lo) & (r <= hi)) - 0.80) < 0.01
    assert info["b_lo"] < 0 < info["b_hi"]
    lo2, hi2, _ = r9.range_fold("scaled_all", r, s, s)
    assert abs(np.mean((r >= lo2) & (r <= hi2)) - 0.80) < 0.02


def test_folds_do_not_use_future_targets():
    d = _synthetic()
    folds = [f for f in r9.fold_cache(d, "tune") if d.index[f["te"][0]].year == 1980]
    start = d.index[folds[0]["te"][0]]
    d2 = d.copy()
    future = d2["end_date_60"] >= start  # objetivos que terminan en o después del inicio del pliegue
    for c in ("logvol_60", "ret_60"):
        d2.loc[future, c] = d2.loc[future, c] * 3 + 1
    d2["crash_60"] = (d2["ret_60"] < -0.10).astype(float).where(d2["ret_60"].notna())
    d2["up_60"] = (d2["ret_60"] > 0).astype(float).where(d2["ret_60"].notna())
    folds2 = [f for f in r9.fold_cache(d2, "tune") if d2.index[f["te"][0]].year == 1980]
    a, b = r9.run_range(d, folds, "qr_all"), r9.run_range(d2, folds2, "qr_all")
    assert np.allclose(a[["lo", "hi"]], b[["lo", "hi"]])
    assert np.allclose(r9.run_crash(d, folds)["pred"], r9.run_crash(d2, folds2)["pred"])
    for v in r9.UP_VARIANTS:
        assert np.allclose(r9.run_up(d, folds, v)["pred"], r9.run_up(d2, folds2, v)["pred"])
