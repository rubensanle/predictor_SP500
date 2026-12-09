"""Componentes visuales, estilo oscuro y utilidades de formato de la aplicación."""
from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Paleta (validada contra la superficie de las tarjetas, #0f1729). Subida/bajada siempre van con ▲/▼ y texto.
UP = "#22c55e"
DOWN = "#f0505f"
NEUTRAL = "#8b9bb4"
ACCENT = "#338ced"
TEXT = "#e6edf7"
MUTED = "#8b9bb4"
GRID = "rgba(139,155,180,0.14)"
REAL = "#eb6263"          # rojo del valor real en el gráfico predicho vs. real
FORECAST = "#22c55e"      # verde de la previsión hacia delante
SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#9887ef"]

CSS = """
<style>
:root {--sp-card:#0f1729; --sp-border:rgba(77,128,214,.22); --sp-text:#e6edf7; --sp-muted:#8b9bb4;
       --sp-blue:#338ced; --sp-up:#22c55e; --sp-down:#f0505f;}
.stApp {background: radial-gradient(1100px 520px at 85% -8%, rgba(51,140,237,.16), transparent 60%),
                    radial-gradient(800px 480px at -10% 105%, rgba(34,197,94,.06), transparent 60%), #070d1a;}
header[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1340px;}
h1, h2, h3, h4, h5 {letter-spacing: -.01em;}

/* ---------- barra lateral */
section[data-testid="stSidebar"] {border-right: 1px solid #1a2742;}
.sp-brand {display:flex; align-items:center; gap:.7rem; padding:.2rem 0 1.1rem 0; margin-bottom:.6rem;
           border-bottom:1px solid #1a2742;}
.sp-brand-logo {width:44px; height:44px; border-radius:12px; display:flex; align-items:flex-end; justify-content:center;
                gap:4px; padding:9px; background:linear-gradient(160deg,#173363,#0d1a33);
                box-shadow:0 0 18px rgba(51,140,237,.35);}
.sp-brand-logo span {width:5px; border-radius:2px; background:linear-gradient(180deg,#7cc4ff,#338ced);}
.sp-brand-name {font-weight:800; font-size:1.15rem; line-height:1.1; color:#fff;}
.sp-brand-tag {font-size:.74rem; color:var(--sp-muted); margin-top:.15rem;}
section[data-testid="stSidebar"] div[role="radiogroup"] {gap:.15rem;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label {width:100%; padding:.62rem .8rem; margin:0;
    border-radius:10px; border-left:3px solid transparent; transition:background .15s ease;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {background:rgba(51,140,237,.08);}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div > div:first-child:not([data-testid="stMarkdownContainer"]) {display:none;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label[data-selected="true"] {
    background:linear-gradient(90deg, rgba(51,140,237,.28), rgba(51,140,237,.04)); border-left-color:var(--sp-blue);}
section[data-testid="stSidebar"] div[role="radiogroup"] > label p {font-size:.95rem; font-weight:500;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label[data-selected="true"] p {color:#fff; font-weight:600;}
.sp-side-card {border:1px solid #1e2c4a; border-radius:12px; padding:.75rem .85rem; margin-top:1.2rem;
               background:rgba(17,27,49,.7); font-size:.8rem; color:var(--sp-muted);}
.sp-side-card b {color:var(--sp-text);}
.sp-dot {display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:.4rem;
         box-shadow:0 0 8px currentColor; background:currentColor;}

/* ---------- cabecera */
.sp-hero {position:relative; overflow:hidden; display:flex; flex-wrap:wrap; justify-content:space-between;
          align-items:center; gap:1rem;
          border:1px solid var(--sp-border); border-radius:18px; padding:1.4rem 1.6rem; margin-bottom:1.1rem;
          background:linear-gradient(115deg, #0f2147 0%, #0b1730 55%, #08142b 100%);
          box-shadow:0 10px 40px rgba(0,0,0,.35), inset 0 0 60px rgba(51,140,237,.08);}
.sp-hero::after {content:""; position:absolute; right:-80px; top:-80px; width:360px; height:360px; border-radius:50%;
                 background:radial-gradient(circle, rgba(51,140,237,.22), transparent 65%); pointer-events:none;}
.sp-hero-kicker {font-size:.78rem; letter-spacing:.08em; text-transform:uppercase; color:#7cc4ff; font-weight:600;}
.sp-hero-title {font-size:1.85rem; font-weight:800; color:#fff; margin:.25rem 0 .35rem 0; line-height:1.15;}
.sp-hero-sub {color:#b6c3d8; font-size:.95rem; max-width:640px;}
.sp-hero-txt {flex:1 1 380px; min-width:0; z-index:1;}
.sp-hero-art {flex:0 1 440px; min-width:240px; z-index:1;}
.sp-hero-art svg {display:block; width:100%; height:auto;}
.sp-pills {display:flex; flex-wrap:wrap; gap:.45rem; margin-top:.8rem;}
.sp-pill {display:inline-flex; align-items:center; padding:.22rem .7rem; border-radius:999px; font-size:.78rem;
          font-weight:600; border:1px solid rgba(139,155,180,.35); background:rgba(7,13,26,.45); color:#cfd9ea;}
.sp-pill-live {border-color:rgba(34,197,94,.5); color:#8ff0b5;}
.sp-pulse {animation: sp-pulse 2s ease-in-out infinite;}
@keyframes sp-pulse {0%,100% {opacity:1} 50% {opacity:.35}}

/* ---------- tarjetas */
.sp-card {background:linear-gradient(180deg, rgba(20,33,60,.92), rgba(12,20,37,.94)); border:1px solid var(--sp-border);
          border-radius:16px; padding:1rem 1.15rem; margin-bottom:.9rem;
          box-shadow:inset 0 1px 0 rgba(255,255,255,.03), 0 8px 28px rgba(0,0,0,.22);}
.sp-kpi {min-height:196px; display:flex; flex-direction:column;}
.sp-mini {padding:.75rem .9rem; min-height:118px;}
.sp-mini .sp-big {font-size:1.35rem;} .sp-mini .sp-sub {font-size:.76rem;}
.sp-kicker {font-size:.86rem; font-weight:600; color:var(--sp-text); margin-bottom:.45rem;}
.sp-kicker small {color:var(--sp-muted); font-weight:500;}
.sp-big {font-size:2.15rem; font-weight:800; line-height:1.05; color:#fff;}
.sp-sub {font-size:.86rem; color:var(--sp-muted); margin-top:.3rem;}
.sp-up {color:var(--sp-up) !important;} .sp-down {color:var(--sp-down) !important;}
.sp-row {display:flex; justify-content:space-between; align-items:center; padding:.42rem 0;
         border-bottom:1px solid rgba(139,155,180,.12); font-size:.9rem;}
.sp-row:last-child {border-bottom:none;}
.sp-row .sp-lbl {color:#c9d4e6;}
.sp-row .sp-val {font-weight:700; font-variant-numeric:tabular-nums; white-space:nowrap;}
.sp-row .sp-mid {color:var(--sp-muted); font-variant-numeric:tabular-nums; white-space:nowrap; margin-left:auto; margin-right:.7rem;}
.sp-tag {display:inline-block; font-size:.72rem; padding:.12rem .5rem; border-radius:6px; margin-top:.5rem;
         background:rgba(51,140,237,.14); color:#9cc9ff; border:1px solid rgba(51,140,237,.3);}
div[class*="st-key-card"] {background:linear-gradient(180deg, rgba(20,33,60,.92), rgba(12,20,37,.94));
          border:1px solid var(--sp-border); border-radius:16px; padding:1rem 1.15rem;
          box-shadow:inset 0 1px 0 rgba(255,255,255,.03), 0 8px 28px rgba(0,0,0,.22);}
.sp-section {font-size:1.05rem; font-weight:700; color:#fff; margin:.2rem 0 .1rem 0;}
.sp-section small {display:block; font-size:.8rem; font-weight:500; color:var(--sp-muted); margin-top:.1rem;}

/* barras de probabilidad */
.sp-bar {display:flex; height:30px; border-radius:9px; overflow:hidden; margin:.7rem 0 .2rem 0; font-weight:700;
         font-size:.85rem; color:#fff;}
.sp-bar div {display:flex; align-items:center; padding:0 .65rem; white-space:nowrap;}
.sp-hbars {display:flex; align-items:flex-end; gap:.7rem; height:110px; margin-top:.4rem; position:relative;}
.sp-hbars::before {content:""; position:absolute; left:0; right:0; bottom:calc(50% * 0.78 + 22px);
                   border-top:1px dashed rgba(139,155,180,.35);}
.sp-hbar {flex:1; display:flex; flex-direction:column; align-items:center; justify-content:flex-end; height:100%;}
.sp-hbar-col {width:100%; max-width:34px; border-radius:6px 6px 2px 2px;}
.sp-hbar-v {font-size:.78rem; font-weight:700; margin-bottom:.2rem; color:var(--sp-text);}
.sp-hbar-l {font-size:.72rem; color:var(--sp-muted); margin-top:.3rem; height:16px;}
/* rango del 80 % */
.sp-range {position:relative; height:46px; margin:.9rem .2rem .3rem .2rem;}
.sp-range-track {position:absolute; top:18px; left:0; right:0; height:6px; border-radius:3px; background:rgba(139,155,180,.18);}
.sp-range-band {position:absolute; top:16px; height:10px; border-radius:5px;
                background:linear-gradient(90deg, rgba(240,80,95,.75), rgba(139,155,180,.5), rgba(34,197,94,.75));}
.sp-range-mark {position:absolute; top:10px; width:3px; height:22px; border-radius:2px; background:#fff;
                box-shadow:0 0 8px rgba(255,255,255,.6);}
.sp-range-zero {position:absolute; top:8px; height:26px; border-left:1px dashed rgba(230,237,247,.45);}
.sp-range-lbl {position:absolute; top:34px; font-size:.72rem; color:var(--sp-muted); transform:translateX(-50%);
               white-space:nowrap;}
.sp-factor {display:flex; justify-content:space-between; gap:.8rem; padding:.45rem 0;
            border-bottom:1px solid rgba(139,155,180,.12); font-size:.9rem;}
.sp-factor:last-child {border-bottom:none;}
.sp-note {font-size:.8rem; color:var(--sp-muted);}
.sp-wide {min-height:204px;}
.sp-split {display:flex; flex-wrap:wrap; gap:.4rem 1.4rem; align-items:flex-start;}
.sp-split > div {flex:1 1 230px; min-width:0;}
.sp-meter {height:12px; border-radius:7px; background:rgba(139,155,180,.18); margin:.75rem 0 .3rem 0; overflow:hidden;}
.sp-meter > div {height:100%; border-radius:7px; background:linear-gradient(90deg, #1d5fae, var(--sp-blue));
                 box-shadow:0 0 10px rgba(51,140,237,.5);}
.sp-regime {font-size:1.5rem; font-weight:800; color:#fff; line-height:1.15;}
.sp-rgrid {display:grid; grid-template-columns:auto repeat(3, 1fr); gap:5px; margin:.75rem 0 .2rem 0; font-size:.74rem;}
.sp-rgrid .h {color:var(--sp-muted); text-align:center;}
.sp-rgrid .r {color:var(--sp-muted); display:flex; align-items:center; padding-right:.35rem; white-space:nowrap;}
.sp-rcell {height:36px; border-radius:8px; border:1px solid var(--sp-border); background:rgba(17,27,49,.7);
           display:flex; align-items:center; justify-content:center;}
.sp-rcell.on {background:linear-gradient(135deg, rgba(51,140,237,.6), rgba(51,140,237,.18)); border-color:var(--sp-blue);
              box-shadow:0 0 16px rgba(51,140,237,.45); color:#fff; font-weight:700;}
.sp-explain {font-size:.84rem; color:#c9d4e6; padding:.38rem 0; border-bottom:1px solid rgba(139,155,180,.12);}
.sp-explain:last-child {border-bottom:none;}
.sp-explain b {color:#fff;}
.sp-foot {font-size:.76rem; color:#6f7f99; text-align:center; margin-top:2rem; padding-top:1rem;
          border-top:1px solid #16223b;}

/* ---------- columnas que pasan a otra fila cuando no caben */
div[data-testid="stHorizontalBlock"] {flex-wrap:wrap; row-gap:.2rem;}
div[data-testid="stColumn"]:has(.sp-kpi) {min-width:215px;}
div[data-testid="stColumn"]:has(.sp-mini) {min-width:150px;}
div[data-testid="stColumn"]:has(.sp-wide) {min-width:330px;}
div[data-testid="stColumn"]:has(div[class*="st-key-card"]) {min-width:300px;}

/* ---------- widgets de Streamlit */
div[data-testid="stMetric"] {background:linear-gradient(180deg, rgba(20,33,60,.9), rgba(12,20,37,.92));
          border:1px solid var(--sp-border); border-radius:14px; padding:.8rem 1rem;}
div[data-testid="stMetricLabel"] p {color:var(--sp-muted);}
div[data-testid="stExpander"] details {background:rgba(15,23,41,.65); border:1px solid var(--sp-border);
          border-radius:12px;}
div[data-testid="stPlotlyChart"] {border-radius:12px;}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"] {
          background:linear-gradient(90deg,#2563eb,#338ced); border:none; font-weight:700;
          box-shadow:0 6px 20px rgba(51,140,237,.35);}
@media (max-width: 900px) {.sp-hero {flex-direction:column; align-items:flex-start;} .sp-hero-art {display:none;}
                           .sp-hero-title {font-size:1.45rem;} .sp-kpi {min-height:0;}}
</style>
"""


# ---------------------------------------------------------------------------------------------- formato
def pct(x, nd: int = 1, sign: bool = False) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    s = f"{x * 100:+.{nd}f} %" if sign else f"{x * 100:.{nd}f} %"
    return s.replace(".", ",")


def num(x, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def esc(s) -> str:
    return html.escape(str(s)) if s is not None else ""


def signed_cls(x) -> str:
    return "sp-up" if x is not None and x > 0 else ("sp-down" if x is not None and x < 0 else "")


def arrow(x) -> str:
    return "▲" if x is not None and x > 0 else ("▼" if x is not None and x < 0 else "■")


def today_madrid() -> pd.Timestamp:
    return pd.Timestamp.now(tz="Europe/Madrid").normalize().tz_localize(None)


# ---------------------------------------------------------------------------------------------- bloques HTML
def card(kicker: str, big: str, sub: str = "", extra: str = "", cls: str = "") -> str:
    return (f'<div class="sp-card {cls}"><div class="sp-kicker">{kicker}</div><div class="sp-big">{big}</div>'
            f'<div class="sp-sub">{sub}</div>{extra}</div>')


def section(title: str, sub: str = "") -> None:
    st.markdown(f'<div class="sp-section">{esc(title)}{f"<small>{esc(sub)}</small>" if sub else ""}</div>',
                unsafe_allow_html=True)


def prob_bar(p_up: float) -> str:
    up = max(min(p_up, 1), 0)
    down = 1 - up
    up_w, down_w = max(up * 100, 14), max(down * 100, 14)
    return (f'<div class="sp-bar" role="img" aria-label="Probabilidad de subida {pct(up)}, de bajada {pct(down)}">'
            f'<div style="width:{up_w}%;background:linear-gradient(90deg,#15803d,{UP})">▲ {pct(up, 0)}</div>'
            f'<div style="width:{down_w}%;background:linear-gradient(90deg,#be3242,{DOWN});justify-content:flex-end">'
            f'{pct(down, 0)} ▼</div></div>')


def horizon_bars(items: list[tuple[str, float | None]]) -> str:
    """Barras verticales de P(subida) por plazo; la línea discontinua marca el 50 %."""
    cols = []
    for label, p in items:
        if p is None:
            cols.append(f'<div class="sp-hbar"><div class="sp-hbar-v">—</div><div class="sp-hbar-l">{esc(label)}</div>'
                        f'</div>')
            continue
        col = UP if p > 0.5 else DOWN
        h = max(6.0, 78 * p)
        cols.append(f'<div class="sp-hbar"><div class="sp-hbar-v">{pct(p, 0)}</div>'
                    f'<div class="sp-hbar-col" style="height:{h:.0f}%;background:linear-gradient(180deg,{col},'
                    f'{col}55)"></div><div class="sp-hbar-l">{esc(label)}</div></div>')
    return f'<div class="sp-hbars" role="img" aria-label="Probabilidad de subida por plazo">{"".join(cols)}</div>'


def meter(frac: float, label: str) -> str:
    """Barra horizontal de 0 a 100 % (por ejemplo, el acierto direccional)."""
    w = 100 * max(min(float(frac), 1.0), 0.0)
    return f'<div class="sp-meter" role="img" aria-label="{esc(label)}"><div style="width:{w:.1f}%"></div></div>'


VOL_LEVELS = ("baja", "media", "alta")


def regime_grid(trend_up: bool, vol_tercile: int) -> str:
    """Cuadrícula tendencia × volatilidad con la celda del régimen actual resaltada."""
    cells = ["<div></div>"] + [f'<div class="h">Volatilidad {v}</div>' for v in VOL_LEVELS]
    for up, name in ((True, "▲ Alcista"), (False, "▼ Bajista")):
        cells.append(f'<div class="r">{name}</div>')
        for t in range(3):
            on = up == trend_up and t == vol_tercile
            cells.append(f'<div class="sp-rcell{" on" if on else ""}">{"Ahora" if on else ""}</div>')
    now = f"{'alcista' if trend_up else 'bajista'} con volatilidad {VOL_LEVELS[vol_tercile]}"
    return f'<div class="sp-rgrid" role="img" aria-label="Régimen actual: {now}">{"".join(cells)}</div>'


def range_bar(low: float, mid: float, high: float) -> str:
    """Rango del 80 % del retorno con el retorno esperado (marca blanca) y el cero (línea discontinua)."""
    lo_ax = min(low, 0) - 0.15 * (high - low)
    hi_ax = max(high, 0) + 0.15 * (high - low)
    span = hi_ax - lo_ax or 1

    def x(v):
        return 100 * (v - lo_ax) / span
    return (f'<div class="sp-range" role="img" aria-label="Rango del 80 %: {pct(low, 1, True)} a {pct(high, 1, True)}">'
            f'<div class="sp-range-track"></div>'
            f'<div class="sp-range-band" style="left:{x(low):.1f}%;width:{x(high) - x(low):.1f}%"></div>'
            f'<div class="sp-range-zero" style="left:{x(0):.1f}%"></div>'
            f'<div class="sp-range-mark" style="left:calc({x(mid):.1f}% - 1px)"></div>'
            f'<div class="sp-range-lbl" style="left:{x(low):.1f}%">{pct(low, 1, True)}</div>'
            f'<div class="sp-range-lbl" style="left:{x(high):.1f}%">{pct(high, 1, True)}</div></div>')


def sparkline_svg(values: pd.Series, width: int = 440, height: int = 150, label: str = "") -> str:
    """Línea de cierres reales con área degradada (decoración de la cabecera hecha con datos reales)."""
    v = pd.Series(values).dropna().astype(float)
    if len(v) < 2:
        return ""
    lo, hi = float(v.min()), float(v.max())
    rng = (hi - lo) or 1.0
    pad = 10
    pts = [(pad + i * (width - 2 * pad) / (len(v) - 1), pad + (height - 2 * pad - 18) * (1 - (y - lo) / rng))
           for i, y in enumerate(v)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"M{pts[0][0]:.1f},{height - 18} L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + \
           f" L{pts[-1][0]:.1f},{height - 18} Z"
    col = UP if v.iloc[-1] >= v.iloc[0] else DOWN
    lx, ly = pts[-1]
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{esc(label)}"><defs><linearGradient id="spg" x1="0" x2="0" y1="0" y2="1">'
            f'<stop offset="0%" stop-color="{col}" stop-opacity=".35"/><stop offset="100%" stop-color="{col}" '
            f'stop-opacity="0"/></linearGradient><filter id="spglow"><feGaussianBlur stdDeviation="3" result="b"/>'
            f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
            f'<path d="{area}" fill="url(#spg)"/>'
            f'<polyline points="{line}" fill="none" stroke="{col}" stroke-width="2.4" stroke-linejoin="round" '
            f'filter="url(#spglow)"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4.5" fill="{col}" class="sp-pulse"/>'
            f'<text x="{width - pad}" y="{height - 3}" text-anchor="end" fill="{MUTED}" font-size="11">'
            f'{esc(label)}</text></svg>')


def hero(kicker: str, title: str, sub: str, pills: str = "", art: str = "") -> None:
    st.markdown(f'<div class="sp-hero"><div class="sp-hero-txt"><div class="sp-hero-kicker">{kicker}</div>'
                f'<div class="sp-hero-title">{title}</div><div class="sp-hero-sub">{sub}</div>'
                f'<div class="sp-pills">{pills}</div></div>'
                f'{f"<div class=sp-hero-art>{art}</div>" if art else ""}</div>',
                unsafe_allow_html=True)


# ---------------------------------------------------------------------------------------------- gráficos
def style(fig: go.Figure, height: int = 340, legend: bool = True) -> go.Figure:
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=height,
        margin=dict(l=8, r=8, t=8, b=8), separators=",.", showlegend=legend,
        font=dict(family="Inter, Segoe UI, Roboto, sans-serif", color=MUTED, size=12),
        hoverlabel=dict(bgcolor="#14203a", bordercolor="#2a3d63", font=dict(color=TEXT, size=12)),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(color="#c9d4e6"),
                    bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=MUTED))
    return fig


