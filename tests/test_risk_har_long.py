"""Volatilidad a 60 sesiones en producción (ronda 8): `har_long` del bloque A reproduce `r8_har_rv_L`."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.models import risk
from src.research import r8
from src.validation.splits import yearly_folds


def _synthetic(start: str = "1950-01-02", end: str = "2002-12-31", seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    n = len(idx)
    lv = np.log(0.15) + np.cumsum(0.02 * rng.standard_normal(n)) * 0.1
    d = pd.DataFrame(index=idx)
    for k, w in (("5", 0.5), ("20", 0.3), ("60", 0.15), ("250", 0.05)):
        d[f"log_rv_{k}"] = lv + w * rng.standard_normal(n)
    d["logvol_60"] = 0.6 * d["log_rv_20"] + 0.3 * d["log_rv_250"] - 0.2 + 0.2 * rng.standard_normal(n)
    d.iloc[-60:, d.columns.get_loc("logvol_60")] = np.nan  # objetivos aún no vencidos
    d["end_date_60"] = pd.Series(idx, index=idx).shift(-60)
    return d


def test_config_pins_vol60_to_har_long():
    c = risk.har_long_cfg()
    assert c["features"] == r8.VOL_VARIANTS["rv4"] and c["params"] == {"alpha": 100.0}
    assert c["train_start"] == "1955-01-01" and c["horizons"] == [60]
    assert risk.adoption("vol", 60)["model"] == risk.HAR_LONG
    assert risk.adoption("vol", 20) is None and risk.adoption("crash", 60) is None


def test_har_long_matches_round8_research():
    d = _synthetic()
    prod = risk._candidate_run(d, 60, "vol", risk.HAR_LONG, {}, yearly_folds(d.index, "2000-01-01"))
    res = r8.run_har(d, "all", "rv4", 100.0)  # mismos pliegues anuales desde 1975
    j = pd.concat([prod["pred"].rename("p"), res["pred"].rename("r")], axis=1, join="inner").dropna()
    assert len(j) > 700 and j.index.min() == pd.Timestamp("2000-01-03")
    assert np.allclose(j["p"], j["r"], atol=1e-12)
    # Entrena desde 1955 con purgado de 60 + embargo: el primer pliegue usa todo lo vencido antes de 2000
    first = prod[prod["fold"] == prod["fold"].iloc[0]]
    assert first["n_train"].iloc[0] > 10000


def test_train_part_uses_history_from_1955():
    d = _synthetic()
    part = risk._train_part(d, "vol", risk.HAR_LONG, 60)
    assert part["train_start"] >= "1955-01-01" and part["train_start"] < "1955-01-10"
    assert part["n_train"] == int(((d.index >= "1955-01-01") & d["logvol_60"].notna()).sum())
    x = d.iloc[[-1]]
    assert np.isfinite(risk._predict_part(part, x))
