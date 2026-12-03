# Ronda 7 — El *nowcast* asiático a 5, 20 y 60 sesiones

Fecha: 2 de diciembre de 2026. Documento escrito a mano. Las cifras salen de `reports/experiments/round7/`:
- `tune_results.json` (ajuste);
- `finalists.json` (congelación; huella `251b8e67…1187`);
- `decision.json` (regla preregistrada);
- `robustness.json` (comprobaciones *post hoc*).

Reglas en `ROUND7_PREREGISTRATION.md`. Código de investigación: `src/research/r7_nowcast.py` y
`scripts/run_round7.py`. **La dirección a 5 sesiones está en producción desde el 2-dic-2026** (§8), con
autorización del usuario.

## Resumen

1. **A 5 sesiones, la dirección mejora a la producción por primera vez en siete rondas**, con la regla de adopción
   completa de la ronda 6 y sin relajarla. La mejora viene de la sesión asiática posterior al cierre de Nueva York,
   tomando solo la parte que no es reacción al día que ya ha cerrado y escalada por la volatilidad. Entra como un
   desplazamiento de un único parámetro sobre la frecuencia histórica.

   | Finalista `r7_nowcast_S` (dirección, 5 sesiones) | Valor |
   |---|---|
   | Δ log loss frente al mejor baseline en 2010-2020, que es la producción (`hist_mean`) | **−0,36 %** |
   | p Diebold-Mariano (HAC, 4 retardos) ajustado por Holm entre los 2 finalistas | **0,0001** |
   | p con Bonferroni sobre los 57 candidatos de dirección de las rondas 1-7 | 0,002 |
   | Efecto mínimo detectable | 0,24 % |
   | Pendiente de calibración en la decisión | +2,89 (positiva) |
   | Test 2021-hoy: Δ frente a producción (veto) | **−0,34 %**: lo supera |
   | AUC en 2010-2020 / test (producción: 0,50 / 0,45) | 0,554 / 0,539 |

2. **Las comprobaciones *post hoc* lo respaldan.**
   - Placebo con la sesión asiática del día anterior: +0,04 % (p 0,41), sin efecto.
   - Sin 2020: −0,32 % (p 0,0004).
   - Mejor que producción en 10 de los 11 años de 2010-2020 y en 5 de los 6 años del test.
3. **Es una mejora pequeña.**
   - La probabilidad mostrada se mueve 1,2 puntos de media y solo el 1,1 % de los días se aleja 5 puntos o más de la
     frecuencia histórica. No llega a la categoría de "mejora relevante" del preregistro.
   - La diferencia sí se ve en los extremos de la señal. En el 10 % de días con la señal más alta subió el 70,8 % de
     las veces en 2010-2020 y el 62,8 % en el test. En el 10 % más bajo, el 52,0 % y el 50,7 %.
4. **A 20 y 60 sesiones no hay mejora**, como predecía la teoría (el efecto cae con 1/h). A 20 sesiones el *nowcast*
   mejora a su propia base (−0,22 %, p 0,01), pero no al mejor baseline.
5. **Retorno esperado a 5 sesiones:** cumple la regla (−1,68 %, p Holm 0,009, veto de test superado), pero la ganancia
   depende casi entera de 2020. Sin 2020, −0,38 % con p 0,37. Es mucho menos robusto que la dirección.
6. **Es un *nowcast*, no una ineficiencia explotable.** Usa información que se conoce antes de la apertura de Nueva
   York y que ya reflejan los futuros del S&P 500. Por eso la predicción a 5 sesiones se emite ahora, como la de 1
   sesión, después del cierre asiático (el flujo de las 09:00 de Madrid ya lo hace).

## 1. Hipótesis y diseño

La sesión asiática anticipa parte del retorno del día siguiente en Nueva York: es el origen de la única mejora a
1 sesión (ronda 3). El retorno a h sesiones empieza ese mismo día, así que debería heredar una fracción de esa
información, del orden de 1/h.

Las rondas 3 y 4 no lo vieron por dos motivos:
- la ronda 3 lo probó con muchos parámetros y Holm sobre 39 candidatos;
- la ronda 4 usó una fórmula gaussiana que desplazaba el nivel de la probabilidad.

Esta ronda lo plantea con el mínimo de parámetros:
- logit P = logit(frecuencia del pliegue) + θ·z;
- θ es el único coeficiente, estimado en el pliegue;
- cuatro variantes de z, elegidas solo en el ajuste: {retorno asiático tal cual, ortogonalizado frente al retorno
  de Nueva York del día t} × {sin escalar, escalado por la volatilidad de 20 sesiones}.

## 2. Ajuste (2000-2009 en S, 1975-1989 en L)

**Control positivo** (1 sesión, Δ frente a la base):
- S: −0,73 % con la variante sin ortogonalizar y −1,61 % con la ortogonalizada (p < 10⁻⁶);
- L: −0,28 %.

