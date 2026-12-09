"""Interfaz del asistente: cuentas (barra lateral), chat, simulador y «Mi espacio».

Todo lo que muestra sale de los módulos de src/ (predicciones, simulación, biblioteca, diario, laboratorio); el
modelo de lenguaje solo redacta. Sin credenciales de la API de Claude, el chat avisa y el resto sigue funcionando.
"""
from __future__ import annotations

import json
import logging
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import components as ui

log = logging.getLogger(__name__)

SECRET_KEYS = ("ANTHROPIC_API_KEY", "ASSISTANT_DATABASE_URL", "ASSISTANT_ADMIN_USERS", "ASSISTANT_INVITE_CODE",
               "FRED_API_KEY")
TOOL_LABELS = {
    "get_current_predictions": "Consultando las predicciones del modelo",
    "get_prediction_history": "Revisando el historial de predicciones",
    "get_model_info": "Consultando la ficha del modelo",
    "get_market_context": "Analizando el contexto de mercado",
    "get_macro_data": "Consultando datos macroeconómicos oficiales",
    "run_investment_simulation": "Simulando escenarios de inversión",
    "run_stress_test": "Calculando escenarios de estrés",
    "evaluate_fixed_income": "Calculando la renta fija",
    "search_library": "Buscando en la biblioteca",
    "save_to_library": "Guardando en tu biblioteca",
    "remember_user_fact": "Guardando en tu memoria",
    "forget_user_fact": "Actualizando tu memoria",
    "propose_hypothesis": "Registrando la hipótesis en el laboratorio",
    "check_hypothesis_data": "Comprobando los datos de la hipótesis",
    "run_lab_experiment": "Ejecutando el experimento en el laboratorio",
    "list_lab_items": "Consultando el laboratorio",
    "record_decision": "Registrando la decisión en tu diario",
    "list_decisions": "Consultando tu diario",
    "review_decision": "Revisando la decisión",
    "web_search": "Buscando en la web",
    "web_fetch": "Leyendo una página web",
}
SUGGESTIONS = [
    "¿Qué espera el modelo para la próxima semana y cuánto debería fiarme?",
    "Tengo 10.000 € y un horizonte de 10 años: compara invertir todo hoy con hacerlo en 12 tramos.",
    "¿Cómo están ahora la inflación y los tipos en EE. UU., y qué suele implicar para la bolsa?",
    "¿Qué dirían Bogle, Graham y Marks sobre invertir ahora en el S&P 500?",
]
STRATEGY_TXT = {"lump_sum": "Invertir todo hoy", "dca": "Por tramos (DCA)", "wait": "Esperar y después invertir",
                "cash": "Mantener liquidez", "split": "Cartera mixta (S&P 500 + renta fija)",
                "fixed_income": "Renta fija / depósito"}
MODEL_TXT = {"garch_fhs": "GARCH con volatilidad actual (recomendado)", "bootstrap": "Bootstrap histórico por bloques",
             "student_t": "Rentabilidades t de Student independientes", "regimes": "Regímenes calma / turbulencia"}
COLORS = [ui.ACCENT, "#c77d2e", "#6a4c93", ui.UP, ui.DOWN, ui.NEUTRAL]


def md(text: str) -> str:
    """Markdown seguro para Streamlit: el símbolo $ no debe activar fórmulas."""
    return (text or "").replace("$", "\\$")


# ---------------------------------------------------------------------------------------------- arranque
def load_secrets_into_env() -> None:
    """En Streamlit Cloud las claves llegan como secrets; se copian al entorno (nunca se muestran)."""
    try:
        secrets = st.secrets
        for k in SECRET_KEYS:
            if k in secrets and not os.environ.get(k):
                os.environ[k] = str(secrets[k])
    except Exception:  # noqa: BLE001 - sin fichero de secrets
        pass


@st.cache_resource(show_spinner=False)
def _prepare_database() -> bool:
    """Crea las tablas y la biblioteca base una vez por proceso. Si falla lanza la excepción, y así el fallo no
    queda en la caché (p. ej. un despliegue que aún no ha instalado las dependencias nuevas)."""
    from src.assistant import db
    from src.knowledge.base_library import ensure_base_library
    ensure_base_library(db.get_engine())
    return True


def bootstrap() -> dict:
    out = {"db_ok": False, "persistent": bool(os.environ.get("ASSISTANT_DATABASE_URL"))}
    try:
        out["db_ok"] = _prepare_database()
    except Exception as exc:
        log.exception("No se pudo preparar la base de datos del asistente")
        out["error"] = type(exc).__name__
    return out


def current_account():
    return st.session_state.get("account")


def _logout() -> None:
    for k in ("account", "conv_id", "sim_result", "queued_prompt"):
        st.session_state.pop(k, None)


