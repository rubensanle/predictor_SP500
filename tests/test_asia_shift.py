"""asia_shift (ronda 7 en producción): equivalencia con la investigación, backtest sin fugas y componente de producción."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.models import asia_shift as A
from src.models import blockb, blockc
from src.models.production import uses_asia


def _synthetic(n: int = 3200, start: str = "1991-01-02", seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n)
    r = rng.standard_normal(n) * 0.01
    news = rng.standard_normal(n) * 0.006
    a = 0.5 * r + news
    a[::40] = np.nan  # festivos asiáticos
    rv = np.abs(0.16 + 0.04 * rng.standard_normal(n))
    # El retorno a 5 sesiones hereda parte de la noticia asiática: P(subida) depende de news/σ_d
    p = 1 / (1 + np.exp(-(0.2 + 25 * news / (rv / np.sqrt(252)) * 0.01)))
    up = (rng.random(n) < p).astype(float)
    up[-5:] = np.nan  # objetivo aún no vencido
    d = pd.DataFrame({"asia_mean_ret": a, "ret_1d": r, "logret_1": r, "rv_20": rv, "up_5": up}, index=idx)
    d["end_date_5"] = pd.Series(idx, index=idx).shift(-5)
    return d


def test_matches_round7_research_implementation():
    from src.research.r7_nowcast import _logit, _sigmoid, fit_offset_logit, signal
    d = _synthetic()
    tr, te = np.arange(0, 2500), np.arange(2510, len(d) - 5)
    y = d["up_5"].to_numpy()
    ztr, zte, info = signal(d, tr, te, orth=True, vol=True)
    b = float(y[tr].mean())
    th = fit_offset_logit(_logit(b), ztr, y[tr])
    ref = _sigmoid(_logit(b) + th * zte)
    params = A.fit(d.iloc[tr], y[tr])
    assert abs(params["beta_orth"] - info["beta_orth"]) < 1e-12
    assert abs(params["theta"] - th) < 1e-10 and params["theta"] > 0
    assert np.allclose(A.predict(params, d.iloc[te]), ref, atol=1e-12)


def test_oos_backtest_is_purged_and_uncalibrated():
    d = _synthetic()
    (o,) = A.oos_candidates(d)
    assert set(o["model"]) == {"asia_shift"} and set(o["horizon"]) == {5} and set(o["task"]) == {"clf"}
    assert o["date"].min() >= pd.Timestamp("2000-01-01")
    assert np.allclose(o["pred_none"], o["pred"]) and "pred_sigmoid" not in o and "pred_isotonic" not in o
    pos = {t: i for i, t in enumerate(d.index)}
    for _, g in o.groupby("fold"):
        # purgado: posición del último dato de entrenamiento + h + embargo < primera fecha de prueba
        assert pos[g["train_end"].iloc[0]] + 5 + 5 < pos[g["date"].min()]


def test_production_part_routing_nowcast_and_factors():
    d = _synthetic()
    part = blockc.train_c_part(d, "asia_shift", "clf", 5, train_standard=None)
    assert part["adapter"] is None and uses_asia(part)  # marca el horizonte como nowcast (diferido sin Asia)
    x = d.iloc[[-1]].copy()
    p = blockb.predict_part(part, x, "clf")
    assert abs(p - A.predict(part["params"], x)[0]) < 1e-15
    x_missing = x.assign(asia_mean_ret=np.nan)
    assert abs(blockb.predict_part(part, x_missing, "clf") - part["params"]["base_rate"]) < 1e-12
    assert A.factors(part, x_missing) == []
    x_up = x.assign(asia_mean_ret=0.02, ret_1d=0.0)
    f = A.factors(part, x_up)
    assert len(f) == 1 and f[0]["direction"] == "al alza" and f[0]["contribution"] > 0
    assert blockb.predict_part(part, x_up, "clf") > part["params"]["base_rate"]
