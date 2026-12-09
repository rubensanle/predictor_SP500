"""Simulador Monte Carlo de inversión en el S&P 500 (cálculos en src/simulation; aquí solo se dibujan)."""
from __future__ import annotations

import json
from dataclasses import asdict

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import components as ui

STRATEGY_TXT = {"lump_sum": "Invertir todo hoy", "dca": "Por tramos (DCA)", "wait": "Esperar y después invertir",
                "cash": "Mantener liquidez", "split": "Cartera mixta (S&P 500 + renta fija)",
                "fixed_income": "Renta fija / depósito"}
MODEL_TXT = {"garch_fhs": "GARCH con la volatilidad actual (recomendado)",
             "bootstrap": "Bootstrap histórico por bloques", "student_t": "Rentabilidades t de Student independientes",
             "regimes": "Regímenes calma / turbulencia"}
QUICK = {"lump_sum": "Invertir todo hoy", "dca": "En 12 tramos mensuales", "wait": "Esperar 6 meses",
         "split": "Cartera 60 % S&P 500 / 40 % renta fija"}


def _sym(cur: str) -> str:
    return "€" if cur == "EUR" else "$"


def money(x, cur: str, nd: int = 0) -> str:
    return f"{ui.num(x, nd)} {_sym(cur)}"


@st.cache_data(ttl=3600, show_spinner=False)
def market_defaults() -> dict:
    from src.simulation.engine import available_models
    from src.simulation.market_model import load_market_model
    mm = load_market_model() or {}
    dy = (mm.get("dividend_yield") or {}).get("trailing_12m")
    cash = (mm.get("cash_rate_usd") or {}).get("annual_pct")
    return {"dividend_yield": dy, "cash_rate": cash / 100 if cash is not None else None, "as_of": mm.get("as_of_date"),
            "models": available_models(mm) if mm else {}}


@st.cache_data(max_entries=24, show_spinner=False)
def _simulate(spec_json: str, n_paths: int) -> dict:
    from src.simulation.engine import SimulationSpec, StrategySpec, simulate
    d = json.loads(spec_json)
    strategies = [StrategySpec(**s) for s in d.pop("strategies")]
    return simulate(SimulationSpec(strategies=strategies, **d), n_paths=n_paths)


def run(spec, n_paths: int = 0) -> dict:
    return _simulate(json.dumps(asdict(spec), sort_keys=True), n_paths)


def _strategy(kind: str, tranches: int = 12, every: float = 1.0, wait_m: float = 6.0, weight: float = 0.6,
              fi_rate: float = 0.025):
    from src.simulation.engine import StrategySpec
    if kind == "dca":
        return StrategySpec("dca", tranches=int(tranches), every_months=float(every))
    if kind == "wait":
        return StrategySpec("wait", wait_months=float(wait_m))
    if kind == "split":
        return StrategySpec("split", equity_weight=float(weight), rate_annual=float(fi_rate))
    if kind == "fixed_income":
        return StrategySpec("fixed_income", rate_annual=float(fi_rate))
    return StrategySpec(kind)


