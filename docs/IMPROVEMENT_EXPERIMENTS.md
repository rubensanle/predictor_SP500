# IMPROVEMENT_EXPERIMENTS — Bloques A y B y decisión final

Objetivo: mejorar la confianza del sistema, ya sea superando al baseline o aportando estimaciones fiables.
Se probaron dos bloques con **el mismo protocolo** que el resto del proyecto:
- walk-forward anual con purgado y embargo;
- hiperparámetros ajustados solo en 2000-2009;
- decisión tomada solo con la validación 2010-2020: un candidato sustituye al baseline únicamente si lo mejora con p de Diebold-Mariano < 0,10;
- confirmación en el test 2021-2026.

Fecha: 1 de diciembre de 2026. Cifras generadas por `python -m scripts.run_experiments`; detalle completo en
`RISK_REPORT.md`, `MODEL_COMPARISON_REPORT.md`, `VALIDATION_REPORT.md` y `DATA_SOURCE_SELECTION.md`.

> Nota metodológica: antes de estos experimentos se hizo un diagnóstico exploratorio que consultó la ventana
> de test (AUC de variables individuales y predictibilidad de la volatilidad). Por eso ninguna decisión se
> basa en el test. La confirmación definitivamente limpia vendrá de las predicciones registradas en vivo.

## Bloque A — Predecir el riesgo (volatilidad, rango probable, caídas fuertes)

| h | Volatilidad futura: modelo y R² en test frente a la referencia (p DM) | Caída fuerte: modelo y AUC en test [IC95 %] | Rango del 80 %: cobertura en test y mejora de pinball (p) |
|---:|---|---|---|
| 1 | XGBoost: +0,106 frente a persistencia (p < 0,001) → **Alta** | XGBoost (< −2 %): 0,767 [0,68-0,83] → **Alta** | Condicionado: 81,3 %, −8,7 % (p < 0,001) → **Alta** |
| 5 | XGBoost: +0,365 (p < 0,001) → **Alta** | Logística de volatilidad (< −3 %): 0,726 [0,64-0,80] → **Alta** | Condicionado: 79,5 %, −8,3 % (p < 0,001) → **Alta** |
| 20 | HAR: +0,406 (p < 0,001) → **Alta** | Sin mejora significativa en validación (p = 0,95) → frecuencia histórica, **Baja** | Condicionado: 78,8 %, −7,0 % (p = 0,01) → **Alta** |
| 60 | HAR +0,27 en test pero no significativo en validación (p = 0,23) → media histórica, **Baja** | Sin mejora → frecuencia histórica, **Baja** | Incondicional: 79,1 % → **Moderada** |

**Conclusión A:** el riesgo a corto y medio plazo es claramente predecible con datos gratuitos. Las mejoras
son grandes, significativas en validación **y** confirmadas en el test.

## Bloque B — Mejorar la dirección / el retorno

| Palanca | Qué se probó | Resultado en validación (selección) |
|---|---|---|
| B1 Combinación | Media de baseline, logística, XGBoost y LightGBM (`combo`); contracción walk-forward hacia el baseline (`shrink`) | Mejor caso: Δ log loss −0,0031 a 20 sesiones (p = 0,63). No significativo |
| B2 Parsimonioso | 5 variables definidas a priori (tendencia, momentum 12-1, prima de varianza, pendiente de curva, spread Baa) | Mejor caso: Δ −0,0004 en test a 5 sesiones (p = 0,54). No significativo |
| B3 Más datos | Historia desde 1953 (`long_*`, 3,7 veces más observaciones) y panel de 9 índices (`panel_*`, ~15 veces más) | Ningún candidato mejora significativamente al baseline |
| B4 Nuevas fuentes | Macro point-in-time (ALFRED), COT de la CFTC, deuda en margen (FINRA) | La macro mejora los **modelos lineales** a 20-60 sesiones (hasta −5,5 % de MSE a 60 sesiones) y el posicionamiento a los GBM a 20-60 sesiones (−0,4 % a −0,7 %). El protocolo los adopta, pero no superan significativamente a la frecuencia histórica |

Cómo queda la dirección en el test (log loss; menor es mejor):

| h | Seleccionado | Seleccionado | Frecuencia histórica | Mejor avanzado (validación) |
|---:|---|---:|---:|---|
| 1 | Logística | 0,6904 | 0,6910 | LightGBM 0,6899 (p = 0,34) |
| 5 | Frecuencia histórica | 0,6797 | 0,6797 | Parsimonioso 0,6794 (p = 0,54) |
| 20 | Logística con macro | 0,6446 | 0,6473 | Combinación 0,6470 |
| 60 | Frecuencia histórica | 0,5757 | 0,5757 | Combinación 0,5775 (peor) |

En regresión, el Ridge con macro a 60 sesiones explica un 3,5 % (validación) y un 3,2 % (test) más de varianza
que la media histórica. Es la mejora más clara en dirección/retorno, pero sigue siendo pequeña.

Consistencia: el mejor avanzado de cada horizonte bate al baseline en 14, 14, 14 y 12 de 27 años.

**Conclusión B:** la dirección del S&P 500 sigue sin ser predecible de forma fiable con estas técnicas y datos
gratuitos. La confianza en la dirección se mantiene **Baja** en los cuatro horizontes.

## Las cuatro opciones

| Opción | Qué aporta | ¿Mejora medida y confirmada? |
|---|---|---|
| Como antes | Dirección = baselines | — (referencia) |
| Solo bloque A | Añade volatilidad, rango condicionado y probabilidad de caída fuerte | **Sí**: confianza Alta en 8 de 12 salidas de riesgo (y Moderada en 1) |
| Solo bloque B | Mantiene la dirección con baselines enriquecidos con macro | Mejoras pequeñas y no significativas frente a la frecuencia histórica |
| **Bloques A + B** | Riesgo (A) + nuevas fuentes donde la validación las justifica (B4) | **Sí (por A)**; B no empeora nada y aporta macro a los lineales |

## Decisión

Se adopta **A + B, tal como lo decide el protocolo automático**:
- **Riesgo (A):**
  - volatilidad: XGBoost a 1 y 5 sesiones, HAR a 20 y media histórica a 60;
  - caída fuerte: XGBoost a 1 sesión, logística de volatilidad a 5 y frecuencia histórica a 20 y 60;
  - rango: condicionado a la volatilidad a 1, 5 y 20 sesiones e incondicional a 60.
- **Dirección (B):**
  - logística a 1 sesión;
  - frecuencia histórica a 5 y 60;
  - logística con macro a 20;
  - retorno esperado con Ridge (con macro y posicionamiento a 20-60).
- **No se adoptan** los modelos nuevos de B1-B3. Siguen en el pipeline y se reevaluarán cuando haya más datos.

En la app, cada componente lleva su **propia etiqueta de confianza**, de modo que el usuario ve que el riesgo es
fiable y la dirección no.
