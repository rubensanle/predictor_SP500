# Ronda 6 — Plan de investigación (5, 20 y 60 sesiones)

Fecha: 2 de diciembre de 2026. Las reglas vinculantes (ventanas, finalistas, criterios de adopción) están en
`ROUND6_PREREGISTRATION.md`. Este documento explica el porqué: qué dejó abierto la ronda 5, qué ha encontrado la
auditoría y qué se va a probar en cada fase.

## 1. Auditoría del trabajo anterior

### 1.1 Lo que se ha comprobado frente al código y los resultados

| Afirmación de la documentación | Comprobación | Resultado |
|---|---|---|
| A 5/20/60 sesiones ningún finalista de la ronda 5 supera al baseline tras Holm | `reports/experiments/round5_evaluation.json`: `adopt = False` en los 9 finalistas de cada horizonte | Coincide |
| Las únicas diferencias significativas de la ronda 5 son empeoramientos | `r5_zoo` a 5 sesiones +1,08 % (p Holm 0,0007); `r5_mix` a 60 +2,56 % (p Holm 0,079); `r5_valuation` a 60 +0,26 % (p Holm 0,0023) | Coincide |
| La producción a 5/20/60 es la frecuencia histórica o un baseline lineal | `models/selection.json`: `hist_mean`, `logistic` y `hist_mean` | Coincide |
| La calibración usa solo información pasada | `walk_forward_calibrate`: el calibrador del año Y usa filas con `end_date` < 1-ene-Y | Correcto, sin fuga |
| Macro *point-in-time* | `clean._macro_pit` usa la primera publicación ALFRED y la sesión siguiente a `realtime_start`; ICSA solo existe desde jun-2009 y NFCI desde jun-2011 (primera *vintage*) | Correcto. Antes de esas fechas las variables valen NaN: no son útiles en 2000-2009 y no hay fuga |
| HMM sin información futura | `test_hmm_features_are_point_in_time` (recalcula con la serie truncada) | Correcto |

### 1.2 Auditoría A: el AUC de 0,698 a 60 sesiones no es una señal

Fuente: `reports/experiments/round6/audit_auc60.json` y `docs/figures/round6/audit_auc60.png`.

| `r5_zoo`, 60 sesiones | 2000-2009 | 2010-2020 | 2015-2020 | Test |
|---|---|---|---|---|
| AUC agrupado sin calibrar | 0,389 | 0,394 | 0,250 | 0,389 |
| AUC agrupado calibrado (Platt) | 0,390 | **0,698** [0,60-0,79] | 0,797 | 0,572 |
| AUC medio dentro de cada año, sin calibrar | 0,630 | 0,342 | 0,266 | 0,453 |
| AUC medio dentro de cada año, calibrado | 0,507 | 0,658 | 0,734 | 0,547 |
| AUC de una predicción que solo conserva el nivel medio de cada año (calibrada) | 0,379 | 0,621 | 0,714 | 0,602 |

Lectura:
1. **El modelo sin calibrar es anti-predictivo** de forma estable (AUC agrupado ≈ 0,39 en todas las ventanas).
2. **El calibrador lo invirtió.** El Platt *walk-forward* aprendió pendientes negativas todos los años, de −1,45 en
   2004 a −3,0 en 2024. La ordenación favorable de 2010-2020 es la inversión de una ordenación desfavorable.
3. **Gran parte del AUC es nivel entre años.** Solo con el nivel medio anual de la predicción calibrada ya se obtiene
   0,621 en 2010-2020: el AUC agrupado premia que el calibrador suba la probabilidad en años alcistas.
4. **La relación cambia de signo entre décadas.** Dentro de cada año y sin calibrar, el AUC fue 0,63 en 2000-2009 y
   0,34 en 2010-2020.
5. **Es el máximo de 93 candidatos.** En 2010-2020, el percentil 95 de los AUC de todos los candidatos de las rondas
   1-5 a 60 sesiones es 0,604 y la mediana es 0,471.
6. **El log loss es peor** que el de la frecuencia histórica (+1,76 %). Una ordenación sin calibración utilizable no
   es una ventaja.
7. **Concentración por régimen** (2010-2020). Tras tendencia bajista, la frecuencia de subidas a 60 sesiones fue del
   87,7 %, frente al 73,1 % con tendencia alcista. Es un rebote tras caídas de una sola década: se registra como
   hipótesis *post hoc* H6-P1, que debe confirmarse fuera de esa ventana.

**Fallo de diseño detectado.** El calibrador Platt podía invertir el signo del modelo. No invalida decisiones
anteriores, porque ningún candidato calibrado se adoptó. Pero hace que el AUC calibrado de cualquier candidato sea
engañoso, así que la ronda 6 solo admite calibradores con pendiente ≥ 0.

### 1.3 Auditoría C: por qué los modelos acaban casi constantes

Fuente: `reports/experiments/round6/diag_near_constant.json`. Se usan solo las ventanas de ajuste, con logística
*walk-forward* con las mismas particiones, purgado y embargo. La nula sale de desplazar circularmente el objetivo
12 veces en bloques de 378 sesiones.

