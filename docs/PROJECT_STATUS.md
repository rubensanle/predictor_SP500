# PROJECT_STATUS

Registro del estado del proyecto por fases (actualizado el 3-dic-2026).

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
| J. Automatización, tests, monitorización | Hecho | `scripts/run_daily.py`, 107 tests (106 sin red + 1 con descarga real), `docs/MONITORING.md` |
| K. Despliegue y documentación | **Desplegado**: <https://predictor-sp500.streamlit.app> (modo público) | `docs/DEPLOYMENT.md`, `scripts/publish_artifacts.py` |
| Mejora — Bloque A (riesgo) | Hecho y adoptado | `src/models/risk.py`, `docs/RISK_REPORT.md`: confianza Alta en 8 de 12 salidas |
| Mejora — Bloque B (dirección) | Hecho; solo se adoptan las nuevas fuentes donde la validación las justifica | `src/models/blockb.py`, `docs/IMPROVEMENT_EXPERIMENTS.md` |
| Mejora — Ronda 9 (60 sesiones, preregistrada) | Hecho: **sin cambios en producción**. El rango del 80 % con regresión cuantílica sobre la volatilidad prevista mejora un 2,8 % en 1990-2020 pero sin significación (p 0,19); la caída fuerte y la P(subida) estructural no pasan el filtro de ajuste | `src/research/r9.py`, `scripts/run_round9.py`, `docs/ROUND9_REPORT.md` |
| Mejora — Ronda 8 (20 y 60 sesiones, preregistrada) | Hecho: **la volatilidad a 60 sesiones cumple la regla** con un HAR de volatilidad realizada entrenado desde 1955 (`r8_har_rv_L`): −32,1 % de MSE frente a la persistencia en 1990-2020 (p Holm < 0,0001) y −13,0 % frente a la media histórica en el test. **En producción desde el 3-dic-2026** (`har_long` del bloque A, versión `v20261203-2e2e8480`, autorizado por el usuario; confianza Moderada). El rango escalado a 60 no se adopta (cobertura del 86 %); la frecuencia base móvil a 60 y el *nowcast* a 20 no mejoran | `src/research/r8.py`, `scripts/run_round8.py`, `docs/ROUND8_REPORT.md` |
| Mejora — Ronda 7 (*nowcast* asiático a 5-60 sesiones, preregistrada) | Hecho: **a 5 sesiones la dirección supera a producción** (−0,36 % de log loss en 2010-2020, p Holm 0,0001; −0,34 % en el test) con la sesión asiática ortogonalizada como desplazamiento de un parámetro sobre la frecuencia histórica. Mejora pequeña (1,2 puntos de media). **En producción desde el 2-dic-2026** (`asia_shift`, versión `v20261202-d132a026`, autorizado por el usuario); la P(subida) a 5 sesiones pasa a ser un *nowcast*. A 20 y 60 sesiones, sin mejora | `src/research/r7_nowcast.py`, `src/models/asia_shift.py`, `scripts/run_round7.py`, `docs/ROUND7_REPORT.md` |
| Mejora — Ronda 6 (5-60 sesiones, preregistrada) | Hecho: **sin mejora en dirección ni retorno**. Explica el AUC de 0,698 (inversión del Platt), descarta 12 calibradores, encuentra que los regímenes cambian de signo entre décadas y un error de cambios de base en ALFRED. Seis salidas de magnitud cumplen la regla para salidas informativas (pendientes de autorización) | `src/research/`, `scripts/run_round6.py`, `docs/ROUND6_REPORT.md`, `docs/ROUND6_FINAL_RECOMMENDATIONS.md` |
| Mejora — Ronda 5 (5-60 sesiones, preregistrada) | Hecho: **sin mejora demostrable** con 186 variables, una docena de familias de modelos (Optuna), regímenes y mezcla online; añade evidencia histórica y calibración por régimen en la app | `src/models/blocke.py`, `src/models/zoo.py`, `src/evaluation/reliability.py`, `docs/ROUND5_REPORT.md` |
| Mejora — Ronda 4 (5-60 sesiones) | Hecho: **sin mejora demostrable**; análisis de potencia y validación de 30 años | `src/models/blockd.py`, `src/models/long_study.py`, `docs/IMPROVEMENT_EXPERIMENTS.md` |
| Mejora — Ronda 3 | **Hecho: a 1 sesión se supera la frecuencia histórica en validación y test** (nowcast con la sesión asiática) | `src/models/blockc.py`, `docs/IMPROVEMENT_EXPERIMENTS.md` |

## Pendiente (requiere acción o decisión del usuario)

1. ~~FRED_API_KEY~~: configurada el 1-dic-2026 en `.env`; macro evaluada.
2. ~~Despliegue~~: hecho el 2-dic-2026 (Streamlit Cloud + GitHub público, modo público).
3. ~~Programar el flujo diario~~: tarea de Windows registrada (lunes a viernes, 09:00).
4. **Experimentos premium** (opciones SPX, breadth sin sesgo): solo con autorización y presupuesto.
5. **Ronda 6, recomendaciones pendientes de autorización** (`docs/ROUND6_FINAL_RECOMMENDATIONS.md`):
   - salidas informativas de magnitud a 5 sesiones;
   - seguimiento en vivo del conformal de Mondrian a 5 sesiones;
   - reingesta de la macro con las *vintages* completas de ALFRED.