# ---------------------------------------------------------------------------------------------- cuentas
def sidebar_account(boot: dict) -> None:
    from src.assistant import accounts
    from src.assistant.accounts import AccountError
    with st.sidebar:
        st.markdown("### Tu cuenta")
        if not boot.get("db_ok"):
            st.error("La base de datos del asistente no está disponible ahora mismo"
                     + (f" ({boot['error']})." if boot.get("error") else "."))
            return
        acc = current_account()
        if acc:
            fresh = accounts.get_account(acc.id)   # la cuenta pudo borrarse desde otra sesión
            if fresh is None:
                _logout()
                st.rerun()
            if fresh != acc:
                st.session_state["account"] = acc = fresh
        if acc:
            st.markdown(f"Hola, **{ui.esc(acc.display_name or acc.username)}**"
                        + (" · administrador" if acc.is_admin else ""))
            st.caption("Tus conversaciones, memoria, biblioteca y diario son privados de tu cuenta.")
            if st.button("Cerrar sesión", width="stretch"):
                _logout()
                st.rerun()
            return
        st.caption("Entra para usar el asistente y guardar tu memoria, biblioteca y diario de decisiones.")
        t_in, t_new = st.tabs(["Entrar", "Crear cuenta"])
        with t_in, st.form("login_form", clear_on_submit=False):
            u = st.text_input("Usuario", key="login_user")
            p = st.text_input("Contraseña", type="password", key="login_pw")
            if st.form_submit_button("Entrar", width="stretch", key="login_submit"):
                try:
                    st.session_state["account"] = accounts.authenticate(u, p)
                    st.session_state.pop("conv_id", None)
                    st.rerun()
                except AccountError as exc:
                    st.error(str(exc))
        with t_new:
            invite = accounts.registration_mode() == "invite"
            with st.form("register_form", clear_on_submit=False):
                u = st.text_input("Usuario", help="3–32 caracteres: letras, números, punto, guion o guion bajo",
                                  key="reg_user")
                dn = st.text_input("Nombre visible (opcional)", key="reg_name")
                p = st.text_input("Contraseña", type="password",
                                  help=f"Mínimo {accounts._cfg().get('min_password_length', 10)} caracteres", key="reg_pw")
                p2 = st.text_input("Repite la contraseña", type="password", key="reg_pw2")
                code = st.text_input("Código de invitación", type="password", key="reg_code") if invite else None
                ok = st.checkbox("Entiendo que el asistente es informativo (no es asesoramiento financiero) y que "
                                 "mis conversaciones se guardan en esta aplicación para recordar el contexto.", key="reg_ok")
                if st.form_submit_button("Crear cuenta", width="stretch", key="reg_submit"):
                    if p != p2:
                        st.error("Las contraseñas no coinciden.")
                    elif not ok:
                        st.error("Marca la casilla para continuar.")
                    else:
                        try:
                            st.session_state["account"] = accounts.register(u, p, display_name=dn or None,
                                                                            invite_code=code)
                            st.rerun()
                        except AccountError as exc:
                            st.error(str(exc))


# ---------------------------------------------------------------------------------------------- gráficos
def fan_chart(res: dict, focus: str | None = None) -> go.Figure:
    cur = res.get("inputs", {}).get("currency", "USD")
    sym = "€" if cur == "EUR" else "$"
    fig = go.Figure()
    fans = res.get("fan") or []
    focus = focus or (fans[0]["strategy"] if fans else None)
    for i, f in enumerate(fans):
        col = COLORS[i % len(COLORS)]
        if f["strategy"] == focus:
            x = f["years"]
            fig.add_trace(go.Scatter(x=x + x[::-1], y=f["p95"] + f["p5"][::-1], fill="toself", line=dict(width=0),
                                     fillcolor="rgba(42,111,151,0.12)", hoverinfo="skip", name="90 % central",
                                     showlegend=True))
            fig.add_trace(go.Scatter(x=x + x[::-1], y=f["p75"] + f["p25"][::-1], fill="toself", line=dict(width=0),
                                     fillcolor="rgba(42,111,151,0.25)", hoverinfo="skip", name="50 % central",
                                     showlegend=True))
        fig.add_trace(go.Scatter(x=f["years"], y=f["p50"], mode="lines", name=f"Mediana · {f['strategy']}",
                                 line=dict(color=col, width=3 if f["strategy"] == focus else 1.6),
                                 hovertemplate=f"{f['strategy']}<br>Año %{{x:.1f}}: %{{y:,.0f}} {sym}<extra></extra>"))
    inv = res.get("invested_total")
    if inv and not res.get("inputs", {}).get("monthly_contribution"):
        fig.add_hline(y=inv, line=dict(color=ui.NEUTRAL, dash="dot", width=1),
                      annotation_text="Capital invertido", annotation_font=dict(size=11, color=ui.NEUTRAL))
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), separators=",.", hovermode="x unified",
                      xaxis_title="Años", yaxis_title=f"Valor de la cartera ({sym})",
                      legend=dict(orientation="h", y=-0.22))
    return fig


def strategies_table(res: dict) -> pd.DataFrame:
    cur = res.get("inputs", {}).get("currency", "USD")
    rows = []
    for s in res.get("strategies", []):
        f = s["final_net"]
        row = {"Estrategia": s["strategy"]}
        for p in (5, 10, 25, 50, 75, 90, 95):
            row[f"P{p}"] = f"{ui.num(f[f'p{p}'], 0)} {cur}"
        row["Prob. ganar"] = ui.pct(s["prob_gain"])
        row["Prob. perder"] = ui.pct(s["prob_loss"])
        row["VaR 95 %"] = f"{ui.num(s['var95_loss'], 0)} {cur}"
        row["CVaR 95 %"] = f"{ui.num(s['cvar95_loss'], 0)} {cur}" if s.get("cvar95_loss") is not None else "—"
        row["Caída máx. (mediana)"] = ui.pct(s["max_drawdown"]["p50"])
        if s.get("annualized_net"):
            row["Rent. anual (mediana)"] = ui.pct(s["annualized_net"]["p50"], sign=True)
        if s.get("final_net_real"):
            row["Mediana real"] = f"{ui.num(s['final_net_real']['p50'], 0)} {cur}"
        rows.append(row)
    return pd.DataFrame(rows)


