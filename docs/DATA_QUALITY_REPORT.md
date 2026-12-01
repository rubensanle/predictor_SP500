# DATA_QUALITY_REPORT

> Informe generado automáticamente por `python -m scripts.build_dataset` a partir de `reports/data_quality.json`. No editar a mano: se sobrescribe en cada ejecución.

- Generado (UTC): **2026-12-01T20:50:29Z**
- Última sesión cerrada según calendario NYSE: **2026-11-30**
- Versión de datos (hash del panel procesado): **`0373ef0a6fcb`**
- Panel procesado: 10559 sesiones × 51 columnas (1985-01-02 → 2026-11-30)

## 1. Resumen por serie

| Serie | Proveedor | Filas último snapshot bruto | Duplicados en bruto | Filas consolidadas | Filas válidas | Eliminadas (motivo) | Rango |
|---|---|---:|---:|---:|---:|---|---|
| GSPC | yahoo | 10560 | 0 | 10560 | 10559 | incomplete_or_future_session=1 | 1985-01-02 → 2026-11-30 |
| SPY | yahoo | 8518 | 0 | 8518 | 8517 | incomplete_or_future_session=1 | 1993-01-29 → 2026-11-30 |
| NDX | yahoo | 9297 | 0 | 9297 | 9296 | incomplete_or_future_session=1 | 1990-01-02 → 2026-11-30 |
| RUT | yahoo | 9297 | 0 | 9297 | 9296 | incomplete_or_future_session=1 | 1990-01-02 → 2026-11-30 |
| IRX | yahoo | 9266 | 0 | 9266 | 9265 | incomplete_or_future_session=1 | 1990-01-02 → 2026-11-30 |
| FVX | yahoo | 9266 | 0 | 9266 | 9265 | incomplete_or_future_session=1 | 1990-01-02 → 2026-11-30 |
| TNX | yahoo | 9266 | 0 | 9266 | 9265 | incomplete_or_future_session=1 | 1990-01-02 → 2026-11-30 |
| TYX | yahoo | 9266 | 0 | 9266 | 9265 | incomplete_or_future_session=1 | 1990-01-02 → 2026-11-30 |
| DXY | yahoo | 9406 | 0 | 9406 | 9405 | incomplete_or_future_session=1 | 1990-01-01 → 2026-11-30 |
| GOLD | yahoo | 6589 | 0 | 6589 | 6588 | incomplete_or_future_session=1 | 2000-08-30 → 2026-11-30 |
| OIL | yahoo | 6597 | 0 | 6597 | 6595 | incomplete_or_future_session=1, missing_close=1 | 2000-08-23 → 2026-11-30 |
| COPPER | yahoo | 6593 | 0 | 6593 | 6592 | incomplete_or_future_session=1 | 2000-08-30 → 2026-11-30 |
| HYG | yahoo | 4943 | 0 | 4943 | 4942 | incomplete_or_future_session=1 | 2007-04-11 → 2026-11-30 |
| LQD | yahoo | 6125 | 0 | 6125 | 6124 | incomplete_or_future_session=1 | 2002-07-30 → 2026-11-30 |
| IEF | yahoo | 6125 | 0 | 6125 | 6124 | incomplete_or_future_session=1 | 2002-07-30 → 2026-11-30 |
| TIP | yahoo | 5783 | 0 | 5783 | 5782 | incomplete_or_future_session=1 | 2003-12-05 → 2026-11-30 |
| RSP | yahoo | 5935 | 0 | 5935 | 5934 | incomplete_or_future_session=1 | 2003-05-01 → 2026-11-30 |
| XLK | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLF | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLE | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLV | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLY | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLP | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLI | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLB | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| XLU | yahoo | 7028 | 0 | 7028 | 7027 | incomplete_or_future_session=1 | 1998-12-22 → 2026-11-30 |
| VIX | cboe | 9327 | 0 | 9327 | 9327 | - | 1990-01-02 → 2026-11-30 |
| SKEW | cboe | 9280 | 0 | 9280 | 9280 | - | 1990-01-02 → 2026-11-30 |
| VIX9D | cboe | 4000 | 0 | 4000 | 4000 | - | 2011-01-04 → 2026-11-30 |
| VIX3M | cboe | 4326 | 0 | 4326 | 4326 | - | 2009-09-18 → 2026-11-30 |
| VVIX | cboe | 5157 | 0 | 5157 | 5157 | - | 2006-03-06 → 2026-11-30 |

