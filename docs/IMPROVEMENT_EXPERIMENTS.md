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
  - volatilidad: XGBoost a 1 y 5 sesiones, HAR a 20 y media histórica a 60 (desde el 3-dic-2026, a 60 sesiones, HAR
    de volatilidad realizada entrenado desde 1955: ronda 8, `ROUND8_REPORT.md`);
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

---

## Ronda 3 (2-dic-2026): más datos, opiniones y combinaciones, con control de comparaciones múltiples

### Qué se añadió

| Palanca | Detalle | ¿Disponible con histórico gratuito? |
|---|---|---|
| Sesión asiática posterior al cierre (*nowcast*) | Retorno del Nikkei, ASX y Kospi en su primera sesión tras el cierre de Nueva York en t. Solo se usa si esa sesión cerró antes de la ejecución del flujo (siguiente día laborable, 09:00 de Madrid) | Sí (Yahoo, desde 1965-1997) |
| Opiniones: inversores particulares | AAII Sentiment Survey: % alcistas/bajistas, semanal desde 1987 | Sí (licencia de AAII: uso interno) |
| Opiniones: economistas profesionales | Livingston Survey (Fed de Filadelfia): previsión mediana del S&P 500 a 6 y 12 meses, semestral | Sí (dominio público) |
| Opiniones de brokers / gestores | Recomendaciones y precios objetivo de analistas, encuesta de gestores de BofA, NAAIM | **No**: de pago o sin descarga utilizable. No evaluable sin contratar datos |
| Datos intradía | Hueco nocturno y retorno de sesión a partir del OHLC del ^GSPC | **No fiable**: en 1990-2009 la apertura coincide con el cierre anterior en el 64-77 % de los días |
| Modelos nuevos | Solo-Asia (logística/Ridge), distribucional (Φ(μ̂/σ̂) con volatilidad HAR) y *stacking* walk-forward | — |
| Control estadístico | Selección con corrección de **Holm** sobre los 39 candidatos avanzados de cada horizonte | — |

### Resultado: el horizonte de 1 sesión supera al baseline ingenuo, en validación y en test

Comparación con la frecuencia histórica de subidas (log loss; negativo = mejor; p de Diebold-Mariano):

| Modelo a 1 sesión | Validación 2010-2020 | Test 2021-2026 |
|---|---|---|
| **Combinación calibrada (seleccionada por el protocolo, p Holm = 0,027 frente al mejor baseline)** | −1,45 % (p < 0,001), AUC 0,581 [0,560-0,605] | **−1,20 % (p = 0,024), AUC 0,580 [0,555-0,608], acierto 57,9 % (tasa de subidas 53,4 %)** |
| Logística solo con la sesión asiática | −1,08 % (p < 0,001), AUC 0,575 | −1,24 % (p = 0,005), acierto 57,0 % |
| Logística de referencia con variables asiáticas | −0,84 % (p < 0,001) | −1,04 % (p = 0,038) |
| XGBoost | −0,99 % (p < 0,001), AUC 0,582 | −1,01 % (p < 0,001), AUC 0,576 |

Retorno esperado a 1 sesión, R² frente a la media histórica:
- validación: +0,016 a +0,057;
- test: +0,011 a +0,018. XGBoost es significativo (p < 0,001); el Ridge solo-Asia, que el protocolo selecciona, no lo es (p = 0,49).

**A 5, 20 y 60 sesiones ningún candidato supera al baseline tras la corrección de Holm.**
- La sesión asiática no aporta a plazos largos.
- El sentimiento AAII (contrario a 60 sesiones) y la macro mejoran algo la ablación de los modelos lineales, pero no lo suficiente.

En el riesgo, la sesión asiática mejora la probabilidad de caída fuerte a 1 sesión (AUC en test 0,776 [0,69-0,84]) y la volatilidad a 5 sesiones (R² en test +0,364).

### Lectura honesta

