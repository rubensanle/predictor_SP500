# MODEL_CARD — Sistema predictivo del S&P 500 (versión A)

## 1. Resumen

| Campo | Valor |
|---|---|
| Propósito | Estimación **informativa**, a 1, 5, 20 y 60 sesiones, de la probabilidad de subida/bajada del S&P 500, su retorno esperado y su **riesgo** (volatilidad, rango probable y caída fuerte) |
| Usuarios | Persona no técnica que consulta una app web; no ejecuta operaciones ni recibe recomendaciones |
| Fuera de alcance | Órdenes, gestión de carteras, recomendaciones personalizadas, garantías de rentabilidad |
| Versión de producción | Ver `models/production.json` (`v20261201-38350da5`, datos hasta el 1-dic-2026) |
| Momento de la predicción | Siguiente día laborable a las 11:30 de Madrid, antes de la apertura de Nueva York y tras el cierre asiático (*nowcast*) |
| Objetivo de dirección | R(t,h) = P(t+h)/P(t) − 1 con P = cierre de ^GSPC; "sube" si R > 0; R = 0 cuenta como "no sube" |
| Objetivos de riesgo | Volatilidad realizada en t+1..t+h; rango de cuantiles 10-90 % de R(t,h); caída fuerte = R(t,h) < −2 / −3 / −5 / −10 % |
| Selección | Solo con la validación 2010-2020; el test 2021-2026 no interviene en las decisiones |

## 2. Modelos en producción

Regla (`configs/config.yaml → evaluation.selection_max_dm_pvalue`): se usa el mejor baseline salvo que otro
modelo lo mejore en validación con significación (Diebold-Mariano, p < 0,10).

### 2.1 Dirección y retorno esperado

| h | Probabilidad de subida | Retorno esperado | Confianza |
|---:|---|---|---|
| 1 | **Combinación calibrada (sigmoide)** de frecuencia histórica, logística, XGBoost y LightGBM, con la sesión asiática posterior al cierre | Ridge solo con la sesión asiática (4 variables) | **Moderada** |
| 5 | Frecuencia histórica expansiva | Ridge (alpha = 1e5, `core`) | Baja |
| 20 | Logística L2 (C = 1e-4, `core_macro_asia_sentiment`) | Ridge (alpha = 1e5, `core_macro_asia_sentiment`) | Baja |
| 60 | Frecuencia histórica expansiva | Ridge (alpha = 1e5, `core_macro_asia_sentiment`) | Baja |

A 1 sesión, la combinación supera a la frecuencia histórica:
- validación: −1,45 % de log loss (p < 0,001);
- test: −1,20 % (p = 0,024), AUC 0,58 [0,56-0,61] y acierto del 57,9 % frente a una tasa de subidas del 53,4 %.

La seleccionó la validación con corrección de Holm sobre 39 candidatos. Es un *nowcast*: ver `IMPROVEMENT_EXPERIMENTS.md` (ronda 3) y `LIMITATIONS.md`.

Para cada horizonte también se entrena un **challenger** (el mejor GBM en validación). La app lo muestra como
"modelo experimental no seleccionado" y su predicción se registra para compararla en vivo.

### 2.2 Riesgo (bloque A)

| h | Volatilidad futura | Caída fuerte | Rango del 80 % | Confianza (vol / caída / rango) |
|---:|---|---|---|---|
| 1 | XGBoost (profundidad 2, 300 árboles) | XGBoost con sesión asiática (< −2 %; AUC en test 0,776) | Escalado por la volatilidad HAR | Alta / Alta / Alta |
| 5 | XGBoost con sesión asiática (R² en test +0,364) | Logística de volatilidad (< −3 %, C = 0,01) | Escalado por la volatilidad HAR | Alta / Alta / Alta |
| 20 | HAR (Ridge alpha = 100 sobre log rv 5/20/60 y log VIX) | Frecuencia histórica (< −5 %) | Escalado por la volatilidad HAR | Alta / Baja / Alta |
| 60 | Media histórica | Frecuencia histórica (< −10 %) | Cuantiles incondicionales | Baja / Baja / Moderada |

## 3. Resultados reales fuera de muestra

### 3.1 Dirección
Validación: 2010-2020 (2.769 sesiones). Test: 2021 → última fecha con el horizonte vencido (1.424-1.483 sesiones).

| h | Ventana | Tasa de subidas | Seleccionado: log loss / Brier / ECE | Frecuencia histórica: log loss | Mejor avanzado en validación: log loss (Δ frente al mejor baseline, p DM) |
|---:|---|---:|---|---:|---|
| 1 | validación | 55.0 % | `combo+sigmoid`: 0,6788 / 0,2429 / 0,017 | 0,6887 | `xgboost+isotonic` 0,6782 (-0.0047, p = 0,02) |
| 1 | test | 53.4 % | `combo+sigmoid`: 0,6827 / 0,2447 / 0,029 | 0,6910 | `xgboost+isotonic` 0,6855 (+0.0017, p = 0,58) |
| 5 | validación | 60.9 % | `hist_mean`: 0,6726 / 0,2398 / 0,042 | 0,6726 | `asia_logistic` 0,6717 (-0.0009, p = 0,01) |
| 5 | test | 58.2 % | `hist_mean`: 0,6797 / 0,2433 / 0,004 | 0,6797 | `asia_logistic` 0,6788 (-0.0010, p = 0,32) |
| 20 | validación | 67.9 % | `logistic`: 0,6344 / 0,2204 / 0,050 | 0,6353 | `combo` 0,6315 (-0.0029, p = 0,67) |
| 20 | test | 65.3 % | `logistic`: 0,6492 / 0,2283 / 0,009 | 0,6473 | `combo` 0,6481 (-0.0011, p = 0,84) |
| 60 | validación | 75.4 % | `hist_mean`: 0,5730 / 0,1918 / 0,076 | 0,5730 | `asia_logistic` 0,5730 (+0.0001, p = 0,95) |
| 60 | test | 74.5 % | `hist_mean`: 0,5757 / 0,1933 / 0,138 | 0,5757 | `asia_logistic` 0,5767 (+0.0010, p = 0,55) |

