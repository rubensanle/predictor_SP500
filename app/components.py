"""Componentes visuales y utilidades de formato de la aplicación."""
from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go

UP = "#1b7f5b"
DOWN = "#b8452f"
NEUTRAL = "#5b6b7a"
ACCENT = "#2a6f97"

CSS = """
<style>
.block-container {padding-top: 1.6rem; max-width: 1200px;}
.sp-card {border: 1px solid rgba(128,128,128,0.28); border-radius: 14px; padding: 1.0rem 1.2rem;
          background: rgba(128,128,128,0.05); margin-bottom: 0.8rem;}
.sp-kicker {font-size: 0.78rem; letter-spacing: .06em; text-transform: uppercase; opacity: .7; margin-bottom: .2rem;}
.sp-big {font-size: 2.1rem; font-weight: 700; line-height: 1.1;}
.sp-sub {font-size: 0.92rem; opacity: .8;}
.sp-bar {display: flex; height: 34px; border-radius: 10px; overflow: hidden; margin: .6rem 0 .3rem 0;
         font-weight: 600; font-size: .95rem; color: #fff;}
.sp-bar div {display: flex; align-items: center; padding: 0 .7rem; white-space: nowrap;}
.sp-pill {display: inline-block; padding: .15rem .6rem; border-radius: 999px; font-size: .8rem; font-weight: 600;
          border: 1px solid rgba(128,128,128,.4);}
.sp-disclaimer {font-size: .85rem; border-left: 4px solid #c9a227; padding: .5rem .8rem;
                background: rgba(201,162,39,.10); border-radius: 6px; margin: .3rem 0 1rem 0;}
.sp-factor {display:flex; justify-content: space-between; gap: .8rem; padding: .35rem 0;
            border-bottom: 1px dashed rgba(128,128,128,.25); font-size: .93rem;}
@media (max-width: 640px) { .sp-big {font-size: 1.7rem;} .block-container {padding-left: 1rem; padding-right: 1rem;} }
</style>
"""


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


def prob_bar(p_up: float) -> str:
    up, down = max(min(p_up, 1), 0), 1 - max(min(p_up, 1), 0)
    up_w, down_w = max(up * 100, 12), max(down * 100, 12)
    return (f'<div class="sp-bar" role="img" aria-label="Probabilidad de subida {pct(up)}, de bajada {pct(down)}">'
            f'<div style="width:{up_w}%;background:{UP}">▲ Subida {pct(up)}</div>'
            f'<div style="width:{down_w}%;background:{DOWN};justify-content:flex-end">Bajada {pct(down)} ▼</div></div>')


def conf_span(level) -> str:
    level = level or "—"
    col = {"Alta": UP, "Moderada": "#b8860b", "Baja": DOWN}.get(level, NEUTRAL)
    return f'<span style="color:{col};font-weight:600">{esc(level)}</span>'


def card(kicker: str, big: str, sub: str = "", extra: str = "") -> str:
    return (f'<div class="sp-card"><div class="sp-kicker">{esc(kicker)}</div><div class="sp-big">{big}</div>'
            f'<div class="sp-sub">{sub}</div>{extra}</div>')


def price_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df.index, y=df["close"], mode="lines", name="S&P 500", line=dict(color=ACCENT, width=2)))
    if "close" in df:
        sma = df["close"].rolling(200, min_periods=200).mean()
        fig.add_trace(go.Scatter(x=df.index, y=sma, mode="lines", name="Media 200 sesiones",
                                 line=dict(color=NEUTRAL, width=1, dash="dot")))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=1.08),
                      hovermode="x unified", yaxis_title="Nivel del índice")
    return fig


def reliability_chart(rel_val: list[dict], rel_test: list[dict]) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Calibración perfecta",
                             line=dict(color="#999", dash="dash")))
    for rel, name, col in ((rel_val, "Validación 2010-2020", ACCENT), (rel_test, "Test 2021-hoy", "#e07a1f")):
        d = pd.DataFrame(rel)
        if d.empty:
            continue
        d = d[d["n"] >= 15]
        fig.add_trace(go.Scatter(x=d["mean_pred"], y=d["obs_freq"], mode="lines+markers", name=name,
                                 line=dict(color=col), text=d["n"], hovertemplate="Predicho %{x:.2f}<br>Observado "
                                 "%{y:.2f}<br>N=%{text}<extra></extra>"))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Probabilidad de subida predicha",
                      yaxis_title="Frecuencia real de subidas", xaxis_range=[0, 1], yaxis_range=[0, 1],
                      legend=dict(orientation="h", y=-0.25))
    return fig


def backtest_chart(bt: pd.DataFrame, title: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=bt.index, y=bt["prob_up"], mode="lines", name="P(subida) estimada",
                             line=dict(color=ACCENT, width=1.5)))
    hit = ((bt["prob_up"] > 0.5) == (bt["y"] > 0.5)).astype(float).where(bt["y"].notna())
    fig.add_trace(go.Scatter(x=bt.index, y=hit.rolling(250, min_periods=120).mean(), mode="lines",
                             name="Acierto móvil (250 sesiones)", line=dict(color=UP, width=1.5)))
    fig.add_trace(go.Scatter(x=bt.index, y=bt["y"].rolling(250, min_periods=120).mean(), mode="lines",
                             name="Frecuencia real de subidas (250 s.)", line=dict(color=NEUTRAL, dash="dot")))
    fig.add_hline(y=0.5, line=dict(color="#aaa", width=1))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=30, b=10), title=dict(text=title, font=dict(size=13)),
                      yaxis_range=[0, 1], legend=dict(orientation="h", y=-0.2), hovermode="x unified")
    return fig


def importance_chart(gi: list[dict], top: int = 10) -> go.Figure:
    d = pd.DataFrame(gi).head(top).iloc[::-1]
    fig = go.Figure(go.Bar(x=d["share"], y=d["label"], orientation="h", marker_color=ACCENT,
                           hovertemplate="%{y}: %{x:.1%}<extra></extra>"))
    fig.update_layout(height=40 + 28 * len(d), margin=dict(l=10, r=10, t=10, b=10),
                      xaxis=dict(tickformat=".0%", title="Peso relativo"), yaxis=dict(automargin=True))
    return fig


def by_year_chart(by_year: dict, cands: list[str], metric: str = "log_loss") -> go.Figure:
    df = pd.DataFrame(by_year).T
    fig = go.Figure()
    for c in cands:
        col = f"{c}|{metric}"
        if col in df:
            fig.add_trace(go.Scatter(x=df.index.astype(str), y=df[col], mode="lines+markers", name=c))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), yaxis_title=metric,
                      legend=dict(orientation="h", y=-0.25))
    return fig