6. ~~Ronda 7: adoptar la dirección a 5 sesiones con el *nowcast* asiático~~: hecho el 2-dic-2026 (`docs/ROUND7_REPORT.md` §8).
7. **Ronda 7, pendientes**: retorno esperado a 5 sesiones (cumple la regla pero depende de 2020; revisar con más datos
   en vivo) y otra ronda preregistrada para el *nowcast* ortogonalizado a 1 sesión y una ventana más corta para θ.
8. **Ronda 8 (20 y 60 sesiones), ejecutada el 3-dic-2026** (`docs/ROUND8_REPORT.md`):
   - ~~adoptar la volatilidad a 60 sesiones de `r8_har_rv_L`~~: hecho el 3-dic-2026 (`har_long`, versión `v20261203-2e2e8480`);
   - el HAR con VIX parece mejor *post hoc*, pero compararlo de forma limpia exige datos en vivo o un preregistro nuevo;
   - la dirección a 20 y 60 sesiones queda cerrada con datos gratuitos.
9. ~~Ronda 9 (60 sesiones)~~: ejecutada el 3-dic-2026 sin adopciones (`docs/ROUND9_REPORT.md`). Revisar el rango
   condicionado a 60 sesiones cuando haya más datos en vivo.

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
| 2026-12-01 | Adoptar el bloque A (riesgo) | Mejoras grandes y significativas en validación, confirmadas en test |
| 2026-12-01 | No adoptar los modelos B1-B3 | Ninguno supera al baseline con p < 0,10 en validación |
| 2026-12-01 | Macro y posicionamiento en los modelos que los justifican | Superan el umbral de parsimonia en la ablación |
| 2026-12-01 | Flujo diario por la mañana (Madrid) | El VIX de Cboe se publica después de las 17:30 ET |
| 2026-12-01 | Primera predicción evaluada en vivo | h=1 del 30-nov: P(subida) 52,5 %, resultado +0,81 %, dentro del rango |
| 2026-12-02 | Repositorio público y despliegue en modo público | Portfolio; sin series de proveedores por licencias |
| 2026-12-02 | Selección con corrección de Holm | 39 candidatos por horizonte: evitar falsos positivos |
| 2026-12-02 | Nowcast con la sesión asiática a 1 sesión | Supera la frecuencia histórica en validación y test; flujo a las 09:00 |
| 2026-12-02 | Intradía descartado | Aperturas de ^GSPC no fiables antes de 2010 |
| 2026-12-02 | Primera ejecución programada real | Equipo suspendido a las 09:00; se ejecutó al despertar (11:26), resultado 0, publicación automática OK |
| 2026-12-04 | Tarea diaria a las 11:30 y sin ventana (`pythonw.exe`) | El equipo está enchufado a esa hora; cerrar la consola mataba el proceso (código 0xC000013A el 3-dic) |
| 2026-12-02 | Despertar el equipo para la tarea (solo enchufado) | La ejecución de las 09:00 no debe depender de que el PC esté despierto |
| 2026-12-02 | Salvaguarda de apertura | Predicción a 1 sesión emitida tras la apertura de Nueva York = no válida |
| 2026-12-02 | Ronda 4 (5-60 sesiones) sin mejora | Nowcast propagado, opinión e historia larga (validación 1990-2020): ninguno supera la frecuencia histórica |
| 2026-12-02 | Ronda 5 (5-60 sesiones) sin mejora | Regla preregistrada; ningún finalista supera al baseline tras Holm; las únicas diferencias significativas son empeoramientos (valoraciones, batería, mezcla) |
| 2026-12-02 | Ronda 6 (5-60 sesiones) sin mejora en dirección ni retorno | Ningún modelo nuevo pasa el filtro de ajuste; los finalistas S son significativamente peores y con pendiente de calibración negativa; producción sin cambios |
| 2026-12-02 | Calibradores con pendiente ≥ 0 y condición 5 en la regla | El Platt sin restricción invierte 91 de 120 series y fabricó el AUC de 0,698 |
| 2026-12-02 | Corrección ALFRED solo en investigación | 20 cambios de base en primeras publicaciones; impacto en producción ≤ 0,3 %; la corrección completa necesita *vintages* y autorización |
| 2026-12-02 | Ronda 7: el *nowcast* asiático mejora la dirección a 5 sesiones | Cumple las cinco condiciones de la regla y el veto de test; placebo nulo; estable por años |
| 2026-12-03 | Ronda 8: la volatilidad a 60 sesiones es predecible con historia desde 1955 | `r8_har_rv_L` cumple la regla (−32,1 % frente a la persistencia en 1990-2020, p Holm < 0,0001; −13,0 % frente a producción en el test); Rango a 60, frecuencia base a 60 y *nowcast* a 20: no |
| 2026-12-03 | Ronda 9 (60 sesiones) sin adopciones | Rango cuantílico −2,8 % sin significación (p 0,19); caída fuerte y P(subida) estructural no pasan el ajuste. Producción sin cambios |
| 2026-12-03 | Volatilidad a 60 sesiones en producción con `har_long` (versión `v20261203-2e2e8480`) | Autorizado por el usuario; adopción explícita en `block_a.adopted`, porque la regla general del bloque A (solo 2010-2020) no tiene potencia a 60 sesiones |
| 2026-12-02 | Adoptar `asia_shift` en la dirección a 5 sesiones (autorizado por el usuario) | La selección estándar lo elige también (p Holm 0,0015 entre 46 candidatos avanzados). La predicción a 5 sesiones ya se aplazaba hasta el cierre asiático por los modelos de riesgo |
