"""Parámetros del simulador derivados del histórico del S&P 500 (se publican solo agregados).

Se calcula en local (necesita la serie diaria, que no se publica por licencia) y escribe
`reports/assistant/market_model.json` con:
- GJR-GARCH(1,1) con innovaciones t de Student sobre rentabilidades logarítmicas diarias de precio desde 1950,
  la varianza prevista para la próxima sesión y los cuantiles de los residuos estandarizados (para la simulación
  histórica filtrada, FHS);
- un modelo de dos regímenes (calma / turbulencia) de Markov con media y varianza propias desde 1990;
- una t de Student iid (referencia sin agrupamiento de volatilidad);
- estadísticas históricas de rentabilidad a distintos plazos y los episodios de caída ≥ 20 % (fechas, profundidad,
  duración y recuperación), que alimentan los escenarios de estrés;
- el contexto actual: indicadores técnicos, rentabilidad por dividendo estimada (SPY ajustado frente a SPY), tipo
  de la letra a 3 meses, datos macro recientes y, si hay clave FRED, el modelo de divisa EUR/USD.

Las rentabilidades del índice son de PRECIO: los dividendos se añaden aparte en el simulador.
"""
from __future__ import annotations

import logging
import warnings

import numpy as np
import pandas as pd

from src.utils.config import get_config, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json

log = logging.getLogger(__name__)

HORIZONS_STATS = (1, 5, 21, 63, 126, 252, 756, 1260, 2520)
N_QUANTILES = 2000


def _cfg() -> dict:
    return get_config().get("simulation", {})


def report_path():
    return path("assistant_reports") / "market_model.json"


def load_market_model() -> dict:
    return read_json(report_path(), {}) or {}


# ------------------------------------------------------------------------------------------------ datos locales
def load_panel() -> pd.DataFrame:
    return read_parquet(path("data_processed") / "market_panel.parquet")


def price_series(panel: pd.DataFrame | None = None) -> pd.Series:
    panel = load_panel() if panel is None else panel
    return panel["GSPC_close"].dropna().astype(float)


def log_returns(close: pd.Series, start: str | None = None) -> pd.Series:
    r = np.log(close).diff().dropna()
    return r[r.index >= pd.Timestamp(start)] if start else r


