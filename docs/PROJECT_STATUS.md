# PROJECT_STATUS

Registro del estado del proyecto por fases (actualizado el 1-dic-2026).

| Fase | Estado | Evidencia |
|---|---|---|
| A. Arquitectura y repositorio | Hecho | `docs/ARCHITECTURE.md`, estructura `src/` modular |
| B. Investigación, selección, ingesta, limpieza, almacenamiento | Hecho (macro pendiente de clave) | `docs/DATA_SOURCES_*.md`, `docs/DATA_INGESTION_DOCUMENTATION.md`, `docs/DATA_QUALITY_REPORT.md` |
| C. Targets y features | Hecho | `src/targets`, `src/features`, `docs/FEATURES_DOCUMENTATION.md`, tests de leakage |
| D. Baselines | Hecho | `docs/BASELINE_REPORT.md` |
| E. Modelos avanzados | Hecho | XGBoost/LightGBM clf+reg por horizonte, ajuste en 2000-2009 |
| F. Walk-forward y calibración | Hecho | `docs/VALIDATION_REPORT.md` |
| G. Comparación y selección | Hecho | `docs/MODEL_COMPARISON_REPORT.md`, `models/selection.json` |
| H. Registro histórico y explicabilidad | Hecho | `data/predictions/predictions.db`, SHAP/contribuciones lineales |
| I. Aplicación web | Hecho y verificada en navegador (escritorio y móvil) | `app/streamlit_app.py` |
| J. Automatización, tests, monitorización | Hecho | `scripts/run_daily.py`, 60 tests (59 sin red + 1 con descarga real, todos en verde), `docs/MONITORING.md` |
| K. Despliegue y documentación | Preparado (no desplegado públicamente) | `Dockerfile`, `docker-compose.yml`, `.github/workflows`, `docs/DEPLOYMENT.md` |

## Pendiente (requiere acción o decisión del usuario)

1. **FRED_API_KEY** (gratuita): para ingerir y evaluar la familia macro point-in-time (ver
   `DATA_SOURCE_SELECTION.md` §4). El conector está implementado y probado con datos de prueba, no contra la API real.
2. **Despliegue**: elegir entre local programado, Docker en VM o Streamlit Cloud + GitHub Actions
   (`DEPLOYMENT.md`). Requiere cuentas del usuario; no se ha publicado nada.
3. **Programar el flujo diario**: `scripts/register_windows_task.ps1` (no se ha registrado la tarea).
4. **Experimentos premium** (opciones SPX, breadth sin sesgo): solo con autorización y presupuesto.

## Pendiente técnico (mejoras posibles, no bloqueantes)

- Reajustar hiperparámetros con el conjunto `core` (hoy se reutilizan los ajustados con `extended`).
- Probar `Dockerfile`/`docker-compose.yml` en una máquina con Docker y el workflow en GitHub.
- Repetir la ablación anualmente o al añadir fuentes; reevaluar con más datos en vivo.
- Medir la degradación en vivo cuando haya ≥ 30 predicciones evaluadas por horizonte.

## Registro de decisiones relevantes

| Fecha | Decisión | Motivo |
|---|---|---|
| 2026-12-01 | ^GSPC como única convención de precio | Claridad para el usuario e historia larga |
| 2026-12-01 | Retorno exactamente 0 → clase "no sube" | P(subida) + P(bajada) = 100 % sin tercera clase |
| 2026-12-01 | Regla de parsimonia en ablación (0,25 %) | Las diferencias entre conjuntos eran de ruido (≤ 0,23 %) |
| 2026-12-01 | Selección con significación (DM p < 0,10) | Evitar complejidad no justificada |
| 2026-12-01 | Sin calibración en producción | La calibración walk-forward empeora la validación (no estacionariedad) |
| 2026-12-01 | EPU: rachas ≥ 5 valores iguales → NaN | Datos congelados detectados en nov-2026 |
| 2026-12-01 | Deriva relativa a su propia historia | El PSI fijo daba avisos permanentes |
| 2026-12-01 | `model_n_jobs` fijo | XGBoost con submuestreo depende del nº de hilos |
