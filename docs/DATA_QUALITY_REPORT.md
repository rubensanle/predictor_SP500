# DATA_QUALITY_REPORT

> Informe generado automáticamente por `python -m scripts.build_dataset` a partir de `reports/data_quality.json`. No editar a mano: se sobrescribe en cada ejecución.

- Generado (UTC): **2026-12-10T12:24:07Z**
- Última sesión cerrada según calendario NYSE: **2026-12-09**
- Versión de datos (hash del panel procesado): **`505a3ea95daf`**
- Panel procesado: 19357 sesiones × 62 columnas (1950-01-03 → 2026-12-09)

## 1. Resumen por serie

| Serie | Proveedor | Filas último snapshot bruto | Duplicados en bruto | Filas consolidadas | Filas válidas | Eliminadas (motivo) | Rango |
|---|---|---:|---:|---:|---:|---|---|
| GSPC | yahoo | 12 | 0 | 19357 | 19357 | - | 1950-01-03 → 2026-12-09 |
| SPY | yahoo | 12 | 0 | 8524 | 8524 | - | 1993-01-29 → 2026-12-09 |
| NDX | yahoo | 12 | 0 | 9303 | 9303 | - | 1990-01-02 → 2026-12-09 |
| RUT | yahoo | 12 | 0 | 9303 | 9303 | - | 1990-01-02 → 2026-12-09 |
| IRX | yahoo | 12 | 0 | 16720 | 16720 | - | 1960-01-04 → 2026-12-09 |
| FVX | yahoo | 12 | 0 | 16223 | 16223 | - | 1962-01-02 → 2026-12-09 |
| TNX | yahoo | 12 | 0 | 16223 | 16223 | - | 1962-01-02 → 2026-12-09 |
| TYX | yahoo | 12 | 0 | 12481 | 12481 | - | 1977-02-15 → 2026-12-09 |
| DXY | yahoo | 12 | 0 | 14204 | 14203 | incomplete_or_future_session=1 | 1971-01-04 → 2026-12-09 |
| GOLD | yahoo | 12 | 0 | 6596 | 6595 | incomplete_or_future_session=1 | 2000-08-30 → 2026-12-09 |
| OIL | yahoo | 12 | 0 | 6604 | 6602 | incomplete_or_future_session=1, missing_close=1 | 2000-08-23 → 2026-12-09 |
| COPPER | yahoo | 12 | 0 | 6600 | 6599 | incomplete_or_future_session=1 | 2000-08-30 → 2026-12-09 |
| HYG | yahoo | 4949 | 0 | 4949 | 4949 | - | 2007-04-11 → 2026-12-09 |
| LQD | yahoo | 6131 | 0 | 6131 | 6131 | - | 2002-07-30 → 2026-12-09 |
| IEF | yahoo | 6131 | 0 | 6131 | 6131 | - | 2002-07-30 → 2026-12-09 |
| TIP | yahoo | 5789 | 0 | 5789 | 5789 | - | 2003-12-05 → 2026-12-09 |
| RSP | yahoo | 12 | 0 | 5941 | 5941 | - | 2003-05-01 → 2026-12-09 |
| XLK | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLF | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLE | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLV | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLY | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLP | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLI | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLB | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| XLU | yahoo | 12 | 0 | 7034 | 7034 | - | 1998-12-22 → 2026-12-09 |
| DJI | yahoo | 12 | 0 | 8797 | 8797 | - | 1992-01-02 → 2026-12-09 |
| DJT | yahoo | 12 | 0 | 8797 | 8797 | - | 1992-01-02 → 2026-12-09 |
| NYA | yahoo | 12 | 0 | 15336 | 15336 | - | 1965-12-31 → 2026-12-09 |
| TLT | yahoo | 6131 | 0 | 6131 | 6131 | - | 2002-07-30 → 2026-12-09 |
| EEM | yahoo | 12 | 0 | 5953 | 5953 | - | 2003-04-14 → 2026-12-09 |
| IVE | yahoo | 12 | 0 | 6674 | 6674 | - | 2000-05-26 → 2026-12-09 |
| IVW | yahoo | 12 | 0 | 6674 | 6674 | - | 2000-05-26 → 2026-12-09 |
| VIX | cboe | 9334 | 0 | 9334 | 9334 | - | 1990-01-02 → 2026-12-09 |
| SKEW | cboe | 9287 | 0 | 9287 | 9287 | - | 1990-01-02 → 2026-12-09 |
| VIX9D | cboe | 4007 | 0 | 4007 | 4007 | - | 2011-01-04 → 2026-12-09 |
| VIX3M | cboe | 4333 | 0 | 4333 | 4333 | - | 2009-09-18 → 2026-12-09 |
| VVIX | cboe | 5164 | 0 | 5164 | 5164 | - | 2006-03-06 → 2026-12-09 |

## 2. Diagnósticos de validación

