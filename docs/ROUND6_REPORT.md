# Ronda 6 — Informe de investigación avanzada (5, 20 y 60 sesiones)

Fecha: 2 de diciembre de 2026. Documento escrito a mano. Las cifras salen de los JSON de
`reports/experiments/round6/` y se detallan en los documentos temáticos:

| Documento | Contenido |
|---|---|
| `ROUND6_PREREGISTRATION.md` | Hipótesis, finalistas congelados y reglas de decisión, con enmiendas y notas de ejecución |
| `ROUND6_RESEARCH_PLAN.md` | Auditoría de las rondas anteriores (A, B y C) y plan razonado |
| `ROUND6_CALIBRATION_REPORT.md` | Doce calibradores, defectos encontrados, fiabilidad por intervalo y régimen, conformal |
| `ROUND6_FEATURE_ANALYSIS.md` | Variables, grupos, otros mercados, objetivos alternativos y auditoría *point-in-time* |
| `ROUND6_REGIME_ANALYSIS.md` | Regímenes, H6-P1, OOD y producción por régimen |
| `ROUND6_MODEL_COMPARISON.md` | Arquitecturas, ajuste, decisión y métricas completas |
| `ROUND6_STATISTICAL_ANALYSIS.md` | Contrastes, familias de Holm, potencia y categorías de resultado |
| `ROUND6_EXPERIMENT_TRACKER.csv` | 357 experimentos registrados (`registry.jsonl`) |
| `ROUND6_FINAL_RECOMMENDATIONS.md` | Qué hacer con los resultados |

Código: `src/research/` y `scripts/run_round6.py`. Nada de producción lo importa: no se ha tocado `models/`,
`configs/`, la app, la API, `predictions.db`, la tarea programada ni la publicación.

## Resumen

1. **La dirección a 5, 20 y 60 sesiones sigue sin ser predecible con datos gratuitos.** Ningún modelo nuevo pasa
   ni el filtro de la ventana de ajuste. Los finalistas (series anteriores recalibradas y una regla de abstención)
   no cumplen la regla de adopción. Los tres del protocolo S son **significativamente peores** que el baseline. La
   producción se mantiene.
2. **El AUC de 0,698 a 60 sesiones de la ronda 5 era un artefacto.** El modelo sin calibrar era anti-predictivo
   (AUC 0,39 estable). Un calibrador Platt sin restricción de signo lo invirtió. Además, buena parte del AUC venía del
   nivel medio de cada año.
3. **Se han encontrado dos defectos de método y uno de datos.**
   - El Platt sin restricciones invierte 91 de las 120 series la mayoría de los años.
   - El escalado por temperatura de la ronda 5 contrae hacia 0,5 y no hacia la tasa base.
   - Las primeras publicaciones de ALFRED mezclan años base: 20 cambios en CPI, INDPRO, PAYEMS y M2.

   Ninguno invalida una decisión anterior, porque nada afectado se adoptó y el impacto en producción es ≤ 0,3 %.
4. **La magnitud sí es predecible, y casi toda su información es volatilidad.** Seis salidas nuevas cumplen la regla
   preregistrada para salidas informativas, cinco de ellas a 5 sesiones. Con una sola variable de volatilidad se
   conserva el 71-115 % de su habilidad en la decisión.
5. **La relación entre las variables y la dirección cambia de signo entre décadas.** Explica por qué los modelos
   entrenados en una década fallan en la siguiente y por qué la calibración no lo arregla.
6. **La confianza apenas se puede medir.** Un solo indicador cumple la regla: las desviaciones grandes de `r5_zoo`
   frente a la base son *menos* fiables a 60 sesiones. El conformal de Mondrian mejora al global a 5 sesiones, pero
   no al rango de producción en 2010-2020.

## 1. Auditoría

### A. El AUC de 0,698 a 60 sesiones

![Auditoría del AUC a 60 sesiones](figures/round6/audit_auc60.png)

| `r5_zoo`, 60 sesiones | 2000-2009 | 2010-2020 | Test |
|---|---|---|---|
| AUC agrupado sin calibrar | 0,389 | 0,394 | 0,389 |
| AUC agrupado calibrado (Platt) | 0,390 | **0,698** | 0,572 |
| AUC de una serie que solo conserva el nivel medio de cada año (calibrada) | 0,379 | 0,621 | 0,602 |

