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