## 2. Diagnósticos de validación

| Serie | % ausentes (consolidado) | Fechas inválidas | Huecos vs calendario NYSE | Fechas fuera de calendario | OHLC inconsistente | Movimientos extremos marcados | Rachas ≥5 valores idénticos | Saltos de unidades |
|---|---|---|---:|---:|---|---:|---:|---|
| GSPC | - |  | 0 | 0 |  | 21 | 0 | - |
| SPY | - |  | 0 | 0 |  | 13 | 0 | - |
| NDX | - |  | 0 | 0 |  | 6 | 0 | - |
| RUT | - |  | 0 | 0 |  | 10 | 0 | - |
| IRX | - |  | 31 | 0 |  | 0 | 27 | - |
| FVX | - |  | 31 | 0 |  | 0 | 0 | - |
| TNX | - |  | 31 | 0 |  | 0 | 0 | - |
| TYX | - |  | 31 | 0 |  | 0 | 0 | - |
| DXY | - |  | n/a | n/a |  | 0 | 0 | - |
| GOLD | - |  | n/a | n/a | high_below_max_oc=236, low_above_min_oc=227, high_below_low=1 | 8 | 0 | - |
| OIL | - |  | n/a | n/a | high_below_max_oc=3, low_above_min_oc=4 | 13 | 0 | - |
| COPPER | - |  | n/a | n/a | high_below_max_oc=170, low_above_min_oc=134 | 2 | 0 | - |
| HYG | - |  | 0 | 0 |  | 35 | 0 | - |
| LQD | - |  | 0 | 0 |  | 15 | 0 | - |
| IEF | - |  | 0 | 0 |  | 0 | 0 | - |
| TIP | - |  | 0 | 0 |  | 4 | 0 | - |
| RSP | - |  | 0 | 0 |  | 12 | 0 | - |
| XLK | - |  | 0 | 0 |  | 6 | 0 | - |
| XLF | - |  | 0 | 0 |  | 9 | 0 | - |
| XLE | - |  | 0 | 0 |  | 8 | 0 | - |
| XLV | - |  | 0 | 0 |  | 12 | 0 | - |
| XLY | - |  | 0 | 0 |  | 6 | 0 | - |
| XLP | - |  | 0 | 0 |  | 11 | 0 | - |
| XLI | - |  | 0 | 0 |  | 10 | 0 | - |
| XLB | - |  | 0 | 0 |  | 5 | 0 | - |
| XLU | - |  | 0 | 0 |  | 17 | 0 | - |
| VIX | - |  | 4 | 35 | high_below_max_oc=20, low_above_min_oc=27 | 8 | 0 | - |
| SKEW | - |  | 16 | 0 | - | 10 | 0 | - |
| VIX9D | - |  | 0 | 0 |  | 3 | 0 | - |
| VIX3M | - |  | 0 | 0 |  | 9 | 0 | - |
| VVIX | - |  | 61 | 0 | - | 9 | 0 | - |

### Ejemplos de movimientos extremos marcados (se CONSERVAN: son movimientos reales de mercado)

