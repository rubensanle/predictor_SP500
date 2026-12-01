"""Fixtures compartidas. Los datos sintéticos se usan SOLO para probar el código (no como resultados)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.utils.market_calendar import sessions


@pytest.fixture(scope="session")
def synthetic_panel() -> pd.DataFrame:
    """Panel con el mismo esquema que data/processed/market_panel.parquet (paseo aleatorio)."""
    rng = np.random.default_rng(0)
    idx = sessions("1995-01-03", "2004-12-31")
    n = len(idx)
    r = rng.normal(0.0003, 0.011, n)
    close = 500 * np.exp(np.cumsum(r))
    panel = pd.DataFrame(index=idx)
    panel["GSPC_close"] = close
    panel["GSPC_open"] = close * (1 + rng.normal(0, 0.002, n))
    panel["GSPC_high"] = np.maximum(panel["GSPC_open"], close) * (1 + np.abs(rng.normal(0, 0.004, n)))
    panel["GSPC_low"] = np.minimum(panel["GSPC_open"], close) * (1 - np.abs(rng.normal(0, 0.004, n)))
    panel["GSPC_volume"] = rng.integers(1_000_000, 2_000_000, n).astype(float)
    panel["SPY_volume"] = rng.integers(10_000_000, 20_000_000, n).astype(float)
    panel["SPY_close"] = close / 10
    panel["SPY_adj_close"] = close / 10
    for k, base in (("VIX", 20), ("SKEW", 120), ("VIX3M", 22), ("VIX9D", 19), ("VVIX", 90)):
        panel[f"{k}_close"] = base * np.exp(np.cumsum(rng.normal(0, 0.03, n)) * 0.1)
    for k, base in (("IRX", 3.0), ("FVX", 4.0), ("TNX", 4.5), ("TYX", 5.0)):
        panel[f"{k}_close"] = base + np.cumsum(rng.normal(0, 0.02, n)) * 0.1
    for k in ("NDX", "RUT", "DXY", "GOLD", "OIL", "COPPER"):
        panel[f"{k}_close"] = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    for k in ("HYG", "LQD", "IEF", "TIP", "RSP", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU"):
        s = 50 * np.exp(np.cumsum(rng.normal(0.0002, 0.01, n)))
        panel[f"{k}_close"] = s
        panel[f"{k}_adj_close"] = s
    panel.index.name = "date"
    return panel


@pytest.fixture(scope="session")
def synthetic_dataset(synthetic_panel) -> pd.DataFrame:
    from src.features.build import compute_features
    from src.targets.targets import make_targets

    feats = compute_features(synthetic_panel)
    tg = make_targets(synthetic_panel["GSPC_close"], [1, 5, 20, 60])
    d = pd.concat([feats, tg], axis=1)
    d["close"] = synthetic_panel["GSPC_close"]
    return d