- **La mejora es real y robusta.** Es muy significativa en validación, se confirma en un test que no intervino en la decisión y sobrevive a la corrección por 39 comparaciones.
- **Su origen es la información, no la complejidad del modelo.** Una logística con 4 variables asiáticas logra casi lo mismo que la combinación de modelos.
- **Es un *nowcast*.** La predicción debe emitirse antes de la apertura de Nueva York, después del cierre asiático. Esa información también está en los futuros del S&P 500, que cotizan por la noche, así que **no es una ineficiencia explotable**: es una estimación mejor informada que la hecha al cierre.
- **La ventana de test se ha consultado en varias rondas** (sin decidir con ella). La prueba definitiva serán las predicciones registradas en vivo desde hoy.

### Decisión

- **A 1 sesión, dirección:** combinación calibrada (protocolo de validación con Holm).
- **A 1 sesión, retorno:** Ridge solo-Asia (protocolo); su ventaja en test no es significativa.
- **A 5, 20 y 60 sesiones:** sin cambios en la dirección.
- **Riesgo:** caída fuerte a 1 sesión y volatilidad a 5 sesiones con XGBoost más la sesión asiática.
- **Operación:** el flujo diario pasa a las **09:00 de Madrid**; la app marca las estimaciones que usan la sesión asiática y avisa si no estaba disponible.
- **Confianza en la dirección a 1 sesión:** sube a **Moderada**. Supera con significación a la frecuencia histórica en validación y test, con el IC95 % del AUC por encima de 0,5. No llega a "Alta" porque frente al mejor baseline (la logística, que ya incluye la sesión asiática) la ventaja adicional en el test no es significativa.

---

## Ronda 4 (2-dic-2026): horizontes de 5, 20 y 60 sesiones

### Análisis de potencia: qué mejora se puede llegar a demostrar

Es la mejora mínima detectable en log loss (5 % bilateral, potencia 80 %, varianza HAC del diferencial de pérdidas):

| Horizonte | Observaciones independientes en validación (2010-2020) | Mejora detectable en validación | Observaciones independientes en test (2021-2026) | Mejora detectable en test |
|---:|---:|---:|---:|---:|
| 1 | ~2.770 | 0,37 % | ~1.480 | 0,60 % |
| 5 | ~550 | 0,41 % | ~300 | 0,53 % |
| 20 | ~140 | 1,60 % | ~73 | 2,85 % |
| 60 | ~46 | 3,92 % | ~23 | 6,81 % |

En la literatura, las mejoras realistas a 1-3 meses rondan el 1 %. **A 20 y 60 sesiones ninguna mejora realista
puede confirmarse con 6 años de test**, aunque existiera. Por eso esta ronda amplía la validación hacia atrás.

### Qué se probó

| Idea | Resultado frente a la frecuencia histórica |
|---|---|
| *Nowcast* propagado: P = Φ((E[r₁ | Asia] + (h−1)·deriva) / σ̂ₕ), con σ̂ₕ de la volatilidad HAR | **Peor**: validación +0,6 % (h=5), +2,6 % (h=20), +5,2 % (h=60); también calibrado. Los retornos no son gaussianos (muchas subidas pequeñas, pocas caídas grandes) y el modelo infravalora la frecuencia de subidas |
| Modelos de opinión (AAII medio y relativo, distancia al objetivo Livingston, tendencia) | Sin mejora significativa (mejor caso −0,39 % a 20 sesiones en validación, p = 0,36; peor en test) |
| **Historia larga**: precio, tipos del Tesoro y macro point-in-time desde 1962; ajuste 1975-1989, **validación 1990-2020** (≈1.560 / 390 / 130 observaciones independientes) | **Ningún candidato supera al baseline tras Holm.** A 20-60 sesiones, la Ridge macro es peor (+2,6 % / +5,2 % de MSE) y la logística también (+0,9 % / +3,9 %) |

### Conclusión de la ronda 4

Tras cuatro rondas, unos 40 candidatos por horizonte, 12 fuentes de datos y una validación de 30 años, **la
dirección del S&P 500 a 5, 20 y 60 sesiones no es predecible mejor que su frecuencia histórica con datos
públicos.** Es el resultado esperable en un mercado eficiente y coincide con la literatura (Welch y Goyal, 2008).

Lo que sí aporta valor a esos horizontes es el **riesgo**:
- volatilidad con confianza Alta a 5 y 20 sesiones;
- rango del 80 % con confianza Alta a 5 y 20 y Moderada a 60;
- caída fuerte con confianza Alta a 5 sesiones.

