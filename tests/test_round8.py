"""Ronda 8: frecuencias base móviles/ponderadas, purgado y referencias de volatilidad sin información futura."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.research import r8


def _synthetic(start: str = "1953-01-02", end: str = "1992-12-31", seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    n = len(idx)
    d = pd.DataFrame(index=idx)
    d["up_60"] = (rng.random(n) < 0.6).astype(float)
    d.iloc[-60:, 0] = np.nan  # objetivos aún no vencidos
    d["end_date_60"] = pd.Series(idx, index=idx).shift(-60)
    d["logvol_60"] = np.log(0.15) + 0.3 * rng.standard_normal(n)
    d["log_rv_20"] = d["logvol_60"].shift(61).fillna(np.log(0.15))
    return d


def test_base_rate_variants():
    y = np.r_[np.zeros(3000), np.ones(2520)]
    pos = np.arange(len(y))
    assert r8.base_rate(y, pos, "roll10") == 1.0  # solo las 2.520 últimas sesiones
    assert abs(r8.base_rate(y, pos, "roll20") - 2520 / 5040) < 1e-12
    # La ponderación exponencial pesa más lo reciente que la media expansiva, y menos con vida media más larga
    e5, e10 = r8.base_rate(y, pos, "ewm5"), r8.base_rate(y, pos, "ewm10")
    assert 1.0 > e5 > e10 > y.mean()
    assert r8.base_rate(np.full(4000, 0.7), np.arange(4000), "ewm5") == 0.7


def test_run_base_is_purged_and_uses_only_matured_targets():
    d = _synthetic()
    df = r8.run_base(d, "L", "tune", "roll10")
    pos = {t: i for i, t in enumerate(d.index)}
    y = d["up_60"].to_numpy()
    for fold, g in df.groupby("fold"):
        p0 = pos[g.index.min()]
        tr = np.arange(len(d))
        tr = tr[(tr + 60 + 5 < p0) & (d.index >= pd.Timestamp("1955-01-01")) & ~np.isnan(y)]
        assert abs(g["pred"].iloc[0] - y[tr][-2520:].mean()) < 1e-12
        assert abs(g["base"].iloc[0] - y[tr].mean()) < 1e-12


def test_vol_baselines_do_not_look_ahead():
    d = _synthetic()
    b1 = r8.vol_baselines(d)
    cut = d.index[5000]
    d2 = d.copy()
    d2.loc[d2.index > cut, "logvol_60"] = 99.0  # objetivos futuros manipulados
    b2 = r8.vol_baselines(d2)
    # En t solo se conocen objetivos con fecha <= t - 60: hasta cut + 60 sesiones las referencias no cambian
    upto = d.index[5000 + 60]
    for k in b1:
        a, b = b1[k].loc[:upto].to_numpy(), b2[k].loc[:upto].to_numpy()
        assert np.allclose(a, b, equal_nan=True), k
