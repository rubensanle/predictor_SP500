"""Aplicación web informativa: previsión probabilística del S&P 500.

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

from app import assistant_ui  # noqa: E402
from app import components as ui  # noqa: E402
from src.inference import service  # noqa: E402
from src.utils.config import get_sources, horizons  # noqa: E402

st.set_page_config(page_title="Previsión S&P 500", page_icon="📈", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)
assistant_ui.load_secrets_into_env()   # claves y URL de la base de datos del asistente (Streamlit secrets → entorno)
BOOT = assistant_ui.bootstrap()
assistant_ui.sidebar_account(BOOT)

DISCLAIMER = ("Herramienta <b>informativa y experimental</b>: no es asesoramiento financiero ni una "
              "recomendación personalizada, y no garantiza resultados.")
DISCLAIMER_FULL = ("Esta aplicación es una herramienta informativa y experimental. No constituye asesoramiento "
                   "financiero, recomendación personalizada ni garantía de resultados. Las previsiones pueden fallar "
                   "y el usuario no debe tomar decisiones económicas relevantes basándose exclusivamente en ellas.")
HORIZON_HELP = {1: "la próxima sesión bursátil", 5: "las próximas 5 sesiones (≈ 1 semana)",
                20: "las próximas 20 sesiones (≈ 1 mes)", 60: "las próximas 60 sesiones (≈ 3 meses)"}
MODEL_NAMES = {"hist_mean": "Frecuencia histórica (referencia)", "zero": "Sin información (50 %)",
               "logistic": "Regresión logística", "linear": "Regresión lineal", "xgboost": "XGBoost",
               "lightgbm": "LightGBM",
               "asia_shift": "Frecuencia histórica ajustada por la sesión asiática"}
ASIA_SHIFT_TXT = ("Parte de la **frecuencia histórica de subidas** a este plazo y la desplaza según la **sesión "
                  "asiática posterior al cierre de Nueva York**, descontada la parte que solo reacciona al día que ya "
                  "ha cerrado y escalada por la volatilidad. Tiene un único parámetro y cambia la probabilidad poco "
                  "(1,2 puntos de media).")


@st.cache_data(ttl=300)
def load_all():
    return {"latest": service.latest_valid_by_horizon(), "metrics": service.metrics_summary(),
            "health": service.health(), "meta": service.model_metadata(), "catalog": service.feature_catalog(),
            "prices": service.price_history(400), "preds": service.predictions_frame(),
            "quality": service.data_quality(), "rel": service.prediction_reliability()}


def model_label(m: str | None) -> str:
    if not m:
        return "—"
    base, *cal = m.split("+")
    name = MODEL_NAMES.get(base, base)
    return f"{name} (calibración {cal[0]})" if cal else name


D = load_all()
health, metrics, meta = D["health"], D["metrics"], D["meta"]

# ------------------------------------------------------------------ Cabecera
def fmt_ts(ts: str | None) -> str:
    if not ts:
        return "—"
    try:
        t = pd.Timestamp(ts)
        t = t.tz_localize("UTC") if t.tzinfo is None else t
        return t.tz_convert("Europe/Madrid").strftime("%d/%m/%Y %H:%M") + " (hora de Madrid)"
    except (ValueError, TypeError):
        return str(ts)


def market_status() -> str:
    try:
        from src.utils.market_calendar import get_calendar, is_session
        now = pd.Timestamp.now(tz="UTC")
        today = now.tz_convert("America/New_York").normalize().tz_localize(None)
        if is_session(today):
            cal = get_calendar()
            if cal.session_open(today) <= now < cal.session_close(today):
                return "Mercado abierto: la previsión usa el último cierre completo"
        return "Mercado cerrado"
    except Exception:  # noqa: BLE001
        return ""


status = health.get("status", "desconocido")
badge = {"ok": ("Datos al día", ui.UP), "warning": ("Datos con avisos", "#b8860b"),
         "critical": ("Datos no fiables", ui.DOWN)}.get(status, ("Estado desconocido", ui.NEUTRAL))
last_data = (D["quality"].get("panel") or {}).get("last_date", "—")
st.markdown("## S&P 500 · Previsión informativa")
st.markdown(f'<span class="sp-pill" style="color:{badge[1]};border-color:{badge[1]}">● {badge[0]}</span> '
            f'<span class="sp-sub">Último cierre: <b>{last_data}</b> · {ui.esc(market_status())} · comprobado '
            f'{fmt_ts(health.get("generated_at_utc"))}</span>', unsafe_allow_html=True)
st.markdown(f'<div class="sp-disclaimer">⚠️ {DISCLAIMER}</div>', unsafe_allow_html=True)

tab_dash, tab_chat, tab_sim, tab_hist, tab_perf, tab_space, tab_method = st.tabs(
    ["Panel", "Asistente", "Simulador", "Histórico", "Rendimiento del modelo", "Mi espacio", "Metodología"])

# ------------------------------------------------------------------ ASISTENTE, SIMULADOR, MI ESPACIO
for _tab, _render in ((tab_chat, lambda: assistant_ui.chat_tab(BOOT)), (tab_sim, assistant_ui.simulator_tab),
                      (tab_space, assistant_ui.my_space_tab)):
    with _tab:
        try:
            _render()
        except Exception as _exc:  # noqa: BLE001 - un fallo aquí no debe tumbar el panel de predicciones
            if type(_exc).__name__ in ("RerunException", "StopException"):
                raise
            import logging
            logging.getLogger(__name__).exception("Fallo en la sección del asistente")
            st.error("Esta sección no está disponible ahora mismo. El resto de la aplicación sigue funcionando.")

# ------------------------------------------------------------------ PANEL
with tab_dash:
    prices = D["prices"]
    st.markdown("##### ¿Para qué plazo?")
    labels = {h: service.HORIZON_UI[h] for h in horizons()}
    h = st.segmented_control("Horizonte", options=horizons(), format_func=lambda x: labels[x], default=5,
                             required=True, label_visibility="collapsed", key="h_sel")
    h = h or 5
    item = D["latest"].get(h)
    if not item:
        st.info("Todavía no hay ninguna predicción registrada para este horizonte. El proceso diario "
                "(`python -m scripts.run_daily`) la generará tras el próximo cierre.")
    else:
        latest, valid = item["latest"], item["latest_valid"]
        show = valid
        if latest["status"] == "invalid":
            st.error(f"La predicción más reciente ({latest['as_of_date']}) no se muestra porque los datos no son "
                     f"fiables: {latest.get('invalid_reason') or ''}")
            if valid:
                st.warning(f"Se muestra la última predicción válida, del cierre del {valid['as_of_date']} "
                           "(puede estar desactualizada).")
        if show:
            hs = metrics.get("horizons", {}).get(str(h), {})
            conf = hs.get("confidence") or {}
            p_up = float(show["prob_up"])
            colA, colB = st.columns([3, 2])
            with colA:
                st.markdown(ui.card(f"Probabilidad estimada · {labels[h]}", f"{ui.pct(p_up, 0)} de subida",
                                    f"Estimación para {HORIZON_HELP[h]}: cierre el {show['target_date']} frente al "
                                    f"cierre del {show['as_of_date']} ({ui.num(show['reference_price'])} puntos).",
                                    ui.prob_bar(p_up)), unsafe_allow_html=True)
                st.caption("P(bajada) = 100 % − P(subida). Un retorno exactamente nulo cuenta como «no sube». "
                           "Una probabilidad no es una certeza: con un 60 % de subida, 4 de cada 10 veces baja.")
            with colB:
                er = show.get("expected_return")
                st.markdown(ui.card("Retorno esperado", ui.pct(er, 2, sign=True),
                                    "Es un promedio estimado, no un objetivo: el resultado real puede ser negativo."),
                            unsafe_allow_html=True)
                rel_h = (D["rel"].get("horizons") or {}).get(str(h)) or {}
                level = rel_h.get("category") or conf.get("level", "—")
                reasons = rel_h.get("reasons") or []
                sub = " ".join(ui.esc(r) for r in reasons[:2]) or (
                    f"Calibración histórica: <b>{ui.esc(conf.get('calibration', '—'))}</b>.")
                if meta.get("version") and show.get("model_version") != meta.get("version"):
                    sub += ("<br>Predicción emitida con la versión anterior del modelo; la próxima ejecución diaria "
                            "usará la versión actual.")
                st.markdown(ui.card("Fiabilidad histórica de la dirección", ui.conf_span(level), sub),
                            unsafe_allow_html=True)
            if (meta.get("horizons", {}).get(str(h)) or {}).get("nowcast"):
                st.info("Esta estimación incorpora la **sesión asiática posterior al cierre de Nueva York** (Nikkei, "
                        "ASX, Kospi), que se conoce antes de la apertura de EE. UU. Solo es válida si se consulta antes "
                        "de esa apertura; parte de esa información ya se refleja en los futuros del S&P 500.")
            # ---- Bloque A: riesgo esperado (volatilidad, rango probable, caída fuerte)
            if pd.notna(show.get("vol_forecast")):
                rconf = show.get("risk_confidence") or {}
                if isinstance(rconf, str):
                    import json as _json
                    rconf = _json.loads(rconf)
                st.markdown(f"#### Riesgo esperado · {labels[h]}")
                r1, r2, r3 = st.columns(3)
                with r1:
                    st.markdown(ui.card("Volatilidad esperada", ui.pct(show["vol_forecast"], 1),
                                        f"Anualizada. Movimiento típico en el periodo: ±"
                                        f"{ui.pct(show['vol_forecast'] * (h / 252) ** 0.5, 1)}.<br>"
                                        f"{ui.conf_span(rconf.get('vol'))}"), unsafe_allow_html=True)
                with r2:
                    lo, hi = show.get("return_low"), show.get("return_high")
                    method = ("ajustado a la volatilidad actual" if show.get("range_method") == "vol_scaled"
                              else "histórico, igual en cualquier contexto")
                    st.markdown(ui.card("Rango probable (80 %)", f"{ui.pct(lo, 1, sign=True)} a {ui.pct(hi, 1, sign=True)}",
                                        f"En 8 de cada 10 casos el retorno del periodo debería caer aquí (rango {method})."
                                        f"<br>{ui.conf_span(rconf.get('range'))}"), unsafe_allow_html=True)
                with r3:
                    st.markdown(ui.card(f"Probabilidad de caída fuerte",
                                        ui.pct(show["crash_prob"], 1),
                                        f"Probabilidad de que el índice caiga más de un "
                                        f"{ui.pct(-show['crash_threshold'], 0)} en el periodo."
                                        f"<br>{ui.conf_span(rconf.get('crash'))}"), unsafe_allow_html=True)
                st.caption("El riesgo (cuánto puede moverse el mercado) es bastante más predecible que la dirección. "
                           "Estas estimaciones no indican hacia dónde irá el mercado.")
            with st.expander("¿Qué significa «fiabilidad» aquí?"):
                st.markdown(
                    "Son tres cosas distintas:\n"
                    "- **Probabilidad**: lo que estima hoy el modelo para este plazo.\n"
                    "- **Fiabilidad histórica**: cómo se han comportado fuera de muestra (desde 2010) las "
                    "probabilidades que emite este modelo: si distinguen los periodos de subida de los de bajada "
                    "(discriminación), si un 60 % ha acabado en subida ~60 % de las veces (calibración) y si eso se "
                    "mantiene año a año. No es la probabilidad de acertar.\n"
                    "- **Incertidumbre**: cuánto puede moverse el índice (volatilidad y rango del 80 %). Existe "
                    "aunque el modelo sea fiable.")
                if reasons:
                    st.markdown("**Por qué esta categoría:**\n" + "\n".join(f"- {r}" for r in reasons))
                live = rel_h.get("live") or {}
                if live.get("n"):
                    st.markdown(f"**En vivo** (predicciones oficiales vencidas desde el {live.get('first')}): "
                                f"{live['hits']} de {live['n']} con la dirección acertada. Con menos de 30 "
                                "evaluaciones es una muestra anecdótica.")
                st.caption("Criterios: alta = límite inferior del intervalo del AUC ≥ 0,60, ECE ≤ 3 puntos, AUC > 0,5 "
                           "en ≥ 75 % de los años y ≥ 100 observaciones independientes; moderada = límite inferior "
                           "> 0,52, AUC ≥ 0,55, ECE ≤ 5 puntos, ≥ 60 % de los años y ≥ 50 independientes; evidencia "
                           "insuficiente con < 30 independientes; limitada en el resto. El acierto direccional no "
                           "decide la categoría porque depende de la tendencia del mercado.")
            # ---- Ronda 5: evidencia histórica de la probabilidad y fiabilidad en el régimen actual
            ev = service.evidence_for(h, p_up)
            if ev:
                txt = (f"Cuando el sistema estimó entre un {ui.pct(ev['p_low'], 0)} y un {ui.pct(ev['p_high'], 0)} "
                       f"(backtest fuera de muestra desde 2000; ≈{ev['n_eff']:.0f} periodos independientes de "
                       f"{labels[h].lower()}), el índice subió un <b>{ui.pct(ev['obs_freq'], 0)}</b> de las veces "
                       f"(IC 95 %: {ui.pct(ev['ci_low'], 0)}–{ui.pct(ev['ci_high'], 0)}).")
                rr = service.regime_reliability(h)
                warn = []
                for key in ("by_vol_regime", "by_trend"):
                    row = rr.get(key)
                    if row and not row["pred_inside_ci"]:
                        warn.append(f"con <b>{ui.esc(row['regime'])}</b> la frecuencia real fue "
                                    f"{ui.pct(row['obs_freq'], 0)} (IC 95 % {ui.pct(row['ci_low'], 0)}–"
                                    f"{ui.pct(row['ci_high'], 0)}) frente a un {ui.pct(row['mean_pred'], 0)} estimado")
                note = ("<br>⚠️ Fiabilidad menor en el contexto actual: " + "; ".join(warn) + "."
                        if warn else "<br>En el régimen actual de volatilidad y tendencia, la probabilidad ha estado "
                                     "históricamente dentro del margen de error.")
                st.markdown(ui.card("Evidencia histórica de esta probabilidad", ui.pct(ev["obs_freq"], 0) +
                                    " de subidas observadas", txt + note), unsafe_allow_html=True)
            st.markdown("#### Principales factores")
            factors = show.get("top_factors") or {}
            sel_f = factors.get("selected", []) if isinstance(factors, dict) else factors
            if not sel_f and show.get("clf_model") == "asia_shift":
                st.markdown(f"El modelo seleccionado para este plazo es **{model_label(show['clf_model'])}**. "
                            + ASIA_SHIFT_TXT + " Hoy la sesión asiática no desplaza la estimación.")
            elif not sel_f:
                st.markdown(
                    f"El modelo seleccionado para este plazo es **{model_label(show['clf_model'])}**: en la "
                    "validación ningún modelo con variables mejoró de forma fiable a esta referencia, así que la "
                    "estimación se basa en la **frecuencia histórica de subidas** a este plazo y no depende de "
                    "factores concretos del mercado actual.")
            else:
                if show.get("clf_model") == "asia_shift":
                    st.markdown(f"El modelo seleccionado para este plazo es **{model_label(show['clf_model'])}**. "
                                + ASIA_SHIFT_TXT)
                st.markdown("".join(f'<div class="sp-factor"><span>{ui.esc(f["label"])}</span><span>empuja '
                                    f'<b>{f["direction"]}</b></span></div>' for f in sel_f), unsafe_allow_html=True)
            ch_f = factors.get("challenger", []) if isinstance(factors, dict) else []
            if show.get("challenger_model"):
                with st.expander("Modelo experimental (no seleccionado)"):
                    st.markdown(
                        f"**{model_label(show['challenger_model'])}** estima un **{ui.pct(show['challenger_prob_up'], 0)}"
                        f"** de subida y un retorno esperado de **{ui.pct(show['challenger_expected_return'], 2, True)}**"
                        ". No se usa como estimación principal porque **no superó** a la referencia en la validación "
                        "histórica. Sus factores describen cómo usa las variables; no son relaciones causales.")
                    if ch_f:
                        st.markdown("".join(f'<div class="sp-factor"><span>{ui.esc(f["label"])}</span><span>'
                                            f'{f["direction"]}</span></div>' for f in ch_f), unsafe_allow_html=True)
            st.caption(f"Predicción calculada el {fmt_ts(show['created_at_utc'])} con datos hasta el cierre del "
                       f"{show['as_of_date']} · modelo {show['model_version']} · datos {show['data_version']}")
    st.markdown("#### Estado actual del mercado")
    if not prices.empty:
        last, prev = prices["close"].iloc[-1], prices["close"].iloc[-2]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Cierre del S&P 500", ui.num(last), ui.pct(last / prev - 1, 2, sign=True),
                  help="Nivel de cierre del índice (^GSPC) en la última sesión completa. Es el precio de referencia.")
        m2.metric("VIX (miedo esperado)", ui.num(prices["vix_level"].iloc[-1], 1),
                  help="Volatilidad implícita a 30 días de las opciones del S&P 500. Por encima de 25 suele indicar "
                       "tensión; por debajo de 15, calma.")
        trend = "Por encima" if prices["dist_sma200"].iloc[-1] > 0 else "Por debajo"
        m3.metric("Tendencia (media 200)", trend, ui.pct(prices["dist_sma200"].iloc[-1], 1, sign=True),
                  delta_color="off", help="Posición del índice respecto a su media de 200 sesiones.")
        m4.metric("Volatilidad 20 sesiones", ui.pct(prices["rv_20"].iloc[-1], 1),
                  help="Volatilidad realizada anualizada de las últimas 20 sesiones.")
    else:
        # Versión pública: no se publican series de precios de terceros (licencias de Yahoo/Cboe).
        ref = next((v["latest_valid"] for v in D["latest"].values() if v.get("latest_valid")), None)
        if ref:
            st.metric("Cierre de referencia del S&P 500", ui.num(ref["reference_price"]),
                      help=f"Cierre del {ref['as_of_date']} usado como precio de referencia de las predicciones.")
        st.caption("Por las licencias de los proveedores de datos, la versión pública no muestra series históricas "
                   "de precios ni de volatilidad; la versión local del proyecto sí.")

    if not prices.empty:
        st.markdown("#### Evolución reciente del índice")
        st.plotly_chart(ui.price_chart(prices), config={"displayModeBar": False})
    warn = [c for c in health.get("checks", []) if c["status"] in ("warning", "critical")]
    if warn:
        with st.expander(f"Avisos del sistema ({len(warn)})"):
            for c in warn:
                st.markdown(f"- **{c['status'].upper()}** · {c['message']}")

# ------------------------------------------------------------------ HISTÓRICO
with tab_hist:
    st.markdown("### Predicciones registradas")
    st.caption("Cada predicción se guarda antes de conocer el resultado. Las pendientes no cuentan como aciertos "
               "ni como errores.")
    preds = D["preds"]
    if preds.empty:
        st.info("Aún no hay predicciones registradas.")
    else:
        hsel = st.selectbox("Horizonte", horizons(), format_func=lambda x: service.HORIZON_UI[x], key="hist_h")
        p = preds[preds["horizon"] == hsel].sort_values(["as_of_date", "created_at_utc"], ascending=False)
        off = p["official"] if "official" in p else pd.Series(True, index=p.index)
        ev = p[(p["status"] == "evaluated") & off]
        c1, c2, c3 = st.columns(3)
        c1.metric("Evaluadas", len(ev), help="Solo la predicción oficial de cada día: la última válida emitida.")
        c2.metric("Pendientes", int(((p["status"] == "pending") & off).sum()))
        c3.metric("Acierto direccional (evaluadas)", ui.pct(ev["direction_correct"].mean(), 1) if len(ev) else "—")
        live = p[off & (p["status"] != "invalid")]
        if not live.empty:
            st.markdown("#### Valor real vs. predicho")
            today = ui.today_madrid()
            st.plotly_chart(ui.live_price_chart(preds, hsel, today), key=f"live_price_{hsel}",
                            config={"displayModeBar": False})
            start = pd.to_datetime(preds.loc[preds["status"] != "invalid", "as_of_date"]).min()
            ses = "la sesión anterior" if hsel == 1 else f"{hsel} sesiones antes"
            st.caption(f"Desde el inicio de la evaluación en vivo ({start:%d/%m/%Y}) hasta hoy ({today:%d/%m/%Y}). "
                       f"Rojo: cierre real del S&P 500. Azul: el valor que el modelo predijo para ese mismo cierre "
                       f"en {ses} (precio de referencia × (1 + retorno esperado)); un punto hueco es una predicción "
                       "que vence hoy y aún no tiene resultado. Se actualiza solo cada día laborable con las "
                       "predicciones oficiales registradas.")
            with st.expander("Probabilidad de subida emitida y acierto acumulado"):
                st.plotly_chart(ui.live_prob_chart(live), key=f"live_prob_{hsel}", config={"displayModeBar": False})
            if ev.empty:
                first_due = pd.to_datetime(live["target_date"]).min()
                st.caption(f"Aún no ha vencido ninguna predicción a este plazo; la primera vence con el cierre del "
                           f"{first_due:%d/%m/%Y}.")
            elif len(ev) < 30:
                st.caption(f"Con {len(ev)} predicciones evaluadas el acierto todavía no es estadísticamente "
                           "significativo; hacen falta varias semanas de registro.")
        st.markdown("#### Detalle de las predicciones")
        show_cols = {"as_of_date": "Fecha", "target_date": "Vence", "reference_price": "Precio ref.",
                     "prob_up": "P(subida)", "expected_return": "Retorno esperado", "status": "Estado",
                     "realized_return": "Retorno real", "direction_correct": "¿Acertó?", "model_version": "Modelo"}
        t = p[list(show_cols)].rename(columns=show_cols).copy()
        t["Estado"] = t["Estado"].map({"pending": "Pendiente", "evaluated": "Evaluada", "invalid": "No válida"})
        t["¿Acertó?"] = t["¿Acertó?"].map({1: "Sí", 0: "No"}).fillna("—")
        t["Oficial"] = off.map({True: "Sí", False: "No (sustituida)"}).values
        st.dataframe(t, hide_index=True, column_config={
            "P(subida)": st.column_config.NumberColumn(format="percent"),
            "Retorno esperado": st.column_config.NumberColumn(format="percent"),
            "Retorno real": st.column_config.NumberColumn(format="percent"),
            "Precio ref.": st.column_config.NumberColumn(format="%.2f")})
    st.markdown("### Simulación histórica (backtest walk-forward)")
    st.caption("Estas NO son predicciones emitidas en tiempo real: son estimaciones fuera de muestra que el sistema "
               "habría producido entrenando cada año solo con el pasado. Sirven para ver cómo se comporta el método.")
    hb = st.selectbox("Horizonte del backtest", horizons(), format_func=lambda x: service.HORIZON_UI[x], index=1,
                      key="bt_h")
    bt = service.backtest_series(hb)
    if bt.empty:
        # Versión pública: resumen anual agregado (sin series diarias de terceros).
        by_year = metrics.get("horizons", {}).get(str(hb), {}).get("by_year_full_clf", {})
        if by_year:
            sel_c = metrics["selection"][str(hb)]["clf_candidate"]
            yb = pd.DataFrame(by_year).T
            cols = {f"{sel_c}|accuracy": "Acierto (seleccionado)", f"{sel_c}|log_loss": "Log loss (seleccionado)",
                    "hist_mean|log_loss": "Log loss (frecuencia histórica)", "n": "Sesiones"}
            yb = yb[[c for c in cols if c in yb.columns]].rename(columns=cols)
            st.caption("Resumen anual del backtest (la serie diaria solo está en la versión local).")
            st.dataframe(yb, column_config={"Acierto (seleccionado)": st.column_config.NumberColumn(format="percent"),
                                            "Sesiones": st.column_config.NumberColumn(format="%d")})
        else:
            st.info("No hay resultados de backtest disponibles.")
    else:
        cand = metrics.get("selection", {}).get(str(hb), {}).get("clf_candidate")
        st.plotly_chart(ui.backtest_chart(bt, f"Modelo seleccionado: {model_label(cand)}"),
                        config={"displayModeBar": False})
        done = bt.dropna(subset=["y"])
        yearly = done.groupby(done.index.year).apply(lambda g: pd.Series({
            "Sesiones": len(g), "P(subida) media": g["prob_up"].mean(), "Subidas reales": g["y"].mean(),
            "Acierto": ((g["prob_up"] > 0.5) == (g["y"] > 0.5)).mean()}))
        st.dataframe(yearly, column_config={c: st.column_config.NumberColumn(format="percent")
                                            for c in ["P(subida) media", "Subidas reales", "Acierto"]})

# ------------------------------------------------------------------ RENDIMIENTO
with tab_perf:
    if not metrics:
        st.info("No hay métricas generadas. Ejecute `python -m scripts.run_experiments --stage all`.")
    else:
        hp = st.segmented_control("Horizonte ", options=horizons(), format_func=lambda x: labels[x], default=5,
                                  required=True, key="perf_h") or 5
        hs = metrics["horizons"][str(hp)]
        sel = metrics["selection"][str(hp)]
        st.markdown(f"**Modelo seleccionado** (solo con la validación 2010-2020): clasificación "
                    f"`{sel['clf_candidate']}`, regresión `{sel['reg_model']}`. Referencia más exigente: "
                    f"`{sel['clf_best_baseline']}` / `{sel['reg_best_baseline']}`.")
        win = st.radio("Periodo", ["test", "validation"], horizontal=True,
                       format_func=lambda x: "Test final 2021-hoy" if x == "test" else "Validación 2010-2020")
        clf = pd.DataFrame(hs[win]["clf"]).T
        keep = ["n", "accuracy", "roc_auc", "brier", "log_loss", "ece", "d_log_loss", "dm_p_log_loss"]
        names = {"n": "N", "accuracy": "Acierto", "roc_auc": "ROC-AUC", "brier": "Brier", "log_loss": "Log loss",
                 "ece": "Error calibración", "d_log_loss": "Δ log loss vs ref", "dm_p_log_loss": "p-valor DM"}
        st.markdown("**Clasificación (subida / bajada)** — menor log loss y Brier es mejor; Δ negativo = mejora")
        st.dataframe(clf[keep].rename(columns=names).sort_values("Log loss"),
                     column_config={"Acierto": st.column_config.NumberColumn(format="percent")})
        reg = pd.DataFrame(hs[win]["reg"]).T
        rk = ["n", "mae", "rmse", "r2_oos_vs_zero", "r2_oos_vs_hist_mean", "directional_accuracy", "dm_p_mse"]
        st.markdown("**Regresión (retorno esperado)** — R² fuera de muestra negativo = peor que la referencia")
        st.dataframe(reg[[c for c in rk if c in reg]].rename(columns={
            "n": "N", "mae": "MAE", "rmse": "RMSE", "r2_oos_vs_zero": "R² vs 0", "r2_oos_vs_hist_mean": "R² vs media",
            "directional_accuracy": "Acierto de signo", "dm_p_mse": "p-valor DM"}).sort_values("RMSE"),
            column_config={"Acierto de signo": st.column_config.NumberColumn(format="percent")})
        cA, cB = st.columns(2)
        with cA:
            st.markdown("**Calibración del modelo seleccionado**")
            st.plotly_chart(ui.reliability_chart(hs["validation"]["reliability"], hs["test"]["reliability"]),
                            config={"displayModeBar": False})
        with cB:
            st.markdown("**Evolución anual del log loss (2000-hoy)**")
            cands = list(dict.fromkeys([sel["clf_candidate"], sel["clf_best_baseline"], "hist_mean",
                                        sel.get("clf_best_advanced", "xgboost")]))
            st.plotly_chart(ui.by_year_chart(hs["by_year_full_clf"], cands), config={"displayModeBar": False})
        rel = service.reliability_summary().get("horizons", {}).get(str(hp), {})
        wkey = "test" if win == "test" else "validation_2010_2020"
        if rel.get(wkey):
            st.markdown("**Evidencia histórica: cuando el sistema dijo X %, ¿cuántas veces subió?**")
            st.caption("Intervalos de confianza calculados con el tamaño muestral EFECTIVO (sesiones / horizonte), "
                       "porque las ventanas de varias sesiones se solapan. Una probabilidad fiable cae dentro de su "
                       "intervalo.")
            evd = pd.DataFrame(rel[wkey]["evidence"])
            if not evd.empty:
                evd["Rango"] = evd.apply(lambda r: f"{r['p_low']:.0%}–{r['p_high']:.0%}", axis=1)
                st.dataframe(evd[["Rango", "n", "n_eff", "mean_pred", "obs_freq", "ci_low", "ci_high"]].rename(columns={
                    "n": "Sesiones", "n_eff": "Periodos indep.", "mean_pred": "Prob. media", "obs_freq": "Subió",
                    "ci_low": "IC 95 % inf.", "ci_high": "IC 95 % sup."}), hide_index=True,
                    column_config={c: st.column_config.NumberColumn(format="percent")
                                   for c in ["Prob. media", "Subió", "IC 95 % inf.", "IC 95 % sup."]})
            regs = pd.DataFrame(rel[wkey]["by_vol_regime"] + rel[wkey]["by_trend"])
            if not regs.empty:
                st.caption("Calibración por régimen: ¿acierta la probabilidad media en cada contexto de mercado?")
                st.dataframe(regs[["regime", "n_eff", "mean_pred", "obs_freq", "ci_low", "ci_high",
                                   "pred_inside_ci"]].rename(columns={
                    "regime": "Régimen", "n_eff": "Periodos indep.", "mean_pred": "Prob. media", "obs_freq": "Subió",
                    "ci_low": "IC 95 % inf.", "ci_high": "IC 95 % sup.", "pred_inside_ci": "Dentro del IC"}),
                    hide_index=True, column_config={c: st.column_config.NumberColumn(format="percent")
                                                    for c in ["Prob. media", "Subió", "IC 95 % inf.", "IC 95 % sup."]})
        st.markdown("**Resultados por régimen de mercado (log loss, periodo elegido)**")
        for key, title in (("by_trend_clf", "Tendencia"), ("by_vol_clf", "Volatilidad")):
            g = pd.DataFrame(hs[win][key]).T
            if not g.empty:
                cols = ["n"] + [c for c in g.columns if c.endswith("|log_loss")]
                st.caption(title)
                st.dataframe(g[cols].rename(columns=lambda c: c.replace("|log_loss", "")))
        rs = service.risk_summary().get("horizons", {}).get(str(hp))
        if rs:
            st.markdown("**Riesgo (bloque A): volatilidad, rango probable y caídas fuertes**")
            wl = "test" if win == "test" else "validation"
            vt = pd.DataFrame(rs["vol"][wl]["table"]).T[["n", "rmse_log", "r2_vs_ref", "r2_vs_hist", "corr", "dm_p"]]
            st.caption(f"Volatilidad futura — seleccionado `{rs['vol']['selected']}` (confianza {rs['vol']['confidence']}); "
                       f"referencia `{rs['vol'][wl]['ref']}`. R² > 0 = mejor que la referencia.")
            if rs["vol"].get("adopted_by"):
                st.caption(f"`{rs['vol']['selected']}` se adoptó por la regla preregistrada de una ronda de "
                           f"investigación ({rs['vol']['adopted_by']}), validada con datos desde 1990; con la regla "
                           f"general de este bloque se habría quedado `{rs['vol'].get('rule_selected')}`.")
            st.dataframe(vt.rename(columns={"n": "N", "rmse_log": "RMSE (log)", "r2_vs_ref": "R² vs ref",
                                            "r2_vs_hist": "R² vs media", "corr": "Correlación", "dm_p": "p-valor DM"})
                         .sort_values("RMSE (log)"))
            ct = pd.DataFrame(rs["crash"][wl]["table"]).T[["n", "base_rate", "log_loss", "auc", "ece", "d_log_loss",
                                                            "dm_p"]]
            st.caption(f"Caída fuerte (< {rs['crash']['threshold']:.0%}) — seleccionado `{rs['crash']['selected']}` "
                       f"(confianza {rs['crash']['confidence']}).")
            st.dataframe(ct.rename(columns={"n": "N", "base_rate": "Frecuencia", "log_loss": "Log loss", "auc": "AUC",
                                            "ece": "Error calibración", "d_log_loss": "Δ log loss vs ref",
                                            "dm_p": "p-valor DM"}).sort_values("Log loss"),
                         column_config={"Frecuencia": st.column_config.NumberColumn(format="percent")})
            rt = pd.DataFrame(rs["range"][wl]["table"]).T
            st.caption(f"Rango del 80 % — seleccionado `{rs['range']['selected']}` (confianza "
                       f"{rs['range']['confidence']}). La cobertura debería estar cerca del 80 %.")
            st.dataframe(rt[[c for c in ["n", "coverage", "below", "above", "mean_width", "pinball", "dm_p"]
                             if c in rt]].rename(columns={"n": "N", "coverage": "Cobertura", "below": "Por debajo",
                                                          "above": "Por encima", "mean_width": "Anchura media",
                                                          "pinball": "Pérdida pinball", "dm_p": "p-valor DM"}),
                         column_config={c: st.column_config.NumberColumn(format="percent")
                                        for c in ["Cobertura", "Por debajo", "Por encima", "Anchura media"]})
        st.markdown("**Importancia global de las variables**")
        st.caption("Cuánto usa cada modelo cada variable de media en las últimas 1.500 sesiones de entrenamiento "
                   "(|SHAP| en árboles; |coeficiente × valor estandarizado| en modelos lineales). Es distinto de la "
                   "explicación de una predicción concreta (Panel → Principales factores) y no implica causalidad.")
        hm = meta.get("horizons", {}).get(str(hp), {})
        blocks = [("Modelo seleccionado", hm.get("clf", {}))]
        if hm.get("challenger"):
            blocks.append(("Modelo experimental (no seleccionado)", hm["challenger"].get("clf", {})))
        cols_imp = st.columns(len(blocks))
        for col, (title, part) in zip(cols_imp, blocks):
            with col:
                st.caption(f"{title}: {model_label(part.get('model'))}")
                gi = part.get("global_importance") or []
                if gi:
                    st.plotly_chart(ui.importance_chart(gi), config={"displayModeBar": False},
                                    key=f"imp_{hp}_{title}")
                elif part.get("model") == "asia_shift":
                    st.markdown(ASIA_SHIFT_TXT)
                else:
                    st.markdown("Este modelo no usa variables (frecuencia histórica de subidas).")

# ------------------------------------------------------------------ METODOLOGÍA
with tab_method:
    st.markdown("### Cómo funciona")
    st.markdown(
        "1. **Datos** diarios gratuitos: índice S&P 500, volatilidad implícita (Cboe), tipos de interés, dólar, "
        "materias primas, bonos corporativos, sectores y calendario de la Reserva Federal.\n"
        "2. **Variables**: se calculan solo con información disponible al cierre de cada día (sin mirar al futuro).\n"
        "3. **Modelos**: para cada plazo se comparan referencias simples (frecuencia histórica, regresión "
        "logística/lineal) con modelos de árboles (XGBoost, LightGBM) y modelos que usan la sesión asiática "
        "posterior al cierre de Nueva York. Un modelo avanzado solo sustituye a la referencia si su mejora es "
        "estadísticamente significativa.\n"
        "4. **Validación walk-forward**: cada año se reentrena solo con el pasado y se predice el año siguiente. "
        "Los modelos se eligen con 2010-2020 y se confirman en 2021-hoy, un periodo que no se usó para decidir.\n"
        "5. **Calibración**: las probabilidades se ajustan con predicciones pasadas para que un 60 % signifique "
        "realmente ~60 %.\n"
        "6. **Registro**: cada predicción se guarda antes de conocer el resultado y se evalúa al vencer.")
    st.markdown("### Fuentes de datos")
    src = get_sources()
    rows = [{"Fuente": "Yahoo Finance (yfinance)", "Datos": f"{len(src['yahoo']['series'])} series: índices, ETFs, "
             "tipos, dólar, materias primas", "Licencia": "Uso personal; no redistribuir"},
            {"Fuente": "Cboe", "Datos": "VIX, VIX9D, VIX3M, VVIX, SKEW", "Licencia": "Términos de cboe.com; uso interno"},
            {"Fuente": "Federal Reserve", "Datos": "Calendario de reuniones del FOMC", "Licencia": "Dominio público"},
            {"Fuente": "FRED / ALFRED", "Datos": "Macro point-in-time (requiere FRED_API_KEY)",
             "Licencia": "Términos de FRED; algunas series con copyright"},
            {"Fuente": "policyuncertainty.com", "Datos": "Índice diario EPU (experimental)", "Licencia": "Uso con cita"}]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    cat = D["catalog"]
    if cat:
        st.markdown(f"### Variables ({len(cat.get('features', {}))})")
        fams = pd.DataFrame([{"Familia": k, "Descripción": v} for k, v in cat.get("families", {}).items()])
        st.dataframe(fams, hide_index=True)
        with st.expander("Ver todas las variables"):
            fdf = pd.DataFrame(cat["features"]).T[["label_es", "family", "source", "definition", "first_valid"]]
            st.dataframe(fdf.rename(columns={"label_es": "Descripción", "family": "Familia", "source": "Fuente",
                                             "definition": "Definición", "first_valid": "Primer dato"}))
    st.markdown("### Aviso de uso")
    st.markdown(DISCLAIMER_FULL)
    st.markdown("### Limitaciones")
    st.markdown(
        "- Los movimientos a corto plazo del mercado son muy difíciles de predecir; las diferencias pequeñas pueden "
        "deberse al azar.\n- Con plazos de 1 y 3 meses hay pocas observaciones independientes para evaluar.\n"
        "- Las relaciones históricas pueden romperse en crisis o cambios de política económica.\n"
        "- Los datos gratuitos pueden tener errores o interrupciones; el sistema avisa y deja de mostrar "
        "predicciones si no son fiables.\n- Ver `docs/LIMITATIONS.md` y `docs/MODEL_CARD.md` para el detalle.")
    st.markdown("### Fechas de actualización")
    st.markdown(f"- Datos: último cierre **{(D['quality'].get('panel') or {}).get('last_date', '—')}** "
                f"(versión `{D['quality'].get('data_version', '—')}`)\n"
                f"- Modelo en producción: `{meta.get('version', '—')}` creado {fmt_ts(meta.get('created_at_utc'))}\n"
                f"- Métricas: generadas {fmt_ts(metrics.get('generated_at_utc'))}")