| Serie | % ausentes (consolidado) | Fechas inválidas | Huecos vs calendario NYSE | Fechas fuera de calendario | OHLC inconsistente | Movimientos extremos marcados | Rachas ≥5 valores idénticos | Saltos de unidades |
|---|---|---|---:|---:|---|---:|---:|---|
| GSPC | - |  | 0 | 0 |  | 26 | 0 | - |
| SPY | - |  | 0 | 0 |  | 13 | 0 | - |
| NDX | - |  | 0 | 0 |  | 6 | 0 | - |
| RUT | - |  | 0 | 0 |  | 10 | 0 | - |
| IRX | - |  | 31 | 0 |  | 0 | 41 | - |
| FVX | - |  | 31 | 0 |  | 0 | 28 | - |
| TNX | - |  | 31 | 0 |  | 0 | 35 | - |
| TYX | - |  | 31 | 0 |  | 0 | 5 | - |
| DXY | - |  | n/a | n/a |  | 42 | 1 | - |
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
| DJI | - |  | 0 | 0 |  | 18 | 0 | - |
| DJT | - |  | 0 | 0 |  | 7 | 0 | - |
| NYA | - |  | 0 | 0 |  | 21 | 0 | - |
| TLT | - |  | 0 | 0 |  | 2 | 0 | - |
| EEM | - |  | 0 | 0 |  | 7 | 0 | - |
| IVE | - |  | 0 | 0 |  | 12 | 0 | - |
| IVW | - |  | 0 | 0 |  | 10 | 0 | - |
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
- **DXY**: 1977-12-28: -1.21%; 1978-01-03: -1.28%; 1978-01-05: 2.99%; 1978-02-24: 1.44%; 1978-11-01: 4.25%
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
- **DJI**: 2020-03-26: 6.18%; 2020-04-06: 7.45%; 2020-06-11: -7.15%; 2025-04-04: -5.66%; 2025-04-09: 7.58%
- **DJT**: 2020-03-12: -11.28%; 2020-03-16: -12.26%; 2020-03-24: 11.77%; 2025-04-03: -9.59%; 2025-04-09: 9.62%
- **NYA**: 2020-03-24: 9.56%; 2020-03-26: 5.61%; 2020-04-06: 6.22%; 2025-04-04: -6.32%; 2025-04-09: 6.80%
- **TLT**: 2020-03-17: -6.90%; 2020-03-20: 7.25%
- **EEM**: 2008-10-28: 19.01%; 2020-03-12: -10.55%; 2020-03-16: -13.33%; 2020-03-18: -9.03%; 2022-03-16: 7.75%
- **IVE**: 2020-03-24: 9.25%; 2020-03-26: 5.99%; 2020-04-06: 6.10%; 2025-04-04: -5.98%; 2025-04-09: 7.21%
- **IVW**: 2020-03-13: 9.11%; 2020-03-16: -12.65%; 2020-03-24: 8.81%; 2020-04-06: 7.05%; 2025-04-09: 10.69%
- **VIX**: 2018-02-05: 76.82%; 2024-08-05: 50.02%; 2024-12-18: 55.41%; 2025-04-09: -44.24%; 2026-11-05: 52.86%
- **SKEW**: 1998-01-12: -7.42%; 1998-10-19: -19.37%; 2004-01-07: -8.50%; 2020-03-13: 13.38%; 2020-03-16: -14.36%
- **VIX9D**: 2017-05-17: 81.14%; 2018-02-05: 114.62%; 2024-12-18: 97.28%
- **VIX3M**: 2024-08-05: 36.76%; 2024-12-18: 29.04%; 2025-04-04: 29.32%; 2025-04-09: -32.72%; 2026-11-05: 30.68%
- **VVIX**: 2018-02-05: 34.57%; 2021-01-27: 31.30%; 2021-11-26: 30.41%; 2024-09-03: 32.55%; 2026-11-05: 40.08%

## 3. Transformaciones aplicadas

- **DXY**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-09): sesión en curso o fecha futura
- **GOLD**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-09): sesión en curso o fecha futura
- **GOLD**: 441 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-09): sesión en curso o fecha futura
- **OIL**: 2 filas con precio <= 0 puestas a NaN (no se puede usar logaritmo)
- **OIL**: 7 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas sin precio de cierre
- **COPPER**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-09): sesión en curso o fecha futura
- **COPPER**: 300 filas con OHLC inconsistente: high/low puestos a NaN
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
| IRX_close | 0 | 126 | 0 |
| FVX_close | 0 | 121 | 0 |
| TNX_close | 0 | 121 | 0 |
| TYX_close | 0 | 76 | 0 |
| DXY_close | 163 | 63 | 0 |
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
| DJI_close | 0 | 0 | 0 |
| DJT_close | 0 | 0 | 0 |
| NYA_close | 0 | 1 | 0 |
| TLT_close | 0 | 0 | 0 |
| TLT_adj_close | 0 | 0 | 0 |
| EEM_close | 0 | 0 | 0 |
| EEM_adj_close | 0 | 0 | 0 |
| IVE_close | 0 | 0 | 0 |
| IVE_adj_close | 0 | 0 | 0 |
| IVW_close | 0 | 0 | 0 |
| IVW_adj_close | 0 | 0 | 0 |
| VIX_close | 35 | 4 | 0 |
| SKEW_close | 0 | 13 | 3 |
| VIX9D_close | 0 | 0 | 0 |
| VIX3M_close | 0 | 0 | 0 |
| VVIX_close | 0 | 37 | 24 |