def plot(fig: go.Figure, key: str | None = None) -> None:
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False}, key=key)


# Sin huecos de fin de semana en el eje temporal (las predicciones vencen en sesiones bursátiles).
_WEEKENDS = [dict(bounds=["sat", "mon"])]


def _area_base(fig: go.Figure, s: pd.Series, base: float) -> None:
    """Traza invisible en el borde inferior para que el sombreado llegue hasta el eje sin forzarlo a cero."""
    fig.add_trace(go.Scatter(x=s.index, y=[base] * len(s), mode="lines", line=dict(width=0), hoverinfo="skip",
                             showlegend=False))


def forecast_chart(real: pd.Series, latest: dict, labels: dict, long_history: bool = False) -> go.Figure:
    """Cierres reales (azul) y la previsión del modelo hacia delante (verde): retorno esperado y rango del 80 %
    de cada plazo, situados en su fecha de vencimiento."""
    fig = go.Figure()
    rows = []
    for h, item in sorted(latest.items()):
        p = (item or {}).get("latest_valid")
        if not p or p.get("expected_return") is None:
            continue
        ref = float(p["reference_price"])
        rows.append({"h": h, "as_of": pd.Timestamp(p["as_of_date"]), "target": pd.Timestamp(p["target_date"]),
                     "ref": ref, "mid": ref * (1 + p["expected_return"]),
                     "lo": ref * (1 + p["return_low"]) if pd.notna(p.get("return_low")) else None,
                     "hi": ref * (1 + p["return_high"]) if pd.notna(p.get("return_high")) else None,
                     "er": p["expected_return"], "p": p["prob_up"], "rl": p.get("return_low"),
                     "rh": p.get("return_high")})
    vals = list(real.values) + [r[k] for r in rows for k in ("mid", "lo", "hi") if r[k] is not None]
    if not vals:
        return style(fig)
    lo_y, hi_y = min(vals), max(vals)
    pad = max((hi_y - lo_y) * 0.08, hi_y * 0.002)
    base = lo_y - pad
    if len(real):
        _area_base(fig, real, base)
        fig.add_trace(go.Scatter(
            x=real.index, y=real.values, mode="lines", name="Cierre real", line=dict(color=ACCENT, width=2.2),
            fill="tonexty", fillgradient=dict(type="vertical", colorscale=[[0, "rgba(51,140,237,0)"],
                                                                           [1, "rgba(51,140,237,0.30)"]]),
            hovertemplate="%{x|%d/%m/%Y}<br>Cierre: %{y:,.2f}<extra></extra>"))
    if rows:
        f = pd.DataFrame(rows).sort_values("target")
        start = f.iloc[0]
        xs = [start["as_of"]] + list(f["target"])
        band = f.dropna(subset=["lo", "hi"])
        if len(band):
            bx = [start["as_of"]] + list(band["target"])
            fig.add_trace(go.Scatter(x=bx + bx[::-1], y=[start["ref"]] + list(band["hi"]) +
                                     list(band["lo"])[::-1] + [start["ref"]], fill="toself",
                                     fillcolor="rgba(34,197,94,0.10)", line=dict(width=0), hoverinfo="skip",
                                     name="Rango probable (80 %)"))
        txt = [f"Último cierre {start['as_of']:%d/%m/%Y}: {num(start['ref'])}"] + [
            f"<b>{labels.get(r.h, r.h)}</b> · vence {r.target:%d/%m/%Y}<br>Esperado: {num(r.mid)} "
            f"({pct(r.er, 2, True)})<br>Rango 80 %: {num(r.lo)} – {num(r.hi)}<br>P(subida): {pct(r.p, 0)}"
            for r in f.itertuples()]
        fig.add_trace(go.Scatter(x=xs, y=[start["ref"]] + list(f["mid"]), mode="lines+markers", name="Previsión",
                                 line=dict(color=FORECAST, width=2.2, dash="dash"),
                                 marker=dict(size=[7] + [9] * len(f), color=FORECAST,
                                             line=dict(color="#070d1a", width=2)),
                                 hovertext=txt, hoverinfo="text"))
        fig.add_vline(x=start["as_of"], line=dict(color="rgba(230,237,247,.45)", width=1, dash="dot"))
        fig.add_annotation(x=start["as_of"], y=1, yref="paper", yanchor="top", text="Hoy", showarrow=False,
                           xanchor="right", xshift=-4, font=dict(size=11, color=TEXT),
                           bgcolor="rgba(20,32,58,.9)", bordercolor="#2a3d63", borderpad=3)
        end = f["target"].max() + pd.Timedelta(days=4)
    else:
        end = real.index.max() + pd.Timedelta(days=2)
    style(fig, height=380)
    fig.update_layout(hovermode="closest", yaxis=dict(range=[base, hi_y + pad], tickformat=",.0f"))
    fig.update_xaxes(rangebreaks=_WEEKENDS, hoverformat="%d/%m/%Y", tickformat="%d/%m/%y")
    if long_history and len(real):
        first = max(real.index.min(), real.index.max() - pd.DateOffset(months=6))
        fig.update_xaxes(range=[first, end], rangeselector=dict(
            buttons=[dict(count=1, label="1M", step="month", stepmode="backward"),
                     dict(count=3, label="3M", step="month", stepmode="backward"),
                     dict(count=6, label="6M", step="month", stepmode="backward"),
                     dict(count=1, label="1A", step="year", stepmode="backward"),
                     dict(step="all", label="Todo")],
            bgcolor="#111b31", activecolor="#1d4ed8", bordercolor="#1e2c4a", borderwidth=1,
            font=dict(color=TEXT, size=11), x=1, xanchor="right", y=1.02, yanchor="bottom"))
    else:
        first = real.index.min() if len(real) else end - pd.Timedelta(days=90)
        fig.update_xaxes(range=[first - pd.Timedelta(days=1), end])
    return fig


