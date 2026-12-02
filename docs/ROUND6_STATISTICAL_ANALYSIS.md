# Ronda 6 — Análisis estadístico

Documento escrito a mano. Las cifras salen de:
- `reports/experiments/round6/decision.json` (finalistas, Holm, Bonferroni global y efecto mínimo detectable);
- `lines_eval.json` (indicadores de confianza y Mondrian);
- `lines_tune.json` (nulas por desplazamiento);
- `docs/IMPROVEMENT_EXPERIMENTS.md` (potencia del test, ronda 4).

Código: `src/research/r6_decide.py`, `r6_lines.py` y `src/evaluation/stats_tests.py`. Las reglas están en
`ROUND6_PREREGISTRATION.md` §5-§10.

## 1. Protocolos y ventanas

| Protocolo | Entrenamiento | Ajuste (todas las elecciones) | Decisión | Test (solo veto) | n decisión | n efectivo decisión (n/h) a 5 / 20 / 60 |
|---|---|---|---|---|---|---|
| S | desde 1991 | 2000-2009 | 2010-2020 | 2021-hoy | 2.769 | 553 / 138 / 46 |
| L | desde 1955 | 1975-1989 | 1990-2020 | 2021-hoy | 7.812 | 1.562 / 390 / 130 |

- Pliegues anuales con ventana expansiva. Purgado `pos + h + 5 < inicio del pliegue` (embargo de 5 sesiones).
- Ninguna elección usa las ventanas de decisión ni el test: variables, C, calibradores, κ, τ, finalistas.
- Aislamiento entre protocolos. La decisión L (1990-2020) contiene el ajuste S (2000-2009), así que ningún
  candidato L usa elecciones tomadas en 2000-2009.
- El test tiene entre 1.425 y 1.485 sesiones según el horizonte: unas 300 / 73 / 23 observaciones independientes.

## 2. Cadena de decisión

1. **Ajuste.** Cada candidato se ajusta y se compara con el mejor baseline de la ventana de ajuste de su protocolo.
2. **Filtro anidado.** Pasa a la decisión solo si mejora a ese baseline en el ajuste.
   - Dirección: pasan 6 de 30 candidatos (10 candidatos × 3 horizontes). Ninguno es un modelo nuevo.
   - Retorno: 0 de 6.
   - Objetivos alternativos: 17.
3. **Congelación.** La lista se guarda en `finalists.json` con su huella SHA-256 (`13c387d0…4329`), y la huella se
   anota en el preregistro antes de calcular nada en la decisión. `r6_decide.load_frozen` la verifica en cada
   ejecución.
4. **Decisión** con las reglas de §6 (producción) y §7 (salidas nuevas).
5. **Test.** Solo como veto para el mejor candidato elegible. No se llegó a usar: ninguno fue elegible.

## 3. Contrastes

| Contraste | Dónde se usa | Detalle |
|---|---|---|
| Diebold-Mariano | Finalistas y objetivos alternativos | Bilateral. Varianza HAC de Newey-West con h − 1 retardos sobre el diferencial de pérdidas diario (`stats_tests.diebold_mariano`) |
| *Bootstrap* por bloques circulares | Indicadores de confianza, H6-P1, días extremos | Bloques de max(20, 2h) sesiones. IC del 95 % por percentiles |
| Nula por desplazamiento circular | Auditoría C y grupos de variables (línea 3) | El objetivo se desplaza en bloques de 378 sesiones: 12 desplazamientos en la auditoría C y 6 en los grupos |
| Tamaño efectivo n/h | Tablas de evidencia, regímenes y potencia | Las etiquetas de h sesiones se solapan, así que n sesiones valen unas n/h observaciones |

## 4. Familias de comparaciones múltiples

| Familia (preregistro) | Tamaño | Corrección | Resultado |
|---|---|---|---|
| Finalistas de dirección, por horizonte | 1 / 2 / 3 (a 5 / 20 / 60) | Holm | Ninguna mejora. Tres empeoramientos significativos (§6) |
| Finalistas de retorno | 0 | — | Sin finalistas |
| Objetivos alternativos, por horizonte (S y L juntos) | 7 / 6 / 4 | Holm | 6 recomendados: 5 a 5 sesiones y 1 a 20 |
| Indicadores de confianza | 12 (4 indicadores × 3 horizontes) | Holm | 1 cumple §7 |
| Mondrian | 3 horizontes | Regla de cobertura, sin p-valor | Cumple a 5 sesiones |
| Transparencia: todos los candidatos de las rondas 1-6 | 55 / 56 / 57 | Bonferroni | Ninguna mejora. Sigue siendo significativo el empeoramiento de `r6_recal_S` a 60 (p = 0,00007) |