def render_simulation(res: dict, key: str) -> None:
    st.caption(f"{ui.num(res['inputs']['n_sims_used'], 0)} trayectorias · modelo "
               f"{MODEL_TXT.get(res['inputs']['model'], res['inputs']['model'])} · capital aportado "
               f"{ui.num(res['invested_total'], 0)} {res['inputs']['currency']} · datos de mercado a "
               f"{res.get('market_model_as_of', '—')}")
    names = [f["strategy"] for f in res.get("fan", [])]
    focus = st.selectbox("Banda de escenarios de", names, key=f"focus_{key}") if len(names) > 1 else None
    st.plotly_chart(fan_chart(res, focus), config={"displayModeBar": False}, key=f"fan_{key}")
    st.markdown("**Resultado al final del plazo** (neto de costes e impuestos indicados; P5 = solo un 5 % de los "
                "escenarios acaba por debajo)")
    st.dataframe(strategies_table(res), hide_index=True, width="stretch")
    if res.get("pairwise"):
        st.markdown("**Comparación directa en los mismos escenarios**")
        st.dataframe(pd.DataFrame([{"Estrategia A": p["a"], "Estrategia B": p["b"],
                                    "A acaba mejor que B": ui.pct(p["prob_a_beats_b"]),
                                    "Diferencia mediana": f"{ui.num(p['median_difference'], 0)} "
                                                          f"{res['inputs']['currency']}"}
                                   for p in res["pairwise"]]), hide_index=True, width="stretch")
    hc = res.get("historical_context")
    if hc and hc.get("pct"):
        p = hc["pct"]
        st.caption(f"Contexto histórico del S&P 500 (solo precio, {hc['period'][0][:4]}–{hc['period'][1][:4]}): en "
                   f"ventanas de {hc['sessions']} sesiones el índice varió una mediana de "
                   f"{ui.pct(p.get('p50'), sign=True)} (P5 {ui.pct(p.get('p5'), sign=True)}, P95 "
                   f"{ui.pct(p.get('p95'), sign=True)}) y acabó en pérdida el {ui.pct(hc.get('prob_loss'))} de las "
                   f"veces. {hc.get('note', '')} Observaciones independientes ≈ {ui.num(hc.get('n_eff'), 1)}.")
    with st.expander("Supuestos de la simulación"):
        st.markdown("\n".join(f"- {md(a)}" for a in res.get("assumptions", [])))
        st.caption("Una simulación describe escenarios posibles con estos supuestos; no es una predicción.")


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


# ---------------------------------------------------------------------------------------------- chat
def _select_conv(cid: int) -> None:
    st.session_state["conv_id"] = cid


def _queue(prompt: str) -> None:
    st.session_state["queued_prompt"] = prompt


def _render_meta(acc, meta: dict, key: str) -> None:
    from src.assistant import memory
    if meta.get("notice"):
        st.caption(f"⚠️ {meta['notice']}")
    for art in meta.get("artifacts") or []:
        a = memory.get_artifact(acc.id, art["id"])
        if not a:
            continue
        label = "Gráfico y tabla de la simulación" if a["kind"] == "simulation" else "Escenarios de estrés"
        with st.expander(label, expanded=False):
            if a["kind"] == "simulation":
                render_simulation(a["payload"], f"{key}_{art['id']}")
            else:
                render_stress(a["payload"])
    web, lib = meta.get("web_citations") or [], meta.get("library_citations") or []
    if web or lib:
        with st.expander(f"Fuentes ({len(web) + len(lib)})"):
            for w in web:
                st.markdown(f"- [{md(w.get('title') or w['url'])}]({w['url']})")
            for c in lib:
                src = f" · {c['source']}" if c.get("source") else ""
                st.markdown(f"- **[{c['cite']}]** {md(c.get('title') or '')}{md(src)}"
                            + (f" — [enlace]({c['url']})" if c.get("url") else ""))


