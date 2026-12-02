# Ronda 6 — Preregistro (5, 20 y 60 sesiones)

Fecha: 2 de diciembre de 2026. Este documento se escribe **después** de la auditoría A y C y **antes** de evaluar
en las ventanas de decisión cualquier candidato, calibrador, objetivo o indicador nuevo de la ronda 6. Fija las
hipótesis, las definiciones, la forma de elegir finalistas y las reglas de decisión. El plan razonado está en
`ROUND6_RESEARCH_PLAN.md`.

## 0. Qué se ha visto ya (transparencia)

| Material | Visto antes de este documento | Consecuencia |
|---|---|---|
| Resultados de las rondas 1-5 en 2010-2020, 1990-2020 y test | Sí (todas las rondas) | Una hipótesis motivada por esos resultados es *post hoc*: necesita confirmación en ventanas no usadas para formularla (§8) |
| Auditoría A (AUC 0,698 de `r5_zoo` a 60 sesiones) | Sí: 2000-2009, 2010-2020 y test | Análisis forense de un resultado ya publicado; no elige nada |
| Auditoría C (modelos casi constantes) | Solo ventanas de ajuste (2000-2009 y 1975-1989) | Exploración permitida |
| Estudio de calibración B | Se resume primero solo en ventanas de ajuste. La elección se congela en `reports/experiments/round6/calibration_tune.json` antes de resumir decisión y test | — |
| Test 2021-hoy | Consultado como informe en varias rondas | Solo sirve como **veto** (§6) y nunca para elegir |

## 1. Referencia de producción (no cambia salvo que se cumpla §6)

| Horizonte | Dirección (P de subida) | Retorno esperado | Riesgo |
|---|---|---|---|
| 5 | `hist_mean` (frecuencia histórica) | `linear` | bloque A adoptado |
| 20 | `logistic` (baseline lineal) | según `models/selection.json` | bloque A adoptado |
| 60 | `hist_mean` | según `models/selection.json` | bloque A adoptado |

## 2. Protocolos y ventanas (iguales a la ronda 5)

| Protocolo | Entrenamiento | Ajuste (todas las elecciones) | Decisión | Test (solo veto) |
|---|---|---|---|---|
| Estándar (S) | desde 1991 | OOS 2000-2009 | OOS 2010-2020 | 2021-hoy |
| Largo (L) | desde 1955 | OOS 1975-1989 | OOS 1990-2020 | 2021-hoy |

- Pliegues anuales con ventana expansiva; purgado `pos + h + 5 < inicio del pliegue` (embargo de 5 sesiones).
- **Ninguna elección** (variables, hiperparámetros, umbrales, calibradores, finalistas, umbrales de abstención) usa
  las ventanas de decisión ni el test.
- **Aislamiento entre protocolos.** La ventana de decisión L (1990-2020) contiene la de ajuste S (2000-2009). Un
  candidato L no puede usar decisiones tomadas con datos de 2000-2009. Sus elecciones salen solo de 1975-1989 o
  se fijan *a priori* en este documento.

## 3. Definiciones fijadas *a priori*

**Umbrales de los objetivos alternativos** (≈ 0,4 σ y ≈ 1,2 σ del retorno del horizonte; los extremos coinciden con
los umbrales de caída ya configurados en el bloque A):

| h | Movimiento moderado *m* | Movimiento extremo *e* |
|---|---|---|
| 5 | 1 % | 3 % |
| 20 | 2 % | 5 % |
| 60 | 4 % | 10 % |

**Conjuntos estructurales de variables** (predictores clásicos de la literatura: Welch y Goyal, Bollerslev-Tauchen-Zhou
para la prima de varianza, Moskowitz et al. para el *momentum* de serie temporal):
- `STRUCT_S` (10): `log_rv_20`, `vix_level`, `vrp_20`, `dist_sma200`, `drawdown_52w`, `mom_12_1`, `term_10y_3m`,
  `default_spread`, `div_yield`, `real_fed_funds`.
