# Sistema predictivo del S&P 500 (versión A)

Aplicación web **informativa y experimental** que estima, para 1, 5, 20 y 60 sesiones bursátiles, la
probabilidad de subida/bajada del S&P 500 y su retorno esperado, con un registro auditable de cada
predicción y una evaluación honesta frente a referencias simples.

> ⚠️ No constituye asesoramiento financiero, recomendación personalizada ni garantía de resultados.

## Resultado principal (medido, no esperado)

Con datos gratuitos diarios y validación walk-forward estricta (ajuste 2000-2009, selección 2010-2020,
test 2021-2026), **ningún modelo avanzado (XGBoost, LightGBM) supera de forma estadísticamente
convincente a las referencias simples** en ningún horizonte. Por eso los modelos en producción son
baselines: regresión logística/Ridge (h = 1) y frecuencia/media histórica (h = 5, 20, 60), con
confianza "Baja" en la app. Detalle: [`docs/MODEL_COMPARISON_REPORT.md`](docs/MODEL_COMPARISON_REPORT.md) y
[`docs/MODEL_CARD.md`](docs/MODEL_CARD.md).

| h | Tasa real de subidas (test) | Log loss seleccionado (test) | Mejor avanzado (test) | ¿Mejora significativa? |
|---:|---:|---:|---:|---|
| 1 | 53,3 % | 0,6904 (logística) | 0,6899 (LightGBM, p = 0,35) | No |
| 5 | 58,2 % | 0,6798 (frecuencia histórica) | 0,6792 (XGBoost, p = 0,61) | No |
| 20 | 65,3 % | 0,6471 (frecuencia histórica) | 0,6460 (LightGBM, p = 0,80) | No |
| 60 | 74,5 % | 0,5752 (frecuencia histórica) | 0,5816 (XGBoost, peor) | No |

## Instalación

Requisitos: Python 3.12 (probado en Windows 11).

```powershell
cd predictorSP500
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env    # opcional: añadir FRED_API_KEY para la familia macro
```

## Uso

| Paso | Comando |
|---|---|
| Todo desde cero (datos → experimentos → modelo → primera predicción) | `python -m scripts.bootstrap` |
| Descargar datos (incremental / completo) | `python -m scripts.run_ingestion [--mode full]` |
| Limpiar, validar y construir el dataset | `python -m scripts.build_dataset` |
| Experimentos (ajuste, ablación, backtest, informes) | `python -m scripts.run_experiments --stage all` |
| Entrenar y versionar producción | `python -m scripts.train_production` |
| Flujo diario (tras el cierre de NY) | `python -m scripts.run_daily` |
| Aplicación web | `python -m streamlit run app/streamlit_app.py` |
| API REST (opcional) | `python -m uvicorn src.api.main:app --port 8000` |
| Tests | `python -m pytest` (con red: `RUN_NETWORK_TESTS=1`) |

Desde la carpeta del proyecto y con el entorno activado (`.\.venv\Scripts\Activate.ps1`) o usando
`.\.venv\Scripts\python.exe`.

## Cómo funciona

1. **Ingesta** (Yahoo Finance, Cboe, Federal Reserve, EPU; FRED/ALFRED con clave): snapshots brutos
   inmutables con hash y manifiesto, actualización incremental, reintentos, control de cambios.
2. **Calidad**: validaciones automáticas (duplicados, calendario NYSE, sesión incompleta, OHLC, unidades,
   valores congelados, extremos marcados pero conservados) → [`DATA_QUALITY_REPORT`](docs/DATA_QUALITY_REPORT.md).
3. **Variables**: 84 variables sin información futura (verificado por tests de truncado) →
   [`FEATURES_DOCUMENTATION`](docs/FEATURES_DOCUMENTATION.md).
4. **Validación walk-forward** anual con purgado de h sesiones + embargo, calibración walk-forward,
   contrastes Diebold-Mariano/Clark-West y bootstrap por bloques.
5. **Selección** solo con validación; el test final no interviene en decisiones.
6. **Registro** SQLite de cada predicción antes de conocer el resultado; evaluación automática al vencer.
7. **Monitorización**: frescura, errores, anomalías, rango de validación, deriva y degradación; bloqueo de
   predicciones si los datos no son fiables.

## Documentación

| Documento | Contenido |
|---|---|
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Arquitectura, contratos de datos, decisiones |
| [DATA_SOURCES_RESEARCH](docs/DATA_SOURCES_RESEARCH.md) · [COMPARISON](docs/DATA_SOURCES_COMPARISON.md) · [SELECTION](docs/DATA_SOURCE_SELECTION.md) | Investigación, tabla comparativa y decisión de fuentes |
| [DATA_INGESTION_DOCUMENTATION](docs/DATA_INGESTION_DOCUMENTATION.md) | Pipeline de ingesta |
| [DATA_DICTIONARY](docs/DATA_DICTIONARY.md) | Convención de precios, zonas horarias, tablas |
| [DATA_QUALITY_REPORT](docs/DATA_QUALITY_REPORT.md) | Informe de calidad (generado) |
| [FEATURES_DOCUMENTATION](docs/FEATURES_DOCUMENTATION.md) | Catálogo de variables (generado) |
| [BASELINE_REPORT](docs/BASELINE_REPORT.md) | Baselines (generado) |
| [MODEL_COMPARISON_REPORT](docs/MODEL_COMPARISON_REPORT.md) | Comparación frente a baselines (generado) |
| [VALIDATION_REPORT](docs/VALIDATION_REPORT.md) | Diseño de validación, ajuste, ablación, calibración (generado) |
| [MODEL_CARD](docs/MODEL_CARD.md) | Ficha del modelo y resultados |
| [DEPLOYMENT](docs/DEPLOYMENT.md) · [MONITORING](docs/MONITORING.md) | Despliegue y monitorización |
| [LIMITATIONS](docs/LIMITATIONS.md) | Limitaciones |
| [PROJECT_STATUS](docs/PROJECT_STATUS.md) | Estado del proyecto y tareas pendientes |

## Licencias de datos

Los datos de Yahoo Finance y Cboe se usan solo para uso personal y **no se incluyen en el repositorio**
(`data/` está en `.gitignore`). Cada usuario los descarga con `scripts.bootstrap`.
