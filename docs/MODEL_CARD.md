# MODEL_CARD — Sistema predictivo del S&P 500 (versión A)

## 1. Resumen

| Campo | Valor |
|---|---|
| Propósito | Estimación **informativa** de la probabilidad de subida/bajada del S&P 500 y del retorno esperado a 1, 5, 20 y 60 sesiones |
| Usuarios | Persona no técnica que consulta una app web; no ejecuta operaciones ni recibe recomendaciones |
| Fuera de alcance | Órdenes, gestión de carteras, recomendaciones personalizadas, garantías de rentabilidad |
| Versión de producción | Ver `models/production.json` (p. ej. `v20261201-d6661f1c`, datos hasta 2026-11-30) |
| Objetivo | R(t,h) = P(t+h)/P(t) − 1 con P = cierre de ^GSPC; clase "sube" si R > 0; R = 0 cuenta como "no sube" |
| Selección | Solo con la ventana de validación 2010-2020; test 2021-2026 sin intervenir en decisiones |

## 2. Modelos en producción (seleccionados con la validación)

| Horizonte | Probabilidad de subida | Calibración | Retorno esperado | Por qué |
|---:|---|---|---|---|
| 1 sesión | Regresión logística L2 (C = 1e-4, 50 variables `core`) | ninguna | Ridge (alpha = 1e5, `core`) | Mejor baseline en validación; ningún GBM lo mejora con p DM < 0,10 |
| 5 sesiones | Frecuencia histórica expansiva | ninguna | Ridge (alpha = 1e5, `core`) | Ídem |
| 20 sesiones | Frecuencia histórica expansiva | ninguna | Media histórica expansiva | Ídem |
| 60 sesiones | Frecuencia histórica expansiva | ninguna | Media histórica expansiva | Ídem |

Regla de selección (`configs/config.yaml → evaluation.selection_max_dm_pvalue`): se usa el mejor baseline salvo
que un modelo avanzado lo mejore en validación con significación (Diebold-Mariano, p < 0,10).
Para cada horizonte también se entrena un **challenger** (mejor GBM en validación), que la app muestra como
"modelo experimental no seleccionado" y cuya predicción se registra para futuras comparaciones en vivo.

## 3. Resultados reales fuera de muestra

Validación: 2010-01-04 → 2020-12-31 (2.769 sesiones). Test: 2021-01-04 → última fecha con el horizonte vencido
(1.424-1.483 sesiones). Los IC y p-valores tienen en cuenta el solapamiento (bloques / HAC).

| h | Ventana | Tasa real de subidas | Modelo seleccionado: acierto / Brier / log loss / ECE | Mejor avanzado (validación): log loss, Δ vs ref, p DM |
|---:|---|---:|---|---|
| 1 | validación | 55,0 % | logistic: 55,0 % / 0,2478 / 0,6887 / 0,013 | lightgbm: 0,6885, −0,0002, p = 0,63 |
| 1 | test | 53,3 % | logistic: 53,3 % / 0,2487 / 0,6904 / 0,007 | lightgbm: 0,6899, −0,0005, p = 0,35 |
| 5 | validación | 60,9 % | hist_mean: 60,9 % / 0,2398 / 0,6726 / 0,042 | xgboost: 0,6738, +0,0012, p = 0,29 |
| 5 | test | 58,2 % | hist_mean: 58,2 % / 0,2434 / 0,6798 / 0,004 | xgboost: 0,6792, −0,0007, p = 0,61 |
| 20 | validación | 67,9 % | hist_mean: 67,9 % / 0,2215 / 0,6353 / 0,058 | lightgbm: 0,6378, +0,0025, p = 0,42 |
| 20 | test | 65,3 % | hist_mean: 65,3 % / 0,2273 / 0,6471 / 0,017 | lightgbm: 0,6460, −0,0011, p = 0,80 |
| 60 | validación | 75,4 % | hist_mean: 75,4 % / 0,1918 / 0,5730 / 0,076 | xgboost: 0,5820, +0,0090, p = 0,18 |
| 60 | test | 74,5 % | hist_mean: 74,5 % / 0,1931 / 0,5752 / 0,138 | xgboost: 0,5816, +0,0064, p = 0,52 |