La primera ejecución usó familias más pequeñas que las preregistradas (por protocolo y horizonte en los objetivos y
por horizonte en los indicadores). Se corrigió en la dirección conservadora (preregistro, Anexo B, nota 5): los
escenarios de S a 20 sesiones pasaron de p Holm 0,068 a 0,136 y dejaron de recomendarse.

## 5. Potencia

Efecto mínimo detectable (MDE) en log loss: 5 % bilateral, potencia del 80 % y varianza HAC del diferencial,
calculado para cada finalista en su ventana de decisión.

| h | Finalista | Ventana | n efectivo | MDE | Δ observado frente al mejor baseline |
|---|---|---|---|---|---|
| 5 | `r6_recal_S` | 2010-2020 | 553 | 0,40 % | +0,42 % |
| 20 | `r6_recal_S` | 2010-2020 | 138 | 2,20 % | +1,62 % |
| 20 | `r6_recal_L` | 1990-2020 | 390 | 0,75 % | +0,18 % |
| 60 | `r6_recal_S` | 2010-2020 | 46 | 3,95 % | +7,02 % |
| 60 | `r6_recal_L` | 1990-2020 | 130 | 3,39 % | +0,96 % |
| 60 | `r6_selective_L` | 1990-2020 | 130 | 1,99 % | +0,42 % |

En el test, según la ronda 4, el MDE es del 0,53 %, el 2,85 % y el 6,81 % a 5, 20 y 60 sesiones.

**Lectura.**
- El protocolo L reduce el MDE a 20 sesiones del 2,2 % al 0,75 %. Es la única ventana en la que una mejora realista
  (≈ 1 %) podría llegar a demostrarse a 20 sesiones.
- A 60 sesiones, incluso el protocolo L exige mejoras del 2-3,4 %.
- En el test, a 20 y 60 sesiones, ninguna mejora realista es demostrable. Por eso el test solo veta.
- Ningún candidato se queda cerca de su MDE en la buena dirección: todos los Δ observados son positivos (peores).
  La conclusión negativa no se debe solo a la falta de potencia.

## 6. Resultados por categoría (§9 del preregistro)

**Dirección.**

| Categoría | 5 | 20 | 60 |
|---|---|---|---|
| 1. Mejor resultado observado (sesgado por selección) | test: `r6_recal_S` 0,6795 frente a 0,6797 de producción | test: `r6_recal_L` −0,7 % frente a producción | test: `r6_recal_L` −1,0 % frente a producción |
| 2. Mejora en validación (condición 1) | ninguno | ninguno | ninguno |
| 3. Mejora estadísticamente significativa | ninguno | ninguno | ninguno |
| 4. Mejora confirmada en test | ninguno | ninguno | ninguno |
| 5. Mejora relevante | ninguno | ninguno | ninguno |

Empeoramientos significativos, todos en el protocolo S y con pendiente de calibración negativa en la decisión:

| h | Candidato | Δ | p Holm | Pendiente |
|---|---|---|---|---|
| 5 | `r6_recal_S` | +0,42 % | 0,008 | −1,78 |
| 20 | `r6_recal_S` | +1,62 % | 0,080 | −0,52 |
| 60 | `r6_recal_S` | +7,02 % | < 0,001 | −2,93 |

**Retorno esperado.** Sin finalistas. R² OOS negativo en el ajuste en los 3 horizontes.

**Salidas nuevas (§7), que no sustituyen a producción.**

| Salida | Decisión: habilidad | p Holm | Test: habilidad | Correlación con P(caída fuerte) |
|---|---|---|---|---|
| S 5, P(subida > 1 %) | +2,78 % | < 0,001 | +2,33 % | 0,81 |
| S 5, P(caída > 1 %) | +1,36 % | 0,004 | +0,60 % | 0,89 |
| S 5, escenarios | +4,59 % | < 0,001 | +2,84 % | 0,81 |
| L 5, P(subida > 1 %) | +1,32 % | 0,003 | +1,70 % | 0,87 |
| L 5, escenarios | +3,15 % | < 0,001 | +1,90 % | 0,81 |
| L 20, escenarios | +1,83 % | 0,003 | +2,88 % | 0,65 |
| Indicador \|p − b\| de `r5_zoo` a 60 (diferencia de ventaja, tercio alto − bajo) | +0,0178 | < 0,001 | +0,0048 (p 0,45) | — |
| Mondrian a 5 (error de cobertura por tercil) | 1,45 frente a 1,57 pp del global | — | 2,67 frente a 4,10 pp | — |