def chat_tab(boot: dict) -> None:
    acc = current_account()
    st.markdown("### Asistente de análisis")
    st.markdown('<div class="sp-disclaimer">El asistente explica las predicciones del modelo, investiga con '
                'fuentes, simula inversiones y te ayuda a razonar decisiones. <b>No es asesoramiento financiero</b> '
                'y no ejecuta operaciones.</div>', unsafe_allow_html=True)
    if not boot.get("db_ok"):
        st.error("El asistente no está disponible: falta la base de datos.")
        return
    if not acc:
        st.info("Entra o crea una cuenta en la barra lateral (a la izquierda) para hablar con el asistente. El "
                "simulador funciona sin cuenta.")
        return
    from src.assistant import agent, memory
    convs = memory.list_conversations(acc.id)
    cid = st.session_state.get("conv_id")
    if cid not in {c["id"] for c in convs}:
        cid = convs[0]["id"] if convs else None
        st.session_state["conv_id"] = cid
    col_list, col_chat = st.columns([1, 3], gap="medium")
    with col_list:
        if st.button("＋ Nueva conversación", width="stretch", key="new_conv"):
            st.session_state["conv_id"] = memory.create_conversation(acc.id)
            st.rerun()
        for c in convs[:40]:
            st.button(c["title"][:42] or "Conversación", key=f"conv_{c['id']}", width="stretch",
                      type="primary" if c["id"] == cid else "secondary", on_click=_select_conv, args=(c["id"],))
        if cid:
            with st.expander("Gestionar conversación"):
                cur = next((c for c in convs if c["id"] == cid), None)
                new_title = st.text_input("Título", value=cur["title"] if cur else "", key=f"title_{cid}")
                if st.button("Renombrar", key=f"ren_{cid}"):
                    memory.rename_conversation(acc.id, cid, new_title or "Conversación")
                    st.rerun()
                sure = st.checkbox("Confirmo que quiero borrarla", key=f"del_ok_{cid}")
                if st.button("Borrar conversación", key=f"del_{cid}", disabled=not sure):
                    memory.delete_conversation(acc.id, cid)
                    st.session_state.pop("conv_id", None)
                    st.rerun()
        use = memory.usage_today(acc.id)
        lim = int(agent._cfg().get("daily_messages_per_account") or 0)
        if lim and not acc.is_admin:
            st.caption(f"Mensajes hoy: {use['messages']} de {lim}")
    with col_chat:
        msgs = memory.get_messages(acc.id, cid) if cid else []
        box = st.container(height=620, border=False)
        with box:
            if not msgs:
                st.markdown("**Prueba con:**")
                for i, s in enumerate(SUGGESTIONS):
                    st.button(s, key=f"sug_{i}", on_click=_queue, args=(s,))
            for m in msgs:
                with st.chat_message(m["role"]):
                    st.markdown(md(m["text"]))
                    if m["role"] == "assistant":
                        _render_meta(acc, m.get("meta") or {}, f"m{m['id']}")
        prompt = st.chat_input("Pregunta sobre el mercado, el modelo o una inversión…", key="chat_in")
        prompt = prompt or st.session_state.pop("queued_prompt", None)
        if not prompt:
            return
        if not cid:
            cid = memory.create_conversation(acc.id)
            st.session_state["conv_id"] = cid
        with box:
            with st.chat_message("user"):
                st.markdown(md(prompt))
            with st.chat_message("assistant"):
                status, ph = st.empty(), st.empty()
                buf = {"t": ""}

                def on_event(kind, data):
                    if kind == "text":
                        buf["t"] += data
                        ph.markdown(md(buf["t"]) + "▌")
                    elif kind == "tool":
                        status.caption(f"🔎 {TOOL_LABELS.get(data, data)}…")
                    elif kind == "reset":
                        buf["t"] = data or ""
                        ph.markdown(md(buf["t"]))

                status.caption("Pensando…")
                try:
                    agent.run_turn(acc, cid, prompt, on_event=on_event)
                except agent.AgentError as exc:
                    status.empty()
                    ph.empty()
                    st.error(str(exc))
                    return
        st.rerun()


# ---------------------------------------------------------------------------------------------- simulador
@st.cache_data(ttl=3600, show_spinner=False)
def _market_defaults() -> dict:
    from src.simulation.engine import available_models
    from src.simulation.market_model import load_market_model
    mm = load_market_model() or {}
    dy = (mm.get("dividend_yield") or {}).get("trailing_12m")
    cash = (mm.get("cash_rate_usd") or {}).get("annual_pct")
    cash = cash / 100 if cash is not None else None
    return {"dividend_yield": dy, "cash_rate": cash, "as_of": mm.get("as_of_date"),
            "models": available_models(mm) if mm else {}}