- **GSPC**: 2020-03-24: 8.97%; 2020-03-26: 6.05%; 2020-04-06: 6.80%; 2025-04-04: -6.16%; 2025-04-09: 9.09%
- **SPY**: 2020-03-16: -11.59%; 2020-03-24: 8.67%; 2020-03-26: 5.67%; 2020-04-06: 6.50%; 2025-04-09: 9.99%
- **NDX**: 2020-03-09: -7.07%; 2020-03-12: -9.73%; 2020-03-13: 9.60%; 2020-03-16: -13.00%; 2025-04-09: 11.35%
- **RUT**: 2020-03-13: 7.48%; 2020-03-16: -15.40%; 2020-03-18: -11.01%; 2020-03-24: 8.98%; 2020-04-06: 7.92%
- **GOLD**: 2013-04-15: -9.82%; 2013-06-20: -6.60%; 2020-03-23: 5.44%; 2020-03-24: 5.78%; 2026-01-30: -11.41%
- **OIL**: 2020-04-27: -28.18%; 2020-04-29: 19.92%; 2020-04-30: 22.39%; 2020-05-05: 18.61%; 2026-04-08: -17.93%
- **COPPER**: 2025-07-08: 12.44%; 2025-07-31: -25.17%
- **HYG**: 2020-04-08: 2.57%; 2020-04-09: 6.34%; 2020-06-11: -2.60%; 2022-06-13: -3.40%; 2025-04-09: 2.64%
- **LQD**: 2020-03-18: -5.13%; 2020-03-19: -5.07%; 2020-03-23: 7.13%; 2020-03-25: 4.68%; 2020-04-09: 4.59%
- **TIP**: 2020-03-10: -2.91%; 2020-03-11: -2.29%; 2020-03-17: -2.84%; 2020-03-20: 4.36%
- **RSP**: 2020-03-18: -6.74%; 2020-03-24: 10.14%; 2020-04-06: 7.29%; 2025-04-04: -5.78%; 2025-04-09: 7.69%
- **XLK**: 2020-03-12: -10.27%; 2020-03-13: 11.09%; 2020-03-16: -14.87%; 2020-03-24: 9.75%; 2025-04-09: 12.60%
- **XLF**: 2020-03-16: -14.74%; 2020-03-18: -8.87%; 2020-03-24: 11.69%; 2025-04-04: -7.60%; 2025-04-09: 7.27%
- **XLE**: 2020-03-16: -14.63%; 2020-03-18: -15.50%; 2020-03-24: 14.87%; 2025-04-03: -8.18%; 2025-04-04: -9.65%
- **XLV**: 2020-03-16: -10.38%; 2020-03-17: 6.09%; 2020-03-24: 7.42%; 2020-03-26: 6.43%; 2025-04-04: -5.64%
- **XLY**: 2020-03-12: -10.65%; 2020-03-16: -13.55%; 2020-03-24: 8.97%; 2020-04-06: 7.99%; 2025-04-09: 10.34%
- **XLP**: 2020-03-16: -7.02%; 2020-03-17: 8.10%; 2020-03-20: -6.70%; 2020-03-26: 5.33%; 2022-05-18: -6.65%
- **XLI**: 2020-03-13: 7.52%; 2020-03-16: -12.04%; 2020-03-18: -7.65%; 2020-03-24: 11.91%; 2025-04-09: 8.51%
- **XLB**: 2020-03-09: -9.83%; 2020-03-12: -10.12%; 2020-03-16: -11.66%; 2020-03-24: 11.12%; 2025-04-09: 8.38%
- **XLU**: 2020-03-23: -6.23%; 2020-03-24: 10.21%; 2020-03-26: 8.18%; 2020-04-01: -6.20%; 2020-04-06: 7.44%
- **VIX**: 2018-02-05: 76.82%; 2024-08-05: 50.02%; 2024-12-18: 55.41%; 2025-04-09: -44.24%; 2026-11-05: 52.86%
- **SKEW**: 1998-01-12: -7.42%; 1998-10-19: -19.37%; 2004-01-07: -8.50%; 2020-03-13: 13.38%; 2020-03-16: -14.36%
- **VIX9D**: 2017-05-17: 81.14%; 2018-02-05: 114.62%; 2024-12-18: 97.28%
- **VIX3M**: 2024-08-05: 36.76%; 2024-12-18: 29.04%; 2025-04-04: 29.32%; 2025-04-09: -32.72%; 2026-11-05: 30.68%
- **VVIX**: 2018-02-05: 34.57%; 2021-01-27: 31.30%; 2021-11-26: 30.41%; 2024-09-03: 32.55%; 2026-11-05: 40.08%

