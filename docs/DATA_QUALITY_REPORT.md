# DATA_QUALITY_REPORT

> Informe generado automáticamente por `python -m scripts.build_dataset` a partir de `reports/data_quality.json`. No editar a mano: se sobrescribe en cada ejecución.

- Generado (UTC): **2026-12-23T10:36:20Z**
- Última sesión cerrada según calendario NYSE: **2026-12-22**
- Versión de datos (hash del panel procesado): **`3797b7bcd330`**
- Panel procesado: 19366 sesiones × 62 columnas (1950-01-03 → 2026-12-22)

## 1. Resumen por serie

| Serie | Proveedor | Filas último snapshot bruto | Duplicados en bruto | Filas consolidadas | Filas válidas | Eliminadas (motivo) | Rango |
|---|---|---:|---:|---:|---:|---|---|
| GSPC | yahoo | 12 | 0 | 19366 | 19366 | - | 1950-01-03 → 2026-12-22 |
| SPY | yahoo | 12 | 0 | 8533 | 8533 | - | 1993-01-29 → 2026-12-22 |
| NDX | yahoo | 12 | 0 | 9312 | 9312 | - | 1990-01-02 → 2026-12-22 |
| RUT | yahoo | 12 | 0 | 9312 | 9312 | - | 1990-01-02 → 2026-12-22 |
| IRX | yahoo | 11 | 0 | 16728 | 16728 | - | 1960-01-04 → 2026-12-21 |
| FVX | yahoo | 11 | 0 | 16231 | 16231 | - | 1962-01-02 → 2026-12-21 |
| TNX | yahoo | 11 | 0 | 16231 | 16231 | - | 1962-01-02 → 2026-12-21 |
| TYX | yahoo | 11 | 0 | 12489 | 12489 | - | 1977-02-15 → 2026-12-21 |
| DXY | yahoo | 12 | 0 | 14213 | 14212 | incomplete_or_future_session=1 | 1971-01-04 → 2026-12-22 |
| GOLD | yahoo | 13 | 0 | 6605 | 6604 | incomplete_or_future_session=1 | 2000-08-30 → 2026-12-22 |
| OIL | yahoo | 13 | 0 | 6613 | 6611 | incomplete_or_future_session=1, missing_close=1 | 2000-08-23 → 2026-12-22 |
| COPPER | yahoo | 13 | 0 | 6609 | 6608 | incomplete_or_future_session=1 | 2000-08-30 → 2026-12-22 |
| HYG | yahoo | 12 | 0 | 4958 | 4958 | - | 2007-04-11 → 2026-12-22 |
| LQD | yahoo | 12 | 0 | 6140 | 6140 | - | 2002-07-30 → 2026-12-22 |
| IEF | yahoo | 12 | 0 | 6140 | 6140 | - | 2002-07-30 → 2026-12-22 |
| TIP | yahoo | 12 | 0 | 5798 | 5798 | - | 2003-12-05 → 2026-12-22 |
| RSP | yahoo | 12 | 0 | 5950 | 5950 | - | 2003-05-01 → 2026-12-22 |
| XLK | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLF | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLE | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLV | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLY | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLP | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLI | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLB | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| XLU | yahoo | 12 | 0 | 7043 | 7043 | - | 1998-12-22 → 2026-12-22 |
| DJI | yahoo | 12 | 0 | 8806 | 8806 | - | 1992-01-02 → 2026-12-22 |
| DJT | yahoo | 12 | 0 | 8806 | 8806 | - | 1992-01-02 → 2026-12-22 |
| NYA | yahoo | 11 | 0 | 15344 | 15344 | - | 1965-12-31 → 2026-12-21 |
| TLT | yahoo | 12 | 0 | 6140 | 6140 | - | 2002-07-30 → 2026-12-22 |
| EEM | yahoo | 12 | 0 | 5962 | 5962 | - | 2003-04-14 → 2026-12-22 |
| IVE | yahoo | 12 | 0 | 6683 | 6683 | - | 2000-05-26 → 2026-12-22 |
| IVW | yahoo | 12 | 0 | 6683 | 6683 | - | 2000-05-26 → 2026-12-22 |
| VIX | cboe | 9343 | 0 | 9343 | 9343 | - | 1990-01-02 → 2026-12-22 |
| SKEW | cboe | 9296 | 0 | 9296 | 9296 | - | 1990-01-02 → 2026-12-22 |
| VIX9D | cboe | 4016 | 0 | 4016 | 4016 | - | 2011-01-04 → 2026-12-22 |
| VIX3M | cboe | 4342 | 0 | 4342 | 4342 | - | 2009-09-18 → 2026-12-22 |
| VVIX | cboe | 5173 | 0 | 5173 | 5173 | - | 2006-03-06 → 2026-12-22 |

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

- **DXY**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-22): sesión en curso o fecha futura
- **GOLD**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-22): sesión en curso o fecha futura
- **GOLD**: 441 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-22): sesión en curso o fecha futura
- **OIL**: 2 filas con precio <= 0 puestas a NaN (no se puede usar logaritmo)
- **OIL**: 7 filas con OHLC inconsistente: high/low puestos a NaN
- **OIL**: Eliminadas 1 filas sin precio de cierre
- **COPPER**: Eliminadas 1 filas posteriores a la última sesión cerrada (2026-12-22): sesión en curso o fecha futura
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
| IRX_close | 0 | 127 | 0 |
| FVX_close | 0 | 122 | 0 |
| TNX_close | 0 | 122 | 0 |
| TYX_close | 0 | 77 | 0 |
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
| NYA_close | 0 | 2 | 0 |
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

