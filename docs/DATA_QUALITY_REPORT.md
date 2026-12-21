# DATA_QUALITY_REPORT

> Informe generado automáticamente por `python -m scripts.build_dataset` a partir de `reports/data_quality.json`. No editar a mano: se sobrescribe en cada ejecución.

- Generado (UTC): **2026-12-21T11:41:52Z**
- Última sesión cerrada según calendario NYSE: **2026-12-18**
- Versión de datos (hash del panel procesado): **`1f82c140c4bf`**
- Panel procesado: 19364 sesiones × 62 columnas (1950-01-03 → 2026-12-18)

## 1. Resumen por serie

| Serie | Proveedor | Filas último snapshot bruto | Duplicados en bruto | Filas consolidadas | Filas válidas | Eliminadas (motivo) | Rango |
|---|---|---:|---:|---:|---:|---|---|
| GSPC | yahoo | 13 | 0 | 19364 | 19364 | - | 1950-01-03 → 2026-12-18 |
| SPY | yahoo | 8531 | 0 | 8531 | 8531 | - | 1993-01-29 → 2026-12-18 |
| NDX | yahoo | 13 | 0 | 9310 | 9310 | - | 1990-01-02 → 2026-12-18 |
| RUT | yahoo | 13 | 0 | 9310 | 9310 | - | 1990-01-02 → 2026-12-18 |
| IRX | yahoo | 13 | 0 | 16727 | 16727 | - | 1960-01-04 → 2026-12-18 |
| FVX | yahoo | 13 | 0 | 16230 | 16230 | - | 1962-01-02 → 2026-12-18 |
| TNX | yahoo | 13 | 0 | 16230 | 16230 | - | 1962-01-02 → 2026-12-18 |
| TYX | yahoo | 13 | 0 | 12488 | 12488 | - | 1977-02-15 → 2026-12-18 |
| DXY | yahoo | 13 | 0 | 14211 | 14210 | incomplete_or_future_session=1 | 1971-01-04 → 2026-12-18 |
| GOLD | yahoo | 13 | 0 | 6603 | 6602 | incomplete_or_future_session=1 | 2000-08-30 → 2026-12-18 |
| OIL | yahoo | 13 | 0 | 6611 | 6609 | incomplete_or_future_session=1, missing_close=1 | 2000-08-23 → 2026-12-18 |
| COPPER | yahoo | 13 | 0 | 6607 | 6606 | incomplete_or_future_session=1 | 2000-08-30 → 2026-12-18 |
| HYG | yahoo | 4956 | 0 | 4956 | 4956 | - | 2007-04-11 → 2026-12-18 |
| LQD | yahoo | 6138 | 0 | 6138 | 6138 | - | 2002-07-30 → 2026-12-18 |
| IEF | yahoo | 6138 | 0 | 6138 | 6138 | - | 2002-07-30 → 2026-12-18 |
| TIP | yahoo | 13 | 0 | 5796 | 5796 | - | 2003-12-05 → 2026-12-18 |
| RSP | yahoo | 13 | 0 | 5948 | 5948 | - | 2003-05-01 → 2026-12-18 |
| XLK | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLF | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLE | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLV | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLY | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLP | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLI | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLB | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| XLU | yahoo | 13 | 0 | 7041 | 7041 | - | 1998-12-22 → 2026-12-18 |
| DJI | yahoo | 13 | 0 | 8804 | 8804 | - | 1992-01-02 → 2026-12-18 |
| DJT | yahoo | 13 | 0 | 8804 | 8804 | - | 1992-01-02 → 2026-12-18 |
| NYA | yahoo | 13 | 0 | 15343 | 15343 | - | 1965-12-31 → 2026-12-18 |
| TLT | yahoo | 6138 | 0 | 6138 | 6138 | - | 2002-07-30 → 2026-12-18 |
| EEM | yahoo | 13 | 0 | 5960 | 5960 | - | 2003-04-14 → 2026-12-18 |
| IVE | yahoo | 13 | 0 | 6681 | 6681 | - | 2000-05-26 → 2026-12-18 |
| IVW | yahoo | 13 | 0 | 6681 | 6681 | - | 2000-05-26 → 2026-12-18 |
| VIX | cboe | 9341 | 0 | 9341 | 9341 | - | 1990-01-02 → 2026-12-18 |
| SKEW | cboe | 9294 | 0 | 9294 | 9294 | - | 1990-01-02 → 2026-12-18 |
| VIX9D | cboe | 4014 | 0 | 4014 | 4014 | - | 2011-01-04 → 2026-12-18 |
| VIX3M | cboe | 4340 | 0 | 4340 | 4340 | - | 2009-09-18 → 2026-12-18 |
| VVIX | cboe | 5171 | 0 | 5171 | 5171 | - | 2006-03-06 → 2026-12-18 |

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

- **DXY**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-18): sesión en curso o fecha futura
- **GOLD**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-18): sesión en curso o fecha futura
- **GOLD**: 441 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-18): sesión en curso o fecha futura
- **OIL**: 2 filas con precio <= 0 puestas a NaN (no se puede usar logaritmo)
- **OIL**: 7 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas sin precio de cierre
- **COPPER**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-18): sesión en curso o fecha futura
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