# ------------------------------------------------------------------------------------------------ modelos
def fit_gjr_garch(r: pd.Series) -> dict:
    from arch import arch_model
    am = arch_model(100 * r, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t", rescale=False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = am.fit(disp="off", options={"maxiter": 500})
    p = res.params
    mu, omega, alpha, gamma, beta, nu = (float(p["mu"]), float(p["omega"]), float(p["alpha[1]"]),
                                         float(p["gamma[1]"]), float(p["beta[1]"]), float(p["nu"]))
    z = (res.resid / res.conditional_volatility).dropna().to_numpy()
    z = (z - z.mean()) / z.std()
    probs = (np.arange(N_QUANTILES) + 0.5) / N_QUANTILES
    persistence = alpha + gamma / 2 + beta
    var_next = float(res.forecast(horizon=1, reindex=False).variance.iloc[-1, 0])
    cond_vol = res.conditional_volatility.dropna() / 100
    lr_var = omega / (1 - persistence) if persistence < 1 else float("nan")
    return {
        "sample": [str(r.index.min().date()), str(r.index.max().date())], "n": int(len(r)),
        "scale": "rentabilidad logarítmica diaria en tanto por uno (parámetros convertidos desde %)",
        "mu": mu / 100, "omega": omega / 1e4, "alpha": alpha, "gamma": gamma, "beta": beta, "nu": nu,
        # La media de la t es un parámetro de localización robusto (> media muestral por la asimetría negativa):
        # el simulador usa la media muestral de las rentabilidades logarítmicas para no sesgar al alza la deriva.
        "mu_sim": float(r.mean()),
        # Sin tope, los choques extremos re-muestreados de forma independiente realimentan la varianza GJR y generan
        # volatilidades (> 700 % anual) nunca vistas. Se limita a la máxima varianza condicional estimada en la muestra.
        "var_cap": float(cond_vol.max() ** 2),
        "var_cap_date": str(cond_vol.idxmax().date()),
        "persistence": persistence,
        "var_next": var_next / 1e4,
        "vol_next_annualized": float(np.sqrt(var_next * 252) / 100),
        "vol_long_run_annualized": float(np.sqrt(lr_var * 252) / 100) if np.isfinite(lr_var) else None,
        "as_of_date": str(r.index.max().date()),
        "std_resid_quantiles": [round(float(q), 5) for q in np.quantile(z, probs)],
        "std_resid_min_max": [round(float(z.min()), 4), round(float(z.max()), 4)],
        "loglik": float(res.loglikelihood),
    }


def fit_student_t(r: pd.Series) -> dict:
    from scipy import stats
    df_, loc, scale = stats.t.fit(r.to_numpy())
    return {"sample": [str(r.index.min().date()), str(r.index.max().date())], "n": int(len(r)),
            "df": float(df_), "loc": float(loc), "scale": float(scale),
            "mean_daily": float(r.mean()), "std_daily": float(r.std()),
            # Con df ≈ 3 la curtosis es infinita y la varianza simulada inestable: se simula con df ≥ 4
            # reescalada para reproducir la media y la desviación típica muestrales.
            "df_sim": float(max(df_, 4.0))}


def fit_regimes(r: pd.Series) -> dict | None:
    """Markov de dos estados con media y varianza propias (statsmodels)."""
    from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression
    y = 100 * r
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mod = MarkovRegression(y.to_numpy(), k_regimes=2, trend="c", switching_variance=True)
        res = mod.fit(disp=False, search_reps=5)
    params = dict(zip(mod.param_names, res.params))
    sig2 = [params["sigma2[0]"], params["sigma2[1]"]]
    calm = int(np.argmin(sig2))
    turb = 1 - calm
    # statsmodels: p[i->j]; P[j, i] en regime_transition (columna = origen)
    trans = np.asarray(res.regime_transition)[:, :, 0]
    P = np.array([[trans[calm, calm], trans[turb, calm]], [trans[calm, turb], trans[turb, turb]]])
    filt = np.asarray(res.filtered_marginal_probabilities)[-1]
    states = []
    for k in (calm, turb):
        states.append({"mu": params[f"const[{k}]"] / 100, "sigma": float(np.sqrt(sig2[k]) / 100)})
    smooth = np.asarray(res.smoothed_marginal_probabilities)[:, turb]
    return {"sample": [str(r.index.min().date()), str(r.index.max().date())], "n": int(len(r)),
            "states": [{"name": "calma", **states[0]}, {"name": "turbulencia", **states[1]}],
            "transition": [[float(P[0, 0]), float(P[0, 1])], [float(P[1, 0]), float(P[1, 1])]],
            "expected_duration_sessions": [float(1 / (1 - P[0, 0])), float(1 / (1 - P[1, 1]))],
            "current_prob_turbulence": float(filt[turb]),
            "share_time_turbulence": float(np.mean(smooth > 0.5))}


# ------------------------------------------------------------------------------------------------ hechos históricos
def horizon_stats(close: pd.Series, start: str = "1950-01-01") -> dict:
    c = close[close.index >= pd.Timestamp(start)]
    lc = np.log(c.to_numpy())
    out = {}
    for h in HORIZONS_STATS:
        if len(lc) <= h + 10:
            continue
        lr = lc[h:] - lc[:-h]
        sr = np.expm1(lr)
        q = np.quantile(sr, [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95])
        out[str(h)] = {"n": int(len(sr)), "n_eff": round(len(sr) / h, 1),
                       "pct": dict(zip(["p5", "p10", "p25", "p50", "p75", "p90", "p95"], [round(float(x), 5) for x in q])),
                       "prob_loss": round(float(np.mean(sr < 0)), 4), "worst": round(float(sr.min()), 5),
                       "best": round(float(sr.max()), 5), "mean": round(float(sr.mean()), 5)}
    return {"start": start, "end": str(c.index.max().date()), "basis": "rentabilidad simple de precio, ventanas solapadas",
            "by_sessions": out}


def drawdown_episodes(close: pd.Series, threshold: float = 0.20) -> list[dict]:
    """Episodios con caída ≥ threshold desde un máximo histórico hasta recuperar ese máximo."""
    c = close.dropna()
    vals, idx = c.to_numpy(), c.index
    episodes, peak_i, i, n = [], 0, 1, len(vals)
    while i < n:
        if vals[i] >= vals[peak_i]:
            peak_i = i
            i += 1
            continue
        # en caída: buscar recuperación del máximo
        j = i
        trough_i = i
        while j < n and vals[j] < vals[peak_i]:
            if vals[j] < vals[trough_i]:
                trough_i = j
            j += 1
        depth = 1 - vals[trough_i] / vals[peak_i]
        if depth >= threshold:
            rec = j if j < n else None
            episodes.append({
                "peak_date": str(idx[peak_i].date()), "peak": round(float(vals[peak_i]), 2),
                "trough_date": str(idx[trough_i].date()), "trough": round(float(vals[trough_i]), 2),
                "depth": round(float(depth), 4), "sessions_to_trough": int(trough_i - peak_i),
                "recovery_date": str(idx[rec].date()) if rec is not None else None,
                "sessions_trough_to_recovery": int(rec - trough_i) if rec is not None else None,
                "recovered": rec is not None})
        if j >= n:
            break
        peak_i, i = j, j + 1
    return episodes


# ------------------------------------------------------------------------------------------------ contexto actual
def technical_snapshot(close: pd.Series, vix: pd.Series | None = None) -> dict:
    c = close.dropna()
    last = float(c.iloc[-1])
    r = np.log(c).diff()
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain / loss)
    ath_i = int(np.argmax(c.to_numpy()))
    w52 = c.iloc[-252:]
    out = {"as_of_date": str(c.index[-1].date()), "close": round(last, 2),
           "sma50": round(float(c.iloc[-50:].mean()), 2), "sma200": round(float(c.iloc[-200:].mean()), 2),
           "dist_sma50": round(last / float(c.iloc[-50:].mean()) - 1, 4),
           "dist_sma200": round(last / float(c.iloc[-200:].mean()) - 1, 4),
           "rsi14": round(float(rsi.iloc[-1]), 1),
           "all_time_high": round(float(c.iloc[ath_i]), 2), "all_time_high_date": str(c.index[ath_i].date()),
           "drawdown_from_ath": round(last / float(c.iloc[ath_i]) - 1, 4),
           "high_52w": round(float(w52.max()), 2), "low_52w": round(float(w52.min()), 2),
           "ret_1m": round(float(c.iloc[-1] / c.iloc[-22] - 1), 4), "ret_3m": round(float(c.iloc[-1] / c.iloc[-64] - 1), 4),
           "ret_12m": round(float(c.iloc[-1] / c.iloc[-253] - 1), 4),
           "realized_vol_20d_annualized": round(float(r.iloc[-20:].std() * np.sqrt(252)), 4)}
    if vix is not None and vix.dropna().size:
        v = vix.dropna()
        out["vix"] = round(float(v.iloc[-1]), 2)
        out["vix_percentile_since_1990"] = round(float((v <= v.iloc[-1]).mean()), 3)
    return out