- `STRUCT_L` (10): `log_rv_20`, `rv_250`, `dist_sma200`, `drawdown_52w`, `mom_12_1`, `term_10y_3m`, `default_spread`,
  `div_yield`, `real_fed_funds`, `indpro_yoy`.
- Núcleo para el análisis incremental por grupos: `log_rv_20`, `dist_sma200`, `mom_12_1`.

**Modelos lineales.** Logística o Ridge con L2, variables estandarizadas e imputadas con la mediana dentro de cada
pliegue. La fuerza de regularización C ∈ {0,001; 0,01; 0,1} se elige en la ventana de ajuste del protocolo.

**Calibración.** El método se elige con la regla congelada en el código (`r6_calib.choose_method`): la menor mediana
del Δ de log loss frente a sin calibrar en la ventana de ajuste, entre los métodos que no pueden invertir el modelo
(se excluye `platt` sin restricción). Si otro está a menos de 0,05 puntos, gana el de menos parámetros. Cada
finalista elige después entre {sin calibrar, método elegido} en su ventana de ajuste.

**Indicador fuera de distribución (OOD).** Distancia de Mahalanobis del vector `STRUCT_*` del día frente a la
distribución de entrenamiento del pliegue (covarianza con contracción de Ledoit-Wolf), expresada como percentil de
las distancias de entrenamiento.

**Desacuerdo.** Desviación típica entre las predicciones de los miembros de la batería (S) o de los finalistas
lineales (L) del mismo día.

## 4. Hipótesis

| Id | Hipótesis | Por qué podría funcionar | h | Métrica |
|---|---|---|---|---|
| H6-B | Un calibrador que no invierte el modelo y está regularizado no empeora a la predicción sin calibrar, como sí hacían Platt e isotónica | La auditoría A mostró pendientes de Platt negativas todos los años; las etiquetas solapadas valen n/h observaciones | 5, 20, 60 | Δ log loss |
| H6-L1 | Los objetivos de **magnitud** (movimiento extremo, caída o subida moderada) contienen información predecible; los de **dirección pura** (subida, superar la deriva histórica) no | La volatilidad es predecible (bloque A) y la dirección casi no | 5, 20, 60 | habilidad de log loss frente a la frecuencia incondicional |
| H6-L1b | El retorno ajustado por volatilidad (r/σ̂) se predice mejor que el retorno bruto | El MSE del retorno bruto está dominado por los periodos de volatilidad alta | 20, 60 | R² OOS |
| H6-L3 | Hay grupos de variables con aportación incremental sobre el núcleo, distintos para dirección y para magnitud | Crédito, volatilidad implícita y curva reflejan aversión al riesgo | 5, 20, 60 | Δ habilidad frente al núcleo, nula por desplazamiento |
| H6-L4a | P(subida) = Φ(μ̄·h / σ̂ₕ): deriva constante y volatilidad prevista, sin pendientes estimadas | Usa solo la parte predecible (volatilidad); sin ruido de estimación en la dirección | 20, 60 | log loss |
| H6-L2 | Una mezcla de dos expertos con puerta suave según la volatilidad mejora al modelo global | La relación entre variables y retorno cambia con el régimen | 20, 60 | log loss |
| H6-L5a | Contraer hacia la frecuencia base cuando el día está fuera de distribución, o cuando los modelos discrepan, reduce el log loss | Los errores grandes se concentran en situaciones poco representadas | 5, 20, 60 | log loss, cobertura |
| H6-L5b | Los intervalos conformales de Mondrian por tercil de volatilidad mejoran la cobertura condicional del rango del 80 % | El método global cubre de más en calma y de menos en tensión | 5, 20, 60 | cobertura por régimen, anchura |
| H6-L6 | Una logística multitarea (pendientes comunes a los tres horizontes con desviaciones penalizadas) mejora a la independiente | Comparte señal entre horizontes y reduce el ruido de estimación | 20, 60 | log loss |
| H6-P1 (*post hoc*) | A 60 sesiones, P(subida) es mayor tras tendencia bajista con volatilidad alta | Observado en 2010-2020 (auditoría A) | 60 | frecuencia por celda |

