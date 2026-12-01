# Sistema predictivo del S&P 500 (versión A)

**App en vivo:** <https://predictor-sp500.streamlit.app> · actualización diaria automática (lunes a viernes, 09:00 de Madrid)

Aplicación web **informativa y experimental** que estima, para 1, 5, 20 y 60 sesiones bursátiles, la
probabilidad de subida/bajada del S&P 500, su retorno esperado y su **riesgo** (volatilidad esperada, rango
probable del 80 % y probabilidad de caída fuerte), con un registro auditable de cada predicción y una
evaluación honesta frente a referencias simples.

> ⚠️ No constituye asesoramiento financiero, recomendación personalizada ni garantía de resultados.

## Resultados principales (medidos, no esperados)

Protocolo: walk-forward anual, ajuste 2000-2009, selección 2010-2020, test 2021-2026.
Detalle en [`docs/IMPROVEMENT_EXPERIMENTS.md`](docs/IMPROVEMENT_EXPERIMENTS.md).

1. **Dirección a 1 sesión: supera al baseline.** Usa la sesión asiática posterior al cierre de Nueva York
   (*nowcast* emitido antes de la apertura). Frente a la frecuencia histórica mejora el log loss un 1,45 % en
   validación y un 1,20 % en test (p = 0,024), con AUC de 0,58 y un acierto del 57,9 % frente a un 53,4 % de
   subidas. Confianza **Moderada**.
2. **Dirección a 5-60 sesiones: sin ventaja demostrada.** Se probaron GBM, combinación, *stacking*, contracción,
   el modelo parsimonioso, la historia desde 1953, el panel de 9 índices, la macro point-in-time, el COT, el margen,
   el sentimiento AAII y las previsiones Livingston, todo con corrección por comparaciones múltiples. Confianza **Baja**.
3. **Riesgo: predecible y fiable.** Volatilidad, rango del 80 % y caídas fuertes mejoran con claridad y de forma
   significativa a sus referencias, en validación y en test. Confianza **Alta** en 8 de 12 salidas.

| h | Dirección: log loss en test (seleccionado / frecuencia histórica) | Volatilidad: R² en test frente a la referencia | Caída fuerte: AUC en test | Rango 80 %: cobertura en test |
|---:|---|---:|---:|---:|
| 1 | **0,6827 / 0,6910** (p = 0,024) | +0,11 | 0,78 | 81 % |
| 5 | 0,6797 / 0,6797 | +0,37 | 0,73 | 80 % |
| 20 | 0,6492 / 0,6473 (peor en test) | +0,41 | no seleccionado | 79 % |
| 60 | 0,5757 / 0,5757 | no seleccionado | no seleccionado | 79 % |

## Instalación

Requisitos: Python 3.12 (probado en Windows 11).

```powershell
cd predictorSP500
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env    # añadir FRED_API_KEY (gratuita) para la macro point-in-time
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

1. **Ingesta** (Yahoo Finance, Cboe, FRED/ALFRED, CFTC COT, FINRA, Federal Reserve, EPU): snapshots brutos
   inmutables con hash y manifiesto, actualización incremental, reintentos, control de cambios.
2. **Calidad**: validaciones automáticas (duplicados, calendario NYSE, sesión incompleta, OHLC, unidades,
   valores congelados, extremos marcados pero conservados) → [`DATA_QUALITY_REPORT`](docs/DATA_QUALITY_REPORT.md).
3. **Variables**: 89 variables sin información futura (verificado por tests de truncado) →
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
| [IMPROVEMENT_EXPERIMENTS](docs/IMPROVEMENT_EXPERIMENTS.md) | Bloques A (riesgo) y B (dirección): opciones y decisión |
| [RISK_REPORT](docs/RISK_REPORT.md) | Resultados detallados del bloque A (generado) |
| [DEPLOYMENT](docs/DEPLOYMENT.md) · [MONITORING](docs/MONITORING.md) | Despliegue y monitorización |
| [LIMITATIONS](docs/LIMITATIONS.md) | Limitaciones |
| [PROJECT_STATUS](docs/PROJECT_STATUS.md) | Estado del proyecto y tareas pendientes |

## Licencias de datos

Los datos de Yahoo Finance y Cboe se usan solo para uso personal y **no se incluyen en el repositorio**
(`data/` está en `.gitignore`). Cada usuario los descarga con `scripts.bootstrap`.