def gauge(p: float) -> go.Figure:
    col = UP if p > 0.5 else DOWN
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=p * 100, number=dict(suffix=" %", valueformat=".0f", font=dict(size=46, color=TEXT)),
        gauge=dict(axis=dict(range=[0, 100], tickvals=[0, 25, 50, 75, 100], ticksuffix=" %",
                             tickfont=dict(color=MUTED, size=11)),
                   bar=dict(color=col, thickness=0.28), bgcolor="rgba(139,155,180,.10)", borderwidth=0,
                   steps=[dict(range=[0, 50], color="rgba(240,80,95,.10)"),
                          dict(range=[50, 100], color="rgba(34,197,94,.10)")],
                   threshold=dict(line=dict(color=TEXT, width=2), thickness=0.8, value=50))))
    return style(fig, height=230, legend=False).update_layout(margin=dict(l=24, r=24, t=16, b=0))


def reliability_chart(rel_val: list[dict], rel_test: list[dict]) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Calibración perfecta",
                             line=dict(color=MUTED, dash="dash", width=1)))
    for rel, name, col in ((rel_val, "Validación 2010-2020", ACCENT), (rel_test, "Test 2021-hoy", SERIES[1])):
        d = pd.DataFrame(rel)
        if d.empty:
            continue
        d = d[d["n"] >= 15]
        fig.add_trace(go.Scatter(x=d["mean_pred"], y=d["obs_freq"], mode="lines+markers", name=name,
                                 line=dict(color=col, width=2), marker=dict(size=8), text=d["n"],
                                 hovertemplate="Predicho %{x:.2f}<br>Observado %{y:.2f}<br>N=%{text}<extra></extra>"))
    style(fig, height=340)
    fig.update_layout(xaxis_title="Probabilidad de subida predicha", yaxis_title="Frecuencia real de subidas",
                      xaxis_range=[0, 1], yaxis_range=[0, 1])
    return fig