Las líneas sin hipótesis suficiente no se ejecutan, y se explica por qué en el informe:
- más baterías de GBM u Optuna: la auditoría C muestra que el sobreajuste domina;
- Transformers y TCN: la GRU de la ronda 5 no aportó y el tamaño efectivo es de 46-1.562 observaciones;
- usar la predicción a 5 sesiones como variable para 20 o 60: la de 5 sesiones no tiene habilidad.

## 5. Finalistas: cómo se eligen

Lista cerrada de candidatos de dirección (por horizonte):

| Candidato | Protocolo | Definición |
|---|---|---|
| `r6_struct_S` | S | Logística L2 con `STRUCT_S` |
| `r6_struct_L` | L | Logística L2 con `STRUCT_L` |
| `r6_driftvol_L` | L | Φ(μ̄·h / σ̂ₕ). μ̄ es la media del retorno logarítmico diario de entrenamiento; σ̂ₕ es la volatilidad prevista por una regresión HAR (log-volatilidad realizada a 5, 20 y 60 sesiones) ajustada en el pliegue |
| `r6_moe_L` | L | Dos expertos logísticos con `STRUCT_L` y una puerta σ(γ₀ + γ₁·`log_rv_20`), ajustados conjuntamente con L2 |
| `r6_multitask_L` | L | Logística conjunta 5/20/60 con interceptos por horizonte, pendientes comunes y desviaciones por horizonte penalizadas ×10 |
| `r6_base_ewma_L` | L | Frecuencia histórica de subidas con ponderación exponencial (vida media de 5, 10 o 20 años, elegida en el ajuste) |
| `r6_recal_S` / `r6_recal_L` | S / L | El candidato existente con menor log loss en la ventana de ajuste tras la calibración elegida en B |
| `r6_ood_shrink_L` | L | El mejor candidato L del ajuste, contraído hacia la frecuencia base según el percentil OOD: q = b + (p − b)·exp(−κ·max(0, pct − 0,9)/0,1), con κ ∈ {0, 1, 3, 10} elegido en el ajuste |
| `r6_selective_L` | L | El mismo candidato con abstención: q = p si \|p − b\| ≥ τ y q = b si no; τ es un percentil de \|p − b\| del ajuste ∈ {0, 25, 50, 75} |

Retorno esperado:
- `r6_ridge_struct_L`: Ridge con `STRUCT_L`;
- `r6_voladj_L`: Ridge sobre r/σ̂, multiplicado después por σ̂.

**Filtro anidado.** Un candidato pasa a la evaluación de decisión solo si, en la ventana de ajuste de su protocolo,
su pérdida es menor que la del mejor baseline de esa ventana. La lista de los que pasan, con su configuración, se
congela en `reports/experiments/round6/finalists.json`. En el Anexo A de este documento se anotan su huella SHA-256
y la fecha, **antes** de calcular ninguna métrica de decisión.

## 6. Regla de adopción para producción (dirección y retorno)

Un finalista sustituye a la elección de producción de su horizonte y tarea solo si cumple todas estas condiciones:
1. En **su** ventana de decisión reduce la pérdida (log loss o MSE) frente al mejor baseline de esa ventana.
2. El p-valor de Diebold-Mariano (HAC con h − 1 retardos), **ajustado por Holm entre todos los finalistas de la
   ronda 6** de ese horizonte y tarea, es < 0,10.