def simulator_tab() -> None:
    from src.simulation.engine import (
        SimulationError,
        SimulationSpec,
        StrategySpec,
        simulate,
        stress_test,
    )
    st.markdown("### Simulador de inversión")
    st.markdown("Compara estrategias sobre los **mismos escenarios simulados** del S&P 500. Los resultados describen "
                "lo que podría pasar con los supuestos elegidos; no son una predicción.")
    d = _market_defaults()
    if not d.get("as_of"):
        st.warning("El modelo de mercado todavía no está disponible (falta reports/assistant/market_model.json).")
        return
    models = [m for m, ok in d["models"].items() if ok] or ["garch_fhs"]
    models = sorted(models, key=lambda m: list(MODEL_TXT).index(m) if m in MODEL_TXT else 9)
    with st.form("sim_form"):
        c1, c2, c3, c4 = st.columns(4)
        amount = c1.number_input("Importe inicial", min_value=100.0, max_value=1e9, value=10000.0, step=1000.0)
        years = c2.number_input("Plazo (años)", min_value=0.25, max_value=30.0, value=10.0, step=1.0)
        currency = c3.selectbox("Divisa del inversor", ["EUR", "USD"],
                                help="En euros se incluye el riesgo de tipo de cambio EUR/USD (sin cobertura)")
        monthly = c4.number_input("Aportación mensual", min_value=0.0, max_value=1e7, value=0.0, step=100.0)
        kinds = st.multiselect("Estrategias a comparar", list(STRATEGY_TXT), default=["lump_sum", "dca"],
                               format_func=STRATEGY_TXT.get, max_selections=6)
        s1, s2, s3, s4 = st.columns(4)
        tranches = s1.number_input("Tramos (DCA)", min_value=2, max_value=120, value=12)
        every = s2.number_input("Cada (meses, DCA)", min_value=0.5, max_value=24.0, value=1.0, step=0.5)
        wait_m = s3.number_input("Meses de espera", min_value=0.0, max_value=120.0, value=6.0, step=1.0)
        weight = s4.slider("% S&P 500 en cartera mixta", 0, 100, 60, step=5)
        f1, f2, f3, f4 = st.columns(4)
        fi_rate = f1.number_input("TAE renta fija (%)", min_value=-5.0, max_value=30.0, value=2.5, step=0.1,
                                  help="Tipo efectivo anual bruto. Si tienes un TIN o un tipo de otro periodo, "
                                       "conviértelo con la calculadora de abajo")
        div = f2.number_input("Dividendo anual (%)", min_value=0.0, max_value=15.0,
                              value=round(100 * (d.get("dividend_yield") or 0.0), 2), step=0.1,
                              help=f"Estimación actual del S&P 500 a {d['as_of']}; 0 = solo precio")
        ter = f3.number_input("Comisión anual del fondo (%)", min_value=0.0, max_value=5.0, value=0.07, step=0.01)
        cash = f4.number_input("Remuneración de la liquidez (%)", min_value=-5.0, max_value=30.0,
                               value=round(100 * (d.get("cash_rate") or 0.0), 2), step=0.1,
                               help="Se aplica al dinero aún no invertido y a la estrategia de liquidez. Por "
                                    "defecto, la letra del Tesoro de EE. UU. a 3 meses; si inviertes en euros, usa "
                                    "lo que te paga tu cuenta o depósito en euros")
        g1, g2, g3, g4 = st.columns(4)
        infl = g1.number_input("Inflación anual (%)", min_value=-10.0, max_value=50.0, value=2.0, step=0.1)
        tax = g2.number_input("Impuesto sobre la ganancia (%)", min_value=0.0, max_value=60.0, value=0.0, step=1.0,
                              help="Simplificación: un tipo único sobre la ganancia final")
        model = g3.selectbox("Modelo de escenarios", models, format_func=MODEL_TXT.get)
        n_sims = g4.select_slider("Simulaciones", [2000, 5000, 10000, 20000], value=10000)
        run = st.form_submit_button("Simular", type="primary")
    if run:
        strategies = []
        for k in kinds:
            if k == "dca":
                strategies.append(StrategySpec("dca", tranches=int(tranches), every_months=float(every)))
            elif k == "wait":
                strategies.append(StrategySpec("wait", wait_months=float(wait_m)))
            elif k == "split":
                strategies.append(StrategySpec("split", equity_weight=weight / 100, rate_annual=fi_rate / 100))
            elif k == "fixed_income":
                strategies.append(StrategySpec("fixed_income", rate_annual=fi_rate / 100))
            else:
                strategies.append(StrategySpec(k))
        spec = SimulationSpec(amount=float(amount), years=float(years), strategies=strategies or [StrategySpec(
            "lump_sum")], model=model, n_sims=int(n_sims), monthly_contribution=float(monthly),
            dividend_yield=div / 100, ter=ter / 100, cash_rate=cash / 100, inflation=infl / 100,
            tax_rate=tax / 100, currency=currency)
        try:
            with st.spinner("Simulando escenarios…"):
                st.session_state["sim_result"] = simulate(spec)
                st.session_state["sim_spec"] = spec
        except SimulationError as exc:
            st.error(str(exc))
    res = st.session_state.get("sim_result")
    if res:
        render_simulation(res, "sim")
        with st.expander("Escenarios de estrés: ¿y si invierto justo antes de una gran crisis?"):
            if st.button("Calcular con las crisis históricas de más del 30 %", key="stress_btn"):
                try:
                    st.session_state["stress_result"] = stress_test(st.session_state["sim_spec"])
                except SimulationError as exc:
                    st.error(str(exc))
            if st.session_state.get("stress_result"):
                render_stress(st.session_state["stress_result"])
    with st.expander("Calculadora de renta fija y depósitos (TAE, TIN, bruto y neto)"):
        fixed_income_calculator()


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


# ---------------------------------------------------------------------------------------------- mi espacio
def my_space_tab() -> None:
    acc = current_account()
    st.markdown("### Mi espacio")
    if not acc:
        st.info("Entra en tu cuenta (barra lateral) para ver tu biblioteca, tu diario de decisiones, tu memoria y el "
                "laboratorio.")
        return
    t_lib, t_dec, t_mem, t_lab, t_acc = st.tabs(["Biblioteca", "Diario de decisiones", "Memoria", "Laboratorio",
                                                 "Cuenta"])
    with t_lib:
        library_section(acc)
    with t_dec:
        journal_section(acc)
    with t_mem:
        memory_section(acc)
    with t_lab:
        lab_section(acc)
    with t_acc:
        account_section(acc)


