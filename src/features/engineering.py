"""Cálculo de variables explicativas.

Regla fundamental: cada variable en la fecha t usa EXCLUSIVAMENTE información disponible al cierre
de t (ventanas móviles hacia atrás, sin `shift` negativo). Las únicas excepciones son datos
conocidos de antemano: calendario bursátil y fechas programadas del FOMC.
Los tests de `tests/test_leakage.py` verifican esta propiedad truncando el futuro.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.features.catalog import register
from src.utils.market_calendar import sessions as nyse_sessions

TRADING_DAYS = 252


def _logret(s: pd.Series, n: int) -> pd.Series:
    s = s.where(s > 0)
    return np.log(s / s.shift(n))


def _rsi(close: pd.Series, n: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def _col(panel: pd.DataFrame, name: str) -> pd.Series:
    return panel[name] if name in panel.columns else pd.Series(np.nan, index=panel.index)


# ---------------------------------------------------------------------------------------------
# Familias basadas en el propio S&P 500
# ---------------------------------------------------------------------------------------------

def price_trend_oscillators_volatility(panel: pd.DataFrame) -> pd.DataFrame:
    c = panel["GSPC_close"]
    h, l = panel["GSPC_high"], panel["GSPC_low"]
    f = pd.DataFrame(index=panel.index)
    src = "Yahoo ^GSPC"
    for n in (1, 5, 10, 20, 60, 120, 250):
        f[register(f"ret_{n}d", "price", src, f"log(C_t / C_(t-{n}))", f"{n} sesiones",
                   f"Rentabilidad de las últimas {n} sesiones")] = _logret(c, n)
    f[register("mom_12_1", "price", src, "log(C_(t-20)/C_(t-250)): momentum 12-1 meses", "250 sesiones",
               "Momentum anual excluyendo el último mes")] = _logret(c.shift(20), 230)

    sma = {n: c.rolling(n, min_periods=n).mean() for n in (20, 50, 200)}
    for n, s in sma.items():
        f[register(f"dist_sma{n}", "trend", src, f"C_t / SMA{n}_t - 1", f"{n} sesiones",
                   f"Distancia del precio a su media de {n} sesiones")] = c / s - 1
    f[register("sma50_sma200", "trend", src, "SMA50/SMA200 - 1", "200 sesiones",
               "Separación entre medias de 50 y 200 sesiones")] = sma[50] / sma[200] - 1
    f[register("golden_cross", "trend", src, "1 si SMA50 > SMA200", "200 sesiones",
               "Media de 50 por encima de la de 200 (tendencia alcista)")] = (sma[50] > sma[200]).astype(float).where(
        sma[200].notna())
    f[register("slope_sma50", "trend", src, "SMA50_t / SMA50_(t-10) - 1", "60 sesiones",
               "Pendiente de la media de 50 sesiones")] = sma[50] / sma[50].shift(10) - 1
    f[register("slope_sma200", "trend", src, "SMA200_t / SMA200_(t-20) - 1", "220 sesiones",
               "Pendiente de la media de 200 sesiones")] = sma[200] / sma[200].shift(20) - 1
    hi, lo = c.rolling(TRADING_DAYS, min_periods=TRADING_DAYS).max(), c.rolling(TRADING_DAYS,
                                                                                 min_periods=TRADING_DAYS).min()
    f[register("pos_52w", "trend", src, "(C - min252)/(max252 - min252)", "252 sesiones",
               "Posición del precio en su rango de 52 semanas")] = (c - lo) / (hi - lo)
    f[register("drawdown_52w", "trend", src, "C / max252 - 1", "252 sesiones",
               "Caída desde el máximo de 52 semanas")] = c / hi - 1

    for n in (5, 14):
        f[register(f"rsi_{n}", "oscillators", src, f"RSI de Wilder ({n})", f"{n} sesiones",
                   f"RSI de {n} sesiones (sobrecompra/sobreventa)")] = _rsi(c, n)
    ema12, ema26 = c.ewm(span=12, adjust=False, min_periods=26).mean(), c.ewm(span=26, adjust=False,
                                                                                 min_periods=26).mean()
    macd = (ema12 - ema26) / c
    signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()
    f[register("macd_norm", "oscillators", src, "(EMA12 - EMA26)/C", "26 sesiones", "MACD normalizado")] = macd
    f[register("macd_signal_norm", "oscillators", src, "EMA9 del MACD normalizado", "35 sesiones",
               "Señal del MACD")] = signal
    f[register("macd_hist_norm", "oscillators", src, "MACD - señal", "35 sesiones",
               "Histograma del MACD (aceleración)")] = macd - signal

    r = _logret(c, 1)
    for n in (5, 20, 60, 250):
        f[register(f"rv_{n}", "volatility", src, f"std(r diarios, {n}) * sqrt(252)", f"{n} sesiones",
                   f"Volatilidad realizada de {n} sesiones")] = r.rolling(n, min_periods=n).std() * np.sqrt(TRADING_DAYS)
    f[register("rv_ratio_5_60", "volatility", src, "rv_5 / rv_60", "60 sesiones",
               "Volatilidad reciente frente a la trimestral")] = f["rv_5"] / f["rv_60"]
    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1, skipna=False)
    f[register("atr_14_norm", "volatility", src, "ATR Wilder(14) / C", "14 sesiones",
               "Rango verdadero medio (ATR) relativo")] = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean() / c
    rng = (h - l) / c
    f[register("range_1d", "volatility", src, "(H - L) / C", "1 sesión", "Rango intradía de la última sesión")] = rng
    f[register("range_avg_20", "volatility", src, "media 20 de (H-L)/C", "20 sesiones",
               "Rango intradía medio de 20 sesiones")] = rng.rolling(20, min_periods=15).mean()
    down = r.where(r < 0, 0.0)
    f[register("downside_vol_20", "volatility", src, "sqrt(media(min(r,0)^2, 20)) * sqrt(252)", "20 sesiones",
               "Volatilidad de las caídas (20 sesiones)")] = np.sqrt((down ** 2).rolling(20, min_periods=20).mean()) * np.sqrt(TRADING_DAYS)

    v = _col(panel, "SPY_volume").where(lambda x: x > 0)
    for n in (20, 60):
        f[register(f"volume_ratio_{n}", "volume", "Yahoo SPY", f"log(V_t / media(V, {n}))", f"{n} sesiones",
                   f"Volumen de SPY frente a su media de {n} sesiones")] = np.log(v / v.rolling(n, min_periods=n).mean())
    return f


# ---------------------------------------------------------------------------------------------
# Familias de otros mercados
# ---------------------------------------------------------------------------------------------

def implied_vol(panel: pd.DataFrame, rv20: pd.Series) -> pd.DataFrame:
    f = pd.DataFrame(index=panel.index)
    vix = _col(panel, "VIX_close")
    src = "Cboe VIX"
    f[register("vix_level", "implied_vol_core", src, "VIX_t", "1 sesión", "Nivel del VIX (miedo esperado)")] = vix
    for n in (5, 20):
        f[register(f"vix_chg_{n}", "implied_vol_core", src, f"log(VIX_t/VIX_(t-{n}))", f"{n} sesiones",
                   f"Variación del VIX en {n} sesiones")] = _logret(vix, n)
    m, s = vix.rolling(TRADING_DAYS, min_periods=200).mean(), vix.rolling(TRADING_DAYS, min_periods=200).std()
    f[register("vix_z_250", "implied_vol_core", src, "(VIX - media252)/std252", "252 sesiones",
               "VIX frente a su media anual (desviaciones típicas)")] = (vix - m) / s
    f[register("vrp_20", "implied_vol_core", "Cboe VIX + Yahoo ^GSPC", "VIX - 100*rv_20", "20 sesiones",
               "Prima de volatilidad (implícita - realizada)")] = vix - 100 * rv20
    skew = _col(panel, "SKEW_close")
    f[register("skew_level", "implied_vol_core", "Cboe SKEW", "SKEW_t", "1 sesión",
               "Índice SKEW (riesgo de cola percibido)")] = skew
    f[register("skew_chg_20", "implied_vol_core", "Cboe SKEW", "SKEW_t - SKEW_(t-20)", "20 sesiones",
               "Variación del SKEW en 20 sesiones")] = skew - skew.shift(20)

    vix3m, vix9d, vvix = _col(panel, "VIX3M_close"), _col(panel, "VIX9D_close"), _col(panel, "VVIX_close")
    f[register("vix_vix3m", "implied_vol_ext", "Cboe VIX/VIX3M", "VIX / VIX3M", "1 sesión",
               "Estructura temporal del VIX (>1 = tensión)")] = vix / vix3m
    f[register("vix9d_vix", "implied_vol_ext", "Cboe VIX9D/VIX", "VIX9D / VIX", "1 sesión",
               "Volatilidad a 9 días frente a 30 días")] = vix9d / vix
    f[register("vvix_level", "implied_vol_ext", "Cboe VVIX", "VVIX_t", "1 sesión", "Volatilidad del VIX (VVIX)")] = vvix
    f[register("vvix_vix", "implied_vol_ext", "Cboe VVIX/VIX", "VVIX / VIX", "1 sesión", "VVIX relativo al VIX")] = vvix / vix
    return f


def rates_fx_indices(panel: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=panel.index)
    y3m, y5, y10, y30 = (_col(panel, f"{k}_close") for k in ("IRX", "FVX", "TNX", "TYX"))
    src = "Yahoo ^IRX/^FVX/^TNX/^TYX"
    f[register("y3m", "rates", src, "Rendimiento T-bill 13 semanas (%)", "1 sesión", "Tipo de interés a 3 meses")] = y3m
    f[register("y10y", "rates", src, "Rendimiento Tesoro 10 años (%)", "1 sesión", "Rendimiento del bono a 10 años")] = y10
    f[register("term_10y_3m", "rates", src, "y10 - y3m (puntos %)", "1 sesión",
               "Pendiente de la curva 10 años - 3 meses")] = y10 - y3m
    f[register("term_30y_5y", "rates", src, "y30 - y5 (puntos %)", "1 sesión",
               "Pendiente de la curva 30 años - 5 años")] = y30 - y5
    for n in (20, 60):
        f[register(f"y10y_chg_{n}", "rates", src, f"y10_t - y10_(t-{n})", f"{n} sesiones",
                   f"Cambio del bono a 10 años en {n} sesiones")] = y10 - y10.shift(n)
    f[register("y3m_chg_60", "rates", src, "y3m_t - y3m_(t-60)", "60 sesiones",
               "Cambio del tipo a 3 meses en 60 sesiones")] = y3m - y3m.shift(60)

    dxy = _col(panel, "DXY_close")
    for n in (20, 60):
        f[register(f"dxy_ret_{n}", "fx", "Yahoo DX-Y.NYB", f"log(DXY_t/DXY_(t-{n}))", f"{n} sesiones",
                   f"Variación del dólar en {n} sesiones")] = _logret(dxy, n)

    spx = panel["GSPC_close"]
    for k, name in (("NDX", "Nasdaq 100"), ("RUT", "Russell 2000")):
        s = _col(panel, f"{k}_close")
        for n in ((20,) if k == "NDX" else (20, 60)):
            f[register(f"{k.lower()}_spx_rel_{n}", "indices", f"Yahoo ^{k}", f"ret_{n}({k}) - ret_{n}(SPX)",
                       f"{n} sesiones", f"{name} frente al S&P 500 ({n} sesiones)")] = _logret(s, n) - _logret(spx, n)
    return f


def commodities_credit_breadth_sectors(panel: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=panel.index)
    gold, oil, copper = _col(panel, "GOLD_close"), _col(panel, "OIL_close"), _col(panel, "COPPER_close")
    f[register("gold_ret_20", "commodities", "Yahoo GC=F", "log(Oro_t/Oro_(t-20))", "20 sesiones",
               "Variación del oro en 20 sesiones")] = _logret(gold, 20)
    for n in (20, 60):
        f[register(f"oil_ret_{n}", "commodities", "Yahoo CL=F", f"log(WTI_t/WTI_(t-{n})) (NaN si precio <= 0)",
                   f"{n} sesiones", f"Variación del petróleo en {n} sesiones")] = _logret(oil, n)
    f[register("copper_gold_chg_60", "commodities", "Yahoo HG=F, GC=F", "Δ60 log(Cobre/Oro)", "60 sesiones",
               "Cobre frente a oro (ciclo económico)")] = _logret(copper / gold, 60)

    def rel(a: str, b: str, n: int) -> pd.Series:
        return _logret(_col(panel, f"{a}_adj_close"), n) - _logret(_col(panel, f"{b}_adj_close"), n)

    for n in (20, 60):
        f[register(f"hyg_ief_rel_{n}", "credit", "Yahoo HYG, IEF", f"ret_{n}(HYG) - ret_{n}(IEF)", f"{n} sesiones",
                   f"Bonos high yield frente a Tesoro ({n} sesiones)")] = rel("HYG", "IEF", n)
    f[register("lqd_ief_rel_20", "credit", "Yahoo LQD, IEF", "ret_20(LQD) - ret_20(IEF)", "20 sesiones",
               "Bonos grado inversión frente a Tesoro")] = rel("LQD", "IEF", 20)
    f[register("tip_ief_rel_20", "credit", "Yahoo TIP, IEF", "ret_20(TIP) - ret_20(IEF)", "20 sesiones",
               "Bonos ligados a inflación frente a Tesoro")] = rel("TIP", "IEF", 20)

    spy = _col(panel, "SPY_adj_close")
    rsp = _col(panel, "RSP_adj_close")
    for n in (20, 60):
        f[register(f"rsp_spy_rel_{n}", "breadth", "Yahoo RSP, SPY", f"ret_{n}(RSP) - ret_{n}(SPY)", f"{n} sesiones",
                   f"S&P equiponderado frente al normal ({n} sesiones)")] = _logret(rsp, n) - _logret(spy, n)

    sectors = ["XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU"]
    px = pd.concat({s: _col(panel, f"{s}_adj_close") for s in sectors}, axis=1)
    complete = px.notna().all(axis=1)
    for n in (50, 200):
        above = (px > px.rolling(n, min_periods=n).mean()).astype(float)
        valid = complete & px.rolling(n, min_periods=n).mean().notna().all(axis=1)
        f[register(f"sector_pct_above_sma{n}", "sectors", "Yahoo XL* (9 sectores)",
                   f"% de sectores con precio > SMA{n}", f"{n} sesiones",
                   f"Porcentaje de sectores por encima de su media de {n}")] = above.mean(axis=1).where(valid)
    r20 = np.log(px / px.shift(20))
    f[register("sector_dispersion_20", "sectors", "Yahoo XL*", "desv. típica transversal de ret_20 sectoriales",
               "20 sesiones", "Dispersión entre sectores")] = r20.std(axis=1).where(r20.notna().all(axis=1))
    defensive = r20[["XLU", "XLP", "XLV"]].mean(axis=1)
    cyclical = r20[["XLY", "XLK", "XLI"]].mean(axis=1)
    f[register("defensive_cyclical_20", "sectors", "Yahoo XL*", "ret_20 defensivos - ret_20 cíclicos",
               "20 sesiones", "Sectores defensivos frente a cíclicos")] = (defensive - cyclical).where(
        r20.notna().all(axis=1))
    return f


# ---------------------------------------------------------------------------------------------
# Calendario y eventos (conocidos de antemano)
# ---------------------------------------------------------------------------------------------

def calendar_features(index: pd.DatetimeIndex) -> pd.DataFrame:
    f = pd.DataFrame(index=index)
    f[register("day_of_week", "calendar", "Calendario NYSE", "0=lunes ... 4=viernes", "-",
               "Día de la semana", availability="conocido de antemano")] = index.dayofweek.astype(float)
    f[register("month", "calendar", "Calendario NYSE", "Mes 1-12", "-", "Mes del año",
               availability="conocido de antemano")] = index.month.astype(float)
    future = nyse_sessions(index.min(), index.max() + pd.Timedelta(days=45))
    month_key = future.to_period("M")
    pos_in_month = pd.Series(range(len(future)), index=future).groupby(month_key).rank(ascending=False) - 1
    f[register("sessions_to_month_end", "calendar", "Calendario NYSE", "Sesiones restantes del mes", "-",
               "Sesiones hasta fin de mes", availability="conocido de antemano")] = pos_in_month.reindex(index).values
    first = index.to_period("M").to_timestamp()
    third_fri = first + pd.to_timedelta((4 - first.dayofweek) % 7 + 14, unit="D")
    opex = (index >= third_fri - pd.Timedelta(days=4)) & (index <= third_fri)
    f[register("opex_week", "calendar", "Calendario", "1 si la semana contiene el tercer viernes del mes", "-",
               "Semana de vencimiento de opciones", availability="conocido de antemano")] = opex.astype(float)
    nxt = pd.Series(future[1:], index=future[:-1]).reindex(index)
    gap = (nxt - index.to_series()).dt.days
    f[register("pre_holiday", "calendar", "Calendario NYSE", "1 si la próxima sesión está a > 1 día hábil", "-",
               "Víspera de festivo", availability="conocido de antemano")] = (
        (gap > 3) | ((gap > 1) & (index.dayofweek < 4))).astype(float).values
    return f


def fomc_features(index: pd.DatetimeIndex, meetings: pd.DatetimeIndex | None) -> pd.DataFrame:
    f = pd.DataFrame(index=index)
    if meetings is None or len(meetings) == 0:
        f["sessions_to_fomc"] = np.nan
        f["sessions_since_fomc"] = np.nan
    else:
        sess = nyse_sessions(index.min(), max(index.max(), meetings.max()) + pd.Timedelta(days=10))
        pos = pd.Series(np.arange(len(sess)), index=sess)
        meet_pos = np.sort(pos.reindex(meetings[meetings.isin(sess)]).dropna().values.astype(int))
        cur = pos.reindex(index).values
        nxt_idx = np.searchsorted(meet_pos, cur, side="right")
        prev_idx = nxt_idx - 1
        to_next = np.where(nxt_idx < len(meet_pos), meet_pos[np.minimum(nxt_idx, len(meet_pos) - 1)] - cur, np.nan)
        since = np.where(prev_idx >= 0, cur - meet_pos[np.maximum(prev_idx, 0)], np.nan)
        first_meeting = meetings.min()
        valid = index >= first_meeting - pd.Timedelta(days=60)
        f["sessions_to_fomc"] = np.where(valid, np.minimum(to_next, 60), np.nan)
        f["sessions_since_fomc"] = np.where(valid & (index >= first_meeting), np.minimum(since, 60), np.nan)
    register("sessions_to_fomc", "events", "federalreserve.gov", "Sesiones hasta la próxima decisión programada (máx 60)",
             "-", "Sesiones hasta la próxima reunión de la Fed", availability="calendario publicado de antemano")
    register("sessions_since_fomc", "events", "federalreserve.gov", "Sesiones desde la última decisión (máx 60)",
             "-", "Sesiones desde la última reunión de la Fed", availability="calendario publicado de antemano")
    return f


def uncertainty_features(epu: pd.Series | None, index: pd.DatetimeIndex) -> pd.DataFrame:
    f = pd.DataFrame(index=index)
    e = epu.reindex(index) if epu is not None else pd.Series(np.nan, index=index)
    ma5 = np.log(e.where(e > 0).rolling(5, min_periods=3).mean())
    f[register("epu_log_ma5", "uncertainty", "policyuncertainty.com", "log(media 5 sesiones EPU)", "5 sesiones",
               "Incertidumbre de política económica", availability="t-1 (publicación al día siguiente)")] = ma5
    f[register("epu_chg_20", "uncertainty", "policyuncertainty.com", "Δ20 de log(media5 EPU)", "25 sesiones",
               "Cambio de la incertidumbre en 20 sesiones", availability="t-1")] = ma5 - ma5.shift(20)
    m, s = ma5.rolling(TRADING_DAYS, min_periods=200).mean(), ma5.rolling(TRADING_DAYS, min_periods=200).std()
    f[register("epu_z_250", "uncertainty", "policyuncertainty.com", "z-score anual de log(media5 EPU)",
               "252 sesiones", "Incertidumbre frente a su media anual", availability="t-1")] = (ma5 - m) / s
    return f


MACRO_SPECS = [
    # (columna en macro_pit, nombre feature, familia, definición, etiqueta)
    ("CPIAUCSL_yoy", "cpi_yoy", "macro", "Inflación interanual IPC (primera publicación)", "Inflación interanual"),
    ("UNRATE_level", "unrate", "macro", "Tasa de paro (primera publicación)", "Tasa de paro"),
    ("UNRATE_chg_short", "unrate_chg_3m", "macro", "Cambio de la tasa de paro en 3 meses", "Cambio del paro (3 meses)"),
    ("PAYEMS_chg_short", "payems_chg_3m", "macro", "Variación de nóminas en 3 meses (miles)", "Creación de empleo (3 meses)"),
    ("INDPRO_yoy", "indpro_yoy", "macro", "Producción industrial interanual", "Producción industrial interanual"),
    ("ICSA_yoy", "claims_yoy", "macro", "Peticiones de desempleo vs hace 52 semanas", "Peticiones de desempleo (interanual)"),
    ("NFCI_level", "nfci", "macro", "Índice de condiciones financieras (Chicago Fed)", "Condiciones financieras"),
    ("NFCI_chg_short", "nfci_chg_4w", "macro", "Cambio del NFCI en 4 semanas", "Cambio de condiciones financieras"),
    ("BAA10Y_level", "baa10y", "credit_fred", "Spread Moody's Baa - Tesoro 10 años", "Spread de crédito Baa"),
    ("T10YIE_level", "breakeven_10y", "credit_fred", "Breakeven de inflación a 10 años", "Inflación esperada a 10 años"),
]


def macro_features(macro: pd.DataFrame | None, index: pd.DatetimeIndex) -> pd.DataFrame:
    f = pd.DataFrame(index=index)
    for col, name, fam, definition, lab in MACRO_SPECS:
        availability = ("sesión siguiente a la primera publicación (ALFRED)" if fam == "macro"
                        else "t-1 (FRED publica al día siguiente)")
        register(name, fam, "FRED/ALFRED", definition, "según publicación", lab,
                 frequency="mensual/semanal" if fam == "macro" else "diaria", availability=availability,
                 missing="NaN si no hay FRED_API_KEY o antes del primer vintage")
        f[name] = macro[col].reindex(index) if macro is not None and col in macro.columns else np.nan
    if macro is not None and "BAA10Y_level" in macro.columns:
        f["baa10y_chg_20"] = f["baa10y"] - f["baa10y"].shift(20)
    else:
        f["baa10y_chg_20"] = np.nan
    register("baa10y_chg_20", "credit_fred", "FRED BAA10Y", "Δ20 del spread Baa", "20 sesiones",
             "Cambio del spread de crédito (20 sesiones)", availability="t-1")
    return f


POSITIONING_SPECS = [
    ("cot_nc_net_pct", "CFTC COT", "(largos - cortos no comerciales) / interés abierto", "semanal",
     "Posición neta de los especuladores en futuros"),
    ("cot_nc_net_z_156w", "CFTC COT", "z-score de 156 semanas de la posición neta", "156 semanas",
     "Posición de especuladores frente a su media de 3 años"),
    ("cot_nc_net_chg_4w", "CFTC COT", "cambio de la posición neta en 4 semanas", "4 semanas",
     "Cambio reciente del posicionamiento especulativo"),
    ("margin_debt_yoy", "FINRA", "Δ12 meses de log(deuda en margen)", "12 meses", "Crecimiento anual de la deuda en margen"),
    ("margin_debt_chg_3m", "FINRA", "Δ3 meses de log(deuda en margen)", "3 meses", "Crecimiento trimestral de la deuda en margen"),
]


def positioning_features(pos: pd.DataFrame | None, index: pd.DatetimeIndex) -> pd.DataFrame:
    f = pd.DataFrame(index=index)
    for name, src, definition, window, lab in POSITIONING_SPECS:
        avail = ("sesión siguiente a la publicación (viernes tras el martes del dato)" if src == "CFTC COT"
                 else "fin de mes + 50 días (conservador)")
        register(name, "positioning", src, definition, window, lab,
                 frequency="semanal" if src == "CFTC COT" else "mensual", availability=avail,
                 missing="NaN antes de 1987 (COT) / 1998 (FINRA)")
        f[name] = pos[name].reindex(index) if pos is not None and name in pos.columns else np.nan
    return f


def asia_features(asia: pd.DataFrame | None, index: pd.DatetimeIndex) -> pd.DataFrame:
    f = pd.DataFrame(index=index)
    specs = [("asia_n225_ret", "Nikkei 225"), ("asia_asx_ret", "S&P/ASX 200"), ("asia_ks11_ret", "KOSPI"),
             ("asia_mean_ret", "media de los mercados asiáticos")]
    for name, lab in specs:
        register(name, "asia_overnight", "Yahoo (índices asiáticos)",
                 f"log-retorno de {lab} en su primera sesión posterior al cierre de EE. UU. en t", "1 sesión",
                 f"Sesión asiática posterior al cierre ({lab})",
                 availability="siguiente día laborable antes de las 09:00 de Madrid (no al cierre de t)",
                 missing="NaN si esa sesión no había cerrado a la hora de ejecución (festivos)")
        f[name] = asia[name].reindex(index) if asia is not None and name in asia.columns else np.nan
    return f


SENTIMENT_SPECS = [
    ("aaii_bull_bear", "AAII", "% alcistas - % bajistas", "semanal", "Sentimiento de inversores (alcistas - bajistas)"),
    ("aaii_bull_bear_ma8", "AAII", "media de 8 semanas de alcistas - bajistas", "8 semanas", "Sentimiento medio de 8 semanas"),
    ("aaii_bullish", "AAII", "% de inversores alcistas", "semanal", "Porcentaje de inversores alcistas"),
    ("aaii_bull_bear_z52", "AAII", "z-score de 52 semanas de alcistas - bajistas", "52 semanas", "Sentimiento frente a su media anual"),
    ("liv_exp_12m", "Livingston (Fed Filadelfia)", "previsión mediana a 12 meses / nivel base - 1", "semestral", "Subida esperada por economistas (12 meses)"),
    ("liv_exp_6m", "Livingston (Fed Filadelfia)", "previsión mediana a 6 meses / nivel base - 1", "semestral", "Subida esperada por economistas (6 meses)"),
    ("liv_target_gap_12m", "Livingston (Fed Filadelfia)", "previsión a 12 meses / cierre actual - 1", "semestral", "Distancia al objetivo de los economistas"),
]


def sentiment_features(sent: pd.DataFrame | None, close: pd.Series, index: pd.DatetimeIndex) -> pd.DataFrame:
    f = pd.DataFrame(index=index)
    for name, src, definition, window, lab in SENTIMENT_SPECS:
        avail = ("viernes tras la publicación del jueves" if src == "AAII"
                 else "desde el fin del mes de la encuesta (junio/diciembre)")
        register(name, "sentiment", src, definition, window, lab, frequency="semanal" if src == "AAII" else "semestral",
                 availability=avail, missing="NaN antes de 1987 (AAII) / 1990 (Livingston)")
        if sent is None:
            f[name] = np.nan
        elif name == "liv_target_gap_12m":
            f[name] = sent["liv_fcst_12m"].reindex(index) / close.reindex(index) - 1
        else:
            f[name] = sent[name].reindex(index) if name in sent.columns else np.nan
    return f
