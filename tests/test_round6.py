"""Tests de la investigación de la ronda 6 (src/research): calibradores, corrección point-in-time y conformal."""
import numpy as np
import pandas as pd

from src.research.r6_calib import Cal
from src.research.r6_lines import mondrian, mondrian_summary
from src.research.r6_pit_fix import affected_mask


def _anti_predictive(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.3, 0.8, n)
    y = (rng.uniform(size=n) < 1.1 - p).astype(float)  # cuanto más alta p, menos sube
    return p, y


def test_platt_can_invert_but_constrained_methods_cannot():
    p, y = _anti_predictive()
    assert Cal("platt", 20).fit(p, y).slope() < 0
    for m in ("platt_pos", "platt_bayes", "shrink"):
        assert Cal(m, 20).fit(p, y).slope() >= 0
    q = Cal("beta", 20).fit(p, y).transform(np.array([0.3, 0.8]))
    assert q[1] >= q[0] - 1e-9  # beta con a, b ≥ 0 es monótona creciente


def test_bayes_prior_weaker_with_more_effective_data():
    rng = np.random.default_rng(1)
    p = rng.uniform(0.2, 0.8, 20000)
    z = np.log(p / (1 - p))
    y = (rng.uniform(size=len(p)) < 1 / (1 + np.exp(-2.0 * z))).astype(float)  # pendiente real 2
    b_h1 = Cal("platt_bayes", 1).fit(p, y).slope()
    b_h60 = Cal("platt_bayes", 60).fit(p, y).slope()
    assert abs(b_h1 - 2.0) < 0.15          # con n efectivo grande domina la verosimilitud
    assert 1.0 < b_h60 < b_h1              # con n/h pequeño el prior (identidad) contrae


def test_affected_mask_yoy_and_short_windows():
    dates = pd.bdate_range("1987-06-01", "1989-12-29")
    # La observación vigente es la del mes anterior (edad ~ 30-60 días)
    obs = (dates - pd.offsets.MonthBegin(2))
    age = pd.Series((dates - obs).days, index=dates)
    ev = [{"obs_month": "1988-01-01"}]
    yoy = affected_mask(dates, age, ev, "yoy")
    chg = affected_mask(dates, age, ev, "chg")
    obs_month = pd.DatetimeIndex(obs)
    assert yoy[(obs_month >= "1988-01-01") & (obs_month < "1989-01-01")].all()
    assert not yoy[(obs_month < "1988-01-01") | (obs_month >= "1989-01-01")].any()
    assert chg.sum() < yoy.sum() and chg[(obs_month >= "1988-01-01") & (obs_month < "1988-04-01")].all()


def test_mondrian_conformal_reaches_nominal_coverage():
    rng = np.random.default_rng(2)
    dates = pd.bdate_range("2000-01-03", "2012-12-31")
    reg = pd.Series(rng.integers(0, 3, len(dates)).astype(float), index=dates)
    sd = np.array([0.01, 0.02, 0.04])[reg.values.astype(int)]
    y = rng.normal(0, sd)
    # Rango ingenuo con anchura común (cubre de más en calma y de menos en tensión)
    risk = pd.DataFrame({"date": dates, "target": "range", "model": "vol_scaled", "horizon": 5,
                         "q_lo": -0.02, "q_hi": 0.02, "y": y, "end_date": dates + pd.Timedelta(days=7)})
    m = mondrian(risk, reg, 5)
    s = mondrian_summary(m, ("2004-01-01", "2012-12-31"))
    assert abs(s["global"]["coverage"] - 0.8) < 0.03
    assert abs(s["mondrian"]["coverage"] - 0.8) < 0.03
    assert s["mondrian"]["mean_abs_coverage_error_by_tercile"] < s["global"]["mean_abs_coverage_error_by_tercile"]
