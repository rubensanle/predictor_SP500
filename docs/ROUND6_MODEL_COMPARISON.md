# Ronda 6 — Comparación de modelos y arquitecturas

Documento escrito a mano. Las cifras salen de `reports/experiments/round6/tune_results.json`, `decision.json` y
`finalist_metrics.json`. Código: `src/research/r6_models.py`, `r6_phase.py`, `r6_decide.py` y `r6_log.py`.

## 1. Qué se probó y por qué

La auditoría C (`ROUND6_RESEARCH_PLAN.md` §1.3) mostró que el sobreajuste domina a 20 y 60 sesiones:
- estimar las 133 variables del protocolo S a 60 sesiones cuesta el 130 % de la entropía de la tasa base;
- las mejoras plausibles rondan el 1 %.

Por eso la ronda 6 **no** repite baterías flexibles. Prueba arquitecturas de pocos parámetros, cada una ligada a
una hipótesis.

| Candidato | Hipótesis | Problema del proyecto que ataca | Parámetros |
|---|---|---|---|
| `r6_struct_S` / `r6_struct_L` | 10 predictores clásicos de la literatura (volatilidad, VRP, tendencia, caída, momento, curva, crédito, dividendo, tipo real) superan a la frecuencia histórica | Demasiadas variables | 10 pendientes + C |
| `r6_moe_L` | Dos expertos con puerta suave por volatilidad mejoran al modelo global | Relaciones que cambian con el régimen | 2 × 10 + 2 |
| `r6_multitask_L` | Compartir pendientes entre horizontes reduce el ruido de estimación | Horizontes independientes | 10 + 3 × 10 penalizadas × 10 |
| `r6_driftvol_L` | P = Φ(μ̄·h/σ̂ₕ): deriva constante y volatilidad prevista, sin pendientes direccionales | Dirección y volatilidad combinadas | HAR (4) |
| `r6_base_ewma_L` | Una frecuencia base que pondera más el pasado reciente mejora a la expansiva | Nivel no estacionario | vida media ∈ {5, 10, 20} años |
| `r6_recal_S` / `r6_recal_L` | El mejor candidato existente, recalibrado sin inversión, supera al baseline | Calibración (auditoría B) | calibrador de B |
| `r6_ood_shrink_L` | Contraer hacia la base en días fuera de distribución reduce el log loss | Regímenes desconocidos | κ ∈ {0, 1, 3, 10} |
| `r6_selective_L` | Abstenerse (mostrar la base) cuando la señal es débil reduce el log loss | Confianza | τ ∈ percentiles {0, 25, 50, 75} |
| `r6_ridge_struct_L` | Ridge con `STRUCT_L` predice el retorno | Retorno esperado | 10 + α |
| `r6_voladj_L` | Ridge sobre r/σ̂, multiplicado después por σ̂ | Retorno dominado por la volatilidad | 10 + α + HAR |

**No ejecutados, con su motivo:**

| Arquitectura | Motivo |
|---|---|
| XGBoost, LightGBM, CatBoost, Random Forest, Extra Trees, MLP, GRU y *splines* (GAM) con Optuna | Ya probados en la ronda 5 (`r5_zoo` y sus 9 miembros). `r5_zoo` empeoró un 1,08 % a 5 sesiones (p Holm 0,0007) y ningún miembro superó al baseline. La auditoría C explica por qué: con 46-140 observaciones independientes, cualquier modelo flexible sobreajusta |
| TCN, LSTM y Transformers temporales | Mismo motivo, con más parámetros. Sin una hipótesis concreta que justifique su coste |
| Stacking y *blending* | `combo` y `stack` (rondas 2-3) y `r5_mix` (ronda 5, +2,56 % a 60) ya los probaron |
| Modelos de Markov y HMM | En la ronda 5 (`r5_long_gbm` con estados HMM); `r6_moe_L` es la versión de transición gradual |
| Modelos de series temporales clásicos (ARIMA, GARCH) | Para la dirección, un AR sobre retornos solapados es una logística con retardos: la auditoría C no encontró habilidad en las variables técnicas. Para la volatilidad, el HAR está en `r6_driftvol_L` y en el bloque de riesgo |

## 2. Fase de ajuste: dirección

Δ log loss frente al **mejor baseline** de la ventana de ajuste (%; negativo = mejor). Un candidato pasa a la
decisión solo si Δ < 0 (filtro anidado).