Tres matices:
- **Los objetivos alternativos son sobre todo volatilidad.** Con una sola variable de volatilidad se conserva el
  71-115 % de la habilidad de decisión y el 36-75 % de la del test (`alt_targets_vol_only.json`).
- **El indicador cumple la regla, pero débilmente.** §7 solo exige el mismo signo en el test, y allí la diferencia
  no es significativa (p 0,45). Dice que las desviaciones grandes de `r5_zoo` respecto de la base son menos
  fiables. Es una advertencia, no una señal utilizable.
- **Mondrian cumple frente al conformal global, pero no frente a producción.** En 2010-2020 el rango de producción
  tiene menos error (0,98 pp).

## 7. Límites de las nulas por desplazamiento

- Con 6 desplazamientos, el p-valor mínimo alcanzable es 1/7 ≈ 0,14 (`r6_log.MIN_P_PERM`). Ningún grupo de
  variables puede llegar a significativo con esa nula. Sirve para descartar, no para confirmar: el gráfico de
  grupos solo marca un punto cuando p ≤ 1/7 y Δ > 0.
- Con objetivos persistentes (la volatilidad), desplazar el objetivo conserva su autocorrelación, pero rompe su
  relación con variables también persistentes solo en parte. Por eso la nula sale muy dispersa y la prueba tiene
  poca potencia.
- En la auditoría C, con 12 desplazamientos, la resolución de la proporción es 1/12 ≈ 0,08.

## 8. Fuga y *point-in-time*

- Las particiones, el purgado y el embargo son los del motor común (`walkforward.run_walk_forward` y
  `splits.py`), con sus tests de fuga (`tests/test_leakage.py`).
- Calibradores: el del año Y solo usa filas con `end_date` anterior al 1 de enero de Y (comprobado en el código).
- Tests nuevos en `tests/test_round6.py`:
  - Platt sin restricción puede invertir y los métodos con restricción no;
  - el prior bayesiano pesa menos cuanto más datos efectivos hay;
  - la máscara de cambios de base ALFRED;
  - el conformal de Mondrian alcanza la cobertura nominal.
- **Error de datos encontrado: cambios de base en las primeras publicaciones de ALFRED.** Afecta a CPI, INDPRO,
  PAYEMS y M2 (20 cambios). Los modelos nuevos se entrenaron con la corrección (enmienda 1). En producción el
  impacto medido es ≤ 0,3 % de log loss y no cambia ninguna decisión anterior. La corrección completa necesita las
  *vintages* completas y no se ha aplicado a producción.
- Regímenes: todas las variables de régimen se calculan con datos hasta el cierre del día de la predicción.

## 9. Errores de ejecución corregidos

Todos están en el Anexo B del preregistro:
1. **Efecto mínimo detectable.** La varianza de la media se dividía dos veces por n. El dato es informativo y no
   cambió ninguna decisión.
2. **Redundancia de los escenarios.** Faltaba calcular su correlación con la P(caída fuerte). Se añadió con
   P(r < −m), y no cambió nada.
3. **Mondrian.** Se añadió la comparación con el rango de producción, que no forma parte de la regla.
4. **Diagnósticos *post hoc*.** Días extremos y descomposición en volatilidad. Ninguno selecciona nada.
5. **Familias de Holm.** Se ampliaron a las preregistradas. Se retiró una recomendación.

Todas las correcciones se hicieron en la dirección conservadora. Ninguna añadió una recomendación ni un finalista.

## 10. Qué se había visto antes (transparencia)

- Las ventanas 2010-2020, 1990-2020 y el test se han consultado en las rondas 1-5. Lo que motivaron esos resultados
  es *post hoc* y necesita confirmación fuera de ellas (H6-P1: no confirmada).
- La calibración B se eligió en el ajuste y se congeló antes de resumir la decisión y el test.
- La lista de finalistas se congeló antes de la decisión, con la huella anotada en el preregistro.
- El test no se usó para elegir nada. Los resultados del test que parecen favorables se informan como "mejor
  resultado observado" y no se usan.