## 5. Consistencia entre series

- Retornos diarios de SPY (ajustado por dividendos) frente a ^GSPC: 8523 días comparados, correlación 0.98502, 36 días con diferencia > 1% (ejemplos: 2008-11-05, 2008-11-17, 2009-07-16, 2009-07-17, 2020-03-16). Las diferencias se concentran en días de volatilidad extrema (desfase de cierre ETF/índice); no se corrige nada.

### Comprobación de unidades de los rendimientos del Tesoro (se esperan % entre -1 y 20)

- FVX: mín 0.195, máx 16.27, filas fuera de rango 0
- TYX: mín 0.937, máx 15.21, filas fuera de rango 0
- IRX: mín -0.105, máx 17.14, filas fuera de rango 0
- TNX: mín 0.499, máx 15.84, filas fuera de rango 0

## 6. Macro (FRED/ALFRED), EPU, FOMC, posicionamiento e índices internacionales

- CPIAUCSL: status=ok, mode=alfred_first_release, rows=651, first_publication=1972-08-22, last_publication=2026-11-10
- UNRATE: status=ok, mode=alfred_first_release, rows=800, first_publication=1960-04-12, last_publication=2026-12-04
- PAYEMS: status=ok, mode=alfred_first_release, rows=859, first_publication=1955-06-07, last_publication=2026-12-04
- INDPRO: status=ok, mode=alfred_first_release, rows=922, first_publication=1950-03-01, last_publication=2026-11-17
- ICSA: status=ok, mode=alfred_first_release, rows=914, first_publication=2009-06-04, last_publication=2026-12-03
- NFCI: status=ok, mode=alfred_first_release, rows=811, first_publication=2011-06-02, last_publication=2026-12-09
- BAA10Y: status=ok, mode=latest, rows=10233, lag_sessions=1
- T10YIE: status=ok, mode=latest, rows=5988, lag_sessions=1
- DFF: status=ok, mode=latest, rows=26459, lag_sessions=1
- BAA: status=ok, mode=latest_monthly, rows=1295, lag=fin de mes + 7 días
- AAA: status=ok, mode=latest_monthly, rows=1295, lag=fin de mes + 7 días
- M2SL: status=ok, mode=alfred_first_release, rows=562, first_publication=1980-02-15, last_publication=2026-11-24
- PERMIT: status=ok, mode=alfred_first_release, rows=327, first_publication=1999-09-17, last_publication=2026-11-18
- UMCSENT: status=ok, mode=alfred_first_release, rows=339, first_publication=1998-08-28, last_publication=2026-10-23
- EPU: status=ok, rows=15318, last_date=2026-12-09, last_valid_date=2026-12-09, lag_sessions=1
- FOMC: status=ok, meetings=272, first=1994-02-04, last=2027-11-17
- COT: status=ok, reports=1946, first=1986-01-15, last=2026-12-01, lag=sesión siguiente a fecha + 3 días (viernes)
- MARGIN_DEBT: status=ok, months=358, first=1997-01-31, last=2026-10-31, lag=fin de mes + 50 días (conservador)
- Índices internacionales (solo experimento de panel; calendario propio, sin alinear): DAX 9850 filas desde 1987-12-30, FTSE 10848 filas desde 1984-01-03, N225 15224 filas desde 1965-01-05, CAC 9342 filas desde 1990-03-01, TSX 11914 filas desde 1979-06-29, ASX 8610 filas desde 1992-11-23, HSI 9858 filas desde 1986-12-31, SMI 9062 filas desde 1990-11-09, KS11 7384 filas desde 1996-12-11

## 7. Control de cambios en las fuentes

Eventos registrados en `data/raw/source_changes.jsonl`: **208**.
- 2026-12-10T12:18:00Z yahoo/HYG: value_revision (4942 filas 2007-04-11..2026-11-30)
- 2026-12-10T12:18:02Z yahoo/LQD: value_revision (6124 filas 2002-07-30..2026-11-30)
- 2026-12-10T12:18:04Z yahoo/IEF: value_revision (6124 filas 2002-07-30..2026-11-30)
- 2026-12-10T12:18:05Z yahoo/TIP: value_revision (5782 filas 2003-12-05..2026-11-30)
- 2026-12-10T12:18:09Z yahoo/XLF: value_revision (1 filas 2026-12-08..2026-12-08)
- 2026-12-10T12:18:24Z yahoo/TLT: value_revision (6125 filas 2002-07-30..2026-12-08)
- 2026-12-10T12:18:29Z yahoo/DAX: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:18:31Z yahoo/FTSE: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:18:32Z yahoo/N225: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:18:33Z yahoo/CAC: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:18:35Z yahoo/ASX: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:18:37Z yahoo/HSI: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:18:38Z yahoo/SMI: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:18:39Z yahoo/KS11: value_revision (1 filas 2026-12-09..2026-12-09)
- 2026-12-10T12:22:33Z epu/EPU: value_revision (22 filas 2026-11-13..2026-12-08)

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