def backtest_chart(bt: pd.DataFrame, title: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=bt.index, y=bt["prob_up"], mode="lines", name="P(subida) estimada",
                             line=dict(color=ACCENT, width=1.5)))
    hit = ((bt["prob_up"] > 0.5) == (bt["y"] > 0.5)).astype(float).where(bt["y"].notna())
    fig.add_trace(go.Scatter(x=bt.index, y=hit.rolling(250, min_periods=120).mean(), mode="lines",
                             name="Acierto móvil (250 sesiones)", line=dict(color=UP, width=1.5)))
    fig.add_trace(go.Scatter(x=bt.index, y=bt["y"].rolling(250, min_periods=120).mean(), mode="lines",
                             name="Frecuencia real de subidas (250 s.)", line=dict(color=MUTED, dash="dot")))
    fig.add_hline(y=0.5, line=dict(color=GRID, width=1))
    style(fig, height=340)
    fig.update_layout(title=dict(text=title, font=dict(size=13, color=TEXT)), margin=dict(t=60),
                      yaxis_range=[0, 1], hovermode="x unified")
    return fig


def _live_frame(p: pd.DataFrame) -> pd.DataFrame:
    d = p.copy()
    d["target"] = pd.to_datetime(d["target_date"])
    d["as_of"] = pd.to_datetime(d["as_of_date"])
    return d.sort_values("target")