**Variables individuales.**

| Protocolo y horizonte | Variables | Mejor habilidad observada | Máximo medio de la nula | P(máx. nulo ≥ observado) | Variables con habilidad > 0 | Ídem bajo la nula |
|---|---|---|---|---|---|---|
| S, 5 | 133 | 0,70 % | 0,57 % | 0,42 | 23 % | 19 % |
| S, 20 | 133 | 1,79 % | 1,77 % | 0,42 | 17 % | 18 % |
| S, 60 | 133 | 5,36 % | 6,28 % | 0,75 | 20 % | 15 % |
| L, 5 | 75 | 0,30 % | 0,34 % | 0,58 | 13 % | 31 % |
| L, 20 | 75 | 0,86 % | 0,86 % | 0,42 | 20 % | 29 % |
| L, 60 | 75 | 2,98 % | 2,31 % | 0,25 | 28 % | 23 % |

**La mejor variable de cada caso no se distingue del mejor resultado que produce el azar.** Las del primer puesto
(`div_yield` en S a 20 y 60, `indpro_yoy` en L a 60) tienen la habilidad que cabe esperar del máximo de entre
75-133 variables sin información.

**Todas las variables juntas** (logística L2, en % de log loss frente al intercepto):

| Protocolo y horizonte | n efectivo final | Dentro de muestra (C = 0,001) | Fuera de muestra (C = 0,001) | Fuera de muestra (C = 1) |
|---|---|---|---|---|
| S, 5 | 958 | +4,5 % | −4,3 % | −153 % |
| S, 20 | 239 | +12,1 % | −16,6 % | −398 % |
| S, 60 | 79 | +23,9 % | −22,8 % | −464 % |
| L, 5 | 1.760 | +3,9 % | −0,5 % | −6,7 % |
| L, 20 | 440 | +6,2 % | −1,5 % | −34 % |
| L, 60 | 146 | +13,1 % | +0,9 % | −61 % |

**Coste esperado de estimar k coeficientes.** La aproximación AIC, k/(2·n/h), en % de la entropía de la tasa base:
- con las 133 variables de S a 60 sesiones es del 130 %;
- con 5 variables, del 4,9 %;
- las mejoras plausibles rondan el 1 %.

**Conclusión C.** Los modelos complejos se acercan a la frecuencia histórica porque es lo óptimo en estas
condiciones: no hay señal individual distinguible del azar y el tamaño efectivo es pequeño. No se debe a un fallo de
optimización ni a una regularización excesiva. Con 46-80 observaciones independientes a 60 sesiones, cualquier modelo
que no contraiga casi del todo pierde fuera de muestra.

Implicaciones para la ronda 6:
- no repetir baterías de modelos flexibles;
- trabajar con muy pocos parámetros elegidos *a priori*: modelos estructurales y conjuntos de 10 variables de la
  literatura;
- buscar señal donde sí existe: magnitud y volatilidad;
- dar más peso a la calibración y la fiabilidad que a la discriminación.

### 1.4 Limitaciones de las rondas anteriores que la ronda 6 aborda

| Limitación | Cómo se aborda |
|---|---|
| Calibradores que pueden invertir o contraer hacia 0,5 | Estudio B: doce métodos, con restricción de signo y prior bayesiano escalado por n/h |
| Solo se modelaba la dirección y el retorno bruto | Línea 1: objetivos de magnitud, de dirección sin deriva, ajustados por volatilidad y escenarios |
| Aportación de las fuentes medida solo dentro de modelos ricos | Línea 3: aportación incremental por grupo sobre un núcleo, con nula, para dirección y magnitud |
| Regímenes probados con cortes duros | Línea 2: puerta suave, OOD y análisis condicional *point-in-time* |
| La confianza se medía, pero no se usaba | Línea 5: contracción por OOD y desacuerdo, abstención con curvas de cobertura, conformal de Mondrian |
| Horizontes independientes | Línea 6: logística multitarea jerárquica y coherencia entre horizontes |

## 2. Fases

| Fase | Contenido | Ventanas que se miran | Salida |
|---|---|---|---|
| 0. Auditoría | A, C y comprobaciones de la §1.1 | ajuste (+ forense de resultados publicados) | §1 de este documento |
| 1. Calibración | B: 12 calibradores sobre las predicciones OOS sin calibrar de las rondas 1-5 | ajuste → congelar → decisión y test | `ROUND6_CALIBRATION_REPORT.md` |
| 2. Objetivos y variables | Línea 1 (objetivos alternativos), línea 3 (grupos, auditoría *point-in-time*) | ajuste | `ROUND6_FEATURE_ANALYSIS.md` |
| 3. Regímenes, arquitecturas, confianza, horizontes | Líneas 2, 4, 5 y 6 | ajuste | `ROUND6_REGIME_ANALYSIS.md`, `ROUND6_MODEL_COMPARISON.md` |
| 4. Decisión | Filtro anidado → Anexo A congelado → regla de §6 del preregistro → veto de test | decisión, después test | `ROUND6_STATISTICAL_ANALYSIS.md` |
| 5. Informe | Registro, gráficos, recomendaciones y resumen ejecutivo | — | `ROUND6_REPORT.md`, `ROUND6_FINAL_RECOMMENDATIONS.md` |

