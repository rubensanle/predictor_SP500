# DATA_DICTIONARY

## 1. Convención de precios (única)

- **Precio de referencia = cierre oficial del índice S&P 500 (^GSPC)**, retorno de precio (sin dividendos),
  en puntos. Se usa igual en entrenamiento, evaluación y presentación.
- Diferencias con SPY (no se mezclan): SPY es un ETF que cotiza ≈ 1/10 del índice, reparte dividendos
  (su `adj_close` incluye ~1,5-2 % anual que ^GSPC no tiene), tiene comisión (0,0945 %) y puede desviarse del
  índice al cierre en días extremos. En este sistema SPY solo aporta **volumen**.
- Los retornos a 60 sesiones de ^GSPC infravaloran el retorno total (con dividendos) en ~0,4 puntos.

## 2. Fechas y zonas horarias

- Todas las fechas son **días de negociación en Nueva York, sin hora** (índice `date`).
- Sesión completa = cierre de NYSE (16:00 ET, 13:00 en cierres anticipados) + 45 minutos de margen; las barras
  de la sesión en curso se eliminan.
- Horas de cierre de las series auxiliares: VIX 16:15 ET; bonos (Cboe) ~15:00 ET; futuros de oro 13:30 ET y
  WTI 14:30 ET; DXY (ICE) ~17:00 ET. Todas están disponibles antes de que el flujo diario genere la predicción
  (≥ 17:30-18:30 ET). La predicción usa información conocida en ese momento; el objetivo se mide de cierre a
  cierre del índice.
- Macro: disponible desde la sesión **siguiente** a su primera publicación (ALFRED `realtime_start`).
  EPU y series diarias de FRED: retraso de 1 sesión.

## 3. Tablas

### 3.1 `data/raw/manifest.jsonl`
`downloaded_at_utc, provider, series_id, file, bytes, sha256, url (sin secretos), rows, status, mode, error`.

### 3.2 `data/interim/<proveedor>/<serie>.parquet`
- Yahoo: `open, high, low, close, adj_close, volume` (moneda/puntos del activo; rendimientos del Tesoro en %).
- Cboe: `close` (+ `open, high, low` cuando existen), puntos de índice.
- FRED ALFRED: `value`, `realtime_start` (fecha de primera publicación). FRED latest: `value`.
- EPU: `epu` (índice). FOMC: `scheduled_meeting = 1` en la fecha del comunicado.

### 3.3 `data/processed/market_panel.parquet`
Columnas `<SERIE>_<campo>` alineadas a las sesiones de ^GSPC (relleno hacia delante ≤ 5 sesiones):
`GSPC_open/high/low/close/volume`, `SPY_close/adj_close/volume`, `NDX_close`, `RUT_close`, `IRX/FVX/TNX/TYX_close`
(%), `DXY_close`, `GOLD/OIL/COPPER_close` (USD), `<ETF>_close/adj_close` para HYG, LQD, IEF, TIP, RSP y 9 sectores,
`VIX/SKEW/VIX9D/VIX3M/VVIX_close`.

### 3.4 `data/processed/dataset.parquet`
- 84 variables (catálogo completo con fuente, definición, ventana, disponibilidad y ausentes:
  `FEATURES_DOCUMENTATION.md`).
- Objetivos por horizonte h ∈ {1, 5, 20, 60}: `ret_h` = R(t,h) (fracción), `up_h` ∈ {0, 1} (NaN si no
  vencido), `end_date_h` = fecha de la sesión t+h.
- `close` = cierre de ^GSPC en t (precio de referencia).

### 3.4 bis Objetivos de riesgo (`src/models/risk.py`, calculados al vuelo)
`vol_fut_h` = sqrt(media de r² en t+1..t+h)·sqrt(252) (h=1: |r|·sqrt(252)); `logvol_h` = log(max(vol, 0,01));
`crash_h` = 1 si R(t,h) < umbral. Predictores transformados: `log_rv_5/20/60`, `log_vix`.
Backtest de riesgo: `data/processed/backtest/risk_oos.parquet` (date, horizon, target ∈ {vol, crash, range}, model,
pred | q_lo/q_hi, y, end_date, fold).

### 3.5 `data/processed/backtest/oos_predictions.parquet`
Formato largo: `date, horizon, task (clf|reg), model, pred` (P(subida) o retorno), `pred_none/pred_sigmoid/
pred_isotonic` (solo clf), `y` (objetivo real), `end_date`, `fold` (año), `train_end`, `n_train`.

### 3.6 `data/predictions/predictions.db` — tabla `predictions`

| Columna | Descripción |
|---|---|
| id | Identificador |
| created_at_utc | Momento de cálculo (UTC) |
| as_of_date | Sesión cuyo cierre se usa (t) |
| horizon | 1, 5, 20 o 60 |
| target_date | Sesión t+h según el calendario NYSE |
| reference_price | Cierre de ^GSPC en t |
| prob_up / prob_down | P(R > 0) y 1 − P(R > 0) |
| expected_return | E[R(t,h)] (fracción) |
| return_low / return_high | Rango empírico del 80 % (cuantiles 10-90 % de residuos del test) |
| clf_model, calibration, reg_model | Modelos usados |
| model_version, data_version, dataset_version, training_end | Trazabilidad |
| confidence_level | Alta / Moderada / Baja |
| status | pending · evaluated · invalid |
| invalid_reason | Motivo si los datos no eran fiables o falló el cálculo |
| realized_date, realized_price, realized_return, direction_correct, evaluated_at_utc | Resultado al vencer |
| top_factors | JSON `{selected: [...], challenger: [...]}` |
| warnings | Avisos de monitorización en el momento de la predicción |
| challenger_model, challenger_prob_up, challenger_expected_return | Modelo experimental no seleccionado |
| vol_forecast | Volatilidad esperada anualizada en t+1..t+h (bloque A) |
| crash_prob, crash_threshold | Probabilidad de R(t,h) < umbral y umbral usado (−2 / −3 / −5 / −10 %) |
| range_method | `vol_scaled` (rango condicionado a la volatilidad) o `uncond` (cuantiles históricos); define `return_low/high` |
| risk_confidence | JSON con la confianza de volatilidad, caída y rango |
| realized_vol, in_range, crash_occurred | Al vencer: volatilidad realizada, si el retorno cayó en el rango, si hubo caída fuerte |

Restricción `UNIQUE(as_of_date, horizon, model_version)`: re-ejecutar el flujo no duplica predicciones.
Dirección predicha = "sube" si `prob_up > 0,5`; acierto si coincide con `realized_return > 0`.

### 3.7 Informes JSON
- `reports/data_quality.json`: diagnóstico por serie, alineación, comprobaciones cruzadas.
- `reports/feature_catalog.json`: metadatos de variables y estadísticas de objetivos.
- `reports/experiments/{tuning,ablation,final_models,comparison_answers}.json`.
- `reports/metrics_summary.json`: consumido por la app.
- `reports/monitoring/health.json`, `health_history.jsonl`, `runs.jsonl`.
