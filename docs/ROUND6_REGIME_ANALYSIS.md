# Ronda 6 — Análisis por regímenes de mercado

Documento escrito a mano. Las cifras salen de:
- `reports/experiments/round6/lines_tune.json` (`regimes_tune`, `post_hoc_p1`, `ood_tune`);
- `lines_eval.json` (`production_regimes`, `indicators`);
- `tune_results.json` y `decision.json`;
- `round5_evaluation.json`.

Código: `src/research/r6_lines.py` (`regimes`, `regime_table`, `post_hoc_p1`). Figura:
`docs/figures/round6/posthoc_p1.png`.

## 1. Pregunta

¿Depende la capacidad predictiva del entorno de mercado? ¿Existe algún régimen, identificable el día de la
predicción, en el que la dirección a 5, 20 o 60 sesiones sea predecible de forma estable?

## 2. Regímenes (todos *point-in-time*)

Cada régimen se calcula con variables del dataset disponibles al cierre del día de la predicción. Nunca se usa el
régimen futuro.

| Régimen | Definición | Desde |
|---|---|---|
| Volatilidad | Tercil de `rv_20` frente a los 10 últimos años (2.520 sesiones, mínimo 1.000; `reg_vol_tercile`) | 1954 |
| Tendencia | Cierre sobre su media de 200 sesiones (`reg_trend_up`) | 1953 |
| Lateral | \|distancia a la media de 200\| < 3 % | 1953 |
| Giro de tendencia | Cambio del cruce de medias de 50/200 en las últimas 20 sesiones | 1953 |
| Ciclo | Paro a 3 meses subiendo (ALFRED, primera publicación) | 1960 |
| Tipos | Fondos federales a 126 sesiones subiendo | 1954 |
| Estrés | Volatilidad realizada a 20 sesiones > 30 % anualizada (`reg_stress`) | 1953 |
| Crédito | Diferencial Baa − Aaa a 126 sesiones ampliándose | 1953 |
| Amplitud | Equiponderado frente a ponderado por capitalización a 60 sesiones < 0 (pocas compañías) | 2003 |

No hay un indicador de liquidez gratuito con historia larga. NFCI solo existe *point-in-time* desde 2011 y la base
monetaria (M2) tiene cambios de base (ver `ROUND6_FEATURE_ANALYSIS.md` §6), así que la liquidez no se trata como
régimen separado. El estrés y el crédito son sus aproximaciones.

## 3. Resultado principal: el efecto de cada régimen cambia de signo entre décadas

Frecuencia de subidas a 60 sesiones por régimen y ventana. Son cuatro ventanas que no se solapan:
- 1975-1989: ajuste L;
- 2000-2009: ajuste S;
- 2010-2020: decisión;
- test: 2021-hoy.

| Régimen | 1975-1989 | 2000-2009 | 2010-2020 | Test |
|---|---|---|---|---|
| Volatilidad alta | 0,73 | **0,46** | **0,89** | 0,64 |
| Volatilidad baja | 0,52 | 0,64 | 0,71 | 0,75 |
| **Alta − baja** | **+0,21** | **−0,18** | **+0,18** | **−0,11** |
| Tendencia alcista | 0,67 | 0,66 | 0,73 | 0,78 |
| Tendencia bajista | 0,57 | 0,42 | 0,88 | 0,62 |
| **Bajista − alcista** | **−0,10** | **−0,24** | **+0,15** | **−0,16** |
| Paro subiendo | 0,64 | 0,52 | 0,80 | 0,85 |
| Paro estable o bajando | 0,64 | 0,58 | 0,74 | 0,69 |
| Diferencial ampliándose | 0,64 | 0,48 | 0,74 | 0,69 |
| Diferencial estrechándose | 0,63 | 0,63 | 0,77 | 0,76 |
| Amplitud estrecha | — | 0,51 | 0,71 | 0,74 |
| Amplitud amplia | — | 0,68 | 0,80 | 0,75 |

A 20 sesiones pasa lo mismo:

| Régimen | 1975-1989 | 2000-2009 | 2010-2020 | Test |
|---|---|---|---|---|
| Volatilidad alta − baja | +0,12 | −0,11 | +0,09 | −0,04 |
| Tendencia bajista − alcista | −0,04 | −0,13 | +0,05 | −0,10 |

**Lectura.**
- La diferencia entre volatilidad alta y baja cambia de signo en **cada** ventana consecutiva. Tras volatilidad
  alta el mercado subió más en 1975-1989 y 2010-2020, y menos en 2000-2009 y en el test.