def dividend_yield_estimate(panel: pd.DataFrame) -> dict | None:
    """Rentabilidad por dividendo implícita en SPY: crecimiento del cierre ajustado menos el del cierre."""
    if not {"SPY_adj_close", "SPY_close"} <= set(panel.columns):
        return None
    s = panel[["SPY_adj_close", "SPY_close"]].dropna()
    if len(s) < 300:
        return None
    ratio = s["SPY_adj_close"] / s["SPY_close"]
    trailing = float(ratio.iloc[-1] / ratio.iloc[-253] - 1)
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    long_run = float((ratio.iloc[-1] / ratio.iloc[0]) ** (1 / yrs) - 1)
    return {"trailing_12m": round(trailing, 4), "average_since_start": round(long_run, 4),
            "start": str(s.index[0].date()), "as_of_date": str(s.index[-1].date()),
            "method": "SPY: crecimiento del cierre ajustado por dividendos frente al cierre sin ajustar (incluye el "
                      "efecto de la comisión del ETF, ~0,09 % anual); aproximación, no dato oficial del índice."}


def cash_rate_usd(panel: pd.DataFrame) -> dict | None:
    if "IRX_close" not in panel.columns:
        return None
    s = panel["IRX_close"].dropna()
    if s.empty:
        return None
    return {"annual_pct": round(float(s.iloc[-1]), 3), "as_of_date": str(s.index[-1].date()),
            "source": "Letra del Tesoro de EE. UU. a 13 semanas (^IRX, rendimiento anual en %)"}


def macro_snapshot() -> dict:
    p = path("data_processed") / "macro_pit.parquet"
    if not p.exists():
        return {}
    m = read_parquet(p)
    names = {"CPIAUCSL_yoy": "Inflación EE. UU. interanual (IPC, primera publicación)",
             "UNRATE_level": "Tasa de paro EE. UU. (%)", "DFF_level": "Tipo de fondos federales efectivo (%)",
             "T10YIE_level": "Inflación esperada a 10 años implícita en bonos (%)",
             "NFCI_level": "Índice de condiciones financieras de Chicago (NFCI; >0 = más tensas que la media)",
             "ICSA_level": "Peticiones iniciales de subsidio de desempleo"}
    # Fuera del informe publicado: series con copyright en FRED (Moody's BAA10Y, Universidad de Michigan UMCSENT).
    # El asistente puede consultarlas en el momento con get_macro_data, sin redistribuirlas.
    out = {}
    for col, label in names.items():
        if col in m.columns and m[col].notna().any():
            s = m[col].dropna()
            v = float(s.iloc[-1])
            if col == "CPIAUCSL_yoy" and abs(v) < 1:
                v = v * 100
            age_col = col.replace("_level", "_age_days").replace("_yoy", "_age_days")
            age = m[age_col].dropna().iloc[-1] if age_col in m.columns and m[age_col].notna().any() else None
            out[col] = {"label": label, "value": round(v, 4), "panel_date": str(s.index[-1].date()),
                        "age_days": None if age is None else int(age)}
    return out