| Candidato | 5 | 20 | 60 | Configuración elegida |
|---|---|---|---|---|
| `r6_struct_S` | +1,77 | +4,03 | +13,55 | C = 0,001 (a 60, con `platt_bayes_regime`) |
| `r6_struct_L` | +0,41 | +0,85 | +1,04 | C = 0,001 |
| `r6_moe_L` | +0,32 | +0,94 | +2,41 | C = 0,001 |
| `r6_multitask_L` | +0,98 | +1,16 | +2,15 | C = 0,001 |
| `r6_driftvol_L` | +0,64 | +1,12 | +3,32 | — |
| `r6_base_ewma_L` | +0,41 | +0,38 | +2,20 | vida media de 20 años |
| `r6_recal_S` | **−0,10** | **−1,80** | **−4,09** | `panel_xgboost` / `long_xgboost` / `long_xgboost` + `platt_bayes_regime` |
| `r6_recal_L` | +0,19 | **−0,11** | **−0,45** | `r5_voltrend`, sin calibrar |
| `r6_ood_shrink_L` | +0,32 | +0,33 | +1,04 | κ = 0 / 3 / 0 |
| `r6_selective_L` | +0,14 | +0,36 | **−1,22** | τ en el percentil 75 / 25 / 75 |

Mejor baseline del ajuste:
- S: `zero` (p = 0,5) a 5 y 20 sesiones y `r14:hist_mean` a 60;
- L: `r5:r5_logistic_long` en los tres horizontes.

**Lectura.**
- **Ningún modelo nuevo pasa el filtro.** Los seis modelos nuevos pierden en los tres horizontes. Todos los
  finalistas son series de rondas anteriores, más una regla de abstención.
- **Los modelos con más estructura pierden más.** `r6_moe_L` y `r6_multitask_L` pierden más que `r6_struct_L`,
  que es su versión sin puerta y sin horizontes.
- **La predicción sin pendientes direccionales (`r6_driftvol_L`) tampoco gana.** Su dispersión es mínima
  (desviación típica 0,006-0,017) y aun así pierde entre un 0,6 % y un 3,3 %. Para la dirección, la volatilidad
  prevista no aporta información útil.
- **Una base más reciente no ayuda.** La EWMA elige la vida media más larga de la rejilla (20 años) y aun así
  pierde frente al mejor baseline en los tres horizontes.
- **El protocolo S castiga mucho.** En 2000-2009 el mejor baseline es p = 0,5, porque esa década tuvo pocas
  subidas. Los modelos que heredan la tasa alcista de los años 90 pierden hasta un 13,6 %.

## 3. Fase de ajuste: retorno esperado

R² OOS frente al mejor baseline del ajuste L:

| Candidato | 5 | 20 | 60 |
|---|---|---|---|
| `r6_ridge_struct_L` | −0,014 | −0,042 | −0,059 |
| `r6_voladj_L` | −0,013 | −0,037 | −0,071 |

No hay finalistas. Ajustar por volatilidad (H6-L1b) no convierte el retorno en predecible.

## 4. Fase de decisión (finalistas congelados)

Regla preregistrada (§6). La huella SHA-256 de los finalistas se verificó antes de calcular nada
(`13c387d0…4329`).

| h | Finalista | Ventana | Δ frente al mejor baseline | p DM | p Holm | Efecto mínimo detectable | Pendiente de calibración | Frente a producción en 2010-2020 | Condiciones cumplidas |
|---|---|---|---|---|---|---|---|---|---|
| 5 | `r6_recal_S` | 2010-2020 | **+0,42 %** | 0,008 | 0,008 | 0,40 % | −1,78 | 0,6754 frente a 0,6726 | solo la 2 (es significativamente **peor**) |
| 20 | `r6_recal_S` | 2010-2020 | **+1,62 %** | 0,040 | 0,080 | 2,20 % | −0,52 | 0,6430 frente a 0,6344 | solo la 2 (peor) |
| 20 | `r6_recal_L` | 1990-2020 | +0,18 % | 0,49 | 0,49 | 0,75 % | −0,26 | 0,6372 frente a 0,6344 | ninguna |
| 60 | `r6_recal_S` | 2010-2020 | **+7,02 %** | < 0,001 | < 0,001 | 3,95 % | −2,93 | 0,6132 frente a 0,5730 | solo la 2 (peor) |
| 60 | `r6_recal_L` | 1990-2020 | +0,96 % | 0,43 | 0,86 | 3,39 % | −0,28 | 0,5795 frente a 0,5730 | ninguna |
| 60 | `r6_selective_L` | 1990-2020 | +0,42 % | 0,56 | 0,86 | 1,99 % | −0,11 | 0,5761 frente a 0,5730 | ninguna |

