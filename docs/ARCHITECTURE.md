# ARCHITECTURE

## 1. Principios

- Módulos independientes con contratos de datos estables (Parquet/SQLite/JSON) para que la versión B
  (asistente con escenarios y riesgo) sea una ampliación, no una reconstrucción.
- La interfaz consume un **formato de predicción estable**: cambiar XGBoost por otro algoritmo no la afecta.
- Separación estricta: datos brutos / intermedios / procesados; experimentos / validación / test final.
- Todo reproducible desde la configuración (`configs/*.yaml`) y semillas fijas.

## 2. Flujo

```
                ┌──────────────────── configs/ (config.yaml, sources.yaml, models.yaml) ───────────────────┐
                ▼                                                                                            │
 Yahoo · Cboe · FRED/ALFRED · EPU · Fed ──► src/ingestion ──► data/raw (inmutable) + manifest                │
                                                    └──────► data/interim (consolidado, revisiones)         │
                                                                 │                                          │
                                         src/preprocessing ◄─────┘  validaciones + alineación NYSE          │
                                                    └──────► data/processed/market_panel, macro_pit, epu, fomc
                                                                 │                                          │
                          src/features + src/targets ◄───────────┘                                          │
                                                    └──────► data/processed/dataset.parquet (+ catálogo)    │
                                                                 │                                          │
   src/validation (walk-forward, purga/embargo) ◄────────────────┤                                          │
   src/baselines · src/models (factory, experiments) ────────────┤ tune → ablation → final → report         │
   src/calibration · src/evaluation (métricas, DM, CW, bootstrap) ──► reports/ + docs/*_REPORT.md           │
                                                                 │                                          │
   src/models/production (versionado) ──► models/<versión>/ + registry.json + production.json              │
                                                                 │                                          │
   src/monitoring/health ──► reports/monitoring/health.json ─────┤                                          │
   src/inference/predict ──► data/predictions/predictions.db (registro auditable) ◄── update_matured        │
                                                                 │                                          │
   src/inference/service (solo lectura) ──► app/streamlit_app.py (UI)  y  src/api/main.py (FastAPI)          │
```

## 3. Estructura del repositorio

| Ruta | Responsabilidad |
|---|---|
| `configs/` | Parámetros: periodos, horizontes, fuentes, rejillas, umbrales |
| `src/utils/` | Configuración, logs sin secretos, E/S atómica y hashes, calendario NYSE |
| `src/ingestion/` | Un módulo por proveedor (Yahoo, Cboe, FRED/ALFRED, CFTC, FINRA, EPU, FOMC); almacén bruto inmutable; consolidación con control de cambios |
| `src/preprocessing/` | Validaciones de calidad, limpieza, alineación, macro point-in-time, informe de calidad |
| `src/targets/` | Definición de R(t,h) y clases (convención de cero) |
| `src/features/` | Cálculo de variables y catálogo con metadatos |
| `src/baselines/` | Cero, media histórica expansiva, Ridge, logística |
| `src/models/` | Fábrica con interfaz única, experimentos reproducibles (`experiments.py`), bloque B (`blockb.py`: combinación, contracción, parsimonioso, historia larga, panel), bloque A (`risk.py`: volatilidad, rango, caída fuerte), producción y versionado |
| `src/validation/` | Pliegues anuales, purgado/embargo, motor walk-forward |
| `src/calibration/` | Platt e isotónica walk-forward |
| `src/evaluation/` | Métricas, contrastes, regímenes, selección e informes |
| `src/explainability/` | SHAP / contribuciones lineales, importancia global y local |
| `src/inference/` | Predicción, registro SQLite, capa de servicio de solo lectura |
| `src/monitoring/` | Frescura, ingesta, anomalías, rango de validación, deriva, degradación |
| `src/api/` | API REST de solo lectura |
| `app/` | Aplicación Streamlit |
| `scripts/` | CLIs: ingesta, dataset, experimentos, producción, flujo diario, bootstrap |
| `tests/` | Unitarios e integración |
| `docs/` | Documentación (parte generada automáticamente) |
| `notebooks/` | Reservado para exploración; ninguna lógica del sistema depende de notebooks |

## 4. Contratos de datos

| Artefacto | Esquema |
|---|---|
| `data/processed/market_panel.parquet` | índice `date` (sesiones ^GSPC); columnas `<SERIE>_<campo>` |
| `data/processed/dataset.parquet` | índice `date`; 84 variables + `ret_h`, `up_h`, `end_date_h` (h ∈ {1,5,20,60}) + `close` |
| `data/processed/backtest/oos_predictions.parquet` | formato largo: date, horizon, task, model, pred, pred_{none,sigmoid,isotonic}, y, end_date, fold, train_end, n_train |
| `data/predictions/predictions.db` | tabla `predictions` (ver `src/inference/registry.py`) |
| `reports/metrics_summary.json` | selección, métricas por ventana, regímenes, fiabilidad, confianza |
| `models/<versión>/h<h>.joblib` | dict: clf, reg, calibrator, calibration, challenger |

## 5. Decisiones técnicas

| Decisión | Alternativas | Motivo |
|---|---|---|
| ^GSPC como precio único | SPY ajustado | Es "el S&P 500" para el usuario; historia más larga; SPY solo para volumen |
| Parquet + SQLite | PostgreSQL | Suficiente para un MVP personal; sin servidor. PostgreSQL si hay varios usuarios |
| Reentrenamiento anual | Mensual | Coste bajo y suficiente para validar; 27 pliegues 2000-2026 |
| Purgado h + embargo 5 | Sin purga | Objetivos solapados a 5-60 sesiones |
| Selección con significación | Mínimo estricto | Evita elegir complejidad por ruido |
| Streamlit lee del servicio, no de la API | Streamlit → API | Funciona en Streamlit Cloud sin backend; la API queda para la versión B |
| `exchange_calendars` | `pandas_market_calendars` | Sesiones, cierres anticipados y horas de cierre en UTC |
| Python 3.12 + venv con paquetes del sistema | Entorno limpio | Reutiliza las librerías ya instaladas; versiones fijadas en `requirements.txt` |