**Variante elegida y Δ frente a su base:**

| Tarea | h | S | L |
|---|---|---|---|
| Dirección | 5 | `orth_vol` −0,10 % | `raw_vol` −0,06 % |
| Dirección | 20 | `orth` −0,12 % | `raw_vol` +0,01 % (no pasa) |
| Dirección | 60 | `orth` −0,01 % | `orth_vol` +0,01 % (no pasa) |
| Retorno | 5 | `orth` −0,52 % | `raw_vol` −0,04 % |
| Retorno | 20 | `orth` −0,15 % | no pasa |
| Retorno | 60 | `orth` −0,04 % | no pasa |

Antes de la decisión, el preregistro (Anexo A) ya anotó que las mejoras del ajuste estaban muy por debajo del efecto
mínimo detectable, y que no se esperaba poder demostrar nada.

## 3. Decisión

**Dirección.**

| h | Finalista | Ventana | Δ frente al mejor baseline | p Holm | Δ frente a su base | 2010-2020 frente a producción | Pendiente | Condiciones |
|---|---|---|---|---|---|---|---|---|
| 5 | `r7_nowcast_S` (`orth_vol`) | 2010-2020 | **−0,36 %** (`r14:hist_mean`) | **0,0001** | −0,37 % | 0,6702 frente a 0,6726 | +2,89 | **1, 2, 3, 5 y veto de test** |
| 5 | `r7_nowcast_L` (`raw_vol`) | 1990-2020 | −0,04 % (`r5_logistic_long`) | 0,78 | −0,11 % (p 0,013) | 0,6732 frente a 0,6726 | +1,49 | 1 y 5 |
| 20 | `r7_nowcast_S` (`orth`) | 2010-2020 | +0,21 % (`r5_logistic_rich`) | 0,45 | −0,22 % (p 0,010) | 0,6341 frente a 0,6344 | +1,54 | 3 y 5 |
| 60 | `r7_nowcast_S` (`orth`) | 2010-2020 | −0,01 % | 0,93 | −0,06 % | 0,5729 frente a 0,5730 | −0,33 | 1 y 3 |

- **Veto de test a 5 sesiones:** 0,6774 frente a 0,6797 de producción (−0,34 %). Lo supera. Frente a su propia
  base, en el test: −0,36 % (p 0,074).
- **Por qué falla L a 5 sesiones.** La variante elegida en 1975-1989 (sin ortogonalizar) es la más débil en la
  época moderna. Además, la frecuencia base desde 1955 es peor que la de producción en 2010-2020. La misma variante
  que S, aplicada en L, mejora a su base en 1990-2020 (−0,09 %, p < 0,001), pero apenas en 1990-1999 (−0,04 %,
  p 0,27): la conexión entre Asia y Nueva York se ha hecho más fuerte con el tiempo.

**Retorno esperado.**

| h | Finalista | Δ MSE frente al mejor baseline | p Holm | Veto de test | Sin 2020 |
|---|---|---|---|---|---|
| 5 | `r7_nowcast_S` (`orth`) | −1,68 % | 0,009 | −0,18 % frente a producción (lo supera) | −0,38 %, p 0,37 |
| 5 | `r7_nowcast_L` (`raw_vol`) | −0,13 % | 0,002 | (no se examina: no es el elegible de menor pérdida) | +0,30 % |
| 20 | `r7_nowcast_S` | −0,14 % | 0,85 | — | — |
| 60 | `r7_nowcast_S` | +3,57 % | 0,37 | — | — |

## 4. Comprobaciones *post hoc* (no deciden nada)

| Comprobación (dirección, 5 sesiones, `r7_nowcast_S`) | Resultado | Lectura |
|---|---|---|
| Placebo: sesión asiática *anterior* al cierre de t | +0,04 % (p 0,41) | El efecto viene de la sesión posterior al cierre |
| Sin 2020 | −0,32 % (p 0,0004) | No depende de la pandemia |
| Años mejores que producción | 10 de 11 (2010-2020) y 5 de 6 (test) | Estable |
| Misma variante, protocolo L, 1990-1999 | −0,04 % (p 0,27) | Débil en los años 90: integración menor y solo el Nikkei hasta 1992 |

Δ frente a producción por año (%; negativo = mejor):

| 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| −0,32 | −0,30 | −0,21 | −0,15 | +0,02 | −0,29 | −0,79 | −0,58 | −0,44 | −0,17 | −0,70 | −0,16 | +0,17 | −0,16 | −0,96 | −0,78 | −0,20 |

## 5. Categorías de resultado (§9 de la ronda 6)

