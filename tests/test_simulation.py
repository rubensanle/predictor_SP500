"""Motor de simulación, estrés y renta fija (modelo de mercado sintético: no depende de datos locales)."""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats

from src.simulation import engine, fixed_income
from src.simulation.engine import SimulationError, SimulationSpec, StrategySpec

CFG = {"max_years": 30, "max_sims": 50000, "block_mean_sessions": 20, "fan_points": 20}


@pytest.fixture(scope="module")
def mm():
    probs = (np.arange(2000) + 0.5) / 2000
    return {
        "as_of_date": "2026-01-02",
        "garch": {"mu": 0.0005, "mu_sim": 0.0003, "omega": 1e-6, "alpha": 0.03, "gamma": 0.1, "beta": 0.9,
                  "var_next": 1e-4, "var_cap": 0.09 ** 2, "std_resid_quantiles": list(stats.norm.ppf(probs)),
                  "std_resid_min_max": [-4.0, 4.0], "vol_next_annualized": 0.159, "vol_long_run_annualized": 0.15,
                  "sample": ["1950-01-04", "2026-01-02"]},
        "student_t": {"df": 3.1, "df_sim": 4.0, "mean_daily": 0.0003, "std_daily": 0.01},
        "regimes": {"states": [{"name": "calma", "mu": 0.0008, "sigma": 0.007},
                               {"name": "turbulencia", "mu": -0.0008, "sigma": 0.018}],
                    "transition": [[0.987, 0.013], [0.032, 0.968]], "current_prob_turbulence": 0.3},
        "horizon_stats": {"start": "1950-01-01", "end": "2026-01-02",
                          "by_sessions": {"252": {"n": 100, "n_eff": 10, "pct": {"p50": 0.1}, "prob_loss": 0.25}}},
        "drawdown_episodes": [{"peak_date": "2007-10-09", "depth": 0.5, "sessions_to_trough": 100,
                               "sessions_trough_to_recovery": 200, "recovered": True}],
        "fx_eurusd": {"vol_annualized": 0.09, "corr_with_spx_daily": 0.07},
    }


def _sim(mm, **kw):
    kw.setdefault("n_sims", 4000)
    return engine.simulate(SimulationSpec(**kw), mm=mm, cfg=CFG)


def test_deterministic_path_exact_accounting():
    r = 0.0004
    T = 504
    strategies = [StrategySpec("lump_sum"), StrategySpec("cash"), StrategySpec("fixed_income", rate_annual=0.03),
                  StrategySpec("dca", tranches=2, every_months=12), StrategySpec("wait", wait_months=12)]
    spec = SimulationSpec(amount=1000, years=2, strategies=strategies, cash_rate=0.02, dividend_yield=0.01,
                          ter=0.002)
    res = engine._run(engine._Path(np.full(T, r)), 1, T, spec, np.random.default_rng(0), None, 0.0, np.array([0, T]))
    daily = r + math.log1p(0.01) / 252 + math.log1p(-0.002) / 252
    f = res["final"][:, 0]
    assert f[0] == pytest.approx(1000 * math.exp(daily * T), rel=1e-9)
    assert f[1] == pytest.approx(1000 * 1.02 ** 2, rel=1e-9)
    assert f[2] == pytest.approx(1000 * 1.03 ** 2, rel=1e-9)
    # DCA: 500 al inicio + 500 (más intereses de la liquidez) a los 12 meses = 252 sesiones
    cash_at_252 = 500 * 1.02 ** (252 / 252)
    exp_dca = 500 * math.exp(daily * T) + cash_at_252 * math.exp(daily * (T - 252))
    assert f[3] == pytest.approx(exp_dca, rel=1e-9)
    exp_wait = 1000 * 1.02 * math.exp(daily * (T - 252))
    assert f[4] == pytest.approx(exp_wait, rel=1e-9)
    assert res["mdd"][:, 0].max() == pytest.approx(0.0, abs=1e-12)


def test_contributions_and_purchase_cost():
    T = 252
    spec = SimulationSpec(amount=1000, years=1, strategies=[StrategySpec("cash"), StrategySpec("lump_sum")],
                          monthly_contribution=100, purchase_cost=0.01)
    res = engine._run(engine._Path(np.zeros(T)), 1, T, spec, np.random.default_rng(0), None, 0.0, np.array([0, T]))
    n = len(range(21, T, 21))
    assert res["n_contributions"] == n
    assert res["invested"] == 1000 + 100 * n
    assert res["final"][0, 0] == pytest.approx(1000 + 100 * n)
    assert res["final"][1, 0] == pytest.approx((1000 + 100 * n) * 0.99)