def library_section(acc) -> None:
    from src.knowledge import ingest, library
    st.markdown("Documentos, datos y notas que el asistente puede consultar y citar. Lo que añades es **privado** y "
                "se trata como contenido no confiable: se guarda, se clasifica y se cita, pero nunca cambia el "
                "modelo ni se ejecuta. La biblioteca base (filosofías de inversión documentadas) es común.")
    with st.expander("Añadir a mi biblioteca", expanded=False):
        how = st.radio("Origen", ["Texto", "Archivo (PDF, HTML, TXT, MD, CSV)", "Enlace web"], horizontal=True,
                       key="lib_how")
        with st.form("lib_form", clear_on_submit=True):
            text_in, up, url = None, None, None
            if how == "Texto":
                text_in = st.text_area("Texto", height=160)
            elif how.startswith("Archivo"):
                up = st.file_uploader("Archivo", type=["pdf", "html", "htm", "txt", "md", "csv", "json"])
            else:
                url = st.text_input("Dirección (https://…)")
            c1, c2 = st.columns(2)
            title = c1.text_input("Título")
            source = c2.text_input("Fuente (medio, organismo, autor…)")
            c3, c4, c5 = st.columns(3)
            doc_type = c3.selectbox("Tipo", library.DOC_TYPES, index=library.DOC_TYPES.index("nota_usuario"))
            category = c4.selectbox("Tema", library.CATEGORIES, index=library.CATEGORIES.index("macro"))
            info = c5.selectbox("Clase de información", ["(automática)"] + list(library.INFO_CLASSES),
                                format_func=lambda x: library.INFO_CLASS_LABEL.get(x, x),
                                help="Por defecto, «Pendiente de verificación» salvo datos oficiales")
            c6, c7, c8 = st.columns(3)
            published = c6.text_input("Fecha de publicación (AAAA-MM-DD)")
            author = c7.text_input("Autor")
            utility = c8.selectbox("Utilidad para el modelo", ["contexto", "posible_variable", "ninguna"])
            summary = st.text_area("Resumen o nota (opcional)", height=70)
            if st.form_submit_button("Guardar", type="primary"):
                try:
                    meta = {}
                    if text_in is not None:
                        text = text_in
                    elif up is not None:
                        data = up.getvalue()
                        if len(data) > 8 * 1024 * 1024:
                            raise ingest.IngestError("El archivo supera 8 MB")
                        text, meta = ingest.extract_text(up.name, data)
                    elif url:
                        fetched = ingest.fetch_url(url)
                        text, meta = fetched["text"], fetched
                        url = fetched.get("url", url)
                    else:
                        text = ""
                    r = library.add_document(
                        acc.id, (title or meta.get("title") or (up.name if up else "") or "Sin título")[:300], text,
                        source_name=source or meta.get("site_name"), url=url or None, author=author or
                        meta.get("author"), published_at=published or meta.get("published_at"), doc_type=doc_type,
                        info_class=None if info == "(automática)" else info, category=category,
                        model_utility=utility, summary=summary or None)
                    if r.get("created"):
                        st.success(f"Guardado como D{r['id']} ({r['chunks']} fragmentos; fiabilidad de la fuente: "
                                   f"{r['source_reliability']}).")
                        if r.get("near_duplicate_of"):
                            st.warning(f"Es muy parecido a D{r['near_duplicate_of']['id']} "
                                       f"«{r['near_duplicate_of'].get('title', '')}».")
                    else:
                        st.info(r.get("message", "Ya estaba en la biblioteca."))
                except (ingest.IngestError, library.LibraryError) as exc:
                    st.error(str(exc))
    docs = library.list_documents(acc.id)
    own = [d for d in docs if not d["shared"]]
    st.markdown(f"**{len(own)} documentos tuyos** · {len(docs) - len(own)} en la biblioteca base")
    if docs:
        df = pd.DataFrame([{"Cita": f"D{d['id']}", "Título": d["title"], "Tipo": d["doc_type"],
                            "Clase": d["info_class_label"], "Tema": d["category"], "Fuente": d.get("source_name"),
                            "Publicado": d.get("published_at"), "Fiabilidad fuente": d.get("source_reliability"),
                            "Verificación": d.get("verification_status"),
                            "Desactualizado": "sí" if d.get("stale") else "",
                            "Propiedad": "base" if d["shared"] else "tuyo"} for d in docs])
        st.dataframe(df, hide_index=True, width="stretch")
    q = st.text_input("Probar una búsqueda en la biblioteca", key="lib_q")
    if q:
        for h in library.search(acc.id, q, k=5):
            st.markdown(f"**[{h['cite']}] {md(h['title'] or '')}** · {h.get('info_class') or ''}"
                        + (" · desactualizado" if h.get("stale") else ""))
            st.caption(h["text"][:400] + ("…" if len(h["text"]) > 400 else ""))
    if own:
        with st.expander("Archivar o borrar documentos"):
            pick = st.selectbox("Documento", [d["id"] for d in own], key="lib_pick",
                                format_func=lambda i: next(f"D{d['id']} · {d['title'][:60]}" for d in own
                                                           if d["id"] == i))
            c1, c2 = st.columns(2)
            if c1.button("Archivar", key="lib_arch"):
                library.archive_document(acc.id, pick)
                st.rerun()
            sure = c2.checkbox("Confirmo el borrado definitivo", key="lib_del_ok")
            if c2.button("Borrar", key="lib_del", disabled=not sure):
                library.delete_document(acc.id, pick)
                st.rerun()


