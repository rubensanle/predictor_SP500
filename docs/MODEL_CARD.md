# MODEL_CARD — Sistema predictivo del S&P 500 (versión A)

## 1. Resumen

| Campo | Valor |
|---|---|
| Propósito | Estimación **informativa**, a 1, 5, 20 y 60 sesiones, de la probabilidad de subida/bajada del S&P 500, su retorno esperado y su **riesgo** (volatilidad, rango probable y caída fuerte) |
| Usuarios | Persona no técnica que consulta una app web; no ejecuta operaciones ni recibe recomendaciones |
| Fuera de alcance | Órdenes, gestión de carteras, recomendaciones personalizadas, garantías de rentabilidad |
| Versión de producción | Ver `models/production.json` (`v20261201-126ad7dc`, datos hasta el 1-dic-2026) |
| Objetivo de dirección | R(t,h) = P(t+h)/P(t) − 1 con P = cierre de ^GSPC; "sube" si R > 0; R = 0 cuenta como "no sube" |
| Objetivos de riesgo | Volatilidad realizada en t+1..t+h; rango de cuantiles 10-90 % de R(t,h); caída fuerte = R(t,h) < −2 / −3 / −5 / −10 % |
| Selección | Solo con la validación 2010-2020; el test 2021-2026 no interviene en las decisiones |

## 2. Modelos en producción

Regla (`configs/config.yaml → evaluation.selection_max_dm_pvalue`): se usa el mejor baseline salvo que otro
modelo lo mejore en validación con significación (Diebold-Mariano, p < 0,10).

### 2.1 Dirección y retorno esperado

| h | Probabilidad de subida | Retorno esperado | Confianza |
|---:|---|---|---|
| 1 | Logística L2 (C = 1e-4, 50 variables `core`) | Ridge (alpha = 1e5, `core`) | Baja |
| 5 | Frecuencia histórica expansiva | Ridge (alpha = 1e5, `core`) | Baja |
| 20 | Logística L2 (C = 1e-4, 79 variables `extended_macro`) | Ridge (alpha = 1e5, `core_macro_positioning`, 66 variables) | Baja |
| 60 | Frecuencia histórica expansiva | Ridge (alpha = 1e5, `core_macro`, 61 variables) | Baja |

Para cada horizonte también se entrena un **challenger** (el mejor GBM en validación). La app lo muestra como
"modelo experimental no seleccionado" y su predicción se registra para compararla en vivo.

### 2.2 Riesgo (bloque A)

| h | Volatilidad futura | Caída fuerte | Rango del 80 % | Confianza (vol / caída / rango) |
|---:|---|---|---|---|
| 1 | XGBoost (profundidad 2, 300 árboles) | XGBoost (< −2 %) | Escalado por la volatilidad HAR | Alta / Alta / Alta |
| 5 | XGBoost (profundidad 2, 300 árboles) | Logística de volatilidad (< −3 %, C = 0,01) | Escalado por la volatilidad HAR | Alta / Alta / Alta |
| 20 | HAR (Ridge alpha = 100 sobre log rv 5/20/60 y log VIX) | Frecuencia histórica (< −5 %) | Escalado por la volatilidad HAR | Alta / Baja / Alta |
| 60 | Media histórica | Frecuencia histórica (< −10 %) | Cuantiles incondicionales | Baja / Baja / Moderada |

## 3. Resultados reales fuera de muestra

### 3.1 Dirección
Validación: 2010-2020 (2.769 sesiones). Test: 2021 → última fecha con el horizonte vencido (1.424-1.483 sesiones).

| h | Ventana | Tasa de subidas | Seleccionado: log loss / Brier / ECE | Frecuencia histórica: log loss | Mejor avanzado: log loss (Δ, p DM) |
|---:|---|---:|---|---:|---|
| 1 | validación | 55,0 % | 0,6887 / 0,2478 / 0,013 | 0,6887 | LightGBM 0,6885 (−0,0002, p = 0,63) |
| 1 | test | 53,4 % | 0,6904 / 0,2486 / 0,007 | 0,6910 | LightGBM 0,6899 (−0,0005, p = 0,34) |
| 5 | validación | 60,9 % | 0,6726 / 0,2398 / 0,042 | 0,6726 | Parsimonioso 0,6728 (+0,0001, p = 0,49) |
| 5 | test | 58,2 % | 0,6797 / 0,2433 / 0,004 | 0,6797 | Parsimonioso 0,6794 (−0,0004, p = 0,54) |
| 20 | validación | 67,9 % | 0,6348 / 0,2208 / 0,049 | 0,6353 | Combinación 0,6317 (−0,0031, p = 0,63) |
| 20 | test | 65,3 % | 0,6446 / 0,2261 / 0,021 | 0,6473 | Combinación 0,6470 (+0,0024, p = 0,66) |
| 60 | validación | 75,4 % | 0,5730 / 0,1918 / 0,076 | 0,5730 | Combinación 0,5744 (+0,0015, p = 0,79) |
| 60 | test | 74,5 % | 0,5757 / 0,1933 / 0,138 | 0,5757 | Combinación 0,5775 (+0,0018, p = 0,86) |

Retorno esperado: R² fuera de muestra frente a la media histórica del modelo seleccionado. En validación:
+0,001 (h=1), +0,000 (h=5), +0,005 (h=20) y +0,035 (h=60). En test: +0,003, +0,006, +0,015 y +0,032.

**Conclusión honesta sobre la dirección**: ningún modelo avanzado (GBM, combinación, contracción, parsimonioso,
historia desde 1953, panel internacional) supera de forma significativa y consistente a las referencias simples.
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

Estado actual: dirección **Baja** en los cuatro horizontes; riesgo **Alta** en 8 de 12 salidas.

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
