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


_REL_FROM_OLD = {"Alta": "Fiabilidad alta", "Moderada": "Fiabilidad moderada", "Baja": "Fiabilidad limitada"}


def conf_span(level) -> str:
    """Etiqueta de fiabilidad coloreada (acepta las categorías nuevas y las antiguas Alta/Moderada/Baja)."""
    level = _REL_FROM_OLD.get(level, level) or "—"
    col = {"Fiabilidad alta": UP, "Fiabilidad moderada": "#b8860b", "Fiabilidad limitada": DOWN}.get(level, NEUTRAL)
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


def _live_frame(p: pd.DataFrame) -> pd.DataFrame:
    d = p.copy()
    d["target"] = pd.to_datetime(d["target_date"])
    d["as_of"] = pd.to_datetime(d["as_of_date"])
    return d.sort_values("target")


# Sin huecos de fin de semana en el eje temporal (las predicciones vencen en sesiones bursátiles).
_WEEKENDS = [dict(bounds=["sat", "mon"])]


REAL = "#d1495b"  # rojo del valor real en el gráfico predicho vs. real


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


def today_madrid() -> pd.Timestamp:
    return pd.Timestamp.now(tz="Europe/Madrid").normalize().tz_localize(None)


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
        return fig
    lo, hi = float(vals.min()), float(vals.max())
    pad = max((hi - lo) * 0.15, hi * 0.002)
    base = lo - pad
    if len(real):
        # Traza invisible en el borde inferior para que el sombreado rojo llegue hasta el eje (como en un gráfico
        # de cotización) sin forzar el eje a empezar en cero.
        fig.add_trace(go.Scatter(x=real.index, y=[base] * len(real), mode="lines", line=dict(width=0),
                                 hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter(
            x=real.index, y=real.values, mode="lines+markers", name="Valor real (cierre)",
            line=dict(color=REAL, width=2.2), marker=dict(size=5), fill="tonexty",
            fillgradient=dict(type="vertical", colorscale=[[0, "rgba(209,73,91,0)"], [1, "rgba(209,73,91,0.25)"]]),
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
            line=dict(color=ACCENT, width=2.2), marker=dict(size=6), hovertext=txt, hoverinfo="text"))
        pend = d[d["status"] == "pending"]
        if len(pend):
            fig.add_trace(go.Scatter(
                x=pend["target"], y=pend["pred_price"], mode="markers", name="Predicho, aún sin vencer",
                marker=dict(color="white", size=8, line=dict(color=ACCENT, width=2)), hoverinfo="skip"))
    if len(real) and len(d) and (d["status"] == "pending").any():
        last = real.index.max()
        fig.add_vline(x=last, line=dict(color="#9aa5b1", width=1, dash="dot"))
        fig.add_annotation(x=last, y=1, yref="paper", text="Último cierre", showarrow=False, xanchor="left",
                           xshift=4, font=dict(size=11, color=NEUTRAL))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), separators=",.", hovermode="x unified",
                      yaxis=dict(range=[base, hi + pad], tickformat=",.0f", title="Nivel del S&P 500"),
                      legend=dict(orientation="h", y=-0.18, traceorder="normal"))
    start = real.index.min() if len(real) else d["target"].min()
    fig.update_xaxes(rangebreaks=_WEEKENDS, hoverformat="%d/%m/%Y",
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
        (d["status"] == "pending", "Pendiente", NEUTRAL, "circle-open"),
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
    fig.add_hline(y=0.5, line=dict(color="#aaa", width=1))
    fig.update_layout(height=330, margin=dict(l=10, r=10, t=10, b=10),
                      yaxis=dict(tickformat=".0%", range=[0, 1], title="Probabilidad / acierto"),
                      legend=dict(orientation="h", y=-0.22), hovermode="closest")
    fig.update_xaxes(rangebreaks=_WEEKENDS)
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