Regresión (R² fuera de muestra frente a la media histórica, test): el mejor avanzado llega a +0,009 (h=1,
p DM = 0,07), +0,006 (h=5, p = 0,94), +0,030 (h=20, p = 0,09) y +0,012 (h=60, p = 0,66): **ninguno
significativo al 5 %** y en validación las mejoras son ≤ 0,01 (p ≥ 0,55).

**Conclusión honesta**: con datos gratuitos diarios y validación walk-forward estricta, **ningún modelo avanzado
supera de forma consistente y estadísticamente convincente a las referencias simples** en ningún horizonte.
El mejor avanzado bate al baseline en 14/27 años (h=1), 12/27 (h=5), 11/27 (h=20) y 8/27 (h=60). Las
probabilidades mostradas son, en la práctica, la frecuencia histórica de subidas a cada plazo (h ≥ 5) o una
logística casi constante (h = 1). El acierto direccional coincide con la tasa de subidas: el sistema "acierta"
porque el mercado sube más a menudo de lo que baja, no por capacidad predictiva.

Nota sobre el AUC: el AUC de la frecuencia histórica (0,34-0,50) no mide capacidad de ordenación (es casi
constante y deriva lentamente en el tiempo); no debe interpretarse como "peor que el azar".

## 4. Calibración

- Métodos estudiados: sigmoide (Platt) e isotónica, entrenados **walk-forward** solo con predicciones OOS de
  años anteriores con el horizonte vencido.
- Resultado: **en validación la calibración empeora el log loss de todos los modelos** (p. ej. h=20, xgboost:
  0,6383 → 0,6433 isotónica). Causa: los calibradores aprendidos en 2000-2009 (dos mercados bajistas) se
  aplican a la década alcista 2010-2020: la relación probabilidad-frecuencia no es estable (no estacionariedad).
  Por eso ningún modelo seleccionado usa calibración.
- Calibración de lo que se muestra (ECE en test): buena a 1, 5 y 20 sesiones (0,004-0,017) y **baja a 60
  sesiones (0,138)**; la app lo indica ("Calibración histórica: baja").
- Fiabilidad: `reports/figures/reliability_h*.png`.

## 5. Etiqueta de confianza mostrada en la app

| Nivel | Criterio (calculado en `src/evaluation/reports.py`) |
|---|---|
| Alta | ECE test < 0,03 y ventaja significativa (Δ log loss < 0, p DM < 0,05) en validación y test |
| Moderada | ECE test < 0,06, IC95 % del AUC en test por encima de 0,5 y sin pérdida de ventaja en test |
| Baja | En cualquier otro caso — incluye usar un baseline o una ventaja no concluyente |

Estado actual: **Baja** en los cuatro horizontes. Se distinguen explícitamente: probabilidad de subida,
calibración, acierto histórico y retorno esperado (con rango empírico del 80 % de los residuos del test).

## 6. Datos de entrenamiento

Ventana expansiva desde 1991-01-01 (1990 = calentamiento). Variables: conjunto `core` (50 variables: precio,
tendencia, osciladores, volatilidad, volumen, VIX/SKEW, tipos, dólar, índices relativos, calendario). Ver
`FEATURES_DOCUMENTATION.md` y `DATA_SOURCE_SELECTION.md`.

## 7. Explicabilidad

- Logística/Ridge: contribución = coeficiente estandarizado × valor estandarizado.
- GBM (challenger): SHAP TreeExplainer. Importancia global = media de |contribución| en las últimas 1.500
  sesiones de entrenamiento (guardada en `models/<versión>/metadata.json`).
- La frecuencia histórica no usa variables: la app lo explica en lugar de mostrar factores.
- Las contribuciones describen el modelo, **no relaciones causales**.

## 8. Riesgos y uso responsable

Ver `LIMITATIONS.md`. Aviso permanente en la app: herramienta informativa y experimental; no es asesoramiento
financiero, recomendación personalizada ni garantía de resultados.

## 9. Mantenimiento

- Reentrenamiento: anual (o tras añadir fuentes): `python -m scripts.run_experiments --stage all` +
  `python -m scripts.train_production`. Cada versión queda en `models/registry.json`.
- El registro de predicciones conserva la versión de modelo y de datos de cada predicción.
