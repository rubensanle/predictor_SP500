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
                 availability="siguiente día laborable, ejecución a las 11:30 de Madrid (no al cierre de t)",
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


# ---------------------------------------------------------------------------------------------
# Ronda 5: familias ampliadas (técnicos, volatilidad, regímenes, calendario de la ventana futura,
# valoraciones, macro adicional y otros activos). Mismas reglas: solo información disponible en t,
# salvo el calendario bursátil y las reuniones programadas del FOMC (conocidos de antemano).
# ---------------------------------------------------------------------------------------------

def _valid_hl(panel: pd.DataFrame) -> pd.Series:
    """True si máximo y mínimo son reales (antes de 1962 Yahoo repite el cierre)."""
    h, l = _col(panel, "GSPC_high"), _col(panel, "GSPC_low")
    return (h > l) & h.notna() & l.notna()


def technical_ext(panel: pd.DataFrame) -> pd.DataFrame:
    c = panel["GSPC_close"]
    hl_ok = _valid_hl(panel)
    h, l = _col(panel, "GSPC_high").where(hl_ok), _col(panel, "GSPC_low").where(hl_ok)
    f = pd.DataFrame(index=panel.index)
    src, fam = "Yahoo ^GSPC", "technical_ext"
    for n in (2, 9, 21):
        f[register(f"rsi_{n}", fam, src, f"RSI de Wilder ({n})", f"{n} sesiones",
                   f"RSI de {n} sesiones")] = _rsi(c, n)
    hh, ll = h.rolling(14, min_periods=14).max(), l.rolling(14, min_periods=14).min()
    k = (c - ll) / (hh - ll)
    f[register("stoch_k_14", fam, src, "(C - mín14)/(máx14 - mín14)", "14 sesiones",
               "Estocástico %K (14)")] = k
    f[register("stoch_d_3", fam, src, "media 3 del %K", "16 sesiones", "Estocástico %D (señal)")] = \
        k.rolling(3, min_periods=3).mean()
    # ADX de Wilder (14) y diferencia de indicadores direccionales.
    up, dn = h.diff(), -l.diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0).where(up.notna())
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0).where(dn.notna())
    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1, skipna=False)
    atr = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    pdi = 100 * plus_dm.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean() / atr
    mdi = 100 * minus_dm.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean() / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    f[register("adx_14", fam, src, "ADX de Wilder (14)", "28 sesiones", "Fuerza de la tendencia (ADX)")] = \
        dx.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    f[register("di_diff_14", fam, src, "+DI(14) - -DI(14)", "14 sesiones",
               "Dirección de la tendencia (+DI menos -DI)")] = pdi - mdi
    m20, s20 = c.rolling(20, min_periods=20).mean(), c.rolling(20, min_periods=20).std()
    f[register("bb_pctb_20", fam, src, "(C - (SMA20 - 2σ)) / (4σ)", "20 sesiones",
               "Posición en las bandas de Bollinger")] = (c - (m20 - 2 * s20)) / (4 * s20)
    f[register("bb_width_20", fam, src, "4σ20 / SMA20", "20 sesiones", "Anchura de las bandas de Bollinger")] = \
        4 * s20 / m20
    tp = ((h + l + c) / 3).where(hl_ok, c)
    tp_m = tp.rolling(20, min_periods=20).mean()
    mad = (tp - tp_m).abs().rolling(20, min_periods=20).mean()  # aproximación de la desviación media
    f[register("cci_20", fam, src, "(TP - SMA20(TP)) / (0.015·desviación media)", "20 sesiones",
               "Commodity Channel Index (20)")] = (tp - tp_m) / (0.015 * mad)
    r = _logret(c, 1)
    for n in (20, 60, 250):
        f[register(f"up_frac_{n}", fam, src, f"% de sesiones con subida en {n}", f"{n} sesiones",
                   f"Porcentaje de días alcistas ({n} sesiones)")] = (r > 0).astype(float).where(r.notna()).rolling(
            n, min_periods=n).mean()
    sign = np.sign(r).fillna(0)
    grp = (sign != sign.shift()).cumsum()
    f[register("streak", fam, src, "racha de sesiones consecutivas (+ subidas, - bajadas)", "-",
               "Racha de días consecutivos al alza o a la baja")] = sign * (sign.groupby(grp).cumcount() + 1)
    for n in (20, 50):
        m, s = c.rolling(n, min_periods=n).mean(), c.rolling(n, min_periods=n).std()
        f[register(f"zscore_{n}", fam, src, f"(C - SMA{n}) / σ{n}(C)", f"{n} sesiones",
                   f"Desviación del precio frente a su media de {n} (en σ)")] = (c - m) / s
    f[register("ret_skew_60", fam, src, "asimetría de r diarios (60)", "60 sesiones",
               "Asimetría de los retornos recientes")] = r.rolling(60, min_periods=60).skew()
    f[register("ret_kurt_60", fam, src, "curtosis de r diarios (60)", "60 sesiones",
               "Curtosis de los retornos recientes")] = r.rolling(60, min_periods=60).kurt()
    f[register("autocorr_60", fam, src, "autocorrelación de orden 1 de r (60)", "60 sesiones",
               "Autocorrelación diaria reciente (tendencia vs reversión)")] = r.rolling(60, min_periods=60).corr(
        r.shift(1))
    r5 = _logret(c, 5)
    f[register("var_ratio_5_250", fam, src, "var(r 5d) / (5·var(r 1d)), 250 sesiones", "250 sesiones",
               "Cociente de varianzas (persistencia semanal)")] = r5.rolling(250, min_periods=250).var() / (
        5 * r.rolling(250, min_periods=250).var())
    for n in (20, 60):
        f[register(f"dist_high_{n}", fam, src, f"C / máx{n} - 1", f"{n} sesiones",
                   f"Distancia al máximo de {n} sesiones")] = c / c.rolling(n, min_periods=n).max() - 1
    f[register("dist_low_20", fam, src, "C / mín20 - 1", "20 sesiones", "Distancia al mínimo de 20 sesiones")] = \
        c / c.rolling(20, min_periods=20).min() - 1
    e10, e50 = c.ewm(span=10, adjust=False, min_periods=10).mean(), c.ewm(span=50, adjust=False, min_periods=50).mean()
    f[register("ema_10_50", fam, src, "EMA10/EMA50 - 1", "50 sesiones", "Cruce de medias exponenciales 10/50")] = \
        e10 / e50 - 1
    return f