La probabilidad de subida que se muestra a esos plazos es una frecuencia histórica **bien calibrada** (ECE de 0,004
a 5 sesiones y 0,02 a 20 en el test): es fiable como referencia, pero no contiene una señal sobre el momento actual.

Vías que podrían cambiar esta conclusión, todas fuera del alcance gratuito:
- datos de opciones detallados (skew y flujos);
- datos de flujos y posicionamiento institucional;
- un registro en vivo de varios años.

## Ronda 5 (2-dic-2026): investigación a fondo a 5, 20 y 60 sesiones

El plan y la regla de decisión se fijaron **antes** de ver resultados, en `ROUND5_PREREGISTRATION.md`. Incluye una
enmienda hecha antes de abrir la ventana de decisión. El detalle completo está en `ROUND5_REPORT.md`, que se genera
desde `reports/experiments/round5_evaluation.json`.

### Qué se añadió

**Datos**, todos *point-in-time*:
- Dow Jones industrial y de transportes, NYSE Composite, bonos largos (TLT), emergentes (EEM), *value* frente a
  *growth*;
- tipo de la Fed, diferencial de crédito BAA-AAA, M2, permisos de construcción y confianza del consumidor;
- valoraciones de Shiller (CAPE, beneficios y dividendos) con 6 meses de retraso de publicación.

**Variables nuevas**, 186 en total:
- RSI de 2, 9 y 21 sesiones, estocástico, ADX, Bollinger, CCI, rachas, z-scores, asimetría y curtosis, autocorrelación
  y *variance ratio*;
- volatilidad de Parkinson, percentiles de 10 años, *vol-of-vol*, *semivariance* y VIX frente a volatilidad realizada;
- regímenes de tendencia × volatilidad, *drawdown*, mercado bajista, corrección, recuperación y estrés;
- un modelo oculto de Markov de 2 estados reajustado cada año;
- el **calendario de la ventana futura** (cambios de mes, víspera de festivo, reuniones de la Fed);
- valoración: CAPE, *excess CAPE yield*, rentabilidad por dividendo y *Fed model*.

**Candidatos por horizonte**, en dos protocolos:
- **S**: entrenamiento desde 1991, ajuste 2000-2009, decisión 2010-2020 (554 / 138 / 46 observaciones independientes
  a 5 / 20 / 60 sesiones);
- **L**: historia desde 1955, ajuste 1975-1989, decisión 1990-2020 (1.562 / 390 / 130).

Se probaron:
- 8 finalistas basados en hipótesis;
- una batería de 9 modelos de dirección y 5 de retorno, con hiperparámetros elegidos por Optuna:
  - ElasticNet/L1, GAM con *splines*, Random Forest, Extra Trees, XGBoost, LightGBM, CatBoost, MLP y GRU con
    secuencias de 40 días;
- la media de la batería;
- una **mezcla bayesiana online** de todos los expertos, que actualiza sus pesos solo con resultados ya vencidos.

Cada candidato elige su calibración en la ventana de ajuste entre cinco métodos: ninguna, Platt, isotónica,
temperatura y contracción hacia la tasa base.

### Resultado: ningún candidato pasa la regla en ningún horizonte

Mejor candidato de cada horizonte y tarea, frente al mejor baseline de su ventana de decisión (Δ negativo = mejor):

| Horizonte | Tarea | Mejor candidato | Δ en decisión | p (Holm) | Δ en test | ¿Adopta? |
|---:|---|---|---:|---:|---:|---|
| 5 | Dirección | Calendario de la ventana futura (L) | −0,20 % | 0,18 (1,00) | +0,30 % | No |
| 5 | Retorno | Calendario de la ventana futura (L) | −0,37 % | 0,09 (0,74) | +0,22 % | No |
| 20 | Dirección | Calendario de la ventana futura (L) | −0,18 % | 0,62 (1,00) | +1,45 % | No |
| 20 | Retorno | Calendario de la ventana futura (L) | −0,41 % | 0,37 (1,00) | +0,97 % | No |
| 60 | Dirección | Tasa base por régimen (L) | −0,26 % | 0,59 (1,00) | −1,46 % | No |
| 60 | Retorno | Calendario de la ventana futura (L) | −0,77 % | 0,52 (1,00) | +2,70 % | No |