def real_closes(p: pd.DataFrame) -> pd.Series:
    """Cierres reales del S&P 500 que constan en el propio registro de predicciones.

    Precio de referencia de cada predicción válida (cierre de as_of_date) más el precio realizado de las ya
    evaluadas. No usa ninguna serie de precios externa, así que funciona igual en el despliegue público.
    """
    ok = p[p["status"] != "invalid"].sort_values("created_at_utc")
    ref = pd.Series(ok["reference_price"].astype(float).values, index=pd.to_datetime(ok["as_of_date"]))
    ref = ref[~ref.index.duplicated(keep="last")]
    ev = ok.dropna(subset=["realized_price", "realized_date"])
    out = pd.Series(ev["realized_price"].astype(float).values, index=pd.to_datetime(ev["realized_date"]))
    out = out[~out.index.duplicated(keep="last")]
    return ref.combine_first(out).sort_index()


def live_price_chart(p: pd.DataFrame, horizon: int, end: pd.Timestamp | None = None) -> go.Figure:
    """Valor real del índice (rojo) frente al valor predicho para ese mismo cierre (azul).

    El valor predicho de cada predicción oficial es precio de referencia × (1 + retorno esperado) y se dibuja en la
    fecha en que vence. `p` es el registro completo (todos los horizontes) para aprovechar todos los cierres.
    El eje va desde el primer día del registro (inicio de la evaluación en vivo) hasta `end` (hoy por defecto):
    las predicciones que vencen después no se dibujan.
    """
    end = today_madrid() if end is None else pd.Timestamp(end)
    real = real_closes(p)
    real = real[real.index <= end]
    d = p[(p["horizon"] == horizon) & (p["status"] != "invalid")]
    if "official" in d:
        d = d[d["official"].astype(bool)]
    d = _live_frame(d)
    d["pred_price"] = d["reference_price"].astype(float) * (1 + d["expected_return"].astype(float))
    d = d.dropna(subset=["pred_price"])
    d = d[d["target"] <= end]
    fig = go.Figure()
    parts = [s for s in (real, d["pred_price"]) if len(s)]
    vals = pd.concat(parts).dropna() if parts else pd.Series(dtype=float)
    if vals.empty:
        return style(fig)
    lo, hi = float(vals.min()), float(vals.max())
    pad = max((hi - lo) * 0.15, hi * 0.002)
    base = lo - pad
    if len(real):
        _area_base(fig, real, base)
        fig.add_trace(go.Scatter(
            x=real.index, y=real.values, mode="lines+markers", name="Valor real (cierre)",
            line=dict(color=REAL, width=2.2), marker=dict(size=7, line=dict(color="#070d1a", width=1.5)),
            fill="tonexty", fillgradient=dict(type="vertical", colorscale=[[0, "rgba(235,98,99,0)"],
                                                                           [1, "rgba(235,98,99,0.25)"]]),
            hovertemplate="Real: %{y:,.2f}<extra></extra>"))
    if len(d):
        txt = []
        for r in d.itertuples():
            s = f"Predicho: {num(r.pred_price)} (emitido el {r.as_of:%d/%m})"
            if r.status == "evaluated" and pd.notna(r.realized_price):
                s += f" · real {pct(r.realized_price / r.pred_price - 1, 2, sign=True)} vs. predicho"
            else:
                s += " · aún sin resultado"
            txt.append(s)
        fig.add_trace(go.Scatter(
            x=d["target"], y=d["pred_price"], mode="lines+markers", name="Valor predicho",
            line=dict(color=ACCENT, width=2.2), marker=dict(size=8, line=dict(color="#070d1a", width=1.5)),
            hovertext=txt, hoverinfo="text"))
        pend = d[d["status"] == "pending"]
        if len(pend):
            fig.add_trace(go.Scatter(
                x=pend["target"], y=pend["pred_price"], mode="markers", name="Predicho, aún sin vencer",
                marker=dict(color="#070d1a", size=9, line=dict(color=ACCENT, width=2)), hoverinfo="skip"))
    if len(real) and len(d) and (d["status"] == "pending").any():
        last = real.index.max()
        fig.add_vline(x=last, line=dict(color="rgba(230,237,247,.4)", width=1, dash="dot"))
        fig.add_annotation(x=last, y=1, yref="paper", text="Último cierre", showarrow=False, xanchor="left",
                           xshift=4, font=dict(size=11, color=MUTED))
    style(fig, height=360)
    fig.update_layout(hovermode="x unified", yaxis=dict(range=[base, hi + pad], tickformat=",.0f",
                                                        title="Nivel del S&P 500"))
    start = real.index.min() if len(real) else d["target"].min()
    fig.update_xaxes(rangebreaks=_WEEKENDS, hoverformat="%d/%m/%Y", tickformat="%d/%m",
                     range=[start - pd.Timedelta(hours=12), end + pd.Timedelta(hours=12)])
    return fig