- Retornos diarios de SPY (ajustado por dividendos) frente a ^GSPC: 8532 días comparados, correlación 0.98505, 36 días con diferencia > 1% (ejemplos: 2008-11-05, 2008-11-17, 2009-07-16, 2009-07-17, 2020-03-16). Las diferencias se concentran en días de volatilidad extrema (desfase de cierre ETF/índice); no se corrige nada.

### Comprobación de unidades de los rendimientos del Tesoro (se esperan % entre -1 y 20)

- IRX: mín -0.105, máx 17.14, filas fuera de rango 0
- TYX: mín 0.937, máx 15.21, filas fuera de rango 0
- TNX: mín 0.499, máx 15.84, filas fuera de rango 0
- FVX: mín 0.195, máx 16.27, filas fuera de rango 0

## 6. Macro (FRED/ALFRED), EPU, FOMC, posicionamiento e índices internacionales

- CPIAUCSL: status=ok, mode=alfred_first_release, rows=652, first_publication=1972-08-22, last_publication=2026-12-10
- UNRATE: status=ok, mode=alfred_first_release, rows=800, first_publication=1960-04-12, last_publication=2026-12-04
- PAYEMS: status=ok, mode=alfred_first_release, rows=859, first_publication=1955-06-07, last_publication=2026-12-04
- INDPRO: status=ok, mode=alfred_first_release, rows=923, first_publication=1950-03-01, last_publication=2026-12-16
- ICSA: status=ok, mode=alfred_first_release, rows=916, first_publication=2009-06-04, last_publication=2026-12-17
- NFCI: status=ok, mode=alfred_first_release, rows=812, first_publication=2011-06-02, last_publication=2026-12-16
- BAA10Y: status=ok, mode=latest, rows=10242, lag_sessions=1
- T10YIE: status=ok, mode=latest, rows=5997, lag_sessions=1
- DFF: status=ok, mode=latest, rows=26472, lag_sessions=1
- BAA: status=ok, mode=latest_monthly, rows=1295, lag=fin de mes + 7 días
- AAA: status=ok, mode=latest_monthly, rows=1295, lag=fin de mes + 7 días
- M2SL: status=ok, mode=alfred_first_release, rows=563, first_publication=1980-02-15, last_publication=2026-12-22
- PERMIT: status=ok, mode=alfred_first_release, rows=328, first_publication=1999-09-17, last_publication=2026-12-17
- UMCSENT: status=ok, mode=alfred_first_release, rows=340, first_publication=1998-08-28, last_publication=2026-11-20
- EPU: status=ok, rows=15331, last_date=2026-12-22, last_valid_date=2026-12-22, lag_sessions=1
- FOMC: status=ok, meetings=272, first=1994-02-04, last=2027-11-17
- COT: status=ok, reports=1949, first=1986-01-15, last=2026-12-16, lag=sesión siguiente a fecha + 3 días (viernes)
- MARGIN_DEBT: status=ok, months=359, first=1997-01-31, last=2026-11-30, lag=fin de mes + 50 días (conservador)
- Índices internacionales (solo experimento de panel; calendario propio, sin alinear): DAX 9859 filas desde 1987-12-30, FTSE 10857 filas desde 1984-01-03, N225 15233 filas desde 1965-01-05, CAC 9351 filas desde 1990-03-01, TSX 11923 filas desde 1979-06-29, ASX 8619 filas desde 1992-11-23, HSI 9867 filas desde 1986-12-31, SMI 9071 filas desde 1990-11-09, KS11 7393 filas desde 1996-12-11

## 7. Control de cambios en las fuentes

Eventos registrados en `data/raw/source_changes.jsonl`: **430**.
- 2026-12-22T12:01:34Z yahoo/DXY: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-22T12:01:35Z yahoo/GOLD: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-22T12:01:36Z yahoo/OIL: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-22T12:01:38Z yahoo/COPPER: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-22T12:02:07Z yahoo/DAX: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-22T12:02:09Z yahoo/FTSE: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-22T12:02:11Z yahoo/CAC: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-22T12:02:18Z yahoo/SMI: value_revision (1 filas 2026-12-22..2026-12-22)
- 2026-12-23T10:30:28Z yahoo/SPY: value_revision (1 filas 2026-12-21..2026-12-21)
- 2026-12-23T10:30:38Z yahoo/GOLD: value_revision (2 filas 2026-12-21..2026-12-22)
- 2026-12-23T10:30:39Z yahoo/OIL: value_revision (2 filas 2026-12-21..2026-12-22)
- 2026-12-23T10:30:41Z yahoo/COPPER: value_revision (2 filas 2026-12-21..2026-12-22)
- 2026-12-23T10:30:57Z yahoo/XLP: value_revision (1 filas 2026-12-21..2026-12-21)
- 2026-12-23T10:31:07Z yahoo/TLT: value_revision (1 filas 2026-12-21..2026-12-21)
- 2026-12-23T10:34:13Z epu/EPU: value_revision (18 filas 2026-11-25..2026-12-21)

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