- El Platt *walk-forward* aprendió pendientes negativas todos los años, de −1,45 a −3,0.
- Es el máximo de 93 candidatos. El percentil 95 de los AUC de todos los candidatos en 2010-2020 es 0,604.
- El log loss es un 1,76 % peor que el de la frecuencia histórica.

### B. Calibración

![Calibradores: Δ log loss frente a sin calibrar](figures/round6/calibration_methods.png)

Se compararon doce métodos sobre 40 series por horizonte: Platt con y sin restricción, bayesiano escalado por n/h,
solo intercepto, beta, isotónica, contracción a la base, ventanas móviles, por régimen y común a los horizontes.
- La elección hecha en el ajuste fue `none` en 5 de 6 casos.
- El único método elegido, `platt_bayes_regime` en S a 60 sesiones, pasó de −2,02 % en el ajuste a +5,49 % en
  la decisión.
- **El error dominante es de nivel, no de forma.** La tasa de subidas a 60 sesiones fue del 54,9 % en 2000-2009 y
  del 75,4 % en 2010-2020. Un calibrador que aprende el nivel de la década anterior se equivoca de década.

### C. Modelos casi constantes

![Mejor variable frente a la nula](figures/round6/diag_near_constant.png)

- La mejor de 75-133 variables no se distingue del máximo de las mismas variables con el objetivo desplazado
  (P = 0,25-0,75).
- Estimar las 133 variables del protocolo S a 60 sesiones cuesta, en la aproximación AIC, el 130 % de la entropía
  de la tasa base. Las mejoras plausibles rondan el 1 %.
- **Los modelos se acercan a la frecuencia histórica porque es lo óptimo**, no por un fallo de optimización.

## 2. Líneas de investigación

### Línea 1. Objetivos alternativos

![Habilidad de los objetivos alternativos](figures/round6/alt_targets_skill.png)

| Objetivo | ¿Predecible? | Por qué |
|---|---|---|
| Subida y subida por encima de la deriva | No | Habilidad negativa o nula en el ajuste |
| Subida > m, caída > m | A 5 sesiones, sí | Sube con la volatilidad: más volatilidad, más probabilidad de moverse más de m |
| \|r\| > e | Sí (15-18 % en S) | Es volatilidad. Redundante con la P(caída fuerte) de producción (correlación 0,92-0,95) |
| Tres escenarios (cae > m, entre medias, sube > m) | Sí a 5 sesiones; a 20 en L | Combina las dos anteriores |
| Retorno, retorno/σ̂, mediana | No | R² OOS y *pinball* negativos en los 3 horizontes |

Pasan la regla de §7 seis salidas (Holm por horizonte, test con el mismo signo y correlación < 0,9 con la
P(caída fuerte)): P(subida > 1 %) en S y L, P(caída > 1 %) en S y escenarios en S y L, a 5 sesiones, más los
escenarios en L a 20 sesiones.

### Línea 2. Regímenes

![H6-P1 por ventanas](figures/round6/posthoc_p1.png)

- El efecto de cada régimen sobre la frecuencia de subidas **cambia de signo entre décadas**. A 60 sesiones, la
  diferencia entre volatilidad alta y baja fue +0,21, −0,18, +0,18 y −0,11 en 1975-1989, 2000-2009, 2010-2020 y
  el test.
- **H6-P1** (rebote tras tendencia bajista con volatilidad alta): positiva en tres ventanas y negativa en otras
  tres. En 2000-2009 el efecto es el contrario, con un IC que excluye cero. **No confirmada.**
- La mezcla de expertos con puerta suave, la calibración por régimen y la contracción por OOD no ganan.

### Línea 3. Variables, otros mercados y *point-in-time*

![Aportación incremental por grupo](figures/round6/groups_increment.png)

- Añadir un grupo al núcleo (volatilidad, distancia a la media de 200, *momentum*) empeora la predicción de la
  subida en 33 de los 36 casos del protocolo S.
- Para la magnitud, la volatilidad implícita (VIX, SKEW) suma unos 6 puntos de habilidad a la log-volatilidad a 5
  y 20 sesiones. Curva y crédito ayudan en L.
- Otros mercados (NYSE, transportes, equiponderado, sectores, divisas, materias primas, internacionales) no aportan
  a la dirección.
- **Error de datos.** Las primeras publicaciones de ALFRED mezclan años base. Los modelos nuevos se entrenaron con
  la corrección; la producción no se ha tocado. El impacto medido es ≤ 0,3 % de log loss.

### Línea 4. Arquitecturas