# ---------------------------------------------------------------------------------------------- simulador rápido
def quick_simulator() -> None:
    """Tarjeta «¿Qué pasaría si…?» del inicio: 3 000 escenarios con los supuestos por defecto, en euros."""
    from src.simulation.engine import SimulationError, SimulationSpec
    d = market_defaults()
    st.markdown('<div class="sp-section">Simulador rápido<small>¿Qué pasaría si invierto hoy en el S&P 500?</small>'
                '</div>', unsafe_allow_html=True)
    if not d.get("as_of"):
        st.info("El modelo de mercado del simulador no está disponible.")
        return
    c1, c2 = st.columns(2)
    amount = c1.number_input("Capital inicial (€)", min_value=100.0, max_value=1e8, value=10000.0, step=1000.0,
                             key="q_amount")
    years = c2.selectbox("Horizonte", [1, 3, 5, 10, 20], index=2, format_func=lambda y: f"{y} año" + ("s" * (y > 1)),
                         key="q_years")
    kind = st.selectbox("Estrategia", list(QUICK), format_func=QUICK.get, key="q_kind")
    spec = SimulationSpec(amount=float(amount), years=float(years), strategies=[_strategy(kind)], n_sims=3000,
                          currency="EUR", dividend_yield=d.get("dividend_yield") or 0.0, ter=0.0007,
                          cash_rate=d.get("cash_rate") or 0.0)
    try:
        with st.spinner("Simulando…"):
            res = run(spec)
    except SimulationError as exc:
        st.error(str(exc))
        return
    s = res["strategies"][0]
    inv = res["invested_total"]
    rows = []
    for key, name, dot in (("p90", "Optimista (P90)", ui.UP), ("p50", "Central (mediana)", ui.ACCENT),
                           ("p10", "Pesimista (P10)", ui.DOWN)):
        v = s["final_net"][key]
        g = v - inv
        rows.append(f'<div class="sp-row"><span class="sp-lbl"><span class="sp-dot" style="color:{dot}"></span>{name}'
                    f'</span><span class="sp-mid">{ui.pct(v / inv - 1, 1, True)}</span>'
                    f'<span class="sp-val {ui.signed_cls(g)}">{"+" if g > 0 else ""}{money(g, "EUR")}</span></div>')
    st.markdown(f'<div style="margin-top:.4rem">{"".join(rows)}</div>'
                f'<div class="sp-note" style="margin-top:.5rem">Probabilidad de acabar con pérdidas: '
                f'<b>{ui.pct(s["prob_loss"], 0)}</b> · 3.000 escenarios en euros (con el riesgo de cambio EUR/USD), '
                f'dividendos reinvertidos y comisión del 0,07 %. No es una predicción.</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------------------------- gráficos Monte Carlo
def _invested_curve(res: dict, years: list[float]) -> list[float]:
    m = res["inputs"].get("monthly_contribution") or 0.0
    a = res["inputs"]["amount"]
    T = res["inputs"]["sessions"]
    return [a + m * len([k for k in range(21, T, 21) if k <= round(y * 252)]) for y in years]


def paths_chart(res: dict, strategy: str) -> go.Figure:
    cur = res["inputs"]["currency"]
    sym = _sym(cur)
    fan = next(f for f in res["fan"] if f["strategy"] == strategy)
    paths = next((p for p in res.get("paths", []) if p["strategy"] == strategy), None)
    x = fan["years"]
    inv_curve = _invested_curve(res, x)
    fig = go.Figure()
    if paths:
        win_x, win_y, loss_x, loss_y = [], [], [], []
        for vals in paths["values"]:
            gx, gy = (win_x, win_y) if vals[-1] >= inv_curve[-1] else (loss_x, loss_y)
            gx.extend(paths["years"] + [None])
            gy.extend(vals + [None])
        n_win = sum(v[-1] >= inv_curve[-1] for v in paths["values"])
        for xs, ys, col, name in ((win_x, win_y, "rgba(34,197,94,0.22)", f"Trayectorias que acaban ganando ({n_win})"),
                                  (loss_x, loss_y, "rgba(240,80,95,0.30)",
                                   f"Trayectorias que acaban perdiendo ({len(paths['values']) - n_win})")):
            if xs:
                fig.add_trace(go.Scattergl(x=xs, y=ys, mode="lines", line=dict(color=col, width=1), name=name,
                                           hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x + x[::-1], y=fan["p95"] + fan["p5"][::-1], fill="toself", line=dict(width=0),
                             fillcolor="rgba(51,140,237,0.10)", hoverinfo="skip", name="90 % de los escenarios"))
    fig.add_trace(go.Scatter(x=x + x[::-1], y=fan["p75"] + fan["p25"][::-1], fill="toself", line=dict(width=0),
                             fillcolor="rgba(51,140,237,0.20)", hoverinfo="skip", name="50 % central"))
    for key, name, dash in (("p95", "P95", "dot"), ("p5", "P5", "dot")):
        fig.add_trace(go.Scatter(x=x, y=fan[key], mode="lines", line=dict(color="rgba(124,196,255,.65)", width=1,
                                                                          dash=dash), name=name, showlegend=False,
                                 hovertemplate=f"{name} año %{{x:.1f}}: %{{y:,.0f}} {sym}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=fan["p50"], mode="lines", name="Mediana", line=dict(color="#ffffff", width=3),
                             hovertemplate=f"Mediana año %{{x:.1f}}: %{{y:,.0f}} {sym}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=inv_curve, mode="lines", name="Capital aportado",
                             line=dict(color="#d28e05", width=1.6, dash="dash"),
                             hovertemplate=f"Aportado: %{{y:,.0f}} {sym}<extra></extra>"))
    ui.style(fig, height=440)
    hi = float(np.percentile(fan["p95"], 100)) * 1.08
    if paths:
        top = sorted(v[-1] for v in paths["values"])
        hi = max(hi, top[int(0.97 * (len(top) - 1))] * 1.05)
    fig.update_layout(hovermode="x unified", xaxis_title="Años", yaxis=dict(title=f"Valor de la cartera ({sym})",
                                                                          tickformat=",.0f", range=[0, hi]),
                      legend=dict(y=-0.16, yanchor="top"), margin=dict(b=10))
    return fig


def histogram_chart(res: dict, strategy: str) -> go.Figure:
    cur = res["inputs"]["currency"]
    sym = _sym(cur)
    inv = res["invested_total"]
    vals = np.asarray(next(f for f in res["final_samples"] if f["strategy"] == strategy)["values"])
    s = next(x for x in res["strategies"] if x["strategy"] == strategy)
    lo, hi = np.percentile(vals, [0.5, 99.5])
    vals = vals[(vals >= lo) & (vals <= hi)]
    size = (hi - lo) / 60 if hi > lo else 1.0
    fig = go.Figure()
    for mask, col, name in ((vals < inv, "rgba(240,80,95,.85)", "Acaba con pérdidas"),
                            (vals >= inv, "rgba(34,197,94,.8)", "Acaba con ganancias")):
        if mask.any():
            fig.add_trace(go.Histogram(x=vals[mask], xbins=dict(start=lo, end=hi, size=size), marker=dict(
                color=col, line=dict(color="#070d1a", width=1)), name=name,
                hovertemplate=f"%{{x:,.0f}} {sym}: %{{y}} escenarios<extra></extra>"))
    for key, name in (("p5", "P5"), ("p50", "Mediana"), ("p95", "P95")):
        v = s["final_net"][key]
        fig.add_vline(x=v, line=dict(color="#ffffff" if key == "p50" else "rgba(124,196,255,.8)", width=1.5,
                                     dash="solid" if key == "p50" else "dot"))
        fig.add_annotation(x=v, y=1, yref="paper", yanchor="bottom", text=f"{name}<br>{money(v, cur)}",
                           showarrow=False, font=dict(size=11, color=ui.TEXT))
    ui.style(fig, height=330)
    fig.update_layout(barmode="overlay", bargap=0.04, margin=dict(t=48), xaxis=dict(title=f"Valor final neto ({sym})",
                                                                                    tickformat=",.0f"),
                      yaxis_title="Escenarios", legend=dict(y=-0.28, yanchor="top"))
    return fig


def medians_chart(res: dict) -> go.Figure:
    sym = _sym(res["inputs"]["currency"])
    fig = go.Figure()
    for i, f in enumerate(res["fan"]):
        col = ui.SERIES[i % len(ui.SERIES)]
        fig.add_trace(go.Scatter(x=f["years"], y=f["p50"], mode="lines", name=f["strategy"],
                                 line=dict(color=col, width=2.4),
                                 hovertemplate=f"{f['strategy']}<br>Año %{{x:.1f}}: %{{y:,.0f}} {sym}<extra></extra>"))
    ui.style(fig, height=320)
    fig.update_layout(hovermode="x unified", xaxis_title="Años", yaxis=dict(title=f"Mediana ({sym})",
                                                                          tickformat=",.0f"))
    return fig


# ---------------------------------------------------------------------------------------------- página
def _kpi(label: str, value: str, sub: str = "", cls: str = "") -> str:
    return (f'<div class="sp-card sp-mini"><div class="sp-kicker"><small>{label}</small></div>'
            f'<div class="sp-big {cls}">{value}</div><div class="sp-sub">{sub}</div></div>')


def _params(d: dict) -> tuple:
    from src.simulation.engine import SimulationSpec
    models = [m for m, ok in d["models"].items() if ok] or ["garch_fhs"]
    models = sorted(models, key=lambda m: list(MODEL_TXT).index(m) if m in MODEL_TXT else 9)
    with st.form("mc_form", border=False):
        st.markdown('<div class="sp-section">Parámetros</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        amount = c1.number_input("Capital inicial", min_value=100.0, max_value=1e9, value=10000.0, step=1000.0)
        monthly = c2.number_input("Aportación mensual", min_value=0.0, max_value=1e7, value=0.0, step=100.0)
        years = st.slider("Horizonte (años)", 1, 30, 10)
        currency = st.segmented_control("Divisa del inversor", ["EUR", "USD"], default="EUR", required=True,
                                        help="En euros se incluye el riesgo de tipo de cambio EUR/USD (sin cobertura)")
        kinds = st.multiselect("Estrategias a comparar", list(STRATEGY_TXT), default=["lump_sum", "dca"],
                               format_func=STRATEGY_TXT.get, max_selections=6)
        c3, c4 = st.columns(2)
        n_sims = c3.select_slider("Escenarios", [1000, 2000, 5000, 10000, 20000], value=5000)
        n_paths = c4.select_slider("Trayectorias dibujadas", [50, 100, 150, 200, 300], value=150)
        with st.expander("Opciones de las estrategias"):
            e1, e2 = st.columns(2)
            tranches = e1.number_input("Tramos (DCA)", min_value=2, max_value=120, value=12)
            every = e2.number_input("Cada (meses, DCA)", min_value=0.5, max_value=24.0, value=1.0, step=0.5)
            wait_m = e1.number_input("Meses de espera", min_value=0.0, max_value=120.0, value=6.0, step=1.0)
            fi_rate = e2.number_input("TAE renta fija (%)", min_value=-5.0, max_value=30.0, value=2.5, step=0.1)
            weight = st.slider("% S&P 500 en la cartera mixta", 0, 100, 60, step=5)
        with st.expander("Costes, impuestos e inflación"):
            f1, f2 = st.columns(2)
            div = f1.number_input("Dividendo anual (%)", min_value=0.0, max_value=15.0,
                                  value=round(100 * (d.get("dividend_yield") or 0.0), 2), step=0.1,
                                  help=f"Estimación actual del S&P 500 a {d['as_of']}; 0 = solo precio")
            ter = f2.number_input("Comisión del fondo (%)", min_value=0.0, max_value=5.0, value=0.07, step=0.01)
            cash = f1.number_input("Liquidez (%)", min_value=-5.0, max_value=30.0,
                                   value=round(100 * (d.get("cash_rate") or 0.0), 2), step=0.1,
                                   help="Remuneración del dinero aún no invertido. Por defecto, la letra del Tesoro de "
                                        "EE. UU. a 3 meses; si inviertes en euros, usa lo que te paga tu cuenta")
            infl = f2.number_input("Inflación anual (%)", min_value=-10.0, max_value=50.0, value=2.0, step=0.1)
            tax = f1.number_input("Impuesto sobre la ganancia (%)", min_value=0.0, max_value=60.0, value=0.0,
                                  step=1.0, help="Simplificación: un tipo único sobre la ganancia final")
            model = st.selectbox("Modelo de escenarios", models, format_func=MODEL_TXT.get)
        go_btn = st.form_submit_button("▶  Lanzar simulación", type="primary", width="stretch")
    strategies = [_strategy(k, tranches, every, wait_m, weight / 100, fi_rate / 100) for k in kinds] or \
        [_strategy("lump_sum")]
    spec = SimulationSpec(amount=float(amount), years=float(years), strategies=strategies, model=model,
                          n_sims=int(n_sims), monthly_contribution=float(monthly), dividend_yield=div / 100,
                          ter=ter / 100, cash_rate=cash / 100, inflation=infl / 100, tax_rate=tax / 100,
                          currency=currency or "EUR")
    return spec, int(n_paths), go_btn


def simulator_page() -> None:
    from src.simulation.engine import SimulationError, stress_test
    d = market_defaults()
    ui.hero("Simulación Monte Carlo", "Simulador de inversión",
            "Genera miles de trayectorias posibles del S&P 500 con su volatilidad actual y compara estrategias sobre "
            "los <b>mismos escenarios</b>. Describe lo que podría pasar con los supuestos elegidos; no es una "
            "predicción.",
            f'<span class="sp-pill">Modelo de mercado a {ui.esc(d.get("as_of") or "—")}</span>'
            '<span class="sp-pill">Sin coste ni registro</span>')
    if not d.get("as_of"):
        st.warning("El modelo de mercado todavía no está disponible (falta reports/assistant/market_model.json).")
        return
    left, right = st.columns([1, 2.35], gap="medium")
    with left:
        with st.container(key="card_mc_params"):
            spec, n_paths, go_btn = _params(d)
    if go_btn or "mc_res" not in st.session_state:
        try:
            with st.spinner("Simulando escenarios…"):
                st.session_state["mc_res"] = run(spec, n_paths=n_paths)
                st.session_state["mc_spec"] = spec
                st.session_state.pop("mc_stress", None)
        except SimulationError as exc:
            st.error(str(exc))
    res = st.session_state.get("mc_res")
    if not res:
        return
    cur = res["inputs"]["currency"]
    inv = res["invested_total"]
    with right:
        names = [s["strategy"] for s in res["strategies"]]
        focus = names[0]
        if len(names) > 1:
            focus = st.segmented_control("Estrategia mostrada", names, default=names[0], required=True,
                                         key="mc_focus") or names[0]
        s = next(x for x in res["strategies"] if x["strategy"] == focus)
        f = s["final_net"]
        k = st.columns(5)
        k[0].markdown(_kpi("Valor final mediano", money(f["p50"], cur), f"{ui.pct(f['p50'] / inv - 1, 0, True)} sobre "
                           f"{money(inv, cur)}", ui.signed_cls(f["p50"] - inv)), unsafe_allow_html=True)
        k[1].markdown(_kpi("Probabilidad de ganar", ui.pct(s["prob_gain"], 0),
                           f"Pérdida > 20 %: {ui.pct(s['prob_loss_over_20pct'], 0)}"), unsafe_allow_html=True)
        k[2].markdown(_kpi("Escenario pesimista", money(f["p5"], cur), "Solo un 5 % acaba por debajo",
                           ui.signed_cls(f["p5"] - inv)), unsafe_allow_html=True)
        k[3].markdown(_kpi("Escenario optimista", money(f["p95"], cur), "Solo un 5 % acaba por encima",
                           ui.signed_cls(f["p95"] - inv)), unsafe_allow_html=True)
        k[4].markdown(_kpi("Caída máxima típica", ui.pct(-s["max_drawdown"]["p50"], 0),
                           f"En 1 de cada 10: {ui.pct(-s['max_drawdown']['p90'], 0)}", "sp-down"),
                      unsafe_allow_html=True)
        with st.container(key="card_mc_paths"):
            ui.section(f"Trayectorias simuladas · {focus}",
                       f"{ui.num(res['inputs']['n_sims_used'], 0)} escenarios; se dibujan "
                       f"{len((res.get('paths') or [{}])[0].get('values', []))} al azar. Banda: 50 % y 90 % centrales.")
            ui.plot(paths_chart(res, focus), key="mc_paths")
    c1, c2 = st.columns([1.35, 1], gap="medium")
    with c1:
        with st.container(key="card_mc_hist"):
            ui.section("Distribución del valor final", "Neto de costes e impuestos indicados")
            ui.plot(histogram_chart(res, focus), key="mc_hist")
    with c2:
        with st.container(key="card_mc_cmp"):
            if len(names) > 1:
                ui.section("Comparación de estrategias", "Mediana de cada estrategia en los mismos escenarios")
                ui.plot(medians_chart(res), key="mc_medians")
                for p in res.get("pairwise", []):
                    st.markdown(f'<div class="sp-row"><span class="sp-lbl">«{ui.esc(p["a"])}» acaba mejor que '
                                f'«{ui.esc(p["b"])}»</span><span class="sp-val">{ui.pct(p["prob_a_beats_b"], 0)}'
                                f'</span></div>', unsafe_allow_html=True)
            else:
                ui.section("Resumen del escenario")
                rows = [("P10", money(f["p10"], cur)), ("P25", money(f["p25"], cur)), ("Mediana", money(f["p50"], cur)),
                        ("P75", money(f["p75"], cur)), ("P90", money(f["p90"], cur)),
                        ("VaR 95 % (pérdida)", money(s["var95_loss"], cur))]
                if s.get("annualized_net"):
                    rows.append(("Rentabilidad anual mediana", ui.pct(s["annualized_net"]["p50"], 1, True)))
                st.markdown("".join(f'<div class="sp-row"><span class="sp-lbl">{a}</span><span class="sp-val">{b}'
                                    f'</span></div>' for a, b in rows), unsafe_allow_html=True)
    with st.expander("Tabla completa por estrategia"):
        st.dataframe(strategies_table(res), hide_index=True, width="stretch")
    hc = res.get("historical_context")
    if hc and hc.get("pct"):
        p = hc["pct"]
        st.caption(f"Contexto histórico del S&P 500 (solo precio, {hc['period'][0][:4]}–{hc['period'][1][:4]}): en "
                   f"ventanas de {hc['sessions']} sesiones el índice varió una mediana de "
                   f"{ui.pct(p.get('p50'), sign=True)} (P5 {ui.pct(p.get('p5'), sign=True)}, P95 "
                   f"{ui.pct(p.get('p95'), sign=True)}) y acabó en pérdida el {ui.pct(hc.get('prob_loss'))} de las "
                   f"veces. Las ventanas se solapan: hay ≈ {ui.num(hc.get('n_eff'), 1)} observaciones independientes.")
    with st.expander("Supuestos de la simulación"):
        st.markdown("\n".join(f"- {a.replace('$', chr(92) + '$')}" for a in res.get("assumptions", [])))
        st.caption("Una simulación describe escenarios posibles con estos supuestos; no es una predicción.")
    with st.expander("Escenarios de estrés: ¿y si invierto justo antes de una gran crisis?"):
        if st.button("Calcular con las crisis históricas de más del 30 %", key="stress_btn"):
            try:
                st.session_state["mc_stress"] = stress_test(st.session_state["mc_spec"])
            except SimulationError as exc:
                st.error(str(exc))
        if st.session_state.get("mc_stress"):
            render_stress(st.session_state["mc_stress"])
    with st.expander("Calculadora de renta fija y depósitos (TAE, TIN, bruto y neto)"):
        fixed_income_calculator()


def strategies_table(res: dict) -> pd.DataFrame:
    cur = res["inputs"]["currency"]
    rows = []
    for s in res.get("strategies", []):
        f = s["final_net"]
        row = {"Estrategia": s["strategy"]}
        for p in (5, 10, 25, 50, 75, 90, 95):
            row[f"P{p}"] = money(f[f"p{p}"], cur)
        row["Prob. ganar"] = ui.pct(s["prob_gain"])
        row["Prob. perder"] = ui.pct(s["prob_loss"])
        row["VaR 95 %"] = money(s["var95_loss"], cur)
        row["CVaR 95 %"] = money(s["cvar95_loss"], cur) if s.get("cvar95_loss") is not None else "—"
        row["Caída máx. (mediana)"] = ui.pct(s["max_drawdown"]["p50"])
        if s.get("annualized_net"):
            row["Rent. anual (mediana)"] = ui.pct(s["annualized_net"]["p50"], sign=True)
        if s.get("final_net_real"):
            row["Mediana real"] = money(s["final_net_real"]["p50"], cur)
        rows.append(row)
    return pd.DataFrame(rows)


def render_stress(res: dict) -> None:
    rows = []
    for sc in res.get("scenarios", []):
        if sc.get("error"):
            rows.append({"Escenario": sc["scenario"], "Estrategia": "—", "Valor final": sc["error"]})
            continue
        for r in sc["results"]:
            rows.append({"Escenario": sc["scenario"], "Estrategia": r["strategy"],
                         "Valor final": ui.num(r["final_net"], 0), "Rentabilidad": ui.pct(r["return_net"], sign=True),
                         "Caída máxima": ui.pct(r["max_drawdown"])})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    for a in res.get("assumptions", []):
        st.caption(a)


def fixed_income_calculator() -> None:
    from src.simulation.fixed_income import FixedIncomeSpec, evaluate
    c1, c2, c3, c4 = st.columns(4)
    amount = c1.number_input("Importe", min_value=1.0, value=10000.0, step=500.0, key="fi_amount")
    rate = c2.number_input("Tipo (%)", value=3.0, step=0.05, key="fi_rate")
    basis = c3.selectbox("El tipo es…", ["tae", "tin", "periodo", "desconocida"], key="fi_basis",
                         format_func={"tae": "TAE (efectivo anual)", "tin": "TIN (nominal anual)",
                                      "periodo": "Del periodo completo", "desconocida": "No lo sé"}.get)
    months = c4.number_input("Plazo (meses)", min_value=1.0, max_value=600.0, value=12.0, step=1.0, key="fi_m")
    d1, d2, d3, d4 = st.columns(4)
    comp = d1.selectbox("Capitalización (TIN)", [0, 1, 2, 4, 12, 365], key="fi_comp",
                        format_func={0: "Al vencimiento", 1: "Anual", 2: "Semestral", 4: "Trimestral",
                                     12: "Mensual", 365: "Diaria"}.get)
    net = d2.checkbox("El tipo ya es neto de impuestos", key="fi_net")
    tax = d3.number_input("Impuesto (%)", min_value=0.0, max_value=60.0, value=19.0, step=1.0, key="fi_tax")
    infl = d4.number_input("Inflación anual (%)", value=2.0, step=0.1, key="fi_infl")
    try:
        r = evaluate(FixedIncomeSpec(amount=amount, rate=rate / 100, basis=basis, months=months,
                                     compounding_per_year=int(comp), rate_is_net=net, tax_rate=tax / 100,
                                     inflation_annual=infl / 100))
    except ValueError as exc:
        st.error(str(exc))
        return
    readings = r["readings"] if r.get("ambiguous") else {basis: r["result"]}
    rows = [{"Lectura del tipo": {"tae": "TAE", "tin": "TIN", "periodo": "Del periodo"}.get(k, k),
             "Valor final neto": ui.num(v["final_net"], 2), "Intereses brutos": ui.num(v["interest_gross"], 2),
             "Impuestos": ui.num(v["tax"], 2), "TAE neta": ui.pct(v.get("tae_net"), 2),
             "Valor real (hoy)": ui.num(v.get("final_net_real"), 2) if v.get("final_net_real") else "—"}
            for k, v in readings.items()]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    for n in r.get("notes", []) or []:
        st.caption(n)