Las mejoras son pequeñas, no significativas y no se mantienen en el test. Las únicas diferencias significativas
tras Holm son **empeoramientos**:
- la media de la batería a 5 sesiones (+1,08 %, p Holm < 0,001);
- las valoraciones a 60 sesiones (+0,26 % en dirección, p Holm 0,002; +4,51 % en retorno, p Holm 0,03);
- LightGBM de historia larga en retorno a 60 sesiones (+6,56 %, p Holm 0,05);
- la mezcla online a 60 sesiones (+2,56 %, p Holm 0,08).

La producción no cambia: frecuencia histórica o logística de referencia en dirección, y la lineal en retorno.

### Lectura honesta

- **Más variables no ayudan.** Con todas las variables:
  - la logística de historia larga (102 variables) queda igual que la frecuencia histórica en 1990-2020: −0,05 %,
    −0,00 % y +0,86 % a 5, 20 y 60 sesiones;
  - la de 174 variables empeora: +5,29 % a 20 sesiones, p = 0,03.
- **Los modelos complejos no encuentran señal.** En el ajuste, casi todos eligieron la esquina de máxima
  regularización, es decir, un modelo casi constante. Por eso se amplió su espacio de búsqueda en la enmienda 1.
  - El mejor miembro individual en 2010-2020 fue XGBoost a 5 sesiones (−0,34 %), pero empeora en el test (+1,34 %).
  - La GRU, el MLP y los árboles no superan a la frecuencia histórica en ningún horizonte.
- **Las valoraciones no sirven a 3 meses.** El CAPE y la rentabilidad por dividendo predicen a 5-10 años (Shiller,
  Campbell). A 60 sesiones su efecto es significativamente negativo, porque el mercado ha estado "caro" casi todo
  1990-2020 y aun así ha subido.
- **Una curiosidad que no es evidencia.** La media de la batería a 60 sesiones ordena bien en 2010-2020: AUC 0,70
  [0,60-0,79]. Pero su log loss es peor (+1,76 %) y en el test el AUC baja a 0,57 [0,39-0,74]. Con 46 observaciones
  independientes y más de 50 candidatos, un AUC así es esperable por azar.
- **Lección sobre calibración.** El escalado por temperatura sin término independiente contrae las probabilidades
  hacia 0,5, no hacia la tasa base.
  - En 2000-2009, una década con pocas subidas, esa contracción "acertó" y se eligió para cuatro miembros a 60
    sesiones.
  - En 2010-2020 (75 % de subidas) les costó 10-11 puntos de log loss frente a la versión sin calibrar.
  - Ningún finalista lo eligió.
  - Para futuros experimentos, la calibración debe contraer hacia la tasa base, no hacia 0,5.

### Qué métricas importan en cada horizonte (objetivo A)

| Objetivo | 5 sesiones | 20 sesiones | 60 sesiones |
|---|---|---|---|
| Decidir entre modelos de dirección | Log loss | Log loss | Log loss |
| Fiabilidad de la probabilidad | ECE, pendiente de calibración, calibración por régimen | Igual, con IC amplios (≈140 observaciones independientes en 2010-2020) | Igual, con IC muy amplios (≈46): solo detecta errores grandes |
| Capacidad de ordenar | AUC con IC de *block bootstrap* | AUC con IC | AUC poco informativo (IC de ±0,1) |
| Acierto, precisión, *recall*, F1 | Engañosos: con tasa base del 57 % decir siempre "sube" acierta el 57 % | Igual (tasa base 64 %) | Igual (tasa base 68-75 %); F1 máximo prediciendo siempre "sube" |
| Retorno esperado | MSE / R² fuera de muestra frente a la media histórica; Clark-West | Igual | Igual |
| Estabilidad | % de años en los que mejora al baseline | Igual | Poco fiable (1-4 observaciones independientes por año) |

### Fiabilidad de la probabilidad publicada

