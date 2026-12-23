# FEATURES_DOCUMENTATION

> Generado automáticamente por `python -m scripts.build_dataset` (fuente: `reports/feature_catalog.json` y `src/features/engineering.py`).

- Versión del dataset: **`da34333d125c`** (datos `3797b7bcd330`)
- Número de variables: **186**

## Principios

1. Toda variable en la fecha t se calcula solo con información disponible al cierre de t (ventanas hacia atrás). Verificado por `tests/test_leakage.py` (truncado del futuro).
2. Excepciones conocidas de antemano: calendario NYSE y fechas programadas del FOMC.
3. Las variables macro usan la PRIMERA publicación (ALFRED) y solo desde la sesión siguiente a su publicación. EPU y series FRED diarias se retrasan 1 sesión.
4. No se escala con todo el dataset: la estandarización (solo modelos lineales) se ajusta dentro de cada ventana de entrenamiento.
5. Ausentes: NaN antes del inicio de cada serie. GBM: tratamiento nativo. Lineales: mediana del train.

## Familias y justificación

| Familia | Justificación |
|---|---|
| `price` | Retornos pasados y momentum del S&P 500: persistencia (momentum) o reversión de tendencias. |
| `trend` | Medias móviles, cruces, pendientes y posición del precio en su rango anual: régimen de tendencia. |
| `oscillators` | RSI y MACD: sobrecompra/sobreventa y aceleración del precio. |
| `volatility` | Volatilidad realizada, ATR y rangos diarios: el riesgo es persistente y condiciona los retornos. |
| `volume` | Volumen relativo del ETF SPY: intensidad de la participación. |
| `implied_vol_core` | VIX y SKEW: expectativas de volatilidad y de cola del mercado de opciones. |
| `implied_vol_ext` | Estructura temporal de la volatilidad implícita (VIX9D, VIX3M) y VVIX. |
| `rates` | Rendimientos del Tesoro y pendiente de la curva: coste del dinero y ciclo económico. |
| `fx` | Índice dólar (DXY): condiciones financieras globales. |
| `indices` | Rendimiento relativo de Nasdaq 100 y Russell 2000 frente al S&P 500: apetito por riesgo. |
| `calendar` | Efectos de calendario conocidos de antemano (día, mes, fin de mes, vencimientos). |
| `commodities` | Oro, petróleo y cobre/oro: inflación, crecimiento y aversión al riesgo. |
| `credit` | Bonos corporativos frente a Tesoro (HYG, LQD, TIP vs IEF): riesgo de crédito y expectativas de inflación. |
| `breadth` | Equiponderado frente a capitalización (RSP vs SPY): amplitud de la subida sin sesgo de supervivencia. |
| `sectors` | Participación sectorial: % de sectores sobre sus medias y dispersión entre sectores. |
| `events` | Calendario de reuniones programadas del FOMC (deriva previa a los anuncios). |
| `uncertainty` | Índice diario de incertidumbre de política económica (EPU), basado en prensa. |
| `macro` | Macro point-in-time (primera publicación ALFRED): inflación, empleo, actividad, condiciones financieras. |
| `credit_fred` | Spread Baa-Tesoro y breakeven de inflación (FRED, series diarias no revisadas). |
| `positioning` | Posicionamiento: especuladores en futuros del S&P 500 (CFTC COT) y deuda en margen (FINRA). |
| `asia_overnight` | Sesión asiática (Nikkei, ASX, Kospi) posterior al cierre de EE. UU.: disponible al ejecutar el flujo antes de la apertura de Nueva York (nowcast). |
| `sentiment` | Opiniones: sentimiento de inversores particulares (AAII) y previsiones del S&P 500 de economistas (Livingston). |
| `technical_ext` | Técnicos ampliados: RSI de varias ventanas, estocástico, ADX, Bollinger, CCI, % de días alcistas, rachas, asimetría y autocorrelación. |
| `long_term` | Reversión de largo plazo: retornos a 3 y 5 años y distancia a la media de 10 años (proxy de valoración solo con precio). |
| `vol_ext` | Volatilidad ampliada: EWMA, Parkinson, percentiles históricos, volatilidad de la volatilidad, semivarianzas y VIX relativo. |
| `regime` | Regímenes de mercado ex ante: tendencia, tercil de volatilidad, bajista/corrección/recuperación, estrés y correlación acciones-bonos. |
| `regime_hmm` | Régimen latente (modelo oculto de Markov de 2 estados, reajuste anual y probabilidades filtradas). |
| `calendar_w5` | Calendario de las próximas 5 sesiones: días de cambio de mes, vísperas de festivo y meses noviembre-abril. |
| `calendar_w20` | Calendario de las próximas 20 sesiones: días de cambio de mes, vísperas de festivo y meses noviembre-abril. |
| `calendar_w60` | Calendario de las próximas 60 sesiones: días de cambio de mes, vísperas de festivo y meses noviembre-abril. |
| `calendar_w5_fomc` | Reuniones programadas del FOMC en las próximas 5 sesiones. |
| `calendar_w20_fomc` | Reuniones programadas del FOMC en las próximas 20 sesiones. |
| `calendar_w60_fomc` | Reuniones programadas del FOMC en las próximas 60 sesiones. |
| `valuation` | Valoraciones de Shiller: CAPE, rentabilidad por beneficios, prima frente al bono real (beneficios con 6 meses de retraso). |
| `valuation_div` | Rentabilidad por dividendo a 12 meses (SPY desde 1994; antes Shiller). |
| `macro_ext` | Macro adicional: tipo oficial y tipo real, spread de impago Baa-Aaa, M2, permisos de construcción, confianza del consumidor, regla de Sahm e inversión de la curva. |
| `cross_asset_ext` | Otros activos: transportes vs industriales (Dow), NYSE amplio, emergentes, valor vs crecimiento, bonos largos, oro y cobre. |