3. En 2010-2020 no empeora la pérdida de la elección de producción actual.
4. **Veto de test (nuevo).** En 2021-hoy su pérdida es menor que la de producción, como estimación puntual. Solo se
   examina para el candidato que cumple 1-3 con menor pérdida de decisión. Si no lo cumple, no se adopta ninguno: no
   se pasa al siguiente.
5. **Sin inversión (nuevo).** Su pendiente de calibración en la ventana de decisión es positiva.

Aunque un candidato cumpla la regla, la sustitución no es automática. Se recomienda en
`ROUND6_FINAL_RECOMMENDATIONS.md` y su paso a producción requiere la autorización del usuario.

Por transparencia se informan también el p-valor de Holm sobre **todos** los candidatos de las rondas 1-6 y la
potencia: el efecto mínimo detectable en cada ventana con su tamaño efectivo n/h.

## 7. Reglas para salidas nuevas (no sustituyen a producción)

**Objetivo alternativo** (línea 1). Se recomienda como salida informativa nueva si cumple todo lo siguiente:
- pasó el filtro de ajuste;
- en su ventana de decisión mejora a su frecuencia incondicional con p de DM ajustado por Holm < 0,10 entre los
  objetivos alternativos de ese horizonte;
- en el test su Δ es < 0;
- no es redundante: su correlación con la probabilidad de caída fuerte ya en producción es < 0,9.

**Indicador de confianza** (desacuerdo, OOD o \|p − b\|). Se recomienda si cumple todo lo siguiente:
- en la ventana de decisión, la ventaja del modelo sobre la frecuencia base es distinta entre el tercio alto y el
  tercio bajo del indicador, con p de *bootstrap* por bloques ajustado por Holm entre indicadores < 0,10;
- el signo se repite en el test.

**Intervalos de Mondrian** (H6-L5b). Se recomiendan si, en decisión y en test, reducen el error de cobertura medio
por tercil de volatilidad sin ensanchar la anchura media más de un 10 %.

## 8. Hipótesis *post hoc*

Una regularidad vista en 2010-2020 o 1990-2020 (como H6-P1) solo cuenta como confirmada si aparece, con el mismo
signo y un IC por *bootstrap* de bloques que excluya cero, en dos ventanas independientes:
- 1955-1989, que es entrenamiento y ajuste L y nunca se usó para formularla;
- el test 2021-hoy.

## 9. Categorías de resultado (se informan por separado)

1. **Mejor resultado observado**: el mínimo de la pérdida entre todos los probados (sesgado por selección).
2. **Mejora en validación**: cumple la condición 1.
3. **Mejora estadísticamente significativa**: cumple 1 y 2.
4. **Mejora confirmada en test**: cumple 1-5.
5. **Mejora relevante**: cumple 1-5 y además cambia la probabilidad mostrada al usuario en ≥ 5 puntos al menos el
   10 % de los días. Es una herramienta informativa, no de inversión, así que no se evalúa una estrategia.

## 10. Estadística

- Diebold-Mariano con varianza HAC de Newey-West y h − 1 retardos (`stats_tests.diebold_mariano`).
- *Bootstrap* por bloques circulares de longitud max(20, 2h).
- Tamaño efectivo n/h en todos los intervalos de la tabla de evidencia.
- Nulas por desplazamiento circular del objetivo en bloques de 378 sesiones para la exploración (auditoría C, línea 3).
- Holm dentro de cada familia preregistrada:
  - finalistas por horizonte y tarea;
  - objetivos alternativos por horizonte;
  - indicadores de confianza.

## 11. Protección de producción

- Código en `src/research/` y `scripts/run_round6.py`, que nada de producción importa.
- Salidas en `reports/experiments/round6/`, `data/processed/backtest/round6_*.parquet`, `docs/ROUND6_*` y
  `docs/figures/round6/`.
- No se tocan:
  - `models/`;
  - `configs/` (en particular la regla de selección);
  - la app y la API;
  - `predictions.db`;
  - la tarea programada;
  - `publish_artifacts`.