def live_prob_chart(p: pd.DataFrame) -> go.Figure:
    """Probabilidad de subida emitida frente a lo que ocurrió, con el acierto direccional acumulado."""
    d = _live_frame(p)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=d["target"], y=d["prob_up"], mode="lines", name="P(subida) emitida", line=dict(color=ACCENT, width=1.5),
        hoverinfo="skip"))
    evaluated = d["status"] == "evaluated"
    groups = [
        (evaluated & (d["realized_return"] > 0), "Subió", UP, "triangle-up"),
        (evaluated & (d["realized_return"] <= 0), "Bajó (o sin cambio)", DOWN, "triangle-down"),
        (d["status"] == "pending", "Pendiente", MUTED, "circle-open"),
    ]
    for mask, name, color, symbol in groups:
        sub = d[mask]
        if sub.empty:
            continue
        fig.add_trace(go.Scatter(
            x=sub["target"], y=sub["prob_up"], mode="markers", name=name,
            marker=dict(color=color, size=12, symbol=symbol),
            customdata=sub["as_of"].dt.strftime("%d/%m/%Y"),
            hovertemplate="Vence %{x|%d/%m/%Y}<br>P(subida) %{y:.1%}<br>Emitida con el cierre del %{customdata}"
                          "<extra>" + name + "</extra>"))
    ev = d[d["status"] == "evaluated"]
    if len(ev):
        acc = ev["direction_correct"].astype(float).expanding().mean()
        fig.add_trace(go.Scatter(x=ev["target"], y=acc, mode="lines", name="Acierto acumulado",
                                 line=dict(color=UP, width=1.5, dash="dash"),
                                 hovertemplate="Acierto acumulado %{y:.0%}<extra></extra>"))
    fig.add_hline(y=0.5, line=dict(color=GRID, width=1))
    style(fig, height=330)
    fig.update_layout(yaxis=dict(tickformat=".0%", range=[0, 1], title="Probabilidad / acierto"), hovermode="closest")
    fig.update_xaxes(rangebreaks=_WEEKENDS, tickformat="%d/%m")
    return fig


def importance_chart(gi: list[dict], top: int = 10) -> go.Figure:
    d = pd.DataFrame(gi).head(top).iloc[::-1]
    fig = go.Figure(go.Bar(x=d["share"], y=d["label"], orientation="h", marker=dict(color=ACCENT,
                           cornerradius=4), hovertemplate="%{y}: %{x:.1%}<extra></extra>"))
    style(fig, height=40 + 30 * len(d), legend=False)
    fig.update_layout(xaxis=dict(tickformat=".0%", title="Peso relativo"), yaxis=dict(automargin=True))
    return fig


def by_year_chart(by_year: dict, cands: list[str], metric: str = "log_loss") -> go.Figure:
    df = pd.DataFrame(by_year).T
    fig = go.Figure()
    for i, c in enumerate(cands):
        col = f"{c}|{metric}"
        if col in df:
            fig.add_trace(go.Scatter(x=df.index.astype(str), y=df[col], mode="lines+markers", name=c,
                                     line=dict(color=SERIES[i % len(SERIES)], width=2)))
    style(fig, height=320)
    fig.update_layout(yaxis_title=metric)
    return fig
