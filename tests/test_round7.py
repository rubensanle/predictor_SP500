"""Ronda 7: el desplazamiento de un parámetro sobre la frecuencia base y la señal asiática."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.research.r7_nowcast import _logit, _sigmoid, fit_offset_logit, signal


def test_offset_logit_recovers_slope_and_keeps_base_without_signal():
    rng = np.random.default_rng(0)
    z = rng.standard_normal(20000)
    off = _logit(0.6)
    y = (rng.random(20000) < _sigmoid(off + 0.3 * z)).astype(float)
    assert abs(fit_offset_logit(off, z, y) - 0.3) < 0.05
    # Sin señal (z = 0) la predicción es exactamente la base
    th = fit_offset_logit(off, np.zeros(1000), y[:1000])
    assert th == 0.0 and np.allclose(_sigmoid(off + th * np.zeros(3)), 0.6)


def test_orthogonal_signal_removes_reaction_to_previous_session():
    rng = np.random.default_rng(1)
    n = 3000
    r = rng.standard_normal(n) * 0.01
    news = rng.standard_normal(n) * 0.005
    a = 0.5 * r + news
    a[::50] = np.nan  # festivos asiáticos
    d = pd.DataFrame({"asia_mean_ret": a, "logret_1": r, "rv_20": np.full(n, 0.16)})
    tr, te = np.arange(0, 2000), np.arange(2000, n)
    ztr, zte, info = signal(d, tr, te, orth=True, vol=False)
    assert abs(info["beta_orth"] - 0.5) < 0.05
    ok = np.isfinite(a[te])
    # sin ortogonalizar la correlación sería ≈ 0,71; tras ortogonalizar solo queda el error de estimación de β
    assert abs(np.corrcoef(zte[ok], r[te][ok])[0, 1]) < 0.15
    assert np.all(zte[~ok] == 0.0)  # sin dato asiático: z = 0 (se predice la base)
    assert np.all(np.abs(ztr) <= 6.0)