- La tendencia bajista va seguida de menos subidas en tres ventanas y de más en una: 2010-2020, la que inspiró
  H6-P1.
- Con 4-25 observaciones independientes por celda a 60 sesiones, estas frecuencias tienen intervalos de ±15-25
  puntos. Ningún régimen permite una regla estable.

Esto explica tres resultados de rondas anteriores:
- los modelos entrenados en 1991-1999 fallaron en 2000-2009;
- los calibradores de 2000-2009 fallaron en 2010-2020;
- el AUC de 0,698 apareció al invertir un modelo (`ROUND6_CALIBRATION_REPORT.md`).

## 4. H6-P1 (*post hoc*): rebote tras tendencia bajista con volatilidad alta

Se observó en 2010-2020 durante la auditoría A. Según §8 del preregistro, debía confirmarse con el mismo signo y un
IC que excluyera cero en 1955-1974, 1975-1989 y el test.

| Ventana | Días en la celda | n efectivo | P(subida) en la celda | Resto | Diferencia | IC 95 % (bloques) |
|---|---|---|---|---|---|---|
| 1955-1974 (entrenamiento L) | 1.313 | 21 | 0,51 | 0,65 | −0,13 | −0,31 a +0,02 |
| 1975-1989 (ajuste L) | 431 | 7 | 0,74 | 0,62 | +0,12 | −0,06 a +0,25 |
| 1990-1999 | 210 | 3 | 0,88 | 0,77 | +0,11 | −0,07 a +0,23 |
| 2000-2009 | 876 | 14 | 0,42 | 0,62 | **−0,20** | −0,34 a −0,01 |
| 2010-2020 (donde se observó) | 374 | 6 | 0,91 | 0,73 | **+0,18** | +0,07 a +0,30 |
| Test 2021-hoy | 271 | 4 | 0,59 | 0,78 | −0,19 | −0,40 a +0,18 |

**No confirmada.** Tiene signo positivo en tres ventanas y negativo en tres. En 2000-2009 el efecto es el
contrario, con un IC que excluye cero. El rebote tras caídas es un rasgo de 2010-2020, no una regularidad del
mercado. Una explicación posible, que no se puede contrastar con estos datos, es la respuesta de la política
monetaria de esa década.

## 5. Modelos con regímenes

| Enfoque | Implementación | Resultado |
|---|---|---|
| Frecuencia por celda de régimen | `r5_regime_rate` (ronda 5) | Δ en decisión +0,04 / +0,01 / −0,26 %; p Holm 1,0 |
| Expertos independientes por régimen | `r5_regime_experts` (ronda 5) | +0,14 / +0,34 / +0,69 %; p Holm ≥ 0,28 |
| Mezcla dinámica *online* | `r5_mix` (ronda 5) | −0,05 / +3,79 / +2,56 % (empeora; p Holm 0,078 a 60) |
| HMM (estados latentes con reajuste anual) | Variables de estado oculto dentro de `r5_long_gbm` (ronda 5, H6 de su preregistro) | `r5_long_gbm` no pasó la regla en ningún horizonte (p Holm 1,0) |
| Transición gradual (mezcla de expertos con puerta suave) | `r6_moe_L`: 2 logísticas + puerta σ(γ₀ + γ₁·`log_rv_20`) | Ajuste: +0,32 / +0,94 / +2,41 % frente al mejor baseline. No pasa el filtro |
| Modelo global con variables de régimen | `r6_struct_L` (`rv_250`, `dist_sma200`, `drawdown_52w`…) | Ajuste: +0,41 / +0,85 / +1,04 %. No pasa el filtro |
| Calibración por régimen | `platt_bayes_regime` (tercil de volatilidad) | Mejor método en el ajuste de S a 60 (−2,02 %); +5,49 % en la decisión |
| Contracción fuera de distribución | `r6_ood_shrink_L` | El ajuste elige κ = 0 (sin contracción) a 5 y 60 sesiones; no pasa el filtro |

Los Δ de la ronda 5 son de las ventanas de decisión a 5 / 20 / 60 sesiones; los de la ronda 6, de las ventanas de
ajuste. Ninguna variante condicionada al régimen mejora al modelo global. Ninguna supera tampoco a la frecuencia
histórica.

**Ventaja del modelo estructural por régimen en el ajuste.** Δ log loss frente a la frecuencia base (%); negativo =
mejor. Entre paréntesis, el n efectivo.