## 3. Transformaciones aplicadas

- **GSPC**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **SPY**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **NDX**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **RUT**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **IRX**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **FVX**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **TNX**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **TYX**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **DXY**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **GOLD**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **GOLD**: 441 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **OIL**: 2 filas con precio <= 0 puestas a NaN (no se puede usar logaritmo)
- **OIL**: 7 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas sin precio de cierre
- **COPPER**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **COPPER**: 300 filas con OHLC inconsistente: high/low puestos a NaN
- **HYG**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **LQD**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **IEF**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **TIP**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **RSP**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLK**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLF**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLE**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLV**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLY**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLP**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLI**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLB**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **XLU**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-11-30): sesión en curso o fecha futura
- **VIX**: 47 filas con OHLC inconsistente: high/low puestos a NaN

## 4. Alineación temporal al calendario del S&P 500

Cada serie auxiliar se reindexa a las sesiones del ^GSPC con relleno hacia delante limitado (máx. 5 sesiones). Se contabilizan los valores rellenados y los huecos que permanecen.

| Columna | Fechas fuera del calendario SPX (descartadas) | Valores rellenados (ffill) | Huecos tras el inicio de la serie |
|---|---:|---:|---:|
| SPY_close | 0 | 0 | 0 |
| SPY_adj_close | 0 | 0 | 0 |
| SPY_volume | 0 | 0 | 0 |
| NDX_close | 0 | 0 | 0 |
| RUT_close | 0 | 0 | 0 |
| IRX_close | 0 | 31 | 0 |
| FVX_close | 0 | 31 | 0 |
| TNX_close | 0 | 31 | 0 |
| TYX_close | 0 | 31 | 0 |
| DXY_close | 111 | 2 | 0 |
| GOLD_close | 6 | 19 | 0 |
| OIL_close | 5 | 16 | 0 |
| COPPER_close | 9 | 18 | 0 |
| HYG_close | 0 | 0 | 0 |
| HYG_adj_close | 0 | 0 | 0 |
| LQD_close | 0 | 0 | 0 |
| LQD_adj_close | 0 | 0 | 0 |
| IEF_close | 0 | 0 | 0 |
| IEF_adj_close | 0 | 0 | 0 |
| TIP_close | 0 | 0 | 0 |
| TIP_adj_close | 0 | 0 | 0 |
| RSP_close | 0 | 0 | 0 |
| RSP_adj_close | 0 | 0 | 0 |
| XLK_close | 0 | 0 | 0 |
| XLK_adj_close | 0 | 0 | 0 |
| XLF_close | 0 | 0 | 0 |
| XLF_adj_close | 0 | 0 | 0 |
| XLE_close | 0 | 0 | 0 |
| XLE_adj_close | 0 | 0 | 0 |
| XLV_close | 0 | 0 | 0 |
| XLV_adj_close | 0 | 0 | 0 |
| XLY_close | 0 | 0 | 0 |
| XLY_adj_close | 0 | 0 | 0 |
| XLP_close | 0 | 0 | 0 |
| XLP_adj_close | 0 | 0 | 0 |
| XLI_close | 0 | 0 | 0 |
| XLI_adj_close | 0 | 0 | 0 |
| XLB_close | 0 | 0 | 0 |
| XLB_adj_close | 0 | 0 | 0 |
| XLU_close | 0 | 0 | 0 |
| XLU_adj_close | 0 | 0 | 0 |
| VIX_close | 35 | 4 | 0 |
| SKEW_close | 0 | 13 | 3 |
| VIX9D_close | 0 | 0 | 0 |
| VIX3M_close | 0 | 0 | 0 |
| VVIX_close | 0 | 37 | 24 |

