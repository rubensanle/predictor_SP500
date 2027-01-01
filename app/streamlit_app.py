"""Aplicación web informativa: previsión probabilística del S&P 500 y simulador Monte Carlo.

Ejecutar:  streamlit run app/streamlit_app.py
Lee únicamente artefactos persistidos (registro de predicciones, métricas, salud); nunca inventa cifras.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _drop_stale_src_modules() -> None:
    """Streamlit solo recarga los módulos de app/. Tras un despliegue, los de src/ seguirían en memoria con la
    versión anterior (p. ej. AttributeError en service). Se descargan si su fichero cambió desde que se cargaron;
    en el primer arranque con esta función, una sola vez, todos."""
    seen = getattr(sys, "_sp500_src_mtimes", None)
    src_dir = str(ROOT / "src")
    current = {}
    for name, mod in list(sys.modules.items()):
        f = getattr(mod, "__file__", None)
        if not f or not (name == "src" or name.startswith("src.")) or not str(Path(f).resolve()).startswith(src_dir):
            continue
        try:
            current[name] = Path(f).stat().st_mtime
        except OSError:
            continue
    stale = list(current) if seen is None else [n for n, m in current.items() if seen.get(n, m) != m]
    for n in stale:
        sys.modules.pop(n, None)
    sys._sp500_src_mtimes = {n: m for n, m in current.items() if n not in stale}


_drop_stale_src_modules()

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import components as ui  # noqa: E402
from app import simulator_ui  # noqa: E402
from src.inference import service  # noqa: E402
from src.utils.config import horizons  # noqa: E402

st.set_page_config(page_title="S&P 500 · Previsión y simulador", page_icon="📈", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(ui.CSS, unsafe_allow_html=True)

DISCLAIMER = ("Herramienta <b>informativa y experimental</b>: no es asesoramiento financiero ni una recomendación "
              "personalizada, y no garantiza resultados. Las previsiones pueden fallar.")
SOURCES = ("Datos: Yahoo Finance, Cboe, FRED/ALFRED y la Reserva Federal. Precios y volatilidad históricos solo en la "
           "versión local, por las licencias de los proveedores.")
HORIZON_HELP = {1: "la próxima sesión bursátil", 5: "las próximas 5 sesiones (≈ 1 semana)",
                20: "las próximas 20 sesiones (≈ 1 mes)", 60: "las próximas 60 sesiones (≈ 3 meses)"}
MODEL_NAMES = {"hist_mean": "Frecuencia histórica (referencia)", "zero": "Sin información (50 %)",
               "logistic": "Regresión logística", "linear": "Regresión lineal", "xgboost": "XGBoost",
               "lightgbm": "LightGBM", "combo": "Combinación de modelos",
               "asia_shift": "Frecuencia histórica ajustada por la sesión asiática"}
ASIA_SHIFT_TXT = ("Parte de la **frecuencia histórica de subidas** a este plazo y la desplaza según la **sesión "
                  "asiática posterior al cierre de Nueva York**, descontada la parte que solo reacciona al día que ya "
                  "ha cerrado y escalada por la volatilidad. Tiene un único parámetro y cambia la probabilidad poco "
                  "(1,2 puntos de media).")
PAGES = {"inicio": ":material/space_dashboard: Inicio", "predicciones": ":material/insights: Predicciones",
         "simulador": ":material/casino: Simulador Monte Carlo", "historico": ":material/history: Histórico",
         "rendimiento": ":material/query_stats: Rendimiento del modelo"}


@st.cache_data(ttl=300)
def load_all():
    return {"latest": service.latest_valid_by_horizon(), "metrics": service.metrics_summary(),
            "health": service.health(), "meta": service.model_metadata(),
            "prices": service.price_history(400), "preds": service.predictions_frame(),
            "quality": service.data_quality(), "regime": service.current_regime()}


def model_label(m: str | None) -> str:
    if not m:
        return "—"
    base, *cal = m.split("+")
    name = MODEL_NAMES.get(base, base)
    return f"{name} (calibración {cal[0]})" if cal else name


def fmt_ts(ts: str | None) -> str:
    if not ts:
        return "—"
    try:
        t = pd.Timestamp(ts)
        t = t.tz_localize("UTC") if t.tzinfo is None else t
        return t.tz_convert("Europe/Madrid").strftime("%d/%m/%Y %H:%M") + " (hora de Madrid)"
    except (ValueError, TypeError):
        return str(ts)


def fmt_date(d) -> str:
    try:
        return pd.Timestamp(d).strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        return str(d or "—")


def market_status() -> str:
    try:
        from src.utils.market_calendar import get_calendar, is_session
        now = pd.Timestamp.now(tz="UTC")
        today = now.tz_convert("America/New_York").normalize().tz_localize(None)
        if is_session(today):
            cal = get_calendar()
            if cal.session_open(today) <= now < cal.session_close(today):
                return "Mercado abierto"
        return "Mercado cerrado"
    except Exception:  # noqa: BLE001
        return ""


D = load_all()
health, metrics, meta = D["health"], D["metrics"], D["meta"]
LABELS = {h: service.HORIZON_UI[h] for h in horizons()}
STATUS = health.get("status", "desconocido")
BADGE = {"ok": ("Datos al día", ui.UP), "warning": ("Datos con avisos", "#d28e05"),
         "critical": ("Datos no fiables", ui.DOWN)}.get(STATUS, ("Estado desconocido", ui.MUTED))
LAST_DATA = (D["quality"].get("panel") or {}).get("last_date")


def current_predictions(latest: dict) -> dict:
    """Solo los plazos cuya última predicción válida parte del cierre más reciente con predicciones.

    La de 1 día no es válida si se calcula con Nueva York ya abierta. Su última válida es entonces la del cierre
    anterior, ya vencida, y no se puede mezclar con las de los demás plazos ni dar su precio como último cierre.
    """
    valid = {h: v for h, v in latest.items() if (v or {}).get("latest_valid")}
    newest = max((v["latest_valid"]["as_of_date"] for v in valid.values()), default=None)
    return {h: v for h, v in valid.items() if v["latest_valid"]["as_of_date"] == newest}


CURRENT = current_predictions(D["latest"])


def market_series() -> tuple[pd.Series, bool]:
    """Cierres del índice: serie completa en local; en la versión pública, los que constan en el registro."""
    prices = D["prices"]
    if not prices.empty:
        return prices["close"].astype(float), True
    return (ui.real_closes(D["preds"]) if not D["preds"].empty else pd.Series(dtype=float)), False


def selected_prediction(h: int) -> dict | None:
    item = D["latest"].get(h)
    if not item:
        st.info("Todavía no hay ninguna predicción registrada para este horizonte. El proceso diario la generará "
                "tras el próximo cierre.")
        return None
    latest, valid = item["latest"], item["latest_valid"]
    if latest["status"] == "invalid":
        reason = latest.get("invalid_reason") or ""
        previous = ""
        if valid:
            expired = valid["target_date"] <= latest["as_of_date"]
            previous = (f"Se muestra la última válida, del cierre del {fmt_date(valid['as_of_date'])}"
                        + (f", que ya venció el {fmt_date(valid['target_date'])}." if expired
                           else " (puede estar desactualizada)."))
        if reason.startswith("Emitida después de la apertura"):
            st.warning(f"No hay predicción a {LABELS[h]} con el cierre del {fmt_date(latest['as_of_date'])}: se calculó "
                       f"con Nueva York ya abierta y no sería una previsión de verdad. {previous}")
        else:
            st.error(f"La predicción más reciente ({fmt_date(latest['as_of_date'])}) no se muestra porque los datos no "
                     f"son fiables: {reason}")
            if previous:
                st.warning(previous)
    return valid


def without_asia(pred: dict) -> bool:
    """¿Se calculó sin la sesión asiática por festivo en Tokio, Sídney y Seúl? (aviso guardado por `predict.py`)."""
    return any(str(w).startswith("Sin sesión asiática") for w in pred.get("warnings") or [])


def status_pills() -> str:
    ref = next((v["latest_valid"] for v in CURRENT.values()), None)
    out = (f'<span class="sp-pill sp-pill-live"><span class="sp-dot sp-pulse" style="color:{BADGE[1]}"></span>'
           f'{BADGE[0]}</span>')
    if LAST_DATA:
        out += f'<span class="sp-pill">Último cierre {fmt_date(LAST_DATA)}</span>'
    if ref:
        day = "" if not LAST_DATA or ref["as_of_date"] == LAST_DATA else f" (cierre del {fmt_date(ref['as_of_date'])})"
        out += f'<span class="sp-pill">S&amp;P 500: {ui.num(ref["reference_price"])} puntos{day}</span>'
    ms = market_status()
    if ms:
        out += f'<span class="sp-pill">{ms}</span>'
    return out


def factors_html(show: dict) -> str:
    factors = show.get("top_factors") or {}
    sel_f = factors.get("selected", []) if isinstance(factors, dict) else factors
    if sel_f:
        return "".join(f'<div class="sp-factor"><span>{ui.esc(f["label"])}</span><span class="'
                       f'{"sp-up" if "alza" in str(f["direction"]) else "sp-down"}">'
                       f'{"▲" if "alza" in str(f["direction"]) else "▼"} empuja <b>{ui.esc(f["direction"])}</b>'
                       f'</span></div>' for f in sel_f)
    return ""


def factors_text(show: dict) -> str:
    """Texto cuando el modelo de este plazo no tiene factores propios que mostrar."""
    if show.get("clf_model") == "asia_shift":
        return ASIA_SHIFT_TXT
    return ("En la validación ningún modelo con variables mejoró de forma fiable a la referencia en este plazo, así "
            "que la estimación se basa en la **frecuencia histórica de subidas** y no depende de factores concretos "
            "del mercado actual.")


def footer() -> None:
    st.markdown(f'<div class="sp-foot">⚠️ {DISCLAIMER}<br>{SOURCES}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------------------------- barra lateral
def _goto(page: str) -> None:
    st.session_state["nav"] = page


def sidebar() -> str:
    with st.sidebar:
        st.markdown('<div class="sp-brand"><div class="sp-brand-logo"><span style="height:40%"></span>'
                    '<span style="height:65%"></span><span style="height:90%"></span></div><div>'
                    '<div class="sp-brand-name">S&amp;P 500<br>Predictor</div>'
                    '<div class="sp-brand-tag">Predice · Simula · Compara</div></div></div>', unsafe_allow_html=True)
        qp = st.query_params.get("p")
        keys = list(PAGES)
        page = st.radio("Navegación", keys, index=keys.index(qp) if qp in keys else 0, format_func=PAGES.get,
                        key="nav", label_visibility="collapsed")
        if st.query_params.get("p") != page:
            st.query_params["p"] = page
        st.markdown(f'<div class="sp-side-card"><span class="sp-dot sp-pulse" style="color:{BADGE[1]}"></span>'
                    f'<b>Modelo activo</b><br>{ui.esc(meta.get("version", "—"))}<br>'
                    f'Actualizado: {fmt_ts(meta.get("created_at_utc")).replace(" (hora de Madrid)", "")}<br>'
                    f'Datos: {ui.esc(BADGE[0].lower())}, cierre del {fmt_date(LAST_DATA)}</div>'
                    f'<div class="sp-side-card">Se actualiza solo cada día laborable, tras la sesión asiática.<br><br>'
                    f'{DISCLAIMER}</div>', unsafe_allow_html=True)
    return page


# ---------------------------------------------------------------------------------------------- INICIO
def accuracy_card(h: int) -> str:
    """Acierto direccional del modelo publicado: test fuera de muestra 2021-hoy y registro en vivo."""
    cand = metrics.get("selection", {}).get(str(h), {}).get("clf_candidate")
    test = metrics.get("horizons", {}).get(str(h), {}).get("test", {})
    row = test.get("clf", {}).get(cand) if cand else None
    kicker = f"Acierto direccional <small>· {LABELS[h]}</small>"
    if not row or row.get("accuracy") is None:
        return ui.card(kicker, "—", "No hay métricas del periodo de test.", cls="sp-wide")
    acc, n = float(row["accuracy"]), int(row["n"])
    bins = [b for b in test.get("reliability", []) if b.get("n")]
    up = sum(b["n"] * b["obs_freq"] for b in bins) / sum(b["n"] for b in bins) if bins else None
    preds = D["preds"]
    live = preds[preds["horizon"] == h] if not preds.empty else preds
    if not live.empty:
        off = live["official"] if "official" in live else pd.Series(True, index=live.index)
        live = live[(live["status"] == "evaluated") & off]
    if len(live):
        k = int(live["direction_correct"].sum())
        live_txt = f"{ui.pct(k / len(live), 0)} · {k} de {len(live)}"
        live_lbl = f"En vivo (desde el {fmt_date(live['as_of_date'].min())})"
    else:
        live_txt, live_lbl = "aún sin evaluar", "En vivo"
    rows = [(live_lbl, live_txt)]
    if up is not None:
        rows.append(("Veces que subió el S&P 500 (2021-hoy)", ui.pct(up, 1)))
    rows_html = "".join(f'<div class="sp-row"><span class="sp-lbl">{a}</span><span class="sp-val">{b}</span></div>'
                        for a, b in rows)
    left = (f'<div><div class="sp-big">{ui.pct(acc, 1)}</div>{ui.meter(acc, f"Acierto {ui.pct(acc, 1)}")}'
            f'<div class="sp-sub">Test fuera de muestra 2021-hoy: acertó si el S&amp;P 500 subía o no en '
            f'{ui.num(round(acc * n), 0)} de {ui.num(n, 0)} predicciones.</div></div>')
    right = (f'<div>{rows_html}<div class="sp-note" style="margin-top:.45rem">Las predicciones aún pendientes no '
             f'cuentan. Más detalle en «Histórico» y «Rendimiento del modelo».</div></div>')
    return (f'<div class="sp-card sp-wide"><div class="sp-kicker">{kicker}</div>'
            f'<div class="sp-split">{left}{right}</div></div>')


def regime_card() -> str:
    """Régimen de la última sesión según tendencia (media de 200 sesiones) y volatilidad (tercil a 10 años)."""
    reg = D["regime"]
    kicker = "Régimen de mercado"
    if not reg or reg.get("vol_tercile") is None or reg.get("trend_up") is None:
        return ui.card(kicker, "—", "No hay datos del régimen actual.", cls="sp-wide")
    up, vt = bool(reg["trend_up"]), int(reg["vol_tercile"])
    level = ui.VOL_LEVELS[vt]
    dist = vol = ""
    prices = D["prices"]
    if not prices.empty and prices.index[-1] == pd.Timestamp(reg["as_of_date"]):
        dist = f" ({ui.pct(prices['dist_sma200'].iloc[-1], 1, True)})"
        vol = f" ({ui.pct(prices['rv_20'].iloc[-1], 1)} anualizada)"
    third = {0: "más bajo", 1: "central", 2: "más alto"}[vt]
    explain = (f'<div class="sp-explain"><b>Tendencia {"alcista" if up else "bajista"}:</b> el S&amp;P 500 cierra '
               f'{"por encima" if up else "por debajo"} de su media de las últimas 200 sesiones{dist}.</div>'
               f'<div class="sp-explain"><b>Volatilidad {level}:</b> la de las últimas 20 sesiones{vol} está en el '
               f'tercio {third} de los últimos 10 años.</div>')
    left = (f'<div><div class="sp-regime">{"Alcista" if up else "Bajista"} · volatilidad {level}</div>'
            f'{ui.regime_grid(up, vt)}</div>')
    return (f'<div class="sp-card sp-wide"><div class="sp-kicker">{kicker} <small>· cierre del '
            f'{fmt_date(reg.get("as_of_date"))}</small></div><div class="sp-split">{left}<div>{explain}</div></div>'
            f'</div>')


def page_home() -> None:
    real, long_hist = market_series()
    art = ui.sparkline_svg(real.tail(130), label=f"Cierres reales del S&P 500 · últimas {min(len(real), 130)} "
                                                 "sesiones") if len(real) > 2 else ""
    ui.hero("📈 Previsión probabilística · S&amp;P 500", "¿Qué espera el modelo para el S&amp;P 500?",
            "Probabilidad de subida, rango de riesgo y escenarios para 1 día, 1 semana, 1 mes y 3 meses, recalculados "
            "cada día laborable. Prueba también el simulador Monte Carlo.", status_pills(), art)
    h = st.segmented_control("Horizonte", options=horizons(), format_func=lambda x: LABELS[x], default=5,
                             required=True, label_visibility="collapsed", key="h_sel") or 5
    show = selected_prediction(h)
    if show:
        p_up, er = float(show["prob_up"]), show.get("expected_return")
        k1, k2, k3, k4 = st.columns(4)
        cls = ui.signed_cls(p_up - 0.5)
        k1.markdown(ui.card(f"Probabilidad de subida <small>· {LABELS[h]}</small>",
                            f'<span class="{cls}">{ui.pct(p_up, 0)}</span>',
                            f"Retorno esperado <b class='{ui.signed_cls(er)}'>{ui.arrow(er)} {ui.pct(er, 2, True)}</b>"
                            f" · cierre del {fmt_date(show['target_date'])}", ui.prob_bar(p_up), cls="sp-kpi"),
                    unsafe_allow_html=True)
        bars = []
        for x in horizons():
            pv = (CURRENT.get(x) or {}).get("latest_valid")
            bars.append((LABELS[x], float(pv["prob_up"]) if pv else None))
        k2.markdown(ui.card("Subida por plazo <small>· P(subida)</small>", "", "", ui.horizon_bars(bars),
                            cls="sp-kpi"), unsafe_allow_html=True)
        ref = float(show["reference_price"])
        rows = ""
        if pd.notna(show.get("return_low")) and pd.notna(show.get("return_high")):
            for name, r, dot in (("Optimista (P90)", show["return_high"], ui.UP), ("Central", er, ui.ACCENT),
                                 ("Pesimista (P10)", show["return_low"], ui.DOWN)):
                rows += (f'<div class="sp-row"><span class="sp-lbl"><span class="sp-dot" style="color:{dot}"></span>'
                         f'{name}</span><span class="sp-mid">{ui.num(ref * (1 + r), 0)}</span>'
                         f'<span class="sp-val {ui.signed_cls(r)}">{ui.pct(r, 1, True)}</span></div>')
        k3.markdown(f'<div class="sp-card sp-kpi"><div class="sp-kicker">Escenarios probables <small>· '
                    f'{LABELS[h]}</small></div>{rows or "<div class=sp-sub>Sin rango disponible.</div>"}'
                    f'<div class="sp-sub" style="margin-top:auto">8 de cada 10 veces el cierre debería quedar entre '
                    f'el pesimista y el optimista.</div></div>', unsafe_allow_html=True)
        if pd.notna(show.get("vol_forecast")):
            move = show["vol_forecast"] * (h / 252) ** 0.5
            k4.markdown(ui.card(f"Riesgo esperado <small>· {LABELS[h]}</small>", ui.pct(show["vol_forecast"], 1),
                                "Volatilidad anualizada prevista",
                                f'<div style="margin-top:.6rem"><div class="sp-row"><span class="sp-lbl">Movimiento '
                                f'típico</span><span class="sp-val">±{ui.pct(move, 1)}</span></div>'
                                f'<div class="sp-row"><span class="sp-lbl">Caída de más del '
                                f'{ui.pct(-show["crash_threshold"], 0)}</span><span class="sp-val sp-down">'
                                f'{ui.pct(show["crash_prob"], 1)}</span></div></div>', cls="sp-kpi"),
                        unsafe_allow_html=True)
    a1, a2 = st.columns(2)
    a1.markdown(accuracy_card(h), unsafe_allow_html=True)
    a2.markdown(regime_card(), unsafe_allow_html=True)
    c1, c2 = st.columns([2.05, 1], gap="medium")
    with c1:
        with st.container(key="card_home_chart"):
            ui.section("Evolución del S&P 500 y previsión",
                       "Azul: cierres reales. Verde: retorno esperado de cada plazo y su rango del 80 %. Pasa el "
                       "ratón por los puntos para ver el detalle.")
            ui.plot(ui.forecast_chart(real, CURRENT, LABELS, long_history=long_hist), key="home_forecast")
    with c2:
        with st.container(key="card_home_quick"):
            simulator_ui.quick_simulator()
            st.button("Abrir el simulador completo →", width="stretch", key="go_sim", on_click=_goto,
                      args=("simulador",))
    if show:
        c3, c4 = st.columns([2.05, 1], gap="medium")
        with c3:
            with st.container(key="card_home_factors"):
                ui.section(f"Qué mueve la previsión a {LABELS[h].lower()}",
                           f"Modelo: {model_label(show.get('clf_model'))}")
                fh = factors_html(show)
                if fh:
                    st.markdown(fh, unsafe_allow_html=True)
                else:
                    st.markdown(factors_text(show))
                if without_asia(show):
                    st.markdown('<div class="sp-note" style="margin-top:.6rem">Calculada sin la sesión asiática: tras '
                                'este cierre fue festivo en Tokio, Sídney y Seúl.</div>', unsafe_allow_html=True)
                elif (meta.get("horizons", {}).get(str(h)) or {}).get("nowcast"):
                    st.markdown('<div class="sp-note" style="margin-top:.6rem">Incorpora la sesión asiática posterior '
                                'al cierre de Nueva York (Nikkei, ASX, Kospi): solo es válida si se consulta antes de '
                                'la apertura de EE. UU.</div>', unsafe_allow_html=True)
        with c4:
            with st.container(key="card_home_status"):
                ui.section("Estado del sistema")
                warn = [c for c in health.get("checks", []) if c["status"] in ("warning", "critical")]
                rows = [("Datos", f'<span style="color:{BADGE[1]}">● {BADGE[0]}</span>'),
                        ("Último cierre", fmt_date(LAST_DATA)),
                        ("Predicción calculada", fmt_ts(show.get("created_at_utc")).replace(" (hora de Madrid)", "")),
                        ("Avisos", str(len(warn)))]
                st.markdown("".join(f'<div class="sp-row"><span class="sp-lbl">{a}</span><span class="sp-val">{b}'
                                    f'</span></div>' for a, b in rows), unsafe_allow_html=True)
                if warn:
                    with st.expander("Ver avisos"):
                        for c in warn:
                            st.markdown(f"- **{c['status'].upper()}** · {c['message']}")


# ---------------------------------------------------------------------------------------------- PREDICCIONES
def page_predictions() -> None:
    ui.hero("Detalle por plazo", "Predicciones del modelo",
            "Probabilidad de que el S&amp;P 500 cierre por encima del último cierre, retorno esperado y riesgo para "
            "cada plazo. Un retorno exactamente nulo cuenta como «no sube».", status_pills())
    h = st.segmented_control("Plazo", options=horizons(), format_func=lambda x: LABELS[x], default=5, required=True,
                             label_visibility="collapsed", key="pred_h") or 5
    show = selected_prediction(h)
    if not show:
        return
    p_up, er = float(show["prob_up"]), show.get("expected_return")
    c1, c2, c3 = st.columns([1.1, 1.2, 1], gap="medium")
    with c1:
        with st.container(key="card_pred_gauge"):
            ui.section(f"Probabilidad de subida · {LABELS[h]}",
                       f"Cierre del {fmt_date(show['target_date'])} frente al del {fmt_date(show['as_of_date'])} "
                       f"({ui.num(show['reference_price'])} puntos)")
            ui.plot(ui.gauge(p_up), key=f"gauge_{h}")
            st.markdown(f'<div class="sp-note">Una probabilidad no es una certeza: con un {ui.pct(p_up, 0)} de subida,'
                        f' {round(10 * (1 - p_up))} de cada 10 veces el índice no sube.</div>', unsafe_allow_html=True)
    with c2:
        lo, hi = show.get("return_low"), show.get("return_high")
        extra = ui.range_bar(lo, er, hi) if pd.notna(lo) and pd.notna(hi) else ""
        method = ("ajustado a la volatilidad actual" if show.get("range_method") == "vol_scaled"
                  else "histórico, igual en cualquier contexto")
        st.markdown(ui.card(f"Retorno esperado <small>· {LABELS[h]}</small>",
                            f'<span class="{ui.signed_cls(er)}">{ui.pct(er, 2, True)}</span>',
                            "Es un promedio estimado, no un objetivo: el resultado real puede ser negativo.",
                            extra + (f'<div class="sp-sub">Rango probable (80 %): {ui.pct(lo, 1, True)} a '
                                     f'{ui.pct(hi, 1, True)}, {method}. La marca blanca es el retorno esperado y la '
                                     f'línea discontinua el 0 %.</div>' if extra else ""), cls="sp-kpi"),
                    unsafe_allow_html=True)
    with c3:
        if pd.notna(show.get("vol_forecast")):
            move = show["vol_forecast"] * (h / 252) ** 0.5
            st.markdown(ui.card(f"Riesgo esperado <small>· {LABELS[h]}</small>", ui.pct(show["vol_forecast"], 1),
                                "Volatilidad anualizada prevista",
                                f'<div style="margin-top:.6rem"><div class="sp-row"><span class="sp-lbl">Movimiento '
                                f'típico en el periodo</span><span class="sp-val">±{ui.pct(move, 1)}</span></div>'
                                f'<div class="sp-row"><span class="sp-lbl">Caída de más del '
                                f'{ui.pct(-show["crash_threshold"], 0)}</span><span class="sp-val sp-down">'
                                f'{ui.pct(show["crash_prob"], 1)}</span></div></div>'
                                '<div class="sp-sub">El riesgo indica cuánto puede moverse el mercado, no hacia '
                                'dónde.</div>', cls="sp-kpi"), unsafe_allow_html=True)
    if without_asia(show):
        st.info("Esta estimación se ha calculado **sin la sesión asiática**: tras este cierre fue festivo en Tokio, "
                "Sídney y Seúl. Solo es válida si se consulta antes de la próxima apertura de EE. UU.")
    elif (meta.get("horizons", {}).get(str(h)) or {}).get("nowcast"):
        st.info("Esta estimación incorpora la **sesión asiática posterior al cierre de Nueva York** (Nikkei, ASX, "
                "Kospi), que se conoce antes de la apertura de EE. UU. Solo es válida si se consulta antes de esa "
                "apertura; parte de esa información ya se refleja en los futuros del S&P 500.")
    with st.container(key="card_pred_all"):
        ui.section("Todas las previsiones de hoy")
        rows = []
        for x in horizons():
            p = (CURRENT.get(x) or {}).get("latest_valid")
            if not p:
                continue
            rows.append({"Plazo": LABELS[x], "Vence": fmt_date(p["target_date"]), "P(subida)": p["prob_up"],
                         "Retorno esperado": p.get("expected_return"), "Rango 80 % (mín.)": p.get("return_low"),
                         "Rango 80 % (máx.)": p.get("return_high"), "Volatilidad": p.get("vol_forecast"),
                         "Prob. caída fuerte": p.get("crash_prob"), "Modelo": model_label(p.get("clf_model"))})
        pct_cols = ["P(subida)", "Retorno esperado", "Rango 80 % (mín.)", "Rango 80 % (máx.)", "Volatilidad",
                    "Prob. caída fuerte"]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config={
            c: st.column_config.NumberColumn(format="percent") for c in pct_cols} | {
            "P(subida)": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)})
        missing = [LABELS[x] for x in D["latest"] if x not in CURRENT]
        if missing:
            st.caption(f"Sin predicción válida con el último cierre: {', '.join(missing)}.")
    c4, c5 = st.columns([1.4, 1], gap="medium")
    with c4:
        with st.container(key="card_pred_factors"):
            ui.section("Principales factores", f"Modelo: {model_label(show.get('clf_model'))}")
            fh = factors_html(show)
            if show.get("clf_model") == "asia_shift":
                st.markdown(ASIA_SHIFT_TXT + ("" if fh else " Hoy la sesión asiática no desplaza la estimación."))
            if fh:
                st.markdown(fh, unsafe_allow_html=True)
            elif show.get("clf_model") != "asia_shift":
                st.markdown(factors_text(show))
            factors = show.get("top_factors") or {}
            ch_f = factors.get("challenger", []) if isinstance(factors, dict) else []
            if show.get("challenger_model"):
                with st.expander("Modelo experimental (no seleccionado)"):
                    st.markdown(
                        f"**{model_label(show['challenger_model'])}** estima un **"
                        f"{ui.pct(show['challenger_prob_up'], 0)}** de subida y un retorno esperado de **"
                        f"{ui.pct(show['challenger_expected_return'], 2, True)}**. No se usa como estimación principal "
                        "porque no mejoró a la referencia en la validación histórica. Sus factores describen cómo usa "
                        "las variables; no son relaciones causales.")
                    if ch_f:
                        st.markdown("".join(f'<div class="sp-factor"><span>{ui.esc(f["label"])}</span><span>'
                                            f'{ui.esc(f["direction"])}</span></div>' for f in ch_f),
                                    unsafe_allow_html=True)
    with c5:
        with st.container(key="card_pred_market"):
            ui.section("Estado actual del mercado")
            prices = D["prices"]
            if not prices.empty:
                last, prev = prices["close"].iloc[-1], prices["close"].iloc[-2]
                ch = last / prev - 1
                trend = prices["dist_sma200"].iloc[-1]
                rows = [("Cierre del S&P 500", f'{ui.num(last)} <span class="{ui.signed_cls(ch)}">'
                                               f'{ui.pct(ch, 2, True)}</span>'),
                        ("VIX (miedo esperado)", ui.num(prices["vix_level"].iloc[-1], 1)),
                        ("Frente a la media de 200 sesiones", f'<span class="{ui.signed_cls(trend)}">'
                                                              f'{ui.pct(trend, 1, True)}</span>'),
                        ("Volatilidad de 20 sesiones", ui.pct(prices["rv_20"].iloc[-1], 1))]
            else:
                rows = [("Cierre de referencia", ui.num(show["reference_price"])),
                        ("Fecha", fmt_date(show["as_of_date"]))]
            st.markdown("".join(f'<div class="sp-row"><span class="sp-lbl">{a}</span><span class="sp-val">{b}'
                                f'</span></div>' for a, b in rows), unsafe_allow_html=True)
            if prices.empty:
                st.caption("La versión pública no muestra series de precios ni de volatilidad por las licencias de "
                           "los proveedores de datos.")
    st.caption(f"Predicción calculada el {fmt_ts(show['created_at_utc'])} con datos hasta el cierre del "
               f"{fmt_date(show['as_of_date'])} · modelo {show['model_version']} · datos {show['data_version']}")


# ---------------------------------------------------------------------------------------------- HISTÓRICO
def page_history() -> None:
    ui.hero("Registro en vivo", "Histórico de predicciones",
            "Cada predicción se guarda antes de conocer el resultado y se evalúa al vencer. Las pendientes no cuentan "
            "como aciertos ni como errores.", status_pills())
    preds = D["preds"]
    if preds.empty:
        st.info("Aún no hay predicciones registradas.")
        return
    hsel = st.segmented_control("Plazo", options=horizons(), format_func=lambda x: LABELS[x], default=1,
                                required=True, label_visibility="collapsed", key="hist_h") or 1
    p = preds[preds["horizon"] == hsel].sort_values(["as_of_date", "created_at_utc"], ascending=False)
    off = p["official"] if "official" in p else pd.Series(True, index=p.index)
    ev = p[(p["status"] == "evaluated") & off]
    c1, c2, c3 = st.columns(3)
    c1.metric("Evaluadas", len(ev), help="Solo la predicción oficial de cada día: la última válida emitida.")
    c2.metric("Pendientes", int(((p["status"] == "pending") & off).sum()))
    c3.metric("Acierto direccional (evaluadas)", ui.pct(ev["direction_correct"].mean(), 1) if len(ev) else "—")
    live = p[off & (p["status"] != "invalid")]
    if not live.empty:
        with st.container(key="card_hist_live"):
            today = ui.today_madrid()
            start = pd.to_datetime(preds.loc[preds["status"] != "invalid", "as_of_date"]).min()
            ses = "la sesión anterior" if hsel == 1 else f"{hsel} sesiones antes"
            ui.section("Valor real vs. predicho",
                       f"Desde el inicio de la evaluación en vivo ({start:%d/%m/%Y}) hasta hoy ({today:%d/%m/%Y}). "
                       f"Rojo: cierre real. Azul: el valor que el modelo predijo para ese cierre en {ses}; un punto "
                       "hueco aún no tiene resultado.")
            ui.plot(ui.live_price_chart(preds, hsel, today), key=f"live_price_{hsel}")
        with st.expander("Probabilidad de subida emitida y acierto acumulado"):
            ui.plot(ui.live_prob_chart(live), key=f"live_prob_{hsel}")
        if ev.empty:
            first_due = pd.to_datetime(live["target_date"]).min()
            st.caption(f"Aún no ha vencido ninguna predicción a este plazo; la primera vence con el cierre del "
                       f"{first_due:%d/%m/%Y}.")
        elif len(ev) < 30:
            st.caption(f"Con {len(ev)} predicciones evaluadas el acierto todavía no es estadísticamente "
                       "significativo; hacen falta varias semanas de registro.")
    with st.container(key="card_hist_table"):
        ui.section("Detalle de las predicciones")
        show_cols = {"as_of_date": "Fecha", "target_date": "Vence", "reference_price": "Precio ref.",
                     "prob_up": "P(subida)", "expected_return": "Retorno esperado", "status": "Estado",
                     "realized_return": "Retorno real", "direction_correct": "¿Acertó?", "model_version": "Modelo"}
        t = p[list(show_cols)].rename(columns=show_cols).copy()
        t["Estado"] = t["Estado"].map({"pending": "Pendiente", "evaluated": "Evaluada", "invalid": "No válida"})
        t["¿Acertó?"] = t["¿Acertó?"].map({1: "Sí", 0: "No"}).fillna("—")
        t["Oficial"] = off.map({True: "Sí", False: "No (sustituida)"}).values
        st.dataframe(t, hide_index=True, width="stretch", column_config={
            "P(subida)": st.column_config.NumberColumn(format="percent"),
            "Retorno esperado": st.column_config.NumberColumn(format="percent"),
            "Retorno real": st.column_config.NumberColumn(format="percent"),
            "Precio ref.": st.column_config.NumberColumn(format="%.2f")})
    with st.container(key="card_hist_bt"):
        ui.section("Simulación histórica (backtest walk-forward)",
                   "No son predicciones emitidas en tiempo real: son estimaciones fuera de muestra que el sistema "
                   "habría producido entrenando cada año solo con el pasado.")
        hb = st.segmented_control("Plazo del backtest", options=horizons(), format_func=lambda x: LABELS[x],
                                  default=5, required=True, key="bt_h") or 5
        bt = service.backtest_series(hb)
        if bt.empty:
            by_year = metrics.get("horizons", {}).get(str(hb), {}).get("by_year_full_clf", {})
            if by_year:
                sel_c = metrics["selection"][str(hb)]["clf_candidate"]
                yb = pd.DataFrame(by_year).T
                cols = {f"{sel_c}|accuracy": "Acierto (seleccionado)", f"{sel_c}|log_loss": "Log loss (seleccionado)",
                        "hist_mean|log_loss": "Log loss (frecuencia histórica)", "n": "Sesiones"}
                yb = yb[[c for c in cols if c in yb.columns]].rename(columns=cols)
                st.caption("Resumen anual del backtest (la serie diaria solo está en la versión local).")
                st.dataframe(yb, width="stretch", column_config={
                    "Acierto (seleccionado)": st.column_config.NumberColumn(format="percent"),
                    "Sesiones": st.column_config.NumberColumn(format="%d")})
            else:
                st.info("No hay resultados de backtest disponibles.")
        else:
            cand = metrics.get("selection", {}).get(str(hb), {}).get("clf_candidate")
            ui.plot(ui.backtest_chart(bt, f"Modelo seleccionado: {model_label(cand)}"), key=f"bt_{hb}")
            done = bt.dropna(subset=["y"])
            yearly = done.groupby(done.index.year).apply(lambda g: pd.Series({
                "Sesiones": len(g), "P(subida) media": g["prob_up"].mean(), "Subidas reales": g["y"].mean(),
                "Acierto": ((g["prob_up"] > 0.5) == (g["y"] > 0.5)).mean()}))
            st.dataframe(yearly, width="stretch", column_config={c: st.column_config.NumberColumn(format="percent")
                                                                 for c in ["P(subida) media", "Subidas reales",
                                                                           "Acierto"]})


# ---------------------------------------------------------------------------------------------- RENDIMIENTO
def page_performance() -> None:
    ui.hero("Validación fuera de muestra", "Rendimiento del modelo",
            "Cómo se han comportado los modelos en la validación (2010-2020) y en el periodo de test (2021-hoy), que "
            "no se usó para elegirlos.", status_pills())
    if not metrics:
        st.info("No hay métricas generadas.")
        return
    hp = st.segmented_control("Plazo", options=horizons(), format_func=lambda x: LABELS[x], default=5,
                              required=True, label_visibility="collapsed", key="perf_h") or 5
    hs = metrics["horizons"][str(hp)]
    sel = metrics["selection"][str(hp)]
    win = st.segmented_control("Periodo", ["test", "validation"], default="test", required=True, key="perf_win",
                               format_func=lambda x: "Test final 2021-hoy" if x == "test"
                               else "Validación 2010-2020") or "test"
    with st.container(key="card_perf_tables"):
        ui.section("Modelos comparados", f"Seleccionado (solo con la validación 2010-2020): clasificación "
                                         f"{model_label(sel['clf_candidate'])}, regresión {model_label(sel['reg_model'])}")
        clf = pd.DataFrame(hs[win]["clf"]).T
        keep = ["n", "accuracy", "roc_auc", "brier", "log_loss", "ece", "d_log_loss", "dm_p_log_loss"]
        names = {"n": "N", "accuracy": "Acierto", "roc_auc": "ROC-AUC", "brier": "Brier", "log_loss": "Log loss",
                 "ece": "Error calibración", "d_log_loss": "Δ log loss vs ref", "dm_p_log_loss": "p-valor DM"}
        st.markdown("**Clasificación (subida / bajada)** — menor log loss y Brier es mejor; Δ negativo = mejora")
        st.dataframe(clf[keep].rename(columns=names).sort_values("Log loss"), width="stretch",
                     column_config={"Acierto": st.column_config.NumberColumn(format="percent")})
        reg = pd.DataFrame(hs[win]["reg"]).T
        rk = ["n", "mae", "rmse", "r2_oos_vs_zero", "r2_oos_vs_hist_mean", "directional_accuracy", "dm_p_mse"]
        st.markdown("**Regresión (retorno esperado)** — R² fuera de muestra negativo = peor que la referencia")
        st.dataframe(reg[[c for c in rk if c in reg]].rename(columns={
            "n": "N", "mae": "MAE", "rmse": "RMSE", "r2_oos_vs_zero": "R² vs 0", "r2_oos_vs_hist_mean": "R² vs media",
            "directional_accuracy": "Acierto de signo", "dm_p_mse": "p-valor DM"}).sort_values("RMSE"),
            width="stretch", column_config={"Acierto de signo": st.column_config.NumberColumn(format="percent")})
    cA, cB = st.columns(2, gap="medium")
    with cA:
        with st.container(key="card_perf_calib"):
            ui.section("Calibración del modelo seleccionado", "Cuando dijo X %, ¿cuántas veces subió?")
            ui.plot(ui.reliability_chart(hs["validation"]["reliability"], hs["test"]["reliability"]),
                    key=f"calib_{hp}")
    with cB:
        with st.container(key="card_perf_years"):
            ui.section("Evolución anual del log loss (2000-hoy)", "Menor es mejor")
            cands = list(dict.fromkeys([sel["clf_candidate"], sel["clf_best_baseline"], "hist_mean",
                                        sel.get("clf_best_advanced", "xgboost")]))
            ui.plot(ui.by_year_chart(hs["by_year_full_clf"], cands), key=f"years_{hp}")
    rs = service.risk_summary().get("horizons", {}).get(str(hp))
    if rs:
        with st.container(key="card_perf_risk"):
            ui.section("Riesgo: volatilidad, rango probable y caídas fuertes")
            wl = "test" if win == "test" else "validation"
            vt = pd.DataFrame(rs["vol"][wl]["table"]).T[["n", "rmse_log", "r2_vs_ref", "r2_vs_hist", "corr", "dm_p"]]
            st.caption(f"Volatilidad futura — seleccionado `{rs['vol']['selected']}`; referencia "
                       f"`{rs['vol'][wl]['ref']}`. R² > 0 = mejor que la referencia.")
            st.dataframe(vt.rename(columns={"n": "N", "rmse_log": "RMSE (log)", "r2_vs_ref": "R² vs ref",
                                            "r2_vs_hist": "R² vs media", "corr": "Correlación", "dm_p": "p-valor DM"})
                         .sort_values("RMSE (log)"), width="stretch")
            ct = pd.DataFrame(rs["crash"][wl]["table"]).T[["n", "base_rate", "log_loss", "auc", "ece", "d_log_loss",
                                                            "dm_p"]]
            st.caption(f"Caída fuerte (< {rs['crash']['threshold']:.0%}) — seleccionado `{rs['crash']['selected']}`.")
            st.dataframe(ct.rename(columns={"n": "N", "base_rate": "Frecuencia", "log_loss": "Log loss", "auc": "AUC",
                                            "ece": "Error calibración", "d_log_loss": "Δ log loss vs ref",
                                            "dm_p": "p-valor DM"}).sort_values("Log loss"), width="stretch",
                         column_config={"Frecuencia": st.column_config.NumberColumn(format="percent")})
            rt = pd.DataFrame(rs["range"][wl]["table"]).T
            st.caption(f"Rango del 80 % — seleccionado `{rs['range']['selected']}`. La cobertura debería estar cerca "
                       "del 80 %.")
            st.dataframe(rt[[c for c in ["n", "coverage", "below", "above", "mean_width", "pinball", "dm_p"]
                             if c in rt]].rename(columns={"n": "N", "coverage": "Cobertura", "below": "Por debajo",
                                                          "above": "Por encima", "mean_width": "Anchura media",
                                                          "pinball": "Pérdida pinball", "dm_p": "p-valor DM"}),
                         width="stretch", column_config={c: st.column_config.NumberColumn(format="percent")
                                                         for c in ["Cobertura", "Por debajo", "Por encima",
                                                                   "Anchura media"]})
    with st.container(key="card_perf_imp"):
        ui.section("Importancia global de las variables",
                   "Cuánto usa cada modelo cada variable de media en las últimas 1.500 sesiones de entrenamiento. No "
                   "implica causalidad.")
        hm = meta.get("horizons", {}).get(str(hp), {})
        blocks = [("Modelo seleccionado", hm.get("clf", {}))]
        if hm.get("challenger"):
            blocks.append(("Modelo experimental (no seleccionado)", hm["challenger"].get("clf", {})))
        for col, (title, part) in zip(st.columns(len(blocks)), blocks):
            with col:
                st.caption(f"{title}: {model_label(part.get('model'))}")
                gi = part.get("global_importance") or []
                if gi:
                    ui.plot(ui.importance_chart(gi), key=f"imp_{hp}_{title}")
                elif part.get("model") == "asia_shift":
                    st.markdown(ASIA_SHIFT_TXT)
                else:
                    st.markdown("Este modelo no usa variables (frecuencia histórica de subidas).")


# ---------------------------------------------------------------------------------------------- arranque
PAGE = sidebar()
{"inicio": page_home, "predicciones": page_predictions, "simulador": simulator_ui.simulator_page,
 "historico": page_history, "rendimiento": page_performance}[PAGE]()
footer()