def journal_section(acc) -> None:
    from src.assistant import journal
    st.markdown("Cada decisión guarda una **foto congelada** del contexto (predicciones, fiabilidad, versión del "
                "modelo y simulación si la hubo) con una huella SHA-256, para revisarla al vencer el plazo. Al "
                "revisar, importa la calidad del razonamiento, no solo el resultado.")
    with st.expander("Registrar una decisión"):
        with st.form("dec_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            amount = c1.number_input("Importe", min_value=1.0, value=10000.0, step=500.0)
            currency = c2.selectbox("Divisa", ["EUR", "USD"])
            hz = c3.selectbox("Plazo", [5, 20, 60, 126, 252, 756, 1260, 2520],
                              format_func=lambda s: {5: "1 semana", 20: "1 mes", 60: "3 meses", 126: "6 meses",
                                                     252: "1 año", 756: "3 años", 1260: "5 años",
                                                     2520: "10 años"}[s] + f" ({s} sesiones)")
            decision = st.selectbox("Decisión", journal.DECISIONS, format_func=lambda x: journal.DECISION_LABEL.get(x, x))
            rationale = st.text_area("¿Por qué?", height=90)
            risks = st.text_area("Riesgos que asumes (uno por línea)", height=70)
            if st.form_submit_button("Registrar", type="primary"):
                try:
                    d = journal.record_decision(acc.id, amount=amount, currency=currency, horizon_sessions=int(hz),
                                                decision=decision, rationale=rationale,
                                                risks=[r.strip() for r in risks.splitlines() if r.strip()])
                    st.success(f"Decisión #{d['id']} registrada; revisión prevista el {d['target_date']}.")
                except journal.JournalError as exc:
                    st.error(str(exc))
    due = {d["id"] for d in journal.due_for_review(acc.id)}
    decs = journal.list_decisions(acc.id)
    if not decs:
        st.caption("Todavía no hay decisiones registradas.")
    for d in decs:
        flag = " · **toca revisarla**" if d["id"] in due else ""
        with st.expander(f"#{d['id']} · {d['decision_label']} · {ui.num(d['amount'], 0)} {d['currency']} · "
                         f"{d['as_of_date']} → {d['target_date']} · {d['status']}{flag}"):
            st.markdown(f"**Motivo:** {md(d['rationale'])}")
            if d["risks"]:
                st.markdown("**Riesgos asumidos:** " + "; ".join(md(r) for r in d["risks"]))
            st.caption(f"Cierre de referencia {ui.num(d['reference_price'], 2)} · huella "
                       f"{d['snapshot_sha256'][:12]}… · integridad "
                       f"{'correcta' if d['integrity_ok'] else 'ALTERADA'}")
            hz = ((d["snapshot"].get("predictions") or {}).get("horizons") or {})
            if hz:
                st.dataframe(pd.DataFrame([{"Plazo": f"{k} sesiones", "P(subida)": ui.pct(v.get("prob_up")),
                                            "Rent. esperada": ui.pct(v.get("expected_return"), 2, sign=True),
                                            "Fiabilidad": v.get("direction_reliability")}
                                           for k, v in sorted(hz.items(), key=lambda kv: int(kv[0]))
                                           if isinstance(v, dict)]),
                             hide_index=True, width="stretch")
            if d.get("review"):
                rv = d["review"]
                exp = rv.get("expected_at_decision") or {}
                st.markdown(f"**Revisión ({str(rv.get('reviewed_at_utc', ''))[:10]}):** el índice hizo "
                            f"{ui.pct(rv.get('index_return'), 2, sign=True)} hasta el {rv.get('realized_date')}"
                            + (f" (se esperaba {ui.pct(exp.get('expected_return'), 2, sign=True)} con P(subida) "
                               f"{ui.pct(exp.get('prob_up'))})" if exp.get("prob_up") is not None else "")
                            + (f" · dentro del rango del 80 %: {'sí' if exp['inside_range80'] else 'no'}"
                               if exp.get("inside_range80") is not None else ""))
                if rv.get("user_notes"):
                    st.markdown(f"**Tus notas:** {md(rv['user_notes'])}")
                st.caption(rv.get("reminder", ""))
            elif d["id"] in due:
                notes = st.text_area("Tus notas de revisión", key=f"rev_n_{d['id']}")
                if st.button("Revisar ahora", key=f"rev_{d['id']}"):
                    try:
                        journal.review_decision(acc.id, d["id"], notes)
                        st.rerun()
                    except journal.JournalError as exc:
                        st.error(str(exc))


def memory_section(acc) -> None:
    from src.assistant import memory
    st.markdown("Lo que el asistente recuerda de ti entre conversaciones (perfil, horizonte, preferencias). Puedes "
                "borrarlo cuando quieras; también puedes pedírselo en el chat.")
    mems = memory.list_memories(acc.id)
    if not mems:
        st.caption("No hay recuerdos guardados.")
    for m in mems:
        c1, c2 = st.columns([8, 1])
        c1.markdown(f"**{m['kind']}** · {md(m['content'])}  \n<span class='sp-sub'>{m['created_at'][:10]}</span>",
                    unsafe_allow_html=True)
        if c2.button("Borrar", key=f"forget_{m['id']}"):
            memory.forget(acc.id, m["id"])
            st.rerun()
    with st.form("mem_form", clear_on_submit=True):
        c1, c2 = st.columns([1, 4])
        kind = c1.selectbox("Tipo", memory.MEMORY_KINDS)
        content = c2.text_input("Añadir un recuerdo", key="mem_content")
        if st.form_submit_button("Guardar", key="mem_submit"):
            try:
                memory.remember(acc.id, kind, content)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))