def fx_eurusd_model(r_spx: pd.Series) -> dict | None:
    """Volatilidad de EUR/USD y su correlación con el S&P 500 (FRED DEXUSEU, dólares por euro)."""
    try:
        from src.assistant.research import fred_series
        fx = fred_series("DEXUSEU", start="1999-01-04")
    except Exception as exc:  # noqa: BLE001
        log.info("Modelo de divisa no disponible: %s", exc)
        return None
    if fx is None or fx.empty:
        return None
    lfx = np.log(fx.dropna()).diff().dropna()
    j = pd.concat([r_spx.rename("spx"), lfx.rename("fx")], axis=1, join="inner").dropna()
    if len(j) < 1000:
        return None
    return {"series": "DEXUSEU (FRED): dólares por euro", "sample": [str(j.index.min().date()), str(j.index.max().date())],
            "n": int(len(j)), "vol_annualized": round(float(j["fx"].std() * np.sqrt(252)), 4),
            "corr_with_spx_daily": round(float(j["spx"].corr(j["fx"])), 4),
            "last": round(float(fx.dropna().iloc[-1]), 4), "last_date": str(fx.dropna().index[-1].date()),
            "drift_assumption": "sin tendencia esperada del tipo de cambio (media cero)"}


def fx_with_fallback(r_spx: pd.Series, previous: dict | None) -> dict | None:
    """Parámetros de EUR/USD; si FRED no responde, los del informe anterior.

    Sin ellos el simulador en euros no funciona, y son estadísticas de más de 25 años que apenas cambian de un
    día a otro. Un corte de red durante la ejecución diaria no debe dejar la app pública sin simulador en euros.
    """
    fx = fx_eurusd_model(r_spx)
    if fx is not None:
        return fx
    prev = (previous or {}).get("fx_eurusd")
    if not prev:
        return None
    log.warning("EUR/USD: FRED no disponible, se reutilizan los parámetros del informe anterior "
                "(datos hasta %s)", prev.get("last_date"))
    return {**prev, "reused_from": prev.get("reused_from") or (previous or {}).get("generated_at_utc")}


# ------------------------------------------------------------------------------------------------ construcción
def build_market_model(write: bool = True, with_fx: bool = True) -> dict:
    panel = load_panel()
    close = price_series(panel)
    r = log_returns(close, "1950-01-01")
    out = {"generated_at_utc": utc_now_str(), "as_of_date": str(close.index[-1].date()),
           "index": "S&P 500 (^GSPC), rentabilidad de precio"}
    out["garch"] = fit_gjr_garch(r)
    out["student_t"] = fit_student_t(r)
    try:
        out["regimes"] = fit_regimes(log_returns(close, "1990-01-01"))
    except Exception as exc:  # noqa: BLE001
        log.warning("Modelo de regímenes no ajustado: %s", exc)
        out["regimes"] = None
    out["horizon_stats"] = horizon_stats(close)
    out["drawdown_episodes"] = drawdown_episodes(close)
    vix = panel["VIX_close"] if "VIX_close" in panel.columns else None
    if vix is not None:
        vix = vix[vix.index >= pd.Timestamp("1990-01-01")]
    out["technical"] = technical_snapshot(close, vix)
    out["dividend_yield"] = dividend_yield_estimate(panel)
    out["cash_rate_usd"] = cash_rate_usd(panel)
    out["macro"] = macro_snapshot()
    out["fx_eurusd"] = fx_with_fallback(r, read_json(report_path(), {})) if with_fx else None
    out["bootstrap_available_locally"] = True
    if write:
        write_json(out, report_path())
    return out


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    mm = build_market_model()
    g = mm["garch"]
    log.info("GARCH: vol próxima sesión %.1f %% anual, largo plazo %.1f %%, persistencia %.3f",
             100 * g["vol_next_annualized"], 100 * (g["vol_long_run_annualized"] or 0), g["persistence"])
    log.info("Episodios de caída >= 20 %%: %d", len(mm["drawdown_episodes"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