| Salida | Mejor observado | Mejora en validación | Significativa | Confirmada en test | Relevante (≥ 5 puntos el ≥ 10 % de los días) |
|---|---|---|---|---|---|
| Dirección a 5 sesiones (`r7_nowcast_S`) | sí | sí | sí | **sí** | no (1,1 % de los días) |
| Retorno a 5 sesiones (`r7_nowcast_S`) | sí | sí | sí | sí, pero depende de 2020 | — |
| Dirección y retorno a 20 y 60 | — | no | no | no | no |

## 6. Limitaciones

- **La validación de 2010-2020 ya se había consultado** en rondas anteriores con otros modelos asiáticos. La
  hipótesis concreta (desplazamiento de un parámetro, señal ortogonalizada) se fijó antes de calcular nada, con la
  variante elegida en 2000-2009. El test lo confirma, pero también se había consultado antes. La prueba definitiva
  serán las predicciones en vivo.
- **La pendiente de calibración de +2,89** indica que el desplazamiento es demasiado tímido. θ se estima con datos
  desde 1991, cuando la conexión era más débil. Podría ganarse más con una ventana de estimación más corta, pero
  eso exige otra hipótesis preregistrada: no se ajusta con la decisión.
- **Depende de los datos asiáticos de Yahoo.** Si faltan (festivos o retrasos del Nikkei), z = 0 y se muestra la
  frecuencia histórica, como hoy.
- **Solo es válida si se emite antes de la apertura de Nueva York.** Es la misma salvaguarda que a 1 sesión.

## 7. Recomendación

1. **Adoptar en producción la dirección a 5 sesiones de `r7_nowcast_S`**: frecuencia histórica + θ·z (`orth_vol`).
   Cumple la regla preregistrada completa. **Hecho el 2-dic-2026** con autorización del usuario (§8).
2. **No adoptar todavía el retorno a 5 sesiones.** Cumple la regla, pero depende de 2020. Conviene revisarlo con más
   datos en vivo.
3. **Siguiente hipótesis (ronda 8, preregistrada).** El mismo *nowcast* ortogonalizado a 1 sesión, frente a la
   combinación actual: en el ajuste ganó el 1,61 % a la base. Y una ventana de estimación de θ más corta, que
   corrija la pendiente de +2,89.

## 8. Adopción en producción (2 de diciembre de 2026)

Autorizada por el usuario tras la decisión. Cifras de `models/selection.json`, `reports/metrics_summary.json` y
`models/v20261202-d132a026/metadata.json`.

**Implementación.**
- `src/models/asia_shift.py` reimplementa la variante `orth_vol` del protocolo S, porque producción no importa
  `src/research/`.
  - Sus predicciones fuera de muestra coinciden con las de `r7_nowcast_S` (diferencia máxima 4·10⁻¹⁵).
  - `tests/test_asia_shift.py` comprueba la equivalencia, el purgado del backtest y el componente de producción.
- La etapa `round7` de `scripts.run_experiments` añade el candidato `asia_shift` al backtest estándar:
  - solo dirección a 5 sesiones;
  - sin recalibración, por la regla de calibración de la ronda 6.
- `blockc.C_NAMES` lo enruta en el entrenamiento y la predicción. `predict._factors` explica cada predicción con un
  único factor: la sesión asiática, que empuja al alza o a la baja.
- La app muestra el modelo como «Frecuencia histórica ajustada por la sesión asiática» y explica qué hace.

**Selección estándar.** Con la regla de siempre (`compare.select_production`), `asia_shift` sustituye a
`hist_mean` a 5 sesiones:
- p Diebold-Mariano ajustado por Holm de 0,0015 entre los 46 candidatos avanzados del horizonte;
- log loss de 0,6702 en 2010-2020.

Los demás horizontes no cambian.

| Métrica a 5 sesiones (`metrics_summary.json`) | Valor |
|---|---|
| Confianza | Moderada (calibración buena; ventaja no concluyente en el test) |
| Frente a la frecuencia histórica, 2010-2020 | −0,36 % (p 0,00003) |
| Frente a la frecuencia histórica, test 2021-hoy | −0,34 % (p 0,088) |
| AUC en el test (IC 95 %) | 0,539 (0,509-0,570) |
| ECE en el test | 0,008 |

**Modelo entrenado** (versión `v20261202-d132a026`, datos de 1991 al 23-nov-2026, 9.039 sesiones):

| Parámetro | Valor |
|---|---|
| Frecuencia base | 57,85 % |
| β de ortogonalización | 0,474 |
| θ | 0,115 |

θ coincide con el del último pliegue del backtest.

**Funcionamiento diario.**
- La predicción a 5 sesiones ya se aplazaba hasta el cierre asiático, porque los modelos de riesgo usan esa
  sesión. Ahora también depende de ella la P(subida).
- Si falta el dato asiático, z = 0 y la P(subida) es la frecuencia histórica.
- Ejemplo con datos hasta el 1-dic-2026 (no registrado): P(subida) del 58,3 % frente al 57,85 % de base. La sesión
  asiática del 2-dic empujó al alza.