## 5. Consistencia entre series

- Retornos diarios de SPY (ajustado por dividendos) frente a ^GSPC: 8516 días comparados, correlación 0.98501, 36 días con diferencia > 1% (ejemplos: 2008-11-05, 2008-11-17, 2009-07-16, 2009-07-17, 2020-03-16). Las diferencias se concentran en días de volatilidad extrema (desfase de cierre ETF/índice); no se corrige nada.

### Comprobación de unidades de los rendimientos del Tesoro (se esperan % entre -1 y 20)

- FVX: mín 0.195, máx 9.1, filas fuera de rango 0
- IRX: mín -0.105, máx 7.99, filas fuera de rango 0
- TYX: mín 0.937, máx 9.18, filas fuera de rango 0
- TNX: mín 0.499, máx 9.09, filas fuera de rango 0

## 6. Macro (FRED/ALFRED), EPU y FOMC

- CPIAUCSL: status=missing (sin FRED_API_KEY o descarga fallida)
- UNRATE: status=missing (sin FRED_API_KEY o descarga fallida)
- PAYEMS: status=missing (sin FRED_API_KEY o descarga fallida)
- INDPRO: status=missing (sin FRED_API_KEY o descarga fallida)
- ICSA: status=missing (sin FRED_API_KEY o descarga fallida)
- NFCI: status=missing (sin FRED_API_KEY o descarga fallida)
- BAA10Y: status=missing (sin FRED_API_KEY o descarga fallida)
- T10YIE: status=missing (sin FRED_API_KEY o descarga fallida)
- EPU: status=ok, rows=15309, last_date=2026-11-30, last_valid_date=2026-10-31, frozen_values_set_to_nan=30, frozen_ranges=2026-11-01..2026-11-30, lag_sessions=1
- FOMC: status=ok, meetings=272, first=1994-02-04, last=2027-11-17

## 7. Control de cambios en las fuentes

Eventos registrados en `data/raw/source_changes.jsonl`: **0**.

## 8. Tratamiento de cada tipo de problema

| Problema | Detección | Tratamiento |
|---|---|---|
| Valores ausentes | % por columna | Se conservan como NaN; GBM los trata de forma nativa; modelos lineales imputan la mediana del periodo de entrenamiento (nunca de todo el dataset). |
| Duplicados | fechas repetidas en el bruto y al consolidar | Se conserva la descarga más reciente. |
| Fechas incorrectas | futuras, fines de semana, desordenadas | Se eliminan / ordenan. |
| Sesión en curso | fecha > última sesión cerrada (calendario NYSE + 45 min) | Se elimina (periodo incompleto). |
| Problemas de frecuencia / calendario | huecos y fechas extra frente a sesiones NYSE | Fechas extra se descartan al alinear; huecos ≤ 5 sesiones se rellenan hacia delante. |
| Valores anómalos | |r| > 8 desviaciones robustas (MAD móvil) | Se MARCAN y se conservan. |
| Precios ≤ 0 (p. ej. WTI 20-04-2020) | comprobación directa | NaN (no admiten logaritmo). |
| OHLC inconsistente | high < max(open, close), low > min(open, close) | high/low a NaN. |
| Cambios de unidades | saltos de escala anuales y rangos esperados | Se informa; no se detectó ninguno real (los marcados en tipos cercanos a cero se descartan por la heurística). |
| Datos congelados | rachas ≥ 5 valores idénticos | Se informa (en tipos a corto plazo son reales). |
| Zonas horarias | fechas de negociación de Nueva York sin hora | Índices normalizados sin zona. |
| Revisiones de la fuente | comparación con la versión consolidada previa | Se registran en source_changes.jsonl; ALFRED se usa en modo primera publicación. |