| Candidato | Δ frente al mejor baseline en el ajuste (5 / 20 / 60) |
|---|---|
| `r6_struct_L` (10 predictores clásicos) | +0,41 / +0,85 / +1,04 % |
| `r6_moe_L` (dos expertos, puerta por volatilidad) | +0,32 / +0,94 / +2,41 % |
| `r6_multitask_L` (pendientes comunes a los horizontes) | +0,98 / +1,16 / +2,15 % |
| `r6_driftvol_L` (Φ(μ̄·h/σ̂ₕ), sin pendientes direccionales) | +0,64 / +1,12 / +3,32 % |
| `r6_base_ewma_L` (frecuencia base con más peso a lo reciente) | +0,41 / +0,38 / +2,20 % |

No se repitieron GBM, redes ni Transformers: la ronda 5 ya los probó con Optuna y la auditoría C explica por qué
sobreajustan con 46-140 observaciones independientes.

### Línea 5. Confianza y fiabilidad

![Curvas de abstención](figures/round6/selective_curves.png)

![Cobertura del rango del 80 % por tercil de volatilidad](figures/round6/mondrian_coverage.png)

- **Abstención.** `r6_selective_L` (mostrar la base salvo que |p − b| ≥ τ) acierta el 91 % de las veces que se
  pronuncia, pero solo lo hace el 7,5 % de los días. El log loss total no mejora (+0,42 %, p 0,56).
- **Indicadores** (OOD, desacuerdo, |p − b|). Solo |p − b| de `r5_zoo` a 60 cumple §7, y con el signo de
  advertencia: cuanto más se aleja de la base, peor.
- **Mondrian.** A 5 sesiones mejora la cobertura condicional frente al conformal global en decisión y test. En el
  test también mejora al rango de producción: en el tercil de volatilidad alta, la cobertura sube del 74,3 % al
  78,0 %. En 2010-2020 no lo mejora (1,45 frente a 0,98 puntos de error medio).
- **Tablas de evidencia.** A 20 sesiones, cuando la logística de producción dice 60-65 %, sube el 65 % de las veces
  (n efectivo 84). Los intervalos de los extremos tienen n efectivo de 1-4: no se puede afirmar nada.

### Línea 6. Relaciones entre horizontes

- La multitarea pierde frente a la logística independiente en los tres horizontes.
- La producción es monótona en el horizonte (P5 ≤ P20 ≤ P60) el 90,2 % de los días de 2010-2020 y el 99,9 % del
  test. De los 272 días no monótonos, 197 son de 2020. No se impone coherencia artificial.

## 3. Decisión

| h | Finalista | Δ frente al mejor baseline (decisión) | p Holm | Pendiente | ¿Cumple §6? |
|---|---|---|---|---|---|
| 5 | `r6_recal_S` | +0,42 % | 0,008 | −1,78 | No (peor) |
| 20 | `r6_recal_S` | +1,62 % | 0,080 | −0,52 | No (peor) |
| 20 | `r6_recal_L` | +0,18 % | 0,49 | −0,26 | No |
| 60 | `r6_recal_S` | +7,02 % | < 0,001 | −2,93 | No (peor) |
| 60 | `r6_recal_L` | +0,96 % | 0,86 | −0,28 | No |
| 60 | `r6_selective_L` | +0,42 % | 0,86 | −0,11 | No |

**Producción sin cambios:** frecuencia histórica a 5 y 60 sesiones y logística a 20, sin calibrar. Rango del 80 %
`vol_scaled` a 5 y 20 sesiones e incondicional a 60.

## 4. Lo que la ronda 6 no puede resolver

- **Potencia.** El efecto mínimo detectable a 60 sesiones es del 3,95 % en S, del 2-3,4 % en L y del 6,8 % en el
  test. Una mejora realista, de un 1 %, no se puede demostrar a 60 sesiones con un siglo de datos diarios
  solapados.
- **No estacionariedad.** La tasa de subidas y el signo de las relaciones cambian por décadas. Cualquier método que
  aprenda del pasado reciente (calibradores, regímenes, bases adaptativas) persigue el nivel de la década anterior.
- **Datos.** No hay gratis y *point-in-time*: opciones del SPX (*skew* e implícitas por plazo antes de 2006),
  amplitud sin sesgo de supervivencia, flujos, ni PMI con fechas de publicación.

Las respuestas a las nueve preguntas del encargo y las propuestas para la ronda 7 están en
`ROUND6_FINAL_RECOMMENDATIONS.md`.