- No se hacen commits ni se publica nada sin autorización.

## 12. Enmiendas

Cualquier cambio de este documento se añade como enmienda fechada y explica qué se había visto hasta ese momento.
No se admiten enmiendas sobre una familia cuyas métricas de decisión ya se han calculado.

**Enmienda 1 (2026-12-02, antes de la fase de ajuste de dirección).** En ese momento ya se habían calculado las
métricas de decisión de la familia de calibración B, pero no las de ningún finalista. La auditoría *point-in-time*
de la línea 3 detectó un error de datos: las primeras publicaciones de ALFRED mezclan años base. Cuando la agencia
cambia la base de un índice (CPI en 1988, INDPRO y PAYEMS varias veces, M2 en 1983 y 1996), la variación interanual
o trimestral calculada sobre primeras publicaciones compara niveles de bases distintas. Se detectaron 20 cambios de
base (`reports/experiments/round6/pit_rebase_events.json`). Decisiones:
- todos los modelos **nuevos** de la ronda 6 se entrenan con esas variables a NaN durante las ventanas afectadas
  (`r6_pit_fix.corrected_features`), sin mirar ningún resultado de decisión;
- las series OOS ya existentes de las rondas 1-5 (baselines, producción y `r6_recal_*`) se usan tal cual, porque
  son las que existían. El impacto medido en los modelos de producción es ≤ 0,3 % de log loss
  (`ROUND6_FEATURE_ANALYSIS.md`);
- la corrección no se aplica a producción: requiere autorización y, para hacerla bien, las *vintages* completas.

**Enmienda 2 (2026-12-02, misma fase).** Interpretación de §5 que aplicó el código al congelar:
- "el mejor candidato L del ajuste" para `r6_ood_shrink_L` y `r6_selective_L` es el mejor de los modelos **nuevos**
  L de la ronda 6 (`struct`, `moe`, `multitask`, `driftvol`, `base_ewma`). No es una serie recalibrada de rondas
  anteriores, porque el percentil OOD solo existe para los modelos que se entrenan aquí;
- para `r6_recal_*`, la calibración se elige serie a serie entre `none` y el método elegido en la fase B para ese
  protocolo y horizonte, y se queda la de menor log loss de ajuste;
- en los objetivos alternativos, `up`, `crash_ref` y `ret` son referencias, no finalistas:
  - `up` es el objetivo actual;
  - `crash_ref` ya está en producción;
  - `ret` se evalúa en la tarea de retorno.

## Anexo A — Finalistas congelados

Completado el 2026-12-02 a las 15:35 UTC, antes de ejecutar `--stage decide`.

- Fichero: `reports/experiments/round6/finalists.json`, congelado el 2026-12-02 a las 15:31:06 UTC.
- Huella del contenido (JSON canónico sin el campo `sha256`; es la que verifica `r6_decide.load_frozen`):
  `13c387d016f960a6776573ca481309e6eb33e40f48ee6aff89b1a567f0464329`.
- Huella del fichero en disco: `c597180799e4146c884089e8f7e5bd9d74b04ae41f517172a26ea05a819a4eab`.

**Dirección.** Pasan el filtro anidado 6 de 30 candidatos. Δ es la diferencia de log loss frente al mejor baseline
de la ventana de ajuste.

| h | Finalista | Configuración | Mejor baseline (ajuste) | Δ ajuste |
|---|---|---|---|---|
| 5 | `r6_recal_S` | `r14:panel_xgboost`, sin calibrar | `zero` | −0,10 % |
| 20 | `r6_recal_S` | `r14:long_xgboost`, sin calibrar | `zero` | −1,80 % |
| 20 | `r6_recal_L` | `r5:r5_voltrend`, sin calibrar | `r5:r5_logistic_long` | −0,11 % |
| 60 | `r6_recal_S` | `r14:long_xgboost`, `platt_bayes_regime` | `r14:hist_mean` | −4,09 % |
| 60 | `r6_recal_L` | `r5:r5_voltrend`, sin calibrar | `r5:r5_logistic_long` | −0,45 % |
| 60 | `r6_selective_L` | base `r6_struct_L`, τ = 0,1023 (percentil 75) | `r5:r5_logistic_long` | −1,22 % |