Esta parte se aplica a los modelos actuales de producción y no cambia la selección. Datos en
`reports/reliability_summary.json`, que la app muestra en la tarjeta "Evidencia histórica de esta probabilidad".

**Calibración global.** Cuando el sistema dijo 55-60 % a 5 sesiones en el test, el índice subió el 58,2 % de las
veces (IC 95 % 52,6-63,7 %), así que está bien calibrado.

**Por régimen** aparecen fallos que el promedio oculta:
- **5 sesiones, volatilidad media, 2010-2020:** la probabilidad media fue 56,6 % y subió el 65,7 % de las veces
  (IC 58-72 %). Infravalora las subidas.
- **1 sesión, test, volatilidad alta:** 56,1 % frente a 50,2 % (IC 46-54 %). Es sobreconfiado.
- **1 sesión, test, tendencia bajista:** 56,4 % frente a 48,2 % (IC 43-54 %). Es sobreconfiado.
- **60 sesiones, volatilidad alta, 2010-2020:** 68,0 % frente a 88,6 % (IC 60-98 %). Está dentro del IC, pero muy
  por debajo de lo ocurrido: los rebotes tras el estrés.

La app avisa cuando, en el régimen actual, la probabilidad publicada ha quedado fuera de su IC en el backtest de
2000 a hoy.

**Rango del 80 % con conformal adaptativo por régimen (ACI).** No mejora en la validación:
- a 5 sesiones la peor desviación por régimen se queda en 1,1 %;
- a 20 sesiones empeora de 2,4 % a 3,6 %;
- a 60 sesiones empeora de 4,0 % a 7,7 %, con más pérdida *pinball*.

Por tanto se queda como diagnóstico, según lo preregistrado. El rango actual, escalado por volatilidad, ya cubre el
78-81 %.

### Conclusión de la ronda 5

Cinco rondas, más de 50 candidatos de dirección por horizonte, 186 variables, una docena de familias de modelos,
regímenes, mezclas online y 30 años de validación llevan a la misma conclusión que la ronda 4:
- **a 5, 20 y 60 sesiones, la dirección y el retorno del S&P 500 no se predicen mejor que su frecuencia o media
  histórica con datos públicos**;
- las mejoras observadas (−0,2 % a −0,8 %) están por debajo de la mejora mínima detectable incluso en la validación
  de 30 años: unos 0,25 %, 0,95 % y 2,3 % a 5, 20 y 60 sesiones, escalando por √n la de 2010-2020 de la ronda 4;
- además, no se repiten en el test.

Lo que sí aporta la ronda es **saber cuándo fiarse de la probabilidad**: tablas de evidencia con IC honestos y
calibración por régimen.

Vías pendientes:
- el registro en vivo (la única validación limpia que queda);
- datos de opciones detallados y flujos;
- una fuente de beneficios más actual que Shiller, cuyas valoraciones llegan solo hasta marzo de 2026.

## Rondas 6 y 7 (2-dic-2026): investigación preregistrada a 5, 20 y 60 sesiones

Detalle en `ROUND6_REPORT.md` y `ROUND7_REPORT.md`. Resumen:
- **Ronda 6:** ninguna mejora en dirección ni retorno. Encontró defectos de método: el Platt sin restricciones
  invierte la mayoría de las series (el AUC de 0,698 a 60 sesiones de la ronda 5 era un artefacto de esa inversión),
  los efectos de régimen cambian de signo entre décadas y las primeras publicaciones de ALFRED mezclan años base.
- **Ronda 7: primera mejora a 5 sesiones.** La sesión asiática posterior al cierre de Nueva York, descontada su
  reacción al retorno de t y escalada por la volatilidad, entra como desplazamiento de un único parámetro sobre la
  frecuencia histórica. Resultados (`reports/experiments/round7/decision.json`):
  - −0,36 % de log loss frente a la frecuencia histórica en 2010-2020, con p Holm de 0,0001;
  - −0,34 % frente a producción en el test.

  La selección estándar también lo elige (`models/selection.json`). **Está en producción desde el 2-dic-2026**
  como `asia_shift`. Es una mejora pequeña: la probabilidad se mueve 1,2 puntos de media. A 20 y 60 sesiones sigue
  sin haber mejora.