**Ningún finalista cumple la regla en ningún horizonte.** No se llega al veto de test. Los tres finalistas S
empeoran de forma significativa, y todos tienen pendiente de calibración negativa en la decisión: lo que ordenaban
bien en el ajuste lo ordenan al revés después.

## 5. Métricas completas en 2010-2020 y en el test

Mismas fechas para todos (`finalist_metrics.json`). La "frecuencia histórica" es `r14:hist_mean`. Con el umbral de
0,5 casi todos los modelos predicen "sube" siempre, y su accuracy coincide con la tasa de subidas. Por eso las
métricas de umbral se dan también con el umbral de la frecuencia histórica de cada fecha: "sube" si p > base.

**20 sesiones**

| Serie | Ventana | Log loss | Brier | ECE | AUC | Acc. (0,5) | Acc. equilibrada (base) | Precisión | Recall | F1 | Matriz de confusión (VN/FP/FN/VP) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Producción (logística) | 2010-2020 | 0,6344 | 0,2204 | 0,050 | 0,498 | 0,679 | 0,504 | 0,682 | 0,621 | 0,650 | 345 / 544 / 713 / 1.167 |
| Producción (logística) | Test | 0,6492 | 0,2283 | 0,009 | 0,467 | 0,653 | 0,479 | 0,638 | 0,615 | 0,626 | 175 / 334 / 368 / 588 |
| Frecuencia histórica | 2010-2020 | 0,6353 | 0,2215 | 0,058 | 0,487 | 0,679 | 0,500 | — | — | — | — |
| Frecuencia histórica | Test | 0,6473 | 0,2274 | 0,016 | 0,399 | 0,653 | 0,500 | — | — | — | — |
| `r6_recal_L` | 2010-2020 | 0,6372 | 0,2225 | 0,066 | 0,526 | 0,679 | 0,544 | 0,723 | 0,466 | 0,567 | 553 / 336 / 1.003 / 877 |
| `r6_recal_L` | Test | 0,6447 | 0,2262 | 0,058 | 0,549 | 0,653 | 0,514 | 0,674 | 0,312 | 0,426 | 365 / 144 / 658 / 298 |
| `r6_recal_S` | 2010-2020 | 0,6430 | 0,2253 | 0,064 | 0,468 | 0,678 | 0,460 | 0,640 | 0,426 | 0,511 | 439 / 450 / 1.080 / 800 |
| `r6_recal_S` | Test | 0,6560 | 0,2314 | 0,064 | 0,494 | 0,646 | 0,502 | 0,655 | 0,336 | 0,444 | 340 / 169 / 635 / 321 |

**60 sesiones**

| Serie | Ventana | Log loss | Brier | ECE | AUC | Acc. (0,5) | Acc. equilibrada (base) | Precisión | Recall | F1 |
|---|---|---|---|---|---|---|---|---|---|---|
| Producción = frecuencia histórica | 2010-2020 | 0,5730 | 0,1918 | 0,076 | 0,439 | 0,754 | 0,500 | — | — | — |
| Producción = frecuencia histórica | Test | 0,5757 | 0,1933 | 0,138 | 0,338 | 0,745 | 0,500 | — | — | — |
| `r6_recal_L` | 2010-2020 | 0,5795 | 0,1951 | 0,081 | 0,481 | 0,754 | 0,482 | 0,742 | 0,516 | 0,609 |
| `r6_recal_L` | Test | **0,5701** | 0,1909 | 0,053 | 0,559 | 0,745 | 0,573 | 0,795 | 0,586 | 0,675 |
| `r6_recal_S` | 2010-2020 | 0,6132 | 0,2104 | 0,162 | 0,348 | 0,743 | 0,396 | 0,555 | 0,142 | 0,226 |
| `r6_recal_S` | Test | **0,5711** | 0,1915 | 0,067 | 0,570 | 0,745 | 0,558 | 0,797 | 0,445 | 0,571 |
| `r6_selective_L` | 2010-2020 | 0,5761 | 0,1936 | 0,101 | 0,508 | 0,754 | 0,532 | 0,913 | 0,091 | 0,165 |
| `r6_selective_L` | Test | 0,5774 | 0,1944 | 0,080 | 0,492 | 0,745 | 0,533 | 1,000 | 0,067 | 0,125 |