- Retornos diarios de SPY (ajustado por dividendos) frente a ^GSPC: 8530 días comparados, correlación 0.98505, 36 días con diferencia > 1% (ejemplos: 2008-11-05, 2008-11-17, 2009-07-16, 2009-07-17, 2020-03-16). Las diferencias se concentran en días de volatilidad extrema (desfase de cierre ETF/índice); no se corrige nada.

### Comprobación de unidades de los rendimientos del Tesoro (se esperan % entre -1 y 20)

- TNX: mín 0.499, máx 15.84, filas fuera de rango 0
- FVX: mín 0.195, máx 16.27, filas fuera de rango 0
- IRX: mín -0.105, máx 17.14, filas fuera de rango 0
- TYX: mín 0.937, máx 15.21, filas fuera de rango 0

## 6. Macro (FRED/ALFRED), EPU, FOMC, posicionamiento e índices internacionales

- CPIAUCSL: status=ok, mode=alfred_first_release, rows=652, first_publication=1972-08-22, last_publication=2026-12-10
- UNRATE: status=ok, mode=alfred_first_release, rows=800, first_publication=1960-04-12, last_publication=2026-12-04
- PAYEMS: status=ok, mode=alfred_first_release, rows=859, first_publication=1955-06-07, last_publication=2026-12-04
- INDPRO: status=ok, mode=alfred_first_release, rows=923, first_publication=1950-03-01, last_publication=2026-12-16
- ICSA: status=ok, mode=alfred_first_release, rows=916, first_publication=2009-06-04, last_publication=2026-12-17
- NFCI: status=ok, mode=alfred_first_release, rows=812, first_publication=2011-06-02, last_publication=2026-12-16
- BAA10Y: status=ok, mode=latest, rows=10240, lag_sessions=1
- T10YIE: status=ok, mode=latest, rows=5995, lag_sessions=1
- DFF: status=ok, mode=latest, rows=26468, lag_sessions=1
- BAA: status=ok, mode=latest_monthly, rows=1295, lag=fin de mes + 7 días
- AAA: status=ok, mode=latest_monthly, rows=1295, lag=fin de mes + 7 días
- M2SL: status=ok, mode=alfred_first_release, rows=562, first_publication=1980-02-15, last_publication=2026-11-24
- PERMIT: status=ok, mode=alfred_first_release, rows=328, first_publication=1999-09-17, last_publication=2026-12-17
- UMCSENT: status=ok, mode=alfred_first_release, rows=340, first_publication=1998-08-28, last_publication=2026-11-20
- EPU: status=ok, rows=15329, last_date=2026-12-20, last_valid_date=2026-12-20, lag_sessions=1
- FOMC: status=ok, meetings=272, first=1994-02-04, last=2027-11-17
- COT: status=ok, reports=1949, first=1986-01-15, last=2026-12-16, lag=sesión siguiente a fecha + 3 días (viernes)
- MARGIN_DEBT: status=ok, months=359, first=1997-01-31, last=2026-11-30, lag=fin de mes + 50 días (conservador)
- Índices internacionales (solo experimento de panel; calendario propio, sin alinear): DAX 9857 filas desde 1987-12-30, FTSE 10855 filas desde 1984-01-03, N225 15231 filas desde 1965-01-05, CAC 9349 filas desde 1990-03-01, TSX 11921 filas desde 1979-06-29, ASX 8617 filas desde 1992-11-23, HSI 9865 filas desde 1986-12-31, SMI 9069 filas desde 1990-11-09, KS11 7391 filas desde 1996-12-11

## 7. Control de cambios en las fuentes

Eventos registrados en `data/raw/source_changes.jsonl`: **388**.
- 2026-12-21T11:37:25Z yahoo/IEF: value_revision (6137 filas 2002-07-30..2026-12-17)
- 2026-12-21T11:37:29Z yahoo/XLK: value_revision (1 filas 2026-12-17..2026-12-17)
- 2026-12-21T11:37:30Z yahoo/XLF: value_revision (1 filas 2026-12-17..2026-12-17)
- 2026-12-21T11:37:39Z yahoo/XLU: value_revision (1 filas 2026-12-17..2026-12-17)
- 2026-12-21T11:37:44Z yahoo/TLT: value_revision (6137 filas 2002-07-30..2026-12-17)
- 2026-12-21T11:37:45Z yahoo/EEM: value_revision (1 filas 2026-12-17..2026-12-17)
- 2026-12-21T11:37:49Z yahoo/DAX: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:37:50Z yahoo/FTSE: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:37:52Z yahoo/N225: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:37:55Z yahoo/CAC: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:37:57Z yahoo/ASX: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:37:59Z yahoo/HSI: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:38:00Z yahoo/SMI: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:38:01Z yahoo/KS11: value_revision (1 filas 2026-12-18..2026-12-18)
- 2026-12-21T11:40:36Z epu/EPU: value_revision (28 filas 2026-11-19..2026-12-17)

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