## 3. Experimentos por línea

Los identificadores son los del registro central (`docs/ROUND6_EXPERIMENT_TRACKER.csv`).

**Auditoría y calibración**
- R6-A01: AUC de 0,698 (hecho).
- R6-C01-*: habilidad univariante frente a la nula y brecha dentro/fuera de muestra (hecho).
- R6-B01-*: elección del calibrador por protocolo y horizonte.
- R6-B02: cuándo funciona cada método, según la dispersión de la predicción sin calibrar.
- R6-B03: calibración por régimen frente a global.
- R6-B04: tablas de fiabilidad por intervalo de probabilidad × régimen × horizonte.

**Línea 1: objetivos alternativos** (por horizonte; logística `STRUCT_S` y `STRUCT_L`; frente a la frecuencia
incondicional)
- R6-L1-up: subida (referencia).
- R6-L1-upm, R6-L1-dnm: subida o caída > m.
- R6-L1-ext: |r| > e.
- R6-L1-drift: r > media histórica de entrenamiento (tasa base ≈ 50 %: dirección sin el efecto nivel).
- R6-L1-scen: tres escenarios (< −m, intermedio, > m), con log loss multinomial.
- R6-L1-voladj: retorno ajustado por volatilidad, con R² OOS.
- R6-L1-q50: mediana del retorno, con pérdida *pinball*.
- No se repiten la volatilidad futura, la caída fuerte (r < −e) ni el rango del 80 %, que ya están en el bloque A
  (`RISK_REPORT.md`). Se citan como referencia.
- P(caída) = 1 − P(subida): tiene el mismo log loss y no es un experimento distinto.

**Línea 3: grupos de variables y *point-in-time***
- R6-L3-*: núcleo + grupo frente al núcleo, para subida, movimiento extremo y log-volatilidad. Grupos:
  - volatilidad implícita;
  - tipos y curva;
  - crédito;
  - divisas y materias primas;
  - macro;
  - posicionamiento y sentimiento;
  - amplitud e índices;
  - valoración;
  - calendario.
- Nula por desplazamiento.
- Tabla de disponibilidad, publicación, revisiones y retrasos por fuente.

**Línea 2: regímenes**
- R6-L2-cond: habilidad y calibración de la producción y de los finalistas por régimen *point-in-time*:
  - volatilidad;
  - tendencia;
  - mercado lateral;
  - giro de tendencia;
  - ciclo (desempleo);
  - tipos subiendo o bajando;
  - estrés de crédito;
  - amplitud (RSP/SPY).
- R6-L2-moe: `r6_moe_L`.
- R6-L2-ood: ¿empeora el error en días fuera de distribución?
- R6-P1: confirmación de la hipótesis *post hoc* del rebote.

**Línea 4: arquitecturas**
- `r6_driftvol_L` (dirección + volatilidad).
- `r6_moe_L`.
- `r6_voladj_L` (retorno + volatilidad).
- `r6_base_ewma_L` (nivel adaptativo).
- No se ejecutan, por la auditoría C y los resultados de la ronda 5:
  - GBM con Optuna;
  - redes recurrentes, TCN y Transformers;
  - otra mezcla dinámica (`r5_mix` empeoró).

**Línea 5: confianza y fiabilidad**
- R6-L5-ood: `r6_ood_shrink_L`.
- R6-L5-sel: `r6_selective_L`, con curvas de cobertura y riesgo.
- R6-L5-dis: el desacuerdo como indicador.
- R6-L5-conf: conformal de Mondrian por régimen para el rango del 80 %.
- R6-L5-evid: ¿cuando se dice 55-60 %, sube un 55-60 % de las veces?, por horizonte y por régimen.

**Línea 6: horizontes**
- `r6_multitask_L`.
- R6-L6-coh: coherencia de P(subida) entre horizontes.
- No se usa la predicción a 5 sesiones como variable para 20 o 60, porque no tiene habilidad (auditoría C).

## 4. Presupuesto y criterios de parada

- Todos los modelos de las fases 2-3 son lineales o tienen como máximo seis parámetros por variable. La fase 2
  completa cabe en minutos.
- Nada de búsquedas grandes: los únicos hiperparámetros son C, κ, τ y la vida media, cada uno con 3-4 valores
  fijados de antemano.
- Una línea se cierra cuando su hipótesis queda contestada en la ventana de ajuste, aunque sea con un resultado
  negativo. Solo los candidatos que pasan el filtro llegan a la decisión.
- Sin datos de pago. PMI e ISM no tienen una versión histórica gratuita *point-in-time*, y la amplitud
  Advance/Decline no tiene una fuente gratuita fiable: se documentan como límites.