@pytest.mark.parametrize("model", ["garch_fhs", "student_t", "regimes"])
def test_simulation_outputs_are_coherent(mm, model):
    out = _sim(mm, amount=10000, years=3, model=model,
               strategies=[StrategySpec("lump_sum"), StrategySpec("dca"), StrategySpec("cash")], cash_rate=0.02)
    for s in out["strategies"]:
        p = [s["final_net"][f"p{k}"] for k in engine.PCTS]
        assert p == sorted(p)
        assert s["prob_gain"] + s["prob_loss"] <= 1 + 2e-4  # ambos redondeados a 4 decimales
        if s["cvar95_loss"] is not None:
            assert s["cvar95_loss"] >= s["var95_loss"] - 1e-6
        assert 0 <= s["max_drawdown"]["p50"] <= s["max_drawdown"]["p95"] <= 1
    cash = out["strategies"][2]
    assert cash["final_net"]["p5"] == cash["final_net"]["p95"] == pytest.approx(10000 * 1.02 ** 3, rel=1e-6)
    assert len(out["pairwise"]) == 3
    assert out["fan"][0]["years"][0] == 0 and out["fan"][0]["years"][-1] == pytest.approx(3, abs=0.01)
    assert out["assumptions"] and out["inputs"]["n_sims_used"] == 4000


def test_common_random_numbers_make_identical_strategies_tie(mm):
    out = _sim(mm, amount=1000, years=2, strategies=[StrategySpec("lump_sum", label="A"),
                                                     StrategySpec("lump_sum", label="B")])
    assert out["pairwise"][0]["prob_a_beats_b"] == 0.0
    assert out["strategies"][0]["final_net"] == out["strategies"][1]["final_net"]


def test_seed_reproducible(mm):
    a = _sim(mm, amount=1000, years=1, seed=7)
    b = _sim(mm, amount=1000, years=1, seed=7)
    c = _sim(mm, amount=1000, years=1, seed=8)
    assert a["strategies"] == b["strategies"]
    assert a["strategies"] != c["strategies"]


def test_garch_mean_log_return_unbiased(mm):
    spec = SimulationSpec(amount=1, years=2)
    rng = np.random.default_rng(3)
    gen = engine._make_gen(spec, mm, 20000, rng, CFG)
    res = engine._run(gen, 20000, 504, spec, rng, None, 0.0, np.array([0, 504]))
    lf = np.log(res["final"][0])
    se = lf.std() / np.sqrt(len(lf))
    assert abs(lf.mean() - 0.0003 * 504) < 4 * se
    assert np.sqrt(gen.s2.max()) <= 0.09 + 1e-12  # tope de varianza


def test_expected_return_override(mm):
    out = _sim(mm, amount=1, years=1, model="student_t", expected_price_return=0.05, n_sims=20000)
    assert out["strategies"][0]["mean_final_net"] == pytest.approx(1.05, abs=0.01)
    assert any("supuesto del usuario" in a for a in out["assumptions"])


def test_taxes_only_on_gains_and_inflation(mm):
    out = _sim(mm, amount=1000, years=2, strategies=[StrategySpec("cash"), StrategySpec("fixed_income",
                                                                                         rate_annual=0.03,
                                                                                         rate_is_net=True)],
               cash_rate=0.0, tax_rate=0.19, inflation=0.02)
    cash, fi = out["strategies"]
    assert cash["final_net"]["p50"] == pytest.approx(1000)          # sin ganancia: sin impuesto
    assert fi["final_net"]["p50"] == pytest.approx(1000 * 1.03 ** 2)  # tipo ya neto: sin impuesto
    assert cash["final_net_real"]["p50"] == pytest.approx(1000 / 1.02 ** 2, abs=0.01)
    assert cash["prob_real_loss"] == 1.0