Ningún modelo **nuevo** de dirección pasa el filtro. `struct`, `moe`, `multitask`, `driftvol` y `base_ewma`
pierden frente al mejor baseline en los 3 horizontes y los 2 protocolos. Los únicos finalistas son series de rondas
anteriores, recalibradas o no, y una regla de abstención.

**Retorno esperado.** No hay finalistas: `r6_ridge_struct_L` y `r6_voladj_L` tienen R² OOS negativo frente al mejor
baseline en los 3 horizontes.

**Objetivos alternativos.** Entre paréntesis, el C de la logística o del Ridge elegido en el ajuste.

| Clave | Finalistas |
|---|---|
| S h=5 | `upm` (C 0,001), `dnm` (0,001), `ext` (0,01), `scen` (0,001) |
| S h=20 | `dnm`, `ext`, `scen` (C 0,001) |
| S h=60 | `dnm`, `ext` (C 0,001) |
| L h=5 | `upm`, `ext`, `scen` (C 0,001) |
| L h=20 | `upm`, `dnm`, `scen` (C 0,001) |
| L h=60 | `upm`, `drift` (C 0,001) |

Holm se aplica sobre esta lista cerrada. Después de ver la decisión no puede añadirse ni retirarse ningún elemento.

## Anexo B — Notas de ejecución (posteriores a la decisión)

Ninguna cambia una regla ni un finalista. Las notas 1-4 no cambian ninguna decisión. La nota 5 corrige un código que
no seguía la regla escrita, y por eso retira una recomendación. Se anotan por transparencia.

1. **Efecto mínimo detectable.** La primera ejecución de `--stage decide` dividía dos veces por n la varianza de
   Newey-West (`newey_west_var` ya devuelve la varianza de la media). El campo `mde_pct` es informativo y no entra
   en ninguna condición de §6. Se corrigió y se volvió a ejecutar la fase completa: decisiones idénticas.
2. **Redundancia de los escenarios (§7).** La primera ejecución calculaba la correlación con la P(caída fuerte)
   solo para los objetivos binarios y daba por no redundante a la multinomial. Se completó con la componente
   comparable, P(r < −m). Solo podía retirar recomendaciones, nunca añadirlas. Las correlaciones fueron 0,65-0,81
   (< 0,9) y no cambió ninguna recomendación.
3. **Mondrian (§7).** La regla compara el conformal de Mondrian con el conformal global, que es el "método global"
   de la hipótesis H6-L5b. Como el rango del 80 % ya está en producción, además se informa de la comparación con
   el rango de producción. Esa comparación es más exigente y no forma parte de la regla.
4. **Contrastes *post hoc* adicionales** (§8): días extremos de la logística (`posthoc_extremes.json`) y
   descomposición de los objetivos alternativos en volatilidad (`alt_targets_vol_only.json`). Son diagnósticos;
   no seleccionan nada.
5. **Familias de Holm.** La primera ejecución aplicaba Holm a los objetivos alternativos por protocolo y horizonte,
   y a los indicadores de confianza por horizonte. §7 y §10 definen familias más amplias:
   - "los objetivos alternativos de ese horizonte", que junta S y L (familias de 7, 6 y 4);
   - "indicadores de confianza", con los 12.

   Se corrigió en la dirección conservadora. Los escenarios de S a 20 sesiones pierden la recomendación (p Holm de
   0,068 a 0,136). El indicador de desacuerdo a 60 pasa de 0,048 a 0,176, aunque ya estaba descartado por el
   cambio de signo en el test. El resto no cambia.