def long_term(panel: pd.DataFrame) -> pd.DataFrame:
    """Reversión de largo plazo (De Bondt-Thaler): proxy de valoración calculable solo con el precio."""
    c = panel["GSPC_close"]
    f = pd.DataFrame(index=panel.index)
    src, fam = "Yahoo ^GSPC", "long_term"
    for n, lab in ((756, "3 años"), (1260, "5 años")):
        f[register(f"ret_{n}d", fam, src, f"log(C_t / C_(t-{n}))", f"{n} sesiones",
                   f"Rentabilidad de los últimos {lab}")] = _logret(c, n)
    f[register("dist_ma10y", fam, src, "log C - log SMA2520", "2520 sesiones",
               "Distancia del precio a su media de 10 años")] = np.log(c) - np.log(
        c.rolling(2520, min_periods=2520).mean())
    return f


def vol_ext(panel: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    c = panel["GSPC_close"]
    f = pd.DataFrame(index=panel.index)
    src, fam = "Yahoo ^GSPC", "vol_ext"
    r = _logret(c, 1)
    floor = 0.01
    f[register("log_rv_20", fam, src, "log(rv_20)", "20 sesiones", "Volatilidad realizada (log)")] = np.log(
        base["rv_20"].clip(lower=floor))
    ewma = np.sqrt((r ** 2).ewm(alpha=0.06, adjust=False, min_periods=60).mean() * TRADING_DAYS)
    f[register("log_ewma_vol", fam, src, "log de la volatilidad EWMA (λ=0,94)", "~60 sesiones",
               "Volatilidad EWMA (RiskMetrics, log)")] = np.log(ewma.clip(lower=floor))
    hl_ok = _valid_hl(panel)
    hl = np.log(_col(panel, "GSPC_high") / _col(panel, "GSPC_low")).where(hl_ok)
    park = np.sqrt((hl ** 2).rolling(20, min_periods=15).mean() / (4 * np.log(2)) * TRADING_DAYS)
    f[register("parkinson_20", fam, src, "volatilidad de Parkinson (máx/mín, 20)", "20 sesiones",
               "Volatilidad de rango (Parkinson)")] = park
    f[register("rv_pct_2520", fam, src, "percentil de rv_20 en los últimos 10 años", "2520 sesiones",
               "Volatilidad frente a su historia de 10 años (percentil)")] = base["rv_20"].rolling(
        2520, min_periods=1000).rank(pct=True)
    lrv5 = np.log(base["rv_5"].clip(lower=floor))
    f[register("vol_of_vol_60", fam, src, "desv. típica de log rv_5 (60)", "65 sesiones",
               "Volatilidad de la volatilidad")] = lrv5.rolling(60, min_periods=60).std()
    f[register("rv_20_250", fam, src, "log(rv_20 / rv_250)", "250 sesiones",
               "Volatilidad reciente frente a la anual")] = np.log(base["rv_20"] / base["rv_250"])
    f[register("rv_trend_20", fam, src, "log(rv_20 / rv_20 hace 20 sesiones)", "40 sesiones",
               "Tendencia de la volatilidad")] = np.log(base["rv_20"] / base["rv_20"].shift(20))
    down2 = (r.clip(upper=0) ** 2).rolling(60, min_periods=60).mean()
    up2 = (r.clip(lower=0) ** 2).rolling(60, min_periods=60).mean()
    f[register("semivar_ratio_60", fam, src, "log(semivarianza bajista / alcista, 60)", "60 sesiones",
               "Asimetría de la volatilidad (caídas frente a subidas)")] = np.log(down2 / up2)
    vix = _col(panel, "VIX_close")
    f[register("vix_pct_2520", fam, "Cboe VIX", "percentil del VIX en 10 años", "2520 sesiones",
               "VIX frente a su historia de 10 años (percentil)")] = vix.rolling(2520, min_periods=1000).rank(pct=True)
    f[register("vix_ma50_dev", fam, "Cboe VIX", "log(VIX / SMA50 VIX)", "50 sesiones",
               "VIX frente a su media de 50 sesiones")] = np.log(vix / vix.rolling(50, min_periods=50).mean())
    f[register("vix_rv_ratio", fam, "Cboe VIX + ^GSPC", "log(VIX / (100·rv_20))", "20 sesiones",
               "Volatilidad implícita frente a realizada (cociente)")] = np.log(vix / (100 * base["rv_20"]))
    return f


def regime_features(panel: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    c = panel["GSPC_close"]
    f = pd.DataFrame(index=panel.index)
    src, fam = "Yahoo ^GSPC", "regime"
    sma200 = c.rolling(200, min_periods=200).mean()
    f[register("reg_trend_up", fam, src, "1 si C > SMA200", "200 sesiones", "Régimen de tendencia alcista")] = (
        c > sma200).astype(float).where(sma200.notna())
    pct = base["rv_20"].rolling(2520, min_periods=1000).rank(pct=True)
    terc = np.floor(pct * 3).clip(upper=2)
    f[register("reg_vol_tercile", fam, src, "tercil de rv_20 frente a 10 años (0 baja, 2 alta)", "2520 sesiones",
               "Régimen de volatilidad (tercil)")] = terc
    f[register("reg_trend_vol", fam, src, "3·tendencia + tercil de volatilidad (6 celdas)", "2520 sesiones",
               "Régimen combinado tendencia × volatilidad")] = 3 * f["reg_trend_up"] + terc
    ath = c.cummax()
    dd = c / ath - 1
    f[register("dd_ath", fam, src, "C / máximo desde el inicio de la serie - 1", "histórico",
               "Caída desde máximos históricos")] = dd
    f[register("reg_bear", fam, src, "1 si caída desde máximos > 20 %", "histórico",
               "Mercado bajista (caída > 20 %)")] = (dd < -0.20).astype(float)
    f[register("reg_correction", fam, src, "1 si caída desde máximos entre 10 % y 20 %", "histórico",
               "Corrección (caída 10-20 %)")] = ((dd < -0.10) & (dd >= -0.20)).astype(float)
    f[register("reg_recovery", fam, src, "1 si caída > 10 % y ret_60 > 0", "histórico",
               "Recuperación tras una caída")] = ((dd < -0.10) & (base["ret_60d"] > 0)).astype(float).where(
        base["ret_60d"].notna())
    f[register("reg_stress", fam, src, "1 si rv_20 > 30 %", "20 sesiones", "Estrés (volatilidad > 30 %)")] = (
        base["rv_20"] > 0.30).astype(float).where(base["rv_20"].notna())
    y10 = _col(panel, "TNX_close")
    bond = -y10.diff()  # aproximación del retorno del bono (sube cuando baja el rendimiento)
    r = _logret(c, 1)
    f[register("stock_bond_corr_120", fam, "Yahoo ^GSPC, ^TNX", "corr(r SPX, -Δy10) en 120 sesiones",
               "120 sesiones", "Correlación acciones-bonos (régimen de inflación)")] = r.rolling(
        120, min_periods=100).corr(bond)
    return f


_HMM_MEMO: dict = {}


def _hmm_fit(returns: np.ndarray) -> np.ndarray | None:
    import warnings

    from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression
    key = (len(returns), round(float(np.sum(returns)), 8), round(float(np.sum(returns ** 2)), 6))
    if key in _HMM_MEMO:
        return _HMM_MEMO[key]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            res = MarkovRegression(returns, k_regimes=2, trend="c", switching_variance=True).fit(disp=False)
            params = np.asarray(res.params, float)
        except Exception:  # noqa: BLE001
            params = None
    _HMM_MEMO[key] = params
    return params


def hmm_features(panel: pd.DataFrame, cache_path=None, min_years: int = 5) -> pd.DataFrame:
    """HMM de 2 estados (media y varianza propias) sobre retornos diarios, reajustado cada año.

    Los parámetros del año Y se estiman con los retornos ANTERIORES al 1 de enero de Y; las probabilidades de
    estado son FILTRADAS (usan solo datos hasta t). Salidas: P(estado de alta volatilidad) y la media diaria
    esperada según el estado filtrado. Caché opcional en disco (clave: año + huella de los datos de ajuste).
    """
    import json
    import warnings

    from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression
    c = panel["GSPC_close"]
    r = (_logret(c, 1) * 100).dropna()
    f = pd.DataFrame(index=panel.index)
    f["hmm_p_highvol"] = np.nan
    f["hmm_mu"] = np.nan
    cache = {}
    if cache_path is not None and cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text())
        except Exception:  # noqa: BLE001
            cache = {}
    changed = False
    if len(r):
        first_year = r.index.min().year + min_years
        for year in range(first_year, r.index.max().year + 1):
            start = pd.Timestamp(year=year, month=1, day=1)
            fit_r = r[r.index < start].values
            if len(fit_r) < 250 * min_years:
                continue
            key = f"{year}|{len(fit_r)}|{float(np.sum(fit_r)):.8f}|{float(np.sum(fit_r ** 2)):.6f}"
            if key in cache:
                params = None if cache[key] is None else np.asarray(cache[key], float)
            else:
                params = _hmm_fit(fit_r)
                cache[key] = None if params is None else params.tolist()
                changed = True
            if params is None:
                continue
            upto = r[r.index < pd.Timestamp(year=year + 1, month=1, day=1)]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                filt = MarkovRegression(upto.values, k_regimes=2, trend="c", switching_variance=True).filter(params)
            probs = np.clip(np.asarray(filt.filtered_marginal_probabilities), 0.0, 1.0)
            # params: [p00, p10, const0, const1, sigma2_0, sigma2_1]
            const, sig2 = params[2:4], params[4:6]
            hi = int(np.argmax(sig2))
            in_year = upto.index >= start
            idx = upto.index[in_year]
            f.loc[idx, "hmm_p_highvol"] = probs[in_year, hi]
            with np.errstate(invalid="ignore"):
                f.loc[idx, "hmm_mu"] = (probs[in_year] @ const) / 100
    if cache_path is not None and changed:
        cache_path.write_text(json.dumps(cache))
    register("hmm_p_highvol", "regime_hmm", "HMM sobre ^GSPC", "P filtrada del estado de alta volatilidad (2 estados)",
             "histórico (reajuste anual)", "Probabilidad de régimen de alta volatilidad (HMM)")
    register("hmm_mu", "regime_hmm", "HMM sobre ^GSPC", "media diaria esperada según el estado filtrado",
             "histórico (reajuste anual)", "Deriva esperada según el régimen (HMM)")
    return f


def calendar_window_features(index: pd.DatetimeIndex, fomc: pd.DatetimeIndex | None,
                             horizons_: tuple[int, ...] = (5, 20, 60)) -> pd.DataFrame:
    """Composición de calendario de la VENTANA FUTURA (t, t+h]: conocida de antemano.

    - tom_days_w{h}: sesiones de cambio de mes (última del mes y tres primeras del siguiente).
    - preholiday_w{h}: vísperas de festivo.
    - fomc_w{h}: decisiones programadas del FOMC (NaN antes del calendario disponible).
    - novapr_frac_w{h}: fracción de sesiones en noviembre-abril.
    """
    f = pd.DataFrame(index=index)
    future = nyse_sessions(index.min(), index.max() + pd.Timedelta(days=140))
    s = pd.Series(np.arange(len(future)), index=future)
    month = future.to_period("M")
    first_rank = s.groupby(month).rank(method="first")
    last_rank = s.groupby(month).rank(method="first", ascending=False)
    tom = ((first_rank <= 3) | (last_rank <= 1)).astype(float).values
    gap = np.r_[(future[1:] - future[:-1]).days, 1]
    dow = future.dayofweek
    pre_hol = ((gap > 3) | ((gap > 1) & (dow < 4))).astype(float)
    novapr = np.isin(future.month, [11, 12, 1, 2, 3, 4]).astype(float)
    fomc_flag = np.zeros(len(future))
    fomc_ok = np.zeros(len(future), bool)
    if fomc is not None and len(fomc):
        fomc_flag = future.isin(fomc).astype(float)
        fomc_ok = future >= fomc.min() - pd.Timedelta(days=1)
    pos = s.reindex(index).values.astype(int)

    def window_sum(x: np.ndarray, h: int) -> np.ndarray:
        cs = np.r_[0.0, np.cumsum(x)]
        return cs[pos + h + 1] - cs[pos + 1]

    for h in horizons_:
        fam = f"calendar_w{h}"
        f[register(f"tom_days_w{h}", fam, "Calendario NYSE", f"nº de sesiones de cambio de mes en (t, t+{h}]",
                   f"{h} sesiones futuras", f"Días de cambio de mes en las próximas {h} sesiones",
                   availability="conocido de antemano")] = window_sum(tom, h)
        f[register(f"preholiday_w{h}", fam, "Calendario NYSE", f"nº de vísperas de festivo en (t, t+{h}]",
                   f"{h} sesiones futuras", f"Vísperas de festivo en las próximas {h} sesiones",
                   availability="conocido de antemano")] = window_sum(pre_hol, h)
        f[register(f"novapr_frac_w{h}", fam, "Calendario NYSE", f"fracción de (t, t+{h}] en noviembre-abril",
                   f"{h} sesiones futuras", f"Parte de las próximas {h} sesiones en noviembre-abril",
                   availability="conocido de antemano")] = window_sum(novapr, h) / h
        fo = window_sum(fomc_flag, h)
        f[register(f"fomc_w{h}", f"{fam}_fomc", "federalreserve.gov", f"nº de decisiones del FOMC en (t, t+{h}]",
                   f"{h} sesiones futuras", f"Reuniones de la Fed en las próximas {h} sesiones",
                   availability="calendario publicado de antemano")] = np.where(fomc_ok[pos], fo, np.nan)
    return f


def valuation_features(val: pd.DataFrame | None, panel: pd.DataFrame) -> pd.DataFrame:
    c = panel["GSPC_close"]
    f = pd.DataFrame(index=panel.index)
    fam = "valuation"
    v = val.reindex(panel.index) if val is not None else pd.DataFrame(index=panel.index)
    e10, e12, d12, infl = (v[k] if k in v else pd.Series(np.nan, index=panel.index)
                           for k in ("shiller_e10", "shiller_e12", "shiller_d12", "shiller_cpi_yoy"))
    src = "Shiller (Yale) + ^GSPC"
    av = "fin de mes + 6 meses (beneficios interpolados)"
    cape = c / e10
    f[register("log_cape", fam, src, "log(C_t / beneficio real medio de 10 años)", "10 años",
               "Valoración CAPE (Shiller, log)", frequency="mensual", availability=av)] = np.log(cape)
    f[register("cape_pct", fam, src, "percentil expansivo del CAPE desde 1953", "histórico",
               "CAPE frente a su historia (percentil)", frequency="mensual", availability=av)] = cape.expanding(
        min_periods=1000).rank(pct=True)
    f[register("earnings_yield", fam, src, "beneficio 12 meses / C_t", "12 meses",
               "Rentabilidad por beneficios", frequency="mensual", availability=av)] = e12 / c
    y10 = _col(panel, "TNX_close") / 100
    f[register("excess_cape_yield", fam, src, "1/CAPE - (y10 - inflación interanual)", "10 años",
               "Prima de rentabilidad de las acciones frente al bono real", frequency="mensual",
               availability=av)] = 1 / cape - (y10 - infl)
    f[register("fed_model_gap", fam, src, "beneficio/precio - y10", "12 meses",
               "Rentabilidad por beneficios menos bono a 10 años", frequency="mensual",
               availability=av)] = e12 / c - y10
    dy_sh = d12 / c
    # Rentabilidad por dividendo de SPY a 12 meses (precio ajustado vs no ajustado): actual y diaria desde 1994.
    adj, raw = _col(panel, "SPY_adj_close"), _col(panel, "SPY_close")
    div_ret = (np.log(adj / adj.shift(1)) - np.log(raw / raw.shift(1))).clip(lower=0)
    dy_spy = div_ret.rolling(252, min_periods=240).sum()
    f[register("div_yield", "valuation_div", "SPY (Yahoo) y Shiller",
               "dividendos 12 meses / precio (SPY desde 1994; antes Shiller)", "12 meses",
               "Rentabilidad por dividendo")] = dy_spy.where(dy_spy.notna(), dy_sh)
    return f


def macro_ext_features(macro: pd.DataFrame | None, panel: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=panel.index)
    fam = "macro_ext"
    m = macro.reindex(panel.index) if macro is not None else pd.DataFrame(index=panel.index)

    def col(name):
        return m[name] if name in m else pd.Series(np.nan, index=panel.index)

    ff = col("DFF_level")
    src = "FRED/ALFRED"
    f[register("fed_funds", fam, "FRED DFF", "tipo efectivo de fondos federales (%)", "1 sesión",
               "Tipo de interés oficial (fondos federales)", availability="t-1")] = ff
    for n, lab in ((126, "6 meses"), (252, "12 meses")):
        f[register(f"fed_funds_chg_{n}", fam, "FRED DFF", f"DFF_t - DFF_(t-{n})", f"{n} sesiones",
                   f"Cambio del tipo oficial en {lab}", availability="t-1")] = ff - ff.shift(n)
    cpi = col("CPIAUCSL_yoy")
    f[register("real_fed_funds", fam, src, "DFF - inflación interanual IPC", "-", "Tipo oficial real",
               availability="según publicación")] = ff - 100 * cpi
    baa, aaa = col("BAA_level"), col("AAA_level")
    f[register("default_spread", fam, "FRED BAA, AAA (Moody's)", "Baa - Aaa (puntos %)", "mensual",
               "Spread de impago (Baa - Aaa)", frequency="mensual", availability="fin de mes + 7 días")] = baa - aaa
    f[register("default_spread_chg_126", fam, "FRED BAA, AAA", "Δ126 sesiones del spread Baa - Aaa", "6 meses",
               "Cambio del spread de impago (6 meses)", frequency="mensual",
               availability="fin de mes + 7 días")] = (baa - aaa) - (baa - aaa).shift(126)
    y10 = _col(panel, "TNX_close")
    f[register("baa_minus_y10", fam, "FRED BAA + ^TNX", "Baa - y10 (historia larga del spread de crédito)", "mensual",
               "Spread de crédito Baa frente al Tesoro (histórico largo)", frequency="mensual",
               availability="fin de mes + 7 días")] = baa - y10
    f[register("m2_yoy", fam, src, "M2 interanual (primera publicación)", "12 meses",
               "Crecimiento de la oferta monetaria (M2)", frequency="mensual",
               availability="sesión siguiente a la publicación")] = col("M2SL_yoy")
    f[register("permits_yoy", fam, src, "permisos de construcción interanual (primera publicación)", "12 meses",
               "Permisos de construcción (interanual)", frequency="mensual",
               availability="sesión siguiente a la publicación")] = col("PERMIT_yoy")
    f[register("umcsent", fam, src, "confianza del consumidor U. Michigan (primera publicación)", "mensual",
               "Confianza del consumidor", frequency="mensual",
               availability="sesión siguiente a la publicación")] = col("UMCSENT_level")
    f[register("umcsent_chg_3m", fam, src, "cambio de la confianza del consumidor en 3 meses", "3 meses",
               "Cambio de la confianza del consumidor", frequency="mensual",
               availability="sesión siguiente a la publicación")] = col("UMCSENT_chg_short")
    un = col("UNRATE_level")
    un3 = un.rolling(63, min_periods=40).mean()
    f[register("sahm_gap", fam, src, "media 3 meses del paro - mínimo de 12 meses de esa media", "12 meses",
               "Indicador de recesión de Sahm", frequency="mensual",
               availability="sesión siguiente a la publicación")] = un3 - un3.rolling(252, min_periods=200).min()
    y3m = _col(panel, "IRX_close")
    term = y10 - y3m
    f[register("inverted_frac_252", fam, "Yahoo ^TNX/^IRX", "fracción de sesiones con curva invertida (252)",
               "252 sesiones", "Tiempo reciente con la curva invertida")] = (term < 0).astype(float).where(
        term.notna()).rolling(252, min_periods=200).mean()
    f[register("term_chg_60", fam, "Yahoo ^TNX/^IRX", "Δ60 de la pendiente 10a-3m", "60 sesiones",
               "Cambio de la pendiente de la curva")] = term - term.shift(60)
    return f


def cross_asset_ext(panel: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=panel.index)
    fam = "cross_asset_ext"
    spx = panel["GSPC_close"]

    def px(sid: str) -> pd.Series:
        s = _col(panel, f"{sid}_adj_close")
        return s if s.notna().any() else _col(panel, f"{sid}_close")

    djt, dji = px("DJT"), px("DJI")
    for n in (20, 60):
        f[register(f"djt_dji_rel_{n}", fam, "Yahoo ^DJT, ^DJI", f"ret_{n}(transportes) - ret_{n}(industriales)",
                   f"{n} sesiones", f"Transportes frente a industriales (teoría de Dow, {n})")] = _logret(
            djt, n) - _logret(dji, n)
        f[register(f"nya_spx_rel_{n}", fam, "Yahoo ^NYA", f"ret_{n}(NYSE Composite) - ret_{n}(SPX)", f"{n} sesiones",
                   f"Mercado amplio NYSE frente al S&P 500 ({n})")] = _logret(px("NYA"), n) - _logret(spx, n)
        f[register(f"eem_spy_rel_{n}", fam, "Yahoo EEM, SPY", f"ret_{n}(emergentes) - ret_{n}(SPY)", f"{n} sesiones",
                   f"Emergentes frente a EE. UU. ({n})")] = _logret(px("EEM"), n) - _logret(px("SPY"), n)
        f[register(f"value_growth_rel_{n}", fam, "Yahoo IVE, IVW", f"ret_{n}(valor) - ret_{n}(crecimiento)",
                   f"{n} sesiones", f"Valor frente a crecimiento ({n})")] = _logret(px("IVE"), n) - _logret(px("IVW"), n)
    tlt = px("TLT")
    f[register("tlt_ret_20", fam, "Yahoo TLT", "log(TLT_t/TLT_(t-20))", "20 sesiones",
               "Bonos largos del Tesoro (20 sesiones)")] = _logret(tlt, 20)
    f[register("stock_tlt_corr_60", fam, "Yahoo TLT, ^GSPC", "corr(r SPX, r TLT) en 60 sesiones", "60 sesiones",
               "Correlación acciones-bonos largos")] = _logret(spx, 1).rolling(60, min_periods=50).corr(_logret(tlt, 1))
    gold = _col(panel, "GOLD_close")
    f[register("gold_spx_rel_60", fam, "Yahoo GC=F, ^GSPC", "ret_60(oro) - ret_60(SPX)", "60 sesiones",
               "Oro frente al S&P 500 (60)")] = _logret(gold, 60) - _logret(spx, 60)
    f[register("copper_ret_20", fam, "Yahoo HG=F", "log(cobre_t/cobre_(t-20))", "20 sesiones",
               "Variación del cobre (20)")] = _logret(_col(panel, "COPPER_close"), 20)
    return f