def test_eur_and_shock(mm):
    usd = _sim(mm, amount=1000, years=1)
    eur = _sim(mm, amount=1000, years=1, currency="EUR")
    shock = _sim(mm, amount=1000, years=1, initial_shock=-0.3)
    assert eur["strategies"][0]["final_net"] != usd["strategies"][0]["final_net"]
    assert shock["strategies"][0]["final_net"]["p50"] < usd["strategies"][0]["final_net"]["p50"] * 0.8
    no_fx = {k: v for k, v in mm.items() if k != "fx_eurusd"}
    with pytest.raises(SimulationError, match="EUR/USD"):
        _sim(no_fx, amount=1000, years=1, currency="EUR")


@pytest.mark.parametrize("kw,msg", [({"model": "magia"}, "Modelo"), ({"years": 40}, "plazo"),
                                    ({"amount": -5}, "importe"), ({"tax_rate": 19}, "tax_rate"),
                                    ({"strategies": [StrategySpec("dca", tranches=24, every_months=1)]}, "tramos")])
def test_validation(mm, kw, msg):
    base = {"amount": 1000, "years": 1}
    with pytest.raises(SimulationError, match=msg):
        _sim(mm, **{**base, **kw})


def test_stress_episode_reproduces_depth(mm):
    out = engine.stress_test(SimulationSpec(amount=1000, years=3, strategies=[StrategySpec("lump_sum"),
                                                                             StrategySpec("cash")]),
                             scenarios=[{"episode": "2007"}, {"drop": -0.2, "months_down": 1}], mm=mm)
    ep, custom = out["scenarios"]
    lump = ep["results"][0]
    assert lump["max_drawdown"] == pytest.approx(0.5, abs=1e-9)
    assert ep["results"][1]["final_net"] == pytest.approx(1000)
    assert custom["results"][0]["max_drawdown"] == pytest.approx(0.2, abs=1e-9)
    assert custom["results"][0]["final_net"] == pytest.approx(800, rel=1e-9)  # sin recuperación


def test_fixed_income_bases():
    base = dict(amount=10000, rate=0.03, months=6)
    tae = fixed_income.evaluate(fixed_income.FixedIncomeSpec(basis="tae", **base))["result"]
    tin = fixed_income.evaluate(fixed_income.FixedIncomeSpec(basis="tin", **base))["result"]
    per = fixed_income.evaluate(fixed_income.FixedIncomeSpec(basis="periodo", **base))["result"]
    assert tae["final_gross"] == pytest.approx(10000 * 1.03 ** 0.5, abs=0.01)
    assert tin["final_gross"] == pytest.approx(10150, abs=0.01)
    assert per["final_gross"] == pytest.approx(10300, abs=0.01)
    assert tin["tae_gross"] == pytest.approx(1.015 ** 2 - 1)
    assert per["tae_gross"] == pytest.approx(1.03 ** 2 - 1)
    monthly = fixed_income.evaluate(fixed_income.FixedIncomeSpec(basis="tin", compounding_per_year=12, **base))
    assert monthly["result"]["final_gross"] == pytest.approx(10000 * (1 + 0.03 / 12) ** 6, abs=0.01)


def test_fixed_income_tax_inflation_and_ambiguity():
    s = fixed_income.FixedIncomeSpec(amount=10000, rate=0.03, basis="tae", months=12, tax_rate=0.19,
                                     inflation_annual=0.025)
    r = fixed_income.evaluate(s)["result"]
    assert r["tax"] == pytest.approx(57.0, abs=0.01)
    assert r["final_net"] == pytest.approx(10243.0, abs=0.01)
    assert r["tae_net_real"] == pytest.approx(1.0243 / 1.025 - 1, abs=1e-9)
    net = fixed_income.evaluate(fixed_income.FixedIncomeSpec(amount=10000, rate=0.03, basis="tae", months=12,
                                                             tax_rate=0.19, rate_is_net=True))["result"]
    assert net["tax"] == 0 and net["final_net"] == pytest.approx(10300, abs=0.01)
    amb = fixed_income.evaluate(fixed_income.FixedIncomeSpec(amount=10000, rate=0.03, basis="desconocida", months=6))
    assert amb["ambiguous"] and set(amb["readings"]) == {"tae", "tin", "periodo"}
    assert any("preguntar" in n for n in amb["notes"])
    with pytest.raises(ValueError):
        fixed_income.evaluate(fixed_income.FixedIncomeSpec(amount=10000, rate=3, basis="tae", months=6))