**5 sesiones**

| Serie | Ventana | Log loss | Brier | ECE | AUC | Acc. (0,5) | Acc. equilibrada (base) |
|---|---|---|---|---|---|---|---|
| Producción = frecuencia histórica | 2010-2020 | 0,6726 | 0,2398 | 0,042 | 0,499 | 0,609 | 0,500 |
| Producción = frecuencia histórica | Test | 0,6797 | 0,2433 | 0,004 | 0,452 | 0,582 | 0,500 |
| `r6_recal_S` | 2010-2020 | 0,6754 | 0,2412 | 0,045 | 0,471 | 0,608 | 0,486 |
| `r6_recal_S` | Test | 0,6795 | 0,2432 | 0,020 | 0,533 | 0,582 | 0,516 |

**Lectura.**
- **La producción tampoco discrimina.**
  - A 20 sesiones, la logística tiene AUC 0,50 en 2010-2020 y 0,47 en el test.
  - Gana a la frecuencia histórica por un 0,14 % en 2010-2020 y pierde un 0,29 % en el test.
  - Las dos diferencias son ruido: el efecto mínimo detectable es del 2,2 %.
  - La logística es un baseline, elegido como el mejor de su ventana de validación. No se cambia por la frecuencia
    histórica, porque decidirlo con el test sería seleccionar con el test.
- **Mejor resultado observado en el test, no utilizable.** `r6_recal_L` y `r6_recal_S` a 60 sesiones mejoran a la
  producción en el test (−1,0 % y −0,8 %), después de perder en la decisión. Es el patrón de toda la ronda: lo que
  gana en una década pierde en la siguiente.
- **La abstención tiene una precisión alta y un recall mínimo.** Cuando `r6_selective_L` dice "más que la base",
  acierta el 91 % (2010-2020) y el 100 % (test) de las veces, pero solo lo dice el 7,5 % y el 5,0 % de los días. El
  log loss total no mejora.
- **Las AUC por debajo de 0,5 de la frecuencia histórica no son anti-predicción.** Dentro de una ventana su valor
  apenas cambia: solo deriva con la tasa acumulada. El AUC mide si sube más en los días en que esa tasa acumulada
  es algo mayor. Es un efecto de calendario sin contenido predictivo.

## 6. Relaciones entre horizontes (línea 6)

- `r6_multitask_L` (pendientes comunes a 5/20/60 con desviaciones penalizadas ×10) pierde frente a
  `r6_struct_L` en los tres horizontes: +0,98 / +1,16 / +2,15 % frente a +0,41 / +0,85 / +1,04 %. Compartir
  señal entre horizontes no reduce el ruido, porque no hay señal común que compartir.
- No se usa la predicción a 5 sesiones como variable a 20 o 60: no tiene habilidad (auditoría C).
- **Coherencia de la producción.** P(subida) es monótona en el horizonte (P5 ≤ P20 ≤ P60) el 90,2 % de los días
  de 2010-2020 y el 99,9 % del test. Las medias son 0,567 / 0,643 / 0,678 (2010-2020). De los 272 días no
  monótonos, 197 son de 2020 y 38 de 2011, y 158 caen en el tercil de volatilidad alta. Casi todos son días en que
  la logística a 20 sesiones supera a la frecuencia a 60 (237). No se impone coherencia artificial.

## 7. Conclusiones

1. Ninguna arquitectura nueva supera al mejor baseline ni en el ajuste: estructurales, mezcla de expertos,
   multitarea, deriva más volatilidad o base adaptativa.
2. Los únicos finalistas (series anteriores recalibradas y una abstención) fallan en la decisión. Los del protocolo
   S fallan con significación y con pendiente de calibración negativa.
3. El retorno esperado no es predecible a 5-60 sesiones con estas variables, ni bruto ni ajustado por volatilidad.
4. La producción se mantiene: frecuencia histórica a 5 y 60 sesiones y logística a 20. No discrimina, y es lo
   correcto: no hay nada que discriminar de forma estable.