| Régimen | S 20 | S 60 | L 20 | L 60 |
|---|---|---|---|---|
| Volatilidad alta | +2,1 (56) | −0,9 (18) | −0,4 (69) | −3,4 (23) |
| Volatilidad baja | +1,6 (38) | +2,0 (12) | +2,3 (42) | +4,4 (14) |
| Tendencia bajista | +3,3 (57) | −1,6 (19) | +4,6 (56) | +0,5 (18) |
| Lateral | +0,5 (32) | +8,4 (10) | +2,5 (46) | −4,1 (15) |
| Giro de tendencia | +14,1 (8) | +34,6 (2) | +1,2 (15) | −7,1 (5) |
| Estrés | −1,1 (14) | +0,7 (4) | +2,2 (3) | — |
| Amplitud estrecha | −0,2 (28) | −11,1 (9) | — | — |

Todas las ventajas mayores de 3 puntos se dan en celdas con menos de 25 observaciones independientes, y no se
repiten entre protocolos. Por ejemplo:
- L 60 con volatilidad alta, −3,4, frente a −0,9 en S 60;
- S 60 con amplitud estrecha, −11,1 (n efectivo 9).

## 6. ¿Reconoce el sistema un régimen desconocido?

**Detector.** Percentil de la distancia de Mahalanobis (covarianza Ledoit-Wolf del pliegue) de las variables de
`STRUCT_L`. El día se clasifica frente a la distribución de entrenamiento.

**Pregunta.** ¿Empeora el modelo, frente a la base, en los días más atípicos?

| Ventana | h | Δ pérdida: tercil OOD alto − bajo | IC 95 % | p |
|---|---|---|---|---|
| Ajuste L | 5 | −0,0075 | −0,020 a +0,004 | 0,22 |
| Ajuste L | 20 | +0,0374 | −0,023 a +0,098 | 0,21 |
| Ajuste L | 60 | −0,0936 | −0,210 a +0,023 | 0,10 |
| Decisión (indicador §7) | 5 / 20 / 60 | −0,0014 / −0,0050 / −0,0032 | todos incluyen 0 | p Holm 1,0 |

**No.** El detector encuentra días atípicos, pero el modelo no se equivoca más en ellos. A 60 sesiones, en el ajuste,
incluso lo hace algo mejor en el tercio más atípico, aunque el IC incluye cero. No hay base para reducir la confianza
según la distancia a los datos de entrenamiento. Tampoco la hay según el desacuerdo entre modelos: es significativo
en la decisión a 60, pero cambia de signo en el test (`ROUND6_CALIBRATION_REPORT.md` §6.3).

## 7. La producción por régimen

A 5 y 60 sesiones la producción es la frecuencia histórica, así que su Δ frente a la base es 0 en todos los
regímenes. Lo que varía es el **error de nivel**. A 60 sesiones, en 2010-2020, dice 0,68 en todos los regímenes:
- con volatilidad alta, sube el 89 % (n efectivo 11);
- con tendencia bajista, el 88 % (n efectivo 7).

En el test, con volatilidad alta, dice 0,70 y sube el 64 % (n efectivo 8). Ese error de nivel no puede corregirse
con datos pasados, porque su signo cambia entre ventanas (§3).

A 20 sesiones (logística), ventaja frente a la frecuencia histórica por régimen:

| Régimen | 2010-2020 | Test |
|---|---|---|
| Volatilidad alta | −5,7 % (n ef. 34) | −0,0 % (25) |
| Volatilidad baja | +2,3 % (61) | −0,5 % (13) |
| Tendencia bajista | −4,8 % (21) | −0,2 % (14) |
| Giro de tendencia | −5,7 % (11) | −3,6 % (4) |
| Paro subiendo | −4,1 % (25) | −0,2 % (24) |
| Estrés | −8,8 % (6) | −0,9 % (2) |

La logística de producción gana en tensión en 2010-2020, pero en el test esa ventaja desaparece.

## 8. Conclusiones

1. **No hay ningún régimen *point-in-time* en el que la dirección sea predecible de forma estable.** El efecto de
   la volatilidad y de la tendencia sobre la frecuencia de subidas cambia de signo entre décadas.
2. Los modelos por régimen, los de transición gradual y la calibración por régimen no mejoran al modelo global, y
   ninguno supera a la frecuencia histórica.
3. La detección de datos fuera de distribución funciona como detector, pero no predice dónde falla el modelo.
4. Lo que sí depende del régimen es la **magnitud**: la volatilidad futura y el rango (`RISK_REPORT.md`, y el
   conformal de Mondrian en `ROUND6_CALIBRATION_REPORT.md` §6.4).
5. Recomendación para la app: mantener la tarjeta de evidencia por régimen de la ronda 5, que muestra este error de
   nivel. No ajustar la probabilidad por régimen.