Retorno esperado: ver `MODEL_COMPARISON_REPORT.md` (R² fuera de muestra frente a la media histórica por horizonte;
a 1 sesión, XGBoost +0,018 en test con p < 0,001; el Ridge solo-Asia seleccionado, +0,011, no es significativo).

**Conclusión honesta sobre la dirección**: a 1 sesión, con la sesión asiática posterior al cierre (*nowcast*), el
sistema supera con significación a la frecuencia histórica en validación y test. A 5-60 sesiones ningún modelo avanzado
(GBM, combinación, stacking, contracción, parsimonioso, historia desde 1953, panel internacional) supera de forma
significativa y consistente a las referencias simples.
La macro point-in-time mejora ligeramente a los modelos lineales a 20-60 sesiones. El acierto direccional
coincide con la tasa de subidas: el sistema "acierta" porque el mercado sube más a menudo de lo que baja.
El AUC de la frecuencia histórica no mide capacidad de ordenación (es casi constante y deriva en el tiempo).

### 3.2 Riesgo (test 2021-2026; detalle en `RISK_REPORT.md`)

| h | Volatilidad: R² frente a la referencia | Caída fuerte: AUC [IC95 %] | Rango del 80 %: cobertura (Δ pinball) |
|---:|---|---|---|
| 1 | +0,106 frente a persistencia (p < 0,001) | 0,767 [0,68-0,83] | 81,3 % (−8,7 %, p < 0,001) |
| 5 | +0,365 (p < 0,001) | 0,726 [0,64-0,80] | 79,5 % (−8,3 %, p < 0,001) |
| 20 | +0,406 (p < 0,001) | (no seleccionado) | 78,8 % (−7,0 %, p = 0,01) |
| 60 | (no seleccionado; HAR +0,27, no significativo en validación) | (no seleccionado) | 79,1 % (incondicional) |

## 4. Calibración

- Estudiadas sigmoide (Platt) e isotónica, entrenadas walk-forward solo con predicciones OOS de años anteriores.
- En validación **empeoran** el log loss de los modelos de dirección (no estacionariedad: calibradores de
  2000-2009 aplicados a 2010-2020). Ningún modelo seleccionado usa calibración.
- ECE de lo que se muestra en test: 0,004-0,021 a 1-20 sesiones (buena) y 0,138 a 60 sesiones (baja).
- Probabilidad de caída fuerte: ECE en test 0,002-0,005 para los modelos seleccionados.

## 5. Etiquetas de confianza

| Componente | Alta | Moderada | Baja |
|---|---|---|---|
| Dirección | ECE < 0,03 y ventaja significativa (p < 0,05) en validación y test | ECE < 0,06 e IC95 % del AUC en test por encima de 0,5 | Resto (incluye baselines) |
| Volatilidad | Mejora significativa (p < 0,05) en validación y test con R² > 0 | Mejora en test no significativa | Baseline |
| Caída fuerte | Ventaja significativa en validación y test, Δ log loss < 0 y ECE < 0,03 | IC95 % del AUC en test > 0,5, ECE < 0,06 y Δ < 0 | Resto |
| Rango | Condicionado, cobertura en test a ±5 puntos del 80 % y mejora de pinball significativa en validación y test | Cobertura a ±5 puntos | Resto |

Regla adicional: si la dirección queda en "Baja" pero el modelo supera con significación (p < 0,05) a la frecuencia
histórica en validación y test, con el IC95 % del AUC por encima de 0,5 y calibración aceptable, sube a "Moderada".

Estado actual: dirección **Moderada a 1 sesión** y **Baja** a 5, 20 y 60 sesiones; riesgo **Alta** en 8 de 12 salidas.

## 6. Datos de entrenamiento

Ventana expansiva desde 1991 (1953 para los candidatos de historia larga). Fuentes:
- Yahoo Finance;
- Cboe;
- FRED/ALFRED (primera publicación);
- CFTC COT;
- FINRA;
- EPU;
- Federal Reserve.

Ver `DATA_SOURCE_SELECTION.md` y `FEATURES_DOCUMENTATION.md`.

## 7. Explicabilidad

- Logística/Ridge: contribución = coeficiente × valor estandarizado.
- GBM: SHAP TreeExplainer.
- Importancia global en `reports/figures/importance_h*.png` y en la app.
- La frecuencia histórica no usa variables, y la app lo explica.
- Las contribuciones describen el modelo, **no relaciones causales**.

## 8. Riesgos y uso responsable
Ver `LIMITATIONS.md`. Aviso permanente: herramienta informativa y experimental; no es asesoramiento financiero,
recomendación personalizada ni garantía de resultados. Las estimaciones de riesgo no indican la dirección.

## 9. Mantenimiento
- Reentrenamiento anual: `python -m scripts.run_experiments --stage all` y `python -m scripts.train_production`.
- Cada versión queda en `models/registry.json`.
- El registro de predicciones conserva la versión de modelo y de datos de cada predicción, y evalúa al vencimiento la dirección, la cobertura del rango, la volatilidad realizada y si hubo caída fuerte.