def lab_section(acc) -> None:
    from src.lab import registry
    from src.lab.apply import load_adopted
    st.markdown("El laboratorio prueba ideas **sin tocar la producción**: validación temporal 2010-2020 con una regla "
                "fijada de antemano (LAB-1). Adoptar un resultado exige que un administrador lo apruebe aquí, y "
                "cada cambio queda versionado y se puede deshacer.")
    hyps = registry.list_hypotheses(acc.id)
    if hyps:
        st.markdown("**Tus hipótesis**")
        for h in hyps:
            c1, c2 = st.columns([6, 2])
            c1.markdown(f"#{h['id']} · **{md(h['title'])}** · {h['kind']} · estado: `{h['status']}`")
            if h.get("variable_spec") and h["status"] == "propuesta":
                if c2.button("Comprobar datos", key=f"chk_{h['id']}"):
                    try:
                        with st.spinner("Comprobando…"):
                            registry.check_data(acc.id, h["id"])
                        st.rerun()
                    except registry.LabError as exc:
                        st.error(str(exc))
                    except (ImportError, OSError):
                        st.error("El laboratorio necesita los datos históricos completos: solo funciona en "
                                 "la instalación local de la aplicación.")
            elif h["status"] == "datos_verificados":
                if c2.button("Ejecutar LAB-1", key=f"run_{h['id']}"):
                    try:
                        with st.spinner("Ejecutando el experimento (puede tardar)…"):
                            exp = registry.create_experiment(acc.id, h["id"])
                            registry.run_experiment(acc.id, exp["id"])
                        st.rerun()
                    except registry.LabError as exc:
                        st.error(str(exc))
                    except (ImportError, OSError):
                        st.error("El laboratorio necesita los datos históricos completos: solo funciona en "
                                 "la instalación local de la aplicación.")
    else:
        st.caption("No has propuesto hipótesis. Puedes hacerlo hablando con el asistente.")
    exps = registry.list_experiments(None if acc.is_admin else acc.id)
    if exps:
        st.markdown("**Experimentos**" + (" (todas las cuentas)" if acc.is_admin else ""))
        st.dataframe(pd.DataFrame([{"Id": e["id"], "Hipótesis": e["hypothesis_id"], "Estado": e["status"],
                                    "Supera la regla": ", ".join(k for k, v in ((e.get("result") or {})
                                                                               .get("summary") or {}).items() if v)
                                    or "—", "Decisión": e.get("decision") or "—",
                                    "Huella": (e.get("spec_sha256") or "")[:12]} for e in exps]),
                     hide_index=True, width="stretch")
    adopted = load_adopted()
    active = [e for e in adopted.get("entries", []) if e.get("active")]
    st.markdown(f"**Ajustes activos en producción:** {len(active)}")
    for e in active:
        st.caption(f"{e['id']}: variable {e['column']} en h={e['horizon']} ({e['target']}), aprobado por "
                   f"{e.get('approved_by')} el {str(e.get('approved_at', ''))[:10]}")
    if not acc.is_admin:
        st.caption("Solo un administrador puede aprobar, revertir o restaurar cambios en producción.")
        return
    st.markdown("---\n**Administración (cambios en producción)**")
    cands = [(e["id"], k) for e in exps if e["status"] == "terminado" and not e.get("decision")
             for k, v in ((e.get("result") or {}).get("summary") or {}).items() if v]
    if cands:
        with st.form("adopt_form"):
            pick = st.selectbox("Resultado que supera la regla", cands,
                                format_func=lambda x: f"Experimento {x[0]} · {x[1]}")
            conf = st.text_input("Escribe APROBAR para activarlo en producción")
            if st.form_submit_button("Aprobar cambio en producción", type="primary"):
                h, t = pick[1].split("_")
                try:
                    with st.spinner("Calculando coeficientes finales y versionando…"):
                        r = registry.adopt(pick[0], int(h[1:]), t, acc.username, acc.is_admin, conf)
                    st.success(f"Activado {r['entry']['id']}. Versión anterior guardada: {r['previous_version']}")
                except registry.LabError as exc:
                    st.error(str(exc))
    else:
        st.caption("No hay resultados pendientes de aprobación.")
    if active:
        c1, c2 = st.columns([3, 1])
        rid = c1.selectbox("Revertir un ajuste activo", [e["id"] for e in active], key="rev_pick")
        if c2.button("Revertir", key="rev_btn"):
            try:
                registry.revert(rid, acc.username, acc.is_admin)
                st.rerun()
            except registry.LabError as exc:
                st.error(str(exc))
    versions = registry.list_versions()
    if versions:
        c1, c2 = st.columns([3, 1])
        v = c1.selectbox("Restaurar una versión anterior completa", versions, key="rb_pick")
        sure = c2.checkbox("Confirmo", key="rb_ok")
        if c2.button("Restaurar", key="rb_btn", disabled=not sure):
            try:
                registry.rollback(v, acc.username, acc.is_admin)
                st.rerun()
            except registry.LabError as exc:
                st.error(str(exc))


def account_section(acc) -> None:
    from src.assistant import accounts
    from src.assistant.accounts import AccountError
    st.markdown(f"Usuario **{ui.esc(acc.username)}**" + (" · administrador" if acc.is_admin else ""),
                unsafe_allow_html=True)
    with st.form("pw_form", clear_on_submit=True):
        st.markdown("**Cambiar contraseña**")
        old = st.text_input("Contraseña actual", type="password")
        new = st.text_input("Nueva contraseña", type="password")
        new2 = st.text_input("Repite la nueva contraseña", type="password")
        if st.form_submit_button("Cambiar"):
            if new != new2:
                st.error("Las contraseñas nuevas no coinciden.")
            else:
                try:
                    accounts.change_password(acc.id, old, new)
                    st.success("Contraseña cambiada.")
                except AccountError as exc:
                    st.error(str(exc))
    st.markdown("**Tus datos**")
    if st.button("Preparar la exportación de mis datos", key="exp_btn"):
        st.session_state["export_blob"] = json.dumps(accounts.export_account(acc.id), ensure_ascii=False,
                                                     default=str, indent=1)
    if st.session_state.get("export_blob"):
        st.download_button("Descargar mis datos (JSON)", st.session_state["export_blob"],
                           file_name=f"mis_datos_{acc.username}.json", mime="application/json")
    with st.expander("Borrar mi cuenta"):
        st.warning("Se borrarán la cuenta y todos sus datos (conversaciones, memoria, biblioteca, diario y "
                   "laboratorio). No se puede deshacer.")
        with st.form("del_acc_form"):
            pw = st.text_input("Contraseña", type="password")
            sure = st.checkbox("Entiendo que el borrado es definitivo")
            if st.form_submit_button("Borrar mi cuenta definitivamente"):
                if not sure:
                    st.error("Marca la casilla para confirmar.")
                else:
                    try:
                        accounts.delete_account(acc.id, pw)
                        _logout()
                        st.rerun()
                    except AccountError as exc:
                        st.error(str(exc))
