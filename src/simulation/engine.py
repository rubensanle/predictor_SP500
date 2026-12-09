"""Motor Monte Carlo de inversión en el S&P 500 y comparación de estrategias.

Modelos de rentabilidad diaria (logarítmica, de precio; los dividendos se suman aparte):
- "garch_fhs": GJR-GARCH(1,1) con residuos estandarizados históricos (simulación histórica filtrada). Parte de la
  volatilidad actual y reproduce el agrupamiento de volatilidad y las colas gruesas. Modelo por defecto.
- "bootstrap": bootstrap estacionario por bloques de las rentabilidades históricas (solo en local: necesita la serie).
- "student_t": rentabilidades independientes con colas gruesas (t de Student), sin agrupamiento de volatilidad.
- "regimes": dos regímenes de Markov (calma / turbulencia) con media y volatilidad propias.
Todos se centran en la media histórica de la rentabilidad logarítmica (salvo `expected_price_return`).

Todas las estrategias se evalúan sobre LAS MISMAS trayectorias (números aleatorios comunes), así que las
diferencias entre ellas no se deben al azar de la simulación. Los escenarios de estrés son deterministas.
El motor no conoce el lenguaje: devuelve cifras y supuestos; el asistente solo los explica.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

from src.simulation.market_model import HORIZONS_STATS, load_market_model

MODELS = ("garch_fhs", "bootstrap", "student_t", "regimes")
STRATEGY_KINDS = ("lump_sum", "wait", "dca", "cash", "split", "fixed_income")
SESSIONS_PER_MONTH = 21
PCTS = (5, 10, 25, 50, 75, 90, 95)
MAX_FINAL_SAMPLES = 5_000        # valores finales devueltos con n_paths (histograma)
MAX_CELLS = 40_000_000           # n_sims × sesiones (≈ 5 000 trayectorias a 30 años, ~5 s)

KIND_LABEL = {"lump_sum": "Invertir todo hoy", "wait": "Esperar y después invertir",
              "dca": "Invertir por tramos (DCA)", "cash": "Mantener liquidez", "split": "Cartera mixta",
              "fixed_income": "Renta fija / depósito"}


class SimulationError(ValueError):
    pass


@dataclass
class StrategySpec:
    kind: str
    label: str | None = None
    wait_months: float = 0.0
    tranches: int = 12
    every_months: float = 1.0
    equity_weight: float = 0.6
    rebalance: str = "none"                # none | annual (solo split)
    rate_annual: float | None = None       # tipo efectivo anual del componente seguro (fixed_income/split)
    rate_is_net: bool = False              # si el tipo ya es neto de impuestos

    def name(self) -> str:
        if self.label:
            return self.label
        if self.kind == "wait":
            return f"Esperar {self.wait_months:g} meses y después invertir"
        if self.kind == "dca":
            return f"Invertir en {self.tranches} tramos cada {self.every_months:g} mes(es)"
        if self.kind == "split":
            return f"{self.equity_weight * 100:.0f} % S&P 500 / {100 - self.equity_weight * 100:.0f} % renta fija"
        return KIND_LABEL.get(self.kind, self.kind)


@dataclass
class SimulationSpec:
    amount: float
    years: float
    strategies: list[StrategySpec] = field(default_factory=lambda: [StrategySpec("lump_sum")])
    model: str = "garch_fhs"
    n_sims: int = 10_000
    seed: int = 20261208
    monthly_contribution: float = 0.0
    dividend_yield: float = 0.0            # anual, reinvertido
    ter: float = 0.0                       # comisión anual del fondo/ETF
    purchase_cost: float = 0.0             # coste por compra (tanto por uno)
    cash_rate: float = 0.0                 # tipo efectivo anual de la liquidez no invertida
    inflation: float | None = None         # anual; si se da, también cifras reales
    tax_rate: float = 0.0                  # sobre la ganancia final (simplificación: tipo único)
    currency: str = "USD"                  # USD | EUR (inversor en euros con el S&P 500 sin cubrir)
    expected_price_return: float | None = None   # sustituye la deriva histórica (análisis de sensibilidad)
    initial_shock: float | None = None     # caída inmediata tras invertir (p. ej. -0.20)
    bootstrap_start: str = "1950-01-01"


# --------------------------------------------------------------------------------------------- validación
def validate(spec: SimulationSpec, cfg: dict | None = None) -> None:
    cfg = cfg or {}
    if spec.model not in MODELS:
        raise SimulationError(f"Modelo no válido: {spec.model}. Opciones: {', '.join(MODELS)}")
    if not 0 < spec.amount <= 1e10:
        raise SimulationError("El importe debe ser positivo")
    if not 1 / 252 <= spec.years <= float(cfg.get("max_years", 30)):
        raise SimulationError(f"El plazo debe estar entre 1 sesión y {cfg.get('max_years', 30)} años")
    if spec.monthly_contribution < 0:
        raise SimulationError("La aportación mensual no puede ser negativa")
    if spec.currency not in ("USD", "EUR"):
        raise SimulationError("Divisa no válida: USD o EUR")
    for name, v, lo, hi in (("dividend_yield", spec.dividend_yield, 0, 0.15), ("ter", spec.ter, 0, 0.05),
                            ("purchase_cost", spec.purchase_cost, 0, 0.1), ("cash_rate", spec.cash_rate, -0.05, 0.3),
                            ("tax_rate", spec.tax_rate, 0, 0.6)):
        if not lo <= v <= hi:
            raise SimulationError(f"{name} fuera de rango ({lo}–{hi}, en tanto por uno)")
    if spec.inflation is not None and not -0.1 <= spec.inflation <= 0.5:
        raise SimulationError("Inflación fuera de rango (tanto por uno)")
    if spec.initial_shock is not None and not -0.95 <= spec.initial_shock <= 0.5:
        raise SimulationError("initial_shock fuera de rango (p. ej. -0.20 = caída del 20 %)")
    if spec.expected_price_return is not None and not -0.5 <= spec.expected_price_return <= 0.5:
        raise SimulationError("expected_price_return fuera de rango (tanto por uno anual)")
    if not 1 <= len(spec.strategies) <= 6:
        raise SimulationError("Entre 1 y 6 estrategias")
    for s in spec.strategies:
        if s.kind not in STRATEGY_KINDS:
            raise SimulationError(f"Estrategia no válida: {s.kind}. Opciones: {', '.join(STRATEGY_KINDS)}")
        if s.kind == "dca" and not (1 <= s.tranches <= 120 and 0 < s.every_months <= 24):
            raise SimulationError("DCA: entre 1 y 120 tramos, cada 0–24 meses")
        if s.kind == "dca" and (s.tranches - 1) * s.every_months > spec.years * 12:
            raise SimulationError("DCA: los tramos terminan después del plazo de la simulación")
        if s.kind == "wait" and not 0 <= s.wait_months <= spec.years * 12:
            raise SimulationError("La espera no puede superar el plazo")
        if s.kind == "split" and not 0 <= s.equity_weight <= 1:
            raise SimulationError("equity_weight entre 0 y 1")
        if s.rate_annual is not None and not -0.05 <= s.rate_annual <= 0.3:
            raise SimulationError("rate_annual fuera de rango (tanto por uno efectivo anual)")


def available_models(mm: dict | None = None) -> dict:
    mm = load_market_model() if mm is None else mm
    out = {"garch_fhs": bool(mm.get("garch")), "student_t": bool(mm.get("student_t")),
           "regimes": bool(mm.get("regimes"))}
    try:
        from src.simulation.market_model import load_panel
        out["bootstrap"] = load_panel() is not None
    except Exception:  # noqa: BLE001
        out["bootstrap"] = False
    return out


# --------------------------------------------------------------------------------------------- generadores
class _Gen:
    """Genera rentabilidades logarítmicas diarias (n,) y el choque estandarizado de renta variable."""
    mean_daily: float = 0.0
    var_daily: float = 0.0

    def step(self, rng) -> tuple[np.ndarray, np.ndarray]:
        raise NotImplementedError


class _Garch(_Gen):
    def __init__(self, g: dict, n: int):
        q = np.asarray(g["std_resid_quantiles"], float)
        zmin, zmax = g.get("std_resid_min_max", [q[0], q[-1]])
        k = len(q)
        self.probs = np.concatenate([[0.0], (np.arange(k) + 0.5) / k, [1.0]])
        self.q = np.concatenate([[zmin], q, [zmax]])
        self.mu = float(g.get("mu_sim", g["mu"]))
        self.omega, self.alpha, self.gamma, self.beta = g["omega"], g["alpha"], g["gamma"], g["beta"]
        self.s2 = np.full(n, float(g["var_next"]))
        self.cap = float(g.get("var_cap") or np.inf)
        pers = self.alpha + self.gamma / 2 + self.beta
        self.mean_daily = self.mu
        self.var_daily = self.omega / (1 - pers) if pers < 1 else float(g["var_next"])

    def step(self, rng):
        z = np.interp(rng.random(self.s2.shape[0]), self.probs, self.q)
        eps = np.sqrt(self.s2) * z
        self.s2 = np.minimum(self.omega + (self.alpha + self.gamma * (eps < 0)) * eps * eps + self.beta * self.s2,
                             self.cap)
        return self.mu + eps, z


class _Bootstrap(_Gen):
    def __init__(self, r: np.ndarray, n: int, block: float, rng):
        self.r = r
        self.p_new = 1.0 / max(block, 1.0)
        self.idx = rng.integers(0, len(r), n)
        self.mean_daily, self.var_daily = float(r.mean()), float(r.var())
        self.sd = float(r.std())

    def step(self, rng):
        n = self.idx.shape[0]
        new = rng.random(n) < self.p_new
        self.idx = np.where(new, rng.integers(0, len(self.r), n), (self.idx + 1) % len(self.r))
        x = self.r[self.idx]
        return x, (x - self.mean_daily) / self.sd


class _StudentT(_Gen):
    def __init__(self, t: dict, n: int):
        self.df = float(t.get("df_sim", max(t["df"], 4.0)))
        self.mean_daily, self.sd = float(t["mean_daily"]), float(t["std_daily"])
        self.var_daily = self.sd ** 2
        self.k = np.sqrt(self.df / (self.df - 2))
        self.n = n

    def step(self, rng):
        z = rng.standard_t(self.df, self.n) / self.k
        return self.mean_daily + self.sd * z, z


class _Regimes(_Gen):
    def __init__(self, rg: dict, n: int, rng):
        self.mu = np.array([s["mu"] for s in rg["states"]])
        self.sig = np.array([s["sigma"] for s in rg["states"]])
        self.P = np.asarray(rg["transition"], float)
        self.state = (rng.random(n) < rg["current_prob_turbulence"]).astype(int)
        pi1 = self.P[0, 1] / (self.P[0, 1] + self.P[1, 0])
        pi = np.array([1 - pi1, pi1])
        self.mean_daily = float(pi @ self.mu)
        self.var_daily = float(pi @ (self.sig ** 2 + self.mu ** 2) - self.mean_daily ** 2)

    def step(self, rng):
        n = self.state.shape[0]
        z = rng.standard_normal(n)
        x = self.mu[self.state] + self.sig[self.state] * z
        self.state = np.where(rng.random(n) < self.P[self.state, 1], 1, 0)
        return x, z


class _Path(_Gen):
    """Trayectoria determinista (escenarios de estrés)."""

    def __init__(self, path: np.ndarray):
        self.path, self.t = path, 0

    def step(self, rng):
        x = np.array([self.path[min(self.t, len(self.path) - 1)]])
        self.t += 1
        return x, np.zeros(1)


def _historical_returns(start: str) -> np.ndarray:
    from src.simulation.market_model import load_panel, log_returns, price_series
    return log_returns(price_series(load_panel()), start).to_numpy()


def _make_gen(spec: SimulationSpec, mm: dict, n: int, rng, cfg: dict) -> _Gen:
    if spec.model == "garch_fhs":
        if not mm.get("garch"):
            raise SimulationError("Parámetros GARCH no disponibles (falta reports/assistant/market_model.json)")
        return _Garch(mm["garch"], n)
    if spec.model == "student_t":
        if not mm.get("student_t"):
            raise SimulationError("Parámetros de la t de Student no disponibles")
        return _StudentT(mm["student_t"], n)
    if spec.model == "regimes":
        if not mm.get("regimes"):
            raise SimulationError("Modelo de regímenes no disponible")
        return _Regimes(mm["regimes"], n, rng)
    try:
        r = _historical_returns(spec.bootstrap_start)
    except Exception as exc:  # noqa: BLE001
        raise SimulationError("El bootstrap histórico solo está disponible en local (necesita la serie diaria, "
                              "que no se publica). Usa garch_fhs, student_t o regimes.") from exc
    return _Bootstrap(r, n, float(cfg.get("block_mean_sessions", 20)), rng)


# --------------------------------------------------------------------------------------------- núcleo
def _run(gen: _Gen, n: int, T: int, spec: SimulationSpec, rng, fx: dict | None, drift_shift: float,
         checkpoints: np.ndarray) -> dict:
    strategies = spec.strategies
    S = len(strategies)
    div = np.log1p(spec.dividend_yield) / 252
    ter = np.log1p(-spec.ter) / 252
    gc = (1 + spec.cash_rate) ** (1 / 252)
    cost = spec.purchase_cost
    m = spec.monthly_contribution
    contrib_steps = set(range(SESSIONS_PER_MONTH, T, SESSIONS_PER_MONTH)) if m > 0 else set()
    gs = np.array([(1 + (s.rate_annual if s.rate_annual is not None else spec.cash_rate)) ** (1 / 252)
                   for s in strategies])
    wait_t = [int(round(s.wait_months * SESSIONS_PER_MONTH)) for s in strategies]
    dca_t = [set(int(round(k * s.every_months * SESSIONS_PER_MONTH)) for k in range(s.tranches))
             if s.kind == "dca" else set() for s in strategies]
    dca_last = [max(d) if d else -1 for d in dca_t]
    tranche_amt = [spec.amount / s.tranches if s.kind == "dca" else 0.0 for s in strategies]

    P = np.ones(n)
    u = np.zeros((S, n))
    c = np.zeros((S, n))
    sf = np.zeros((S, n))

    def buy(i, amt, P):
        u[i] += amt * (1 - cost) / P

    for i, s in enumerate(strategies):
        if s.kind == "lump_sum" or (s.kind == "wait" and wait_t[i] == 0):
            buy(i, spec.amount, P)
        elif s.kind in ("wait", "cash"):
            c[i] += spec.amount
        elif s.kind == "dca":
            c[i] += spec.amount
            if 0 in dca_t[i]:
                amt = spec.amount if dca_last[i] == 0 else tranche_amt[i]
                c[i] -= amt
                buy(i, amt, P)
        elif s.kind == "split":
            buy(i, s.equity_weight * spec.amount, P)
            sf[i] += (1 - s.equity_weight) * spec.amount
        elif s.kind == "fixed_income":
            sf[i] += spec.amount

    v_post = u * P + c + sf
    idx = np.ones((S, n))
    peak = np.ones((S, n))
    mdd = np.zeros((S, n))
    cps = {int(t): k for k, t in enumerate(checkpoints)}
    fan = np.zeros((S, len(checkpoints), n))
    if 0 in cps:
        fan[:, cps[0], :] = v_post
    fx_sd = fx_rho = None
    if fx:
        fx_sd = fx["vol_annualized"] / np.sqrt(252)
        fx_rho = fx["corr_with_spx_daily"]

    for t in range(1, T + 1):
        r, z = gen.step(rng)
        r = r + drift_shift
        if fx_sd is not None:
            e = rng.standard_normal(r.shape[0])
            r = r - fx_sd * (fx_rho * z + np.sqrt(1 - fx_rho ** 2) * e)
        if t == 1 and spec.initial_shock is not None:
            r = r + np.log1p(spec.initial_shock)
        P = P * np.exp(r + div + ter)
        c *= gc
        sf *= gs[:, None]
        v_pre = u * P + c + sf
        ratio = np.divide(v_pre, v_post, out=np.ones_like(v_pre), where=v_post > 0)
        idx *= ratio
        np.maximum(peak, idx, out=peak)
        np.maximum(mdd, 1 - idx / peak, out=mdd)
        for i, s in enumerate(strategies):
            if t in contrib_steps:
                if s.kind in ("lump_sum", "dca") or (s.kind == "wait" and t >= wait_t[i]):
                    buy(i, m, P)
                elif s.kind in ("wait", "cash"):
                    c[i] += m
                elif s.kind == "split":
                    buy(i, s.equity_weight * m, P)
                    sf[i] += (1 - s.equity_weight) * m
                elif s.kind == "fixed_income":
                    sf[i] += m
            if s.kind == "wait" and t == wait_t[i]:
                buy(i, c[i], P)
                c[i] = 0
            elif s.kind == "dca" and t in dca_t[i]:
                amt = c[i].copy() if t == dca_last[i] else np.minimum(c[i], tranche_amt[i])  # copia: c[i] es una vista
                c[i] -= amt
                buy(i, amt, P)
            elif s.kind == "split" and s.rebalance == "annual" and t % 252 == 0:
                tot = u[i] * P + sf[i]
                u[i] = s.equity_weight * tot / P
                sf[i] = (1 - s.equity_weight) * tot
        v_post = u * P + c + sf
        if t in cps:
            fan[:, cps[t], :] = v_post
    n_contrib = len(contrib_steps)
    return {"final": v_post, "mdd": mdd, "fan": fan, "invested": spec.amount + n_contrib * m,
            "n_contributions": n_contrib}


def _pct(x: np.ndarray) -> dict:
    q = np.percentile(x, PCTS)
    return {f"p{p}": round(float(v), 2) for p, v in zip(PCTS, q)}


def _summarize(final: np.ndarray, mdd: np.ndarray, invested: float, spec: SimulationSpec, s: StrategySpec,
               years: float) -> dict:
    gain = final - invested
    taxable = not (s.kind == "fixed_income" and s.rate_is_net)
    tax = spec.tax_rate * np.maximum(gain, 0) if taxable else np.zeros_like(final)
    net = final - tax
    p5 = np.percentile(net, 5)
    worst = net[net <= p5]
    out = {
        "strategy": s.name(), "kind": s.kind, "params": {k: v for k, v in asdict(s).items() if v is not None},
        "final_net": _pct(net), "mean_final_net": round(float(net.mean()), 2),
        "prob_gain": round(float(np.mean(net > invested)), 4),
        "prob_loss": round(float(np.mean(net < invested)), 4),
        "prob_loss_over_10pct": round(float(np.mean(net < 0.9 * invested)), 4),
        "prob_loss_over_20pct": round(float(np.mean(net < 0.8 * invested)), 4),
        "var95_loss": round(float(max(invested - p5, 0.0)), 2),
        "cvar95_loss": round(float(max(invested - worst.mean(), 0.0)), 2) if worst.size else None,
        "max_drawdown": {"p50": round(float(np.median(mdd)), 4), "p90": round(float(np.percentile(mdd, 90)), 4),
                         "p95": round(float(np.percentile(mdd, 95)), 4)},
        "multiple_net": {k: round(v / invested, 4) for k, v in _pct(net).items()},
    }
    if spec.monthly_contribution == 0 and years >= 1:
        out["annualized_net"] = {k: round((v / invested) ** (1 / years) - 1, 4) for k, v in _pct(net).items()}
    if spec.inflation is not None:
        defl = (1 + spec.inflation) ** years
        out["final_net_real"] = _pct(net / defl)
        out["prob_real_loss"] = round(float(np.mean(net / defl < invested)), 4)
    return out


def _drift_shift(gen: _Gen, target: float | None) -> float:
    if target is None:
        return 0.0
    mu_target = np.log1p(target) / 252 - 0.5 * gen.var_daily
    return float(mu_target - gen.mean_daily)


def _historical_context(mm: dict, T: int) -> dict | None:
    hs = (mm.get("horizon_stats") or {}).get("by_sessions") or {}
    if not hs:
        return None
    k = min(HORIZONS_STATS, key=lambda h: abs(h - T))
    row = hs.get(str(k))
    if not row:
        return None
    return {"sessions": k, "period": [mm["horizon_stats"]["start"], mm["horizon_stats"]["end"]], **row,
            "note": "Rentabilidad de precio (sin dividendos) en todas las ventanas históricas de esa duración; "
                    "las ventanas se solapan, así que hay pocas observaciones independientes en plazos largos."}


def simulate(spec: SimulationSpec, mm: dict | None = None, cfg: dict | None = None, n_paths: int = 0) -> dict:
    """Simula las estrategias sobre los mismos escenarios. Con `n_paths` > 0 añade una muestra aleatoria de
    trayectorias (valor de la cartera antes de impuestos en los puntos del abanico) y de valores finales netos,
    para dibujarlas; por defecto no se devuelven porque ocupan mucho."""
    from src.utils.config import get_config
    cfg = cfg or get_config().get("simulation", {})
    validate(spec, cfg)
    mm = load_market_model() if mm is None else mm
    T = max(1, int(round(spec.years * 252)))
    n = int(min(spec.n_sims, int(cfg.get("max_sims", 50_000)), max(500, MAX_CELLS // T)))
    rng = np.random.default_rng(spec.seed)
    gen = _make_gen(spec, mm, n, rng, cfg)
    fx = None
    if spec.currency == "EUR":
        fx = mm.get("fx_eurusd")
        if not fx:
            raise SimulationError("No hay parámetros de EUR/USD disponibles: simula en USD o indica que el "
                                  "resultado ignora el tipo de cambio")
    shift = _drift_shift(gen, spec.expected_price_return)
    npts = int(cfg.get("fan_points", 60))
    checkpoints = np.unique(np.linspace(0, T, min(npts, T + 1)).round().astype(int))
    res = _run(gen, n, T, spec, rng, fx, shift, checkpoints)
    years = T / 252
    strategies = [_summarize(res["final"][i], res["mdd"][i], res["invested"], spec, s, years)
                  for i, s in enumerate(spec.strategies)]
    fan = []
    for i, s in enumerate(spec.strategies):
        q = np.percentile(res["fan"][i], [5, 25, 50, 75, 95], axis=1)
        fan.append({"strategy": s.name(), "years": [round(t / 252, 4) for t in checkpoints],
                    **{f"p{p}": [round(float(v), 2) for v in q[j]] for j, p in enumerate((5, 25, 50, 75, 95))}})
    pairwise = []
    gain = res["final"] - res["invested"]
    nets = res["final"] - spec.tax_rate * np.maximum(gain, 0)
    for i, s in enumerate(spec.strategies):
        if s.kind == "fixed_income" and s.rate_is_net:
            nets[i] = res["final"][i]
    for i in range(len(spec.strategies)):
        for j in range(i + 1, len(spec.strategies)):
            d = nets[i] - nets[j]
            pairwise.append({"a": spec.strategies[i].name(), "b": spec.strategies[j].name(),
                             "prob_a_beats_b": round(float(np.mean(d > 0)), 4),
                             "median_difference": round(float(np.median(d)), 2)})
    out = {
        "inputs": {**{k: v for k, v in asdict(spec).items() if k != "strategies"}, "n_sims_used": n, "sessions": T},
        "invested_total": round(res["invested"], 2), "n_contributions": res["n_contributions"],
        "strategies": strategies, "pairwise": pairwise, "fan": fan,
        "historical_context": _historical_context(mm, T),
        "assumptions": assumptions(spec, mm, gen, shift),
        "market_model_as_of": mm.get("as_of_date"),
    }
    if n_paths > 0:
        pick = np.random.default_rng(spec.seed + 1).choice(n, size=min(int(n_paths), n), replace=False)
        sub = np.random.default_rng(spec.seed + 2).choice(n, size=min(n, MAX_FINAL_SAMPLES), replace=False)
        yrs = [round(t / 252, 4) for t in checkpoints]
        out["paths"] = [{"strategy": s.name(), "years": yrs, "values": np.round(res["fan"][i][:, pick].T, 2).tolist()}
                        for i, s in enumerate(spec.strategies)]
        out["final_samples"] = [{"strategy": s.name(), "values": np.round(nets[i][sub], 2).tolist()}
                                for i, s in enumerate(spec.strategies)]
    return out


def assumptions(spec: SimulationSpec, mm: dict, gen: _Gen, shift: float) -> list[str]:
    a = []
    g = mm.get("garch") or {}
    if spec.model == "garch_fhs":
        a.append(f"GJR-GARCH(1,1) con residuos históricos ({g.get('sample', ['?'])[0][:4]}-hoy), partiendo de la "
                 f"volatilidad prevista para la próxima sesión ({(g.get('vol_next_annualized') or 0) * 100:.1f} % anual) "
                 f"que revierte hacia la de largo plazo ({(g.get('vol_long_run_annualized') or 0) * 100:.1f} %). "
                 "La volatilidad simulada se limita a la máxima estimada en la muestra (octubre de 1987). Sus colas "
                 "son más gruesas que las observadas desde 1950: incluye, con probabilidad muy baja, caídas del orden "
                 "de la de 1929-1932.")
    elif spec.model == "bootstrap":
        a.append(f"Bootstrap estacionario por bloques (media {20} sesiones) de las rentabilidades diarias desde "
                 f"{spec.bootstrap_start[:4]}: repite el pasado en orden aleatorio por tramos.")
    elif spec.model == "student_t":
        a.append("Rentabilidades diarias independientes con colas gruesas (t de Student); no reproduce las rachas de "
                 "volatilidad, así que tiende a subestimar las caídas prolongadas.")
    else:
        a.append("Dos regímenes de Markov (calma / turbulencia) estimados desde 1990, partiendo de la probabilidad "
                 "actual de cada régimen.")
    if shift:
        a.append(f"Deriva sustituida: rentabilidad de precio esperada del {spec.expected_price_return * 100:.1f} % anual "
                 "(supuesto del usuario, no estimación del modelo).")
    else:
        a.append(f"Deriva = media histórica de la rentabilidad logarítmica diaria ({gen.mean_daily * 252 * 100:.1f} % "
                 "anual de precio, sin dividendos). Es el supuesto que más pesa a largo plazo.")
    a.append(f"Dividendos: {spec.dividend_yield * 100:.2f} % anual reinvertido." if spec.dividend_yield
             else "Sin dividendos: rentabilidad solo de precio (infravalora el resultado de largo plazo).")
    a.append(f"Costes: comisión anual {spec.ter * 100:.2f} %, coste por compra {spec.purchase_cost * 100:.2f} %."
             if spec.ter or spec.purchase_cost else "Sin comisiones ni costes de compra.")
    a.append(f"Liquidez no invertida al {spec.cash_rate * 100:.2f} % anual efectivo, constante." if spec.cash_rate
             else "La liquidez no invertida no rinde (0 %).")
    a.append(f"Impuestos: {spec.tax_rate * 100:.1f} % sobre la ganancia al final (tipo único simplificado)."
             if spec.tax_rate else "Sin impuestos: cifras brutas.")
    a.append(f"Inflación: {spec.inflation * 100:.1f} % anual constante para las cifras reales."
             if spec.inflation is not None else "Sin ajuste por inflación: cifras nominales.")
    if spec.currency == "EUR":
        fx = mm.get("fx_eurusd") or {}
        a.append(f"Inversor en euros sin cobertura: EUR/USD con volatilidad {fx.get('vol_annualized', 0) * 100:.1f} % "
                 f"y correlación {fx.get('corr_with_spx_daily', 0):.2f} con el S&P 500 (desde 1999), sin tendencia.")
    else:
        a.append("Cifras en dólares (sin efecto del tipo de cambio).")
    if spec.initial_shock is not None:
        a.append(f"Estrés: caída inmediata del {-spec.initial_shock * 100:.0f} % justo después de la inversión inicial.")
    a.append("No incluye cambios de régimen fiscal, de tipos de interés ni acontecimientos sin precedentes en la "
             "muestra; los percentiles describen el modelo, no garantizan resultados.")
    return a


# --------------------------------------------------------------------------------------------- estrés
def episode_profile(depth: float, sessions_down: int, sessions_recovery: int | None, T: int,
                    drift_daily: float) -> np.ndarray:
    """Trayectoria estilizada: caída log-lineal hasta el mínimo y recuperación log-lineal hasta el máximo previo."""
    down = max(int(sessions_down), 1)
    path = [np.log1p(-depth) / down] * down
    if sessions_recovery:
        path += [-np.log1p(-depth) / int(sessions_recovery)] * int(sessions_recovery)
    else:
        path += [0.0] * max(T - down, 0)
    if len(path) < T:
        path += [drift_daily] * (T - len(path))
    return np.asarray(path[:T])


def stress_test(spec: SimulationSpec, scenarios: list[dict] | None = None, mm: dict | None = None) -> dict:
    """Escenarios deterministas: episodios históricos (estilizados) o una caída definida por el usuario."""
    from src.utils.config import get_config
    validate(spec, get_config().get("simulation", {}))
    mm = load_market_model() if mm is None else mm
    T = max(1, int(round(spec.years * 252)))
    drift = float((mm.get("garch") or {}).get("mu_sim", 0.0))
    eps = mm.get("drawdown_episodes") or []
    if not scenarios:
        scenarios = [{"episode": e["peak_date"][:4]} for e in eps if e["depth"] >= 0.30][-4:]
    out = []
    for sc in scenarios:
        if "episode" in sc:
            e = next((x for x in eps if x["peak_date"].startswith(str(sc["episode"]))), None)
            if e is None:
                out.append({"scenario": str(sc["episode"]), "error": "Episodio no encontrado"})
                continue
            label = (f"Crisis con máximo en {e['peak_date']}: caída del {e['depth'] * 100:.0f} % en "
                     f"{e['sessions_to_trough']} sesiones y recuperación en {e['sessions_trough_to_recovery']} más")
            path = episode_profile(e["depth"], e["sessions_to_trough"], e["sessions_trough_to_recovery"], T, drift)
        else:
            depth = float(sc.get("drop", -0.3))
            if not -0.95 <= depth < 0:
                out.append({"scenario": str(sc), "error": "drop debe estar entre -0.95 y 0"})
                continue
            md, mr = float(sc.get("months_down", 6)), sc.get("months_recovery")
            rec = None if mr is None else int(round(float(mr) * SESSIONS_PER_MONTH))
            label = (f"Caída del {-depth * 100:.0f} % en {md:g} meses" +
                     (f" y recuperación en {float(mr):g} meses" if mr is not None else " sin recuperación"))
            path = episode_profile(-depth, int(round(md * SESSIONS_PER_MONTH)), rec, T, drift)
        sspec = SimulationSpec(**{**asdict(spec), "strategies": spec.strategies, "initial_shock": None,
                                  "currency": "USD"})
        res = _run(_Path(path), 1, T, sspec, np.random.default_rng(0), None, 0.0, np.array([0, T]))
        rows = []
        for i, s in enumerate(spec.strategies):
            f = float(res["final"][i][0])
            gain = f - res["invested"]
            taxable = not (s.kind == "fixed_income" and s.rate_is_net)
            net = f - (spec.tax_rate * max(gain, 0) if taxable else 0)
            rows.append({"strategy": s.name(), "final_net": round(net, 2),
                         "return_net": round(net / res["invested"] - 1, 4),
                         "max_drawdown": round(float(res["mdd"][i][0]), 4)})
        out.append({"scenario": label, "invested_total": round(res["invested"], 2), "results": rows})
    return {"horizon_years": round(T / 252, 2), "scenarios": out,
            "assumptions": ["Trayectorias estilizadas y deterministas: la inversión empieza en el máximo previo a la "
                            "crisis (peor momento posible), el índice cae de forma regular hasta el mínimo histórico "
                            "del episodio y se recupera de forma regular en el tiempo que tardó entonces; después crece "
                            "a la media histórica. Las crisis reales tuvieron rebotes y recaídas intermedios.",
                            "Fechas y profundidades calculadas con el cierre del S&P 500 (precio, sin dividendos)."]}