## Catálogo de variables

| Nombre | Familia | Fuente | Frecuencia | Definición / transformación | Ventana | Disponibilidad | Primer dato | % ausente desde 1991 | Ausentes |
|---|---|---|---|---|---|---|---|---:|---|
| `mom_12_1` | price | Yahoo ^GSPC | diaria | log(C_(t-20)/C_(t-250)): momentum 12-1 meses | 250 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dist_sma20` | trend | Yahoo ^GSPC | diaria | C_t / SMA20_t - 1 | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dist_sma50` | trend | Yahoo ^GSPC | diaria | C_t / SMA50_t - 1 | 50 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dist_sma200` | trend | Yahoo ^GSPC | diaria | C_t / SMA200_t - 1 | 200 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sma50_sma200` | trend | Yahoo ^GSPC | diaria | SMA50/SMA200 - 1 | 200 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `golden_cross` | trend | Yahoo ^GSPC | diaria | 1 si SMA50 > SMA200 | 200 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `slope_sma50` | trend | Yahoo ^GSPC | diaria | SMA50_t / SMA50_(t-10) - 1 | 60 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `slope_sma200` | trend | Yahoo ^GSPC | diaria | SMA200_t / SMA200_(t-20) - 1 | 220 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `pos_52w` | trend | Yahoo ^GSPC | diaria | (C - min252)/(max252 - min252) | 252 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `drawdown_52w` | trend | Yahoo ^GSPC | diaria | C / max252 - 1 | 252 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rsi_5` | oscillators | Yahoo ^GSPC | diaria | RSI de Wilder (5) | 5 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rsi_14` | oscillators | Yahoo ^GSPC | diaria | RSI de Wilder (14) | 14 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `macd_norm` | oscillators | Yahoo ^GSPC | diaria | (EMA12 - EMA26)/C | 26 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `macd_signal_norm` | oscillators | Yahoo ^GSPC | diaria | EMA9 del MACD normalizado | 35 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `macd_hist_norm` | oscillators | Yahoo ^GSPC | diaria | MACD - señal | 35 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_5` | volatility | Yahoo ^GSPC | diaria | std(r diarios, 5) * sqrt(252) | 5 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_20` | volatility | Yahoo ^GSPC | diaria | std(r diarios, 20) * sqrt(252) | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_60` | volatility | Yahoo ^GSPC | diaria | std(r diarios, 60) * sqrt(252) | 60 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_250` | volatility | Yahoo ^GSPC | diaria | std(r diarios, 250) * sqrt(252) | 250 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_ratio_5_60` | volatility | Yahoo ^GSPC | diaria | rv_5 / rv_60 | 60 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `atr_14_norm` | volatility | Yahoo ^GSPC | diaria | ATR Wilder(14) / C | 14 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `range_1d` | volatility | Yahoo ^GSPC | diaria | (H - L) / C | 1 sesión | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `range_avg_20` | volatility | Yahoo ^GSPC | diaria | media 20 de (H-L)/C | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `downside_vol_20` | volatility | Yahoo ^GSPC | diaria | sqrt(media(min(r,0)^2, 20)) * sqrt(252) | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `volume_ratio_20` | volume | Yahoo SPY | diaria | log(V_t / media(V, 20)) | 20 sesiones | cierre de t | 1993-02-26 | 6.02 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `volume_ratio_60` | volume | Yahoo SPY | diaria | log(V_t / media(V, 60)) | 60 sesiones | cierre de t | 1993-04-26 | 6.46 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_level` | implied_vol_core | Cboe VIX | diaria | VIX_t | 1 sesión | cierre de t | 1990-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_chg_5` | implied_vol_core | Cboe VIX | diaria | log(VIX_t/VIX_(t-5)) | 5 sesiones | cierre de t | 1990-01-09 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_chg_20` | implied_vol_core | Cboe VIX | diaria | log(VIX_t/VIX_(t-20)) | 20 sesiones | cierre de t | 1990-01-30 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_z_250` | implied_vol_core | Cboe VIX | diaria | (VIX - media252)/std252 | 252 sesiones | cierre de t | 1990-10-15 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vrp_20` | implied_vol_core | Cboe VIX + Yahoo ^GSPC | diaria | VIX - 100*rv_20 | 20 sesiones | cierre de t | 1990-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `skew_level` | implied_vol_core | Cboe SKEW | diaria | SKEW_t | 1 sesión | cierre de t | 1990-01-02 | 0.03 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `skew_chg_20` | implied_vol_core | Cboe SKEW | diaria | SKEW_t - SKEW_(t-20) | 20 sesiones | cierre de t | 1990-01-30 | 0.07 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_vix3m` | implied_vol_ext | Cboe VIX/VIX3M | diaria | VIX / VIX3M | 1 sesión | cierre de t | 2009-09-18 | 52.07 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix9d_vix` | implied_vol_ext | Cboe VIX9D/VIX | diaria | VIX9D / VIX | 1 sesión | cierre de t | 2011-01-04 | 55.67 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vvix_level` | implied_vol_ext | Cboe VVIX | diaria | VVIX_t | 1 sesión | cierre de t | 2006-03-06 | 42.49 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vvix_vix` | implied_vol_ext | Cboe VVIX/VIX | diaria | VVIX / VIX | 1 sesión | cierre de t | 2006-03-06 | 42.49 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `y3m` | rates | Yahoo ^IRX/^FVX/^TNX/^TYX | diaria | Rendimiento T-bill 13 semanas (%) | 1 sesión | cierre de t | 1960-01-04 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `y10y` | rates | Yahoo ^IRX/^FVX/^TNX/^TYX | diaria | Rendimiento Tesoro 10 años (%) | 1 sesión | cierre de t | 1962-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `term_10y_3m` | rates | Yahoo ^IRX/^FVX/^TNX/^TYX | diaria | y10 - y3m (puntos %) | 1 sesión | cierre de t | 1962-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `term_30y_5y` | rates | Yahoo ^IRX/^FVX/^TNX/^TYX | diaria | y30 - y5 (puntos %) | 1 sesión | cierre de t | 1977-02-15 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `y10y_chg_20` | rates | Yahoo ^IRX/^FVX/^TNX/^TYX | diaria | y10_t - y10_(t-20) | 20 sesiones | cierre de t | 1962-01-30 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `y10y_chg_60` | rates | Yahoo ^IRX/^FVX/^TNX/^TYX | diaria | y10_t - y10_(t-60) | 60 sesiones | cierre de t | 1962-03-28 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `y3m_chg_60` | rates | Yahoo ^IRX/^FVX/^TNX/^TYX | diaria | y3m_t - y3m_(t-60) | 60 sesiones | cierre de t | 1960-03-29 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dxy_ret_20` | fx | Yahoo DX-Y.NYB | diaria | log(DXY_t/DXY_(t-20)) | 20 sesiones | cierre de t | 1971-02-01 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dxy_ret_60` | fx | Yahoo DX-Y.NYB | diaria | log(DXY_t/DXY_(t-60)) | 60 sesiones | cierre de t | 1971-03-30 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `ndx_spx_rel_20` | indices | Yahoo ^NDX | diaria | ret_20(NDX) - ret_20(SPX) | 20 sesiones | cierre de t | 1990-01-30 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rut_spx_rel_20` | indices | Yahoo ^RUT | diaria | ret_20(RUT) - ret_20(SPX) | 20 sesiones | cierre de t | 1990-01-30 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rut_spx_rel_60` | indices | Yahoo ^RUT | diaria | ret_60(RUT) - ret_60(SPX) | 60 sesiones | cierre de t | 1990-03-28 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `gold_ret_20` | commodities | Yahoo GC=F | diaria | log(Oro_t/Oro_(t-20)) | 20 sesiones | cierre de t | 2000-09-28 | 27.18 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `oil_ret_20` | commodities | Yahoo CL=F | diaria | log(WTI_t/WTI_(t-20)) (NaN si precio <= 0) | 20 sesiones | cierre de t | 2000-09-21 | 27.12 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `oil_ret_60` | commodities | Yahoo CL=F | diaria | log(WTI_t/WTI_(t-60)) (NaN si precio <= 0) | 60 sesiones | cierre de t | 2000-11-16 | 27.56 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `copper_gold_chg_60` | commodities | Yahoo HG=F, GC=F | diaria | Δ60 log(Cobre/Oro) | 60 sesiones | cierre de t | 2000-11-24 | 27.62 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `hyg_ief_rel_20` | credit | Yahoo HYG, IEF | diaria | ret_20(HYG) - ret_20(IEF) | 20 sesiones | cierre de t | 2007-05-09 | 45.49 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `hyg_ief_rel_60` | credit | Yahoo HYG, IEF | diaria | ret_60(HYG) - ret_60(IEF) | 60 sesiones | cierre de t | 2007-07-06 | 45.93 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `lqd_ief_rel_20` | credit | Yahoo LQD, IEF | diaria | ret_20(LQD) - ret_20(IEF) | 20 sesiones | cierre de t | 2002-08-27 | 32.44 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `tip_ief_rel_20` | credit | Yahoo TIP, IEF | diaria | ret_20(TIP) - ret_20(IEF) | 20 sesiones | cierre de t | 2004-01-06 | 36.22 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rsp_spy_rel_20` | breadth | Yahoo RSP, SPY | diaria | ret_20(RSP) - ret_20(SPY) | 20 sesiones | cierre de t | 2003-05-30 | 34.54 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rsp_spy_rel_60` | breadth | Yahoo RSP, SPY | diaria | ret_60(RSP) - ret_60(SPY) | 60 sesiones | cierre de t | 2003-07-28 | 34.98 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sector_pct_above_sma50` | sectors | Yahoo XL* (9 sectores) | diaria | % de sectores con precio > SMA50 | 50 sesiones | cierre de t | 1999-03-05 | 22.8 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sector_pct_above_sma200` | sectors | Yahoo XL* (9 sectores) | diaria | % de sectores con precio > SMA200 | 200 sesiones | cierre de t | 1999-10-07 | 24.45 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sector_dispersion_20` | sectors | Yahoo XL* | diaria | desv. típica transversal de ret_20 sectoriales | 20 sesiones | cierre de t | 1999-01-22 | 22.47 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `defensive_cyclical_20` | sectors | Yahoo XL* | diaria | ret_20 defensivos - ret_20 cíclicos | 20 sesiones | cierre de t | 1999-01-22 | 22.47 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `day_of_week` | calendar | Calendario NYSE | diaria | 0=lunes ... 4=viernes | - | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `month` | calendar | Calendario NYSE | diaria | Mes 1-12 | - | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sessions_to_month_end` | calendar | Calendario NYSE | diaria | Sesiones restantes del mes | - | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `opex_week` | calendar | Calendario | diaria | 1 si la semana contiene el tercer viernes del mes | - | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `pre_holiday` | calendar | Calendario NYSE | diaria | 1 si la próxima sesión está a > 1 día hábil | - | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sessions_to_fomc` | events | federalreserve.gov | diaria | Sesiones hasta la próxima decisión programada (máx 60) | - | calendario publicado de antemano | 1993-12-06 | 8.18 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sessions_since_fomc` | events | federalreserve.gov | diaria | Sesiones desde la última decisión (máx 60) | - | calendario publicado de antemano | 1994-02-04 | 8.65 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `epu_log_ma5` | uncertainty | policyuncertainty.com | diaria | log(media 5 sesiones EPU) | 5 sesiones | t-1 (publicación al día siguiente) | 1985-01-07 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `epu_chg_20` | uncertainty | policyuncertainty.com | diaria | Δ20 de log(media5 EPU) | 25 sesiones | t-1 | 1985-02-04 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `epu_z_250` | uncertainty | policyuncertainty.com | diaria | z-score anual de log(media5 EPU) | 252 sesiones | t-1 | 1985-10-21 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `cpi_yoy` | macro | FRED/ALFRED | mensual/semanal | Inflación interanual IPC (primera publicación) | según publicación | sesión siguiente a la primera publicación (ALFRED) | 1973-08-22 | 0.0 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `unrate` | macro | FRED/ALFRED | mensual/semanal | Tasa de paro (primera publicación) | según publicación | sesión siguiente a la primera publicación (ALFRED) | 1960-04-13 | 0.0 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `unrate_chg_3m` | macro | FRED/ALFRED | mensual/semanal | Cambio de la tasa de paro en 3 meses | según publicación | sesión siguiente a la primera publicación (ALFRED) | 1960-07-13 | 0.0 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `payems_chg_3m` | macro | FRED/ALFRED | mensual/semanal | Variación de nóminas en 3 meses (miles) | según publicación | sesión siguiente a la primera publicación (ALFRED) | 1955-09-08 | 0.0 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `indpro_yoy` | macro | FRED/ALFRED | mensual/semanal | Producción industrial interanual | según publicación | sesión siguiente a la primera publicación (ALFRED) | 1953-01-02 | 0.0 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `claims_yoy` | macro | FRED/ALFRED | mensual/semanal | Peticiones de desempleo vs hace 52 semanas | según publicación | sesión siguiente a la primera publicación (ALFRED) | 2010-06-04 | 54.03 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `nfci` | macro | FRED/ALFRED | mensual/semanal | Índice de condiciones financieras (Chicago Fed) | según publicación | sesión siguiente a la primera publicación (ALFRED) | 2011-06-03 | 56.82 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `nfci_chg_4w` | macro | FRED/ALFRED | mensual/semanal | Cambio del NFCI en 4 semanas | según publicación | sesión siguiente a la primera publicación (ALFRED) | 2011-06-30 | 57.03 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `baa10y` | credit_fred | FRED/ALFRED | diaria | Spread Moody's Baa - Tesoro 10 años | según publicación | t-1 (FRED publica al día siguiente) | 1986-01-03 | 0.0 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `breakeven_10y` | credit_fred | FRED/ALFRED | diaria | Breakeven de inflación a 10 años | según publicación | t-1 (FRED publica al día siguiente) | 2003-01-03 | 33.43 | NaN si no hay FRED_API_KEY o antes del primer vintage |
| `baa10y_chg_20` | credit_fred | FRED BAA10Y | diaria | Δ20 del spread Baa | 20 sesiones | t-1 | 1986-01-31 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `cot_nc_net_pct` | positioning | CFTC COT | semanal | (largos - cortos no comerciales) / interés abierto | semanal | sesión siguiente a la publicación (viernes tras el martes del dato) | 1986-01-20 | 0.0 | NaN antes de 1987 (COT) / 1998 (FINRA) |
| `cot_nc_net_z_156w` | positioning | CFTC COT | semanal | z-score de 156 semanas de la posición neta | 156 semanas | sesión siguiente a la publicación (viernes tras el martes del dato) | 1990-05-04 | 0.0 | NaN antes de 1987 (COT) / 1998 (FINRA) |
| `cot_nc_net_chg_4w` | positioning | CFTC COT | semanal | cambio de la posición neta en 4 semanas | 4 semanas | sesión siguiente a la publicación (viernes tras el martes del dato) | 1986-03-18 | 0.0 | NaN antes de 1987 (COT) / 1998 (FINRA) |
| `margin_debt_yoy` | positioning | FINRA | mensual | Δ12 meses de log(deuda en margen) | 12 meses | fin de mes + 50 días (conservador) | 1998-03-23 | 20.15 | NaN antes de 1987 (COT) / 1998 (FINRA) |
| `margin_debt_chg_3m` | positioning | FINRA | mensual | Δ3 meses de log(deuda en margen) | 3 meses | fin de mes + 50 días (conservador) | 1997-06-20 | 18.06 | NaN antes de 1987 (COT) / 1998 (FINRA) |
| `asia_n225_ret` | asia_overnight | Yahoo (índices asiáticos) | diaria | log-retorno de Nikkei 225 en su primera sesión posterior al cierre de EE. UU. en t | 1 sesión | siguiente día laborable, ejecución a las 11:30 de Madrid (no al cierre de t) | 1965-01-05 | 5.84 | NaN si esa sesión no había cerrado a la hora de ejecución (festivos) |
| `asia_asx_ret` | asia_overnight | Yahoo (índices asiáticos) | diaria | log-retorno de S&P/ASX 200 en su primera sesión posterior al cierre de EE. UU. en t | 1 sesión | siguiente día laborable, ejecución a las 11:30 de Madrid (no al cierre de t) | 1992-11-23 | 7.59 | NaN si esa sesión no había cerrado a la hora de ejecución (festivos) |
| `asia_ks11_ret` | asia_overnight | Yahoo (índices asiáticos) | diaria | log-retorno de KOSPI en su primera sesión posterior al cierre de EE. UU. en t | 1 sesión | siguiente día laborable, ejecución a las 11:30 de Madrid (no al cierre de t) | 1996-12-11 | 21.44 | NaN si esa sesión no había cerrado a la hora de ejecución (festivos) |
| `asia_mean_ret` | asia_overnight | Yahoo (índices asiáticos) | diaria | log-retorno de media de los mercados asiáticos en su primera sesión posterior al cierre de EE. UU. en t | 1 sesión | siguiente día laborable, ejecución a las 11:30 de Madrid (no al cierre de t) | 1965-01-05 | 0.6 | NaN si esa sesión no había cerrado a la hora de ejecución (festivos) |
| `aaii_bull_bear` | sentiment | AAII | semanal | % alcistas - % bajistas | semanal | viernes tras la publicación del jueves | 1987-07-27 | 0.0 | NaN antes de 1987 (AAII) / 1990 (Livingston) |
| `aaii_bull_bear_ma8` | sentiment | AAII | semanal | media de 8 semanas de alcistas - bajistas | 8 semanas | viernes tras la publicación del jueves | 1987-08-31 | 0.0 | NaN antes de 1987 (AAII) / 1990 (Livingston) |
| `aaii_bullish` | sentiment | AAII | semanal | % de inversores alcistas | semanal | viernes tras la publicación del jueves | 1987-07-27 | 0.0 | NaN antes de 1987 (AAII) / 1990 (Livingston) |
| `aaii_bull_bear_z52` | sentiment | AAII | semanal | z-score de 52 semanas de alcistas - bajistas | 52 semanas | viernes tras la publicación del jueves | 1988-04-25 | 0.0 | NaN antes de 1987 (AAII) / 1990 (Livingston) |
| `liv_exp_12m` | sentiment | Livingston (Fed Filadelfia) | semestral | previsión mediana a 12 meses / nivel base - 1 | semestral | desde el fin del mes de la encuesta (junio/diciembre) | 1991-01-02 | 0.0 | NaN antes de 1987 (AAII) / 1990 (Livingston) |
| `liv_exp_6m` | sentiment | Livingston (Fed Filadelfia) | semestral | previsión mediana a 6 meses / nivel base - 1 | semestral | desde el fin del mes de la encuesta (junio/diciembre) | 1991-01-02 | 0.0 | NaN antes de 1987 (AAII) / 1990 (Livingston) |
| `liv_target_gap_12m` | sentiment | Livingston (Fed Filadelfia) | semestral | previsión a 12 meses / cierre actual - 1 | semestral | desde el fin del mes de la encuesta (junio/diciembre) | 1991-01-02 | 0.0 | NaN antes de 1987 (AAII) / 1990 (Livingston) |
| `rsi_2` | technical_ext | Yahoo ^GSPC | diaria | RSI de Wilder (2) | 2 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rsi_9` | technical_ext | Yahoo ^GSPC | diaria | RSI de Wilder (9) | 9 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rsi_21` | technical_ext | Yahoo ^GSPC | diaria | RSI de Wilder (21) | 21 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `stoch_k_14` | technical_ext | Yahoo ^GSPC | diaria | (C - mín14)/(máx14 - mín14) | 14 sesiones | cierre de t | 1962-01-19 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `stoch_d_3` | technical_ext | Yahoo ^GSPC | diaria | media 3 del %K | 16 sesiones | cierre de t | 1962-01-23 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `adx_14` | technical_ext | Yahoo ^GSPC | diaria | ADX de Wilder (14) | 28 sesiones | cierre de t | 1962-02-08 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `di_diff_14` | technical_ext | Yahoo ^GSPC | diaria | +DI(14) - -DI(14) | 14 sesiones | cierre de t | 1962-01-22 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `bb_pctb_20` | technical_ext | Yahoo ^GSPC | diaria | (C - (SMA20 - 2σ)) / (4σ) | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `bb_width_20` | technical_ext | Yahoo ^GSPC | diaria | 4σ20 / SMA20 | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `cci_20` | technical_ext | Yahoo ^GSPC | diaria | (TP - SMA20(TP)) / (0.015·desviación media) | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `streak` | technical_ext | Yahoo ^GSPC | diaria | racha de sesiones consecutivas (+ subidas, - bajadas) | - | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `zscore_20` | technical_ext | Yahoo ^GSPC | diaria | (C - SMA20) / σ20(C) | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `zscore_50` | technical_ext | Yahoo ^GSPC | diaria | (C - SMA50) / σ50(C) | 50 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `autocorr_60` | technical_ext | Yahoo ^GSPC | diaria | autocorrelación de orden 1 de r (60) | 60 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `var_ratio_5_250` | technical_ext | Yahoo ^GSPC | diaria | var(r 5d) / (5·var(r 1d)), 250 sesiones | 250 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dist_high_20` | technical_ext | Yahoo ^GSPC | diaria | C / máx20 - 1 | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dist_high_60` | technical_ext | Yahoo ^GSPC | diaria | C / máx60 - 1 | 60 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dist_low_20` | technical_ext | Yahoo ^GSPC | diaria | C / mín20 - 1 | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `ema_10_50` | technical_ext | Yahoo ^GSPC | diaria | EMA10/EMA50 - 1 | 50 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dist_ma10y` | long_term | Yahoo ^GSPC | diaria | log C - log SMA2520 | 2520 sesiones | cierre de t | 1960-01-14 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `log_rv_20` | vol_ext | Yahoo ^GSPC | diaria | log(rv_20) | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `log_ewma_vol` | vol_ext | Yahoo ^GSPC | diaria | log de la volatilidad EWMA (λ=0,94) | ~60 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `parkinson_20` | vol_ext | Yahoo ^GSPC | diaria | volatilidad de Parkinson (máx/mín, 20) | 20 sesiones | cierre de t | 1962-01-22 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_pct_2520` | vol_ext | Yahoo ^GSPC | diaria | percentil de rv_20 en los últimos 10 años | 2520 sesiones | cierre de t | 1954-02-01 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vol_of_vol_60` | vol_ext | Yahoo ^GSPC | diaria | desv. típica de log rv_5 (60) | 65 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_20_250` | vol_ext | Yahoo ^GSPC | diaria | log(rv_20 / rv_250) | 250 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `rv_trend_20` | vol_ext | Yahoo ^GSPC | diaria | log(rv_20 / rv_20 hace 20 sesiones) | 40 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `semivar_ratio_60` | vol_ext | Yahoo ^GSPC | diaria | log(semivarianza bajista / alcista, 60) | 60 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_pct_2520` | vol_ext | Cboe VIX | diaria | percentil del VIX en 10 años | 2520 sesiones | cierre de t | 1993-12-13 | 8.23 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_ma50_dev` | vol_ext | Cboe VIX | diaria | log(VIX / SMA50 VIX) | 50 sesiones | cierre de t | 1990-03-13 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `vix_rv_ratio` | vol_ext | Cboe VIX + ^GSPC | diaria | log(VIX / (100·rv_20)) | 20 sesiones | cierre de t | 1990-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `reg_trend_up` | regime | Yahoo ^GSPC | diaria | 1 si C > SMA200 | 200 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `reg_vol_tercile` | regime | Yahoo ^GSPC | diaria | tercil de rv_20 frente a 10 años (0 baja, 2 alta) | 2520 sesiones | cierre de t | 1954-02-01 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `reg_trend_vol` | regime | Yahoo ^GSPC | diaria | 3·tendencia + tercil de volatilidad (6 celdas) | 2520 sesiones | cierre de t | 1954-02-01 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `dd_ath` | regime | Yahoo ^GSPC | diaria | C / máximo desde el inicio de la serie - 1 | histórico | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `reg_bear` | regime | Yahoo ^GSPC | diaria | 1 si caída desde máximos > 20 % | histórico | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `reg_correction` | regime | Yahoo ^GSPC | diaria | 1 si caída desde máximos entre 10 % y 20 % | histórico | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `reg_recovery` | regime | Yahoo ^GSPC | diaria | 1 si caída > 10 % y ret_60 > 0 | histórico | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `reg_stress` | regime | Yahoo ^GSPC | diaria | 1 si rv_20 > 30 % | 20 sesiones | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `stock_bond_corr_120` | regime | Yahoo ^GSPC, ^TNX | diaria | corr(r SPX, -Δy10) en 120 sesiones | 120 sesiones | cierre de t | 1962-05-24 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `hmm_p_highvol` | regime_hmm | HMM sobre ^GSPC | diaria | P filtrada del estado de alta volatilidad (2 estados) | histórico (reajuste anual) | cierre de t | 1955-01-03 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `hmm_mu` | regime_hmm | HMM sobre ^GSPC | diaria | media diaria esperada según el estado filtrado | histórico (reajuste anual) | cierre de t | 1955-01-03 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `tom_days_w5` | calendar_w5 | Calendario NYSE | diaria | nº de sesiones de cambio de mes en (t, t+5] | 5 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `preholiday_w5` | calendar_w5 | Calendario NYSE | diaria | nº de vísperas de festivo en (t, t+5] | 5 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `novapr_frac_w5` | calendar_w5 | Calendario NYSE | diaria | fracción de (t, t+5] en noviembre-abril | 5 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `fomc_w5` | calendar_w5_fomc | federalreserve.gov | diaria | nº de decisiones del FOMC en (t, t+5] | 5 sesiones futuras | calendario publicado de antemano | 1994-02-03 | 8.64 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `tom_days_w20` | calendar_w20 | Calendario NYSE | diaria | nº de sesiones de cambio de mes en (t, t+20] | 20 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `preholiday_w20` | calendar_w20 | Calendario NYSE | diaria | nº de vísperas de festivo en (t, t+20] | 20 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `novapr_frac_w20` | calendar_w20 | Calendario NYSE | diaria | fracción de (t, t+20] en noviembre-abril | 20 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `fomc_w20` | calendar_w20_fomc | federalreserve.gov | diaria | nº de decisiones del FOMC en (t, t+20] | 20 sesiones futuras | calendario publicado de antemano | 1994-02-03 | 8.64 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `tom_days_w60` | calendar_w60 | Calendario NYSE | diaria | nº de sesiones de cambio de mes en (t, t+60] | 60 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `preholiday_w60` | calendar_w60 | Calendario NYSE | diaria | nº de vísperas de festivo en (t, t+60] | 60 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `novapr_frac_w60` | calendar_w60 | Calendario NYSE | diaria | fracción de (t, t+60] en noviembre-abril | 60 sesiones futuras | conocido de antemano | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `fomc_w60` | calendar_w60_fomc | federalreserve.gov | diaria | nº de decisiones del FOMC en (t, t+60] | 60 sesiones futuras | calendario publicado de antemano | 1994-02-03 | 8.64 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `log_cape` | valuation | Shiller (Yale) + ^GSPC | mensual | log(C_t / beneficio real medio de 10 años) | 10 años | fin de mes + 6 meses (beneficios interpolados) | 1953-01-02 | 2.16 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `cape_pct` | valuation | Shiller (Yale) + ^GSPC | mensual | percentil expansivo del CAPE desde 1953 | histórico | fin de mes + 6 meses (beneficios interpolados) | 1954-01-04 | 2.16 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `earnings_yield` | valuation | Shiller (Yale) + ^GSPC | mensual | beneficio 12 meses / C_t | 12 meses | fin de mes + 6 meses (beneficios interpolados) | 1953-01-02 | 2.16 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `excess_cape_yield` | valuation | Shiller (Yale) + ^GSPC | mensual | 1/CAPE - (y10 - inflación interanual) | 10 años | fin de mes + 6 meses (beneficios interpolados) | 1962-01-02 | 2.16 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `fed_model_gap` | valuation | Shiller (Yale) + ^GSPC | mensual | beneficio/precio - y10 | 12 meses | fin de mes + 6 meses (beneficios interpolados) | 1962-01-02 | 2.16 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `div_yield` | valuation_div | SPY (Yahoo) y Shiller | diaria | dividendos 12 meses / precio (SPY desde 1994; antes Shiller) | 12 meses | cierre de t | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `fed_funds` | macro_ext | FRED DFF | diaria | tipo efectivo de fondos federales (%) | 1 sesión | t-1 | 1954-07-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `fed_funds_chg_126` | macro_ext | FRED DFF | diaria | DFF_t - DFF_(t-126) | 126 sesiones | t-1 | 1955-01-03 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `fed_funds_chg_252` | macro_ext | FRED DFF | diaria | DFF_t - DFF_(t-252) | 252 sesiones | t-1 | 1955-07-01 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `real_fed_funds` | macro_ext | FRED/ALFRED | diaria | DFF - inflación interanual IPC | - | según publicación | 1973-08-22 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `default_spread` | macro_ext | FRED BAA, AAA (Moody's) | mensual | Baa - Aaa (puntos %) | mensual | fin de mes + 7 días | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `default_spread_chg_126` | macro_ext | FRED BAA, AAA | mensual | Δ126 sesiones del spread Baa - Aaa | 6 meses | fin de mes + 7 días | 1953-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `baa_minus_y10` | macro_ext | FRED BAA + ^TNX | mensual | Baa - y10 (historia larga del spread de crédito) | mensual | fin de mes + 7 días | 1962-01-02 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `m2_yoy` | macro_ext | FRED/ALFRED | mensual | M2 interanual (primera publicación) | 12 meses | sesión siguiente a la publicación | 1981-02-17 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `permits_yoy` | macro_ext | FRED/ALFRED | mensual | permisos de construcción interanual (primera publicación) | 12 meses | sesión siguiente a la publicación | 2000-09-20 | 27.11 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `umcsent` | macro_ext | FRED/ALFRED | mensual | confianza del consumidor U. Michigan (primera publicación) | mensual | sesión siguiente a la publicación | 1998-08-31 | 21.38 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `umcsent_chg_3m` | macro_ext | FRED/ALFRED | mensual | cambio de la confianza del consumidor en 3 meses | 3 meses | sesión siguiente a la publicación | 1998-11-27 | 22.07 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `sahm_gap` | macro_ext | FRED/ALFRED | mensual | media 3 meses del paro - mínimo de 12 meses de esa media | 12 meses | sesión siguiente a la publicación | 1961-03-24 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `inverted_frac_252` | macro_ext | Yahoo ^TNX/^IRX | diaria | fracción de sesiones con curva invertida (252) | 252 sesiones | cierre de t | 1962-10-15 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `term_chg_60` | macro_ext | Yahoo ^TNX/^IRX | diaria | Δ60 de la pendiente 10a-3m | 60 sesiones | cierre de t | 1962-03-28 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `djt_dji_rel_20` | cross_asset_ext | Yahoo ^DJT, ^DJI | diaria | ret_20(transportes) - ret_20(industriales) | 20 sesiones | cierre de t | 1992-01-30 | 3.01 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `nya_spx_rel_20` | cross_asset_ext | Yahoo ^NYA | diaria | ret_20(NYSE Composite) - ret_20(SPX) | 20 sesiones | cierre de t | 1966-01-28 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `eem_spy_rel_20` | cross_asset_ext | Yahoo EEM, SPY | diaria | ret_20(emergentes) - ret_20(SPY) | 20 sesiones | cierre de t | 2003-05-13 | 34.41 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `value_growth_rel_20` | cross_asset_ext | Yahoo IVE, IVW | diaria | ret_20(valor) - ret_20(crecimiento) | 20 sesiones | cierre de t | 2000-06-26 | 26.45 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `djt_dji_rel_60` | cross_asset_ext | Yahoo ^DJT, ^DJI | diaria | ret_60(transportes) - ret_60(industriales) | 60 sesiones | cierre de t | 1992-03-27 | 3.46 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `nya_spx_rel_60` | cross_asset_ext | Yahoo ^NYA | diaria | ret_60(NYSE Composite) - ret_60(SPX) | 60 sesiones | cierre de t | 1966-03-28 | 0.0 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `eem_spy_rel_60` | cross_asset_ext | Yahoo EEM, SPY | diaria | ret_60(emergentes) - ret_60(SPY) | 60 sesiones | cierre de t | 2003-07-10 | 34.85 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `value_growth_rel_60` | cross_asset_ext | Yahoo IVE, IVW | diaria | ret_60(valor) - ret_60(crecimiento) | 60 sesiones | cierre de t | 2000-08-22 | 26.89 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `tlt_ret_20` | cross_asset_ext | Yahoo TLT | diaria | log(TLT_t/TLT_(t-20)) | 20 sesiones | cierre de t | 2002-08-27 | 32.44 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `stock_tlt_corr_60` | cross_asset_ext | Yahoo TLT, ^GSPC | diaria | corr(r SPX, r TLT) en 60 sesiones | 60 sesiones | cierre de t | 2002-10-09 | 32.77 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `gold_spx_rel_60` | cross_asset_ext | Yahoo GC=F, ^GSPC | diaria | ret_60(oro) - ret_60(SPX) | 60 sesiones | cierre de t | 2000-11-24 | 27.62 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |
| `copper_ret_20` | cross_asset_ext | Yahoo HG=F | diaria | log(cobre_t/cobre_(t-20)) | 20 sesiones | cierre de t | 2000-09-28 | 27.18 | NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train |

## Estadísticas de los objetivos

| Horizonte | Observaciones | Retornos exactamente 0 | % subidas | Media | Desv. típica |
|---:|---:|---:|---:|---:|---:|
| 1 | 18617 | 99 | 53.08% | 0.0352% | 1.0025% |
| 5 | 18613 | 36 | 56.56% | 0.1750% | 2.1926% |
| 20 | 18598 | 12 | 61.45% | 0.6978% | 4.2410% |
| 60 | 18558 | 9 | 66.37% | 2.1096% | 7.1983% |
