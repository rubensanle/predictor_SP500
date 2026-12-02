# Ronda 6 — Calibración y fiabilidad de las probabilidades

Documento escrito a mano. Las cifras salen de:
- `reports/experiments/round6/calibration_tune.json`, `calibration_eval.json` y `calibration_slopes.json`;
- `reports/experiments/round6/audit_auc60.json`;
- `reports/experiments/round6/lines_eval.json` (tablas de evidencia y conformal);
- las series OOS de las rondas 1-5 (`oos_predictions.parquet`, `round5_final.parquet`).

Código: `src/research/r6_calib.py`. Gráfico: `docs/figures/round6/calibration_methods.png`.

## 1. Pregunta

¿Puede una recalibración aprendida **solo con datos anteriores** a cada predicción convertir en probabilidades
fiables las predicciones de los modelos de las rondas 1-5 a 5, 20 y 60 sesiones? ¿Qué método funciona mejor y
cuándo?

## 2. Defectos de calibración encontrados

### 2.1 Escalado por temperatura sin intercepto (ronda 5): confirmado

p' = σ(logit(p)/T) contrae hacia 0,5, no hacia la tasa base. Con una tasa de subidas a 60 sesiones del 75 % en
2010-2020, contraer hacia 0,5 es un sesgo sistemático. Se ha medido sobre las 12 series S de la ronda 5 (Δ log loss
frente a la serie sin calibrar, mediana entre series):

| h | Ventana | Temperatura | Contracción a la tasa base (`shrink`) |
|---|---|---|---|
| 60 | ajuste 2000-2009 | −0,28 % | +0,96 % |
| 60 | decisión 2010-2020 | **+10,95 %** | +5,48 % |
| 60 | test 2021-hoy | +4,00 % | +1,57 % |
| 20 | decisión 2010-2020 | +2,18 % | +1,36 % |
| 5 | decisión 2010-2020 | +1,00 % | +0,70 % |

La temperatura parecía la mejor en 2000-2009, que es como se eligió, y fue la peor después. No invalida ninguna
decisión: ningún finalista de la ronda 5 se adoptó y ninguno usaba temperatura. La ronda 6 no la incluye.

### 2.2 Platt sin restricciones invierte modelos: nuevo

El Platt *walk-forward* estima a + b·logit(p) y no impide b < 0. En las 120 series (modelo × horizonte) de las
rondas 1-5:
- **104** tienen al menos un año con pendiente negativa;
- **91** la tienen negativa la mayoría de los años.

Una pendiente negativa significa que el calibrador ha aprendido que el modelo es anti-predictivo y le da la vuelta.
Eso fabricó el AUC de 0,698 de `r5_zoo` a 60 sesiones: la serie sin calibrar tiene AUC 0,39 de forma estable, y
las pendientes anuales fueron de −1,45 en 2004 a −3,0 en 2024 (`audit_auc60.json`). Invertir un modelo cuya
relación cambia de signo entre décadas no es información, así que la ronda 6 exige pendiente ≥ 0 en todos los
calibradores salvo el Platt de referencia, y añade la condición 5 a la regla de adopción.

### 2.3 Otros puntos revisados

- **Sin fuga temporal.** `walk_forward_calibrate` y los calibradores de la ronda 6 usan para el año Y solo filas
  con `end_date` anterior al 1 de enero de Y. Se ha comprobado en el código.
- **Recorte de la isotónica.** Con un recorte de 1e-4, la isotónica produce pérdidas enormes en los escalones
  extremos. Se usa 1e-3, como el proyecto.
- **El error dominante no es de forma, sino de nivel.** La tasa de subidas cambia mucho entre décadas:

  | Horizonte | 2000-2009 | 2010-2020 | Test |
  |---|---|---|---|
  | 5 | 52,2 % | 60,9 % | 58,2 % |
  | 20 | 56,2 % | 67,9 % | 65,3 % |
  | 60 | 54,9 % | 75,4 % | 74,5 % |

  Un calibrador que aprende un intercepto con los años anteriores sigue el nivel de la década pasada. A 60 sesiones
  hay unos 4 bloques independientes por año, así que el intercepto anual es casi ruido.

## 3. Diseño

**Series.** Todas las predicciones OOS sin calibrar de las rondas 1-5 de cada protocolo:
- S: 31 series por horizonte (rondas 1-4 y ronda 5 S);
- L: 9 series por horizonte (ronda 5 L).

**Métodos.** Todos se reajustan cada año con las filas cuyo `end_date` es anterior al 1 de enero, con un mínimo de
750 filas.

| Método | Definición | Qué pregunta responde |
|---|---|---|
| `none` | Sin calibrar | Referencia |
| `platt` | a + b·z, sin restricciones | Referencia histórica (puede invertir) |
| `platt_pos` | a + b·z con b ≥ 0 | Platt sin inversión |
| `platt_bayes` | Prior a ~ N(0; 0,25²), b − 1 ~ N(0; 0,5²); verosimilitud dividida por h; b ≥ 0 | Regularización escalada por el tamaño efectivo |
| `citl` | Solo intercepto (b = 1) | ¿Basta corregir el nivel? |
| `beta` | Calibración beta con a, b ≥ 0 | Forma flexible y monótona |
| `isotonic` | Isotónica, recorte 1e-3 | No paramétrica |
| `shrink` | p' = σ(w·z + (1 − w)·logit p̄), w ∈ [0, 1] | Contracción a la tasa base |
| `platt_pos_roll10` | `platt_pos` con los 10 últimos años | Calibración por periodo |
| `citl_roll5` | `citl` con los 5 últimos años | Nivel reciente |
| `platt_bayes_regime` | `platt_bayes` por tercil de volatilidad (global si hay < 250 filas) | Calibración por régimen |
| `platt_pos_pooled_h` | `platt_pos` común a 5, 20 y 60 sesiones | Calibración entre horizontes |

z = logit p.

**Elección.** En la ventana de ajuste de cada protocolo, el método con menor mediana de Δ frente a `none`. Se
excluye `platt`, que puede invertir. Hay una tolerancia de 0,05 puntos a favor del método con menos parámetros. La
elección se congeló antes de resumir las ventanas de decisión y test.

## 4. Resultados

Mediana entre series de Δ log loss frente a `none` (%; negativo = mejor), en el orden ajuste / decisión / test:

| Método | S 5 | S 20 | S 60 | L 5 | L 20 | L 60 |
|---|---|---|---|---|---|---|
| `platt` | +0,53 / +0,55 / +0,14 | +0,28 / +1,52 / +0,40 | +1,71 / +1,93 / +1,59 | +0,56 / +0,01 / +0,02 | +1,40 / +0,11 / +0,11 | +2,83 / +0,42 / −0,75 |
| `platt_pos` | +0,57 / +0,55 / +0,06 | +2,14 / +1,35 / +0,13 | +2,21 / +5,17 / +0,60 | +0,40 / −0,01 / +0,00 | +1,01 / −0,07 / −0,04 | +1,42 / +0,10 / −1,17 |
| `platt_bayes` | +0,54 / +0,67 / +0,06 | +1,37 / +1,32 / +0,29 | −0,72 / +5,65 / +2,04 | +0,31 / −0,03 / −0,04 | +0,53 / −0,12 / −0,34 | +0,53 / −0,10 / −1,57 |
| `citl` | +0,98 / +0,73 / +0,07 | +3,18 / +1,03 / +0,26 | +6,77 / +6,09 / +1,17 | +0,40 / −0,03 / −0,05 | +0,97 / −0,13 / −0,39 | +1,34 / −0,15 / −1,86 |
| `beta` | +0,57 / +0,55 / +0,06 | +2,05 / +1,34 / +0,13 | +2,05 / +5,25 / +0,99 | +0,40 / −0,01 / +0,00 | +1,00 / −0,08 / −0,05 | +1,38 / +0,26 / −1,17 |
| `isotonic` | +0,99 / +0,59 / +0,08 | +2,36 / +1,34 / +0,20 | +7,20 / +5,21 / +1,15 | +1,18 / +0,85 / +1,46 | +4,41 / +1,02 / +1,18 | +3,13 / +6,16 / +0,96 |
| `shrink` | +0,56 / +0,55 / +0,04 | +2,04 / +1,31 / +0,10 | +2,05 / +4,91 / +0,99 | +0,34 / −0,01 / −0,03 | +0,82 / −0,08 / −0,24 | +1,10 / −0,44 / −1,17 |
| `platt_pos_roll10` | +0,57 / −0,15 / +0,56 | +2,14 / −0,26 / +1,24 | +2,21 / +0,72 / +0,50 | +0,33 / +0,02 / +0,52 | +0,95 / −0,07 / +1,36 | +1,23 / +0,79 / −0,34 |
| `citl_roll5` | +1,01 / −0,12 / +0,75 | +5,18 / +0,47 / +2,36 | +11,92 / +1,91 / +4,55 | +0,43 / +0,38 / +0,60 | +0,62 / +1,81 / +1,81 | +1,21 / +4,24 / +3,95 |
| `platt_bayes_regime` | +0,37 / +0,98 / +0,15 | +0,62 / +1,72 / −0,06 | **−2,02** / +5,49 / +0,56 | +0,48 / +0,09 / +0,02 | +0,15 / +0,41 / +0,20 | −0,04 / +0,56 / −0,41 |
| `platt_pos_pooled_h` | +0,56 / +0,55 / +0,05 | +2,05 / +1,34 / +0,19 | +2,05 / +5,41 / +0,99 | +0,39 / +0,01 / +0,00 | +0,87 / −0,07 / −0,08 | +1,61 / −0,11 / −1,81 |
| **Elección congelada** | `none` | `none` | `platt_bayes_regime` | `none` | `none` | `none` |

Error de calibración (ECE) mediano sin calibrar, en el ajuste:

| | 5 | 20 | 60 |
|---|---|---|---|
| S | 0,015 | 0,021 | 0,084 |
| L | 0,022 | 0,047 | 0,059 |

### Lectura

1. **Ningún método mejora de forma estable a no calibrar.** En 5 de los 6 casos, la elección hecha en el ajuste es
   `none`. El único método elegido, `platt_bayes_regime` en S a 60 sesiones, pasó de −2,02 % en el ajuste a
   +5,49 % en la decisión.
2. **La mejora aparente del test en L a 60 no se puede usar.** Allí casi todos los métodos mejoran entre un 1 % y un
   1,9 %, pero en el ajuste empeoraron entre un 0,5 % y un 2,8 %, y en la decisión el resultado es mixto. Elegir el
   calibrador con el test sería exactamente lo que el preregistro prohíbe.
3. **Las ventanas cortas son las peores.** `citl_roll5` llega a +11,9 % en S a 60 sesiones en el ajuste: seguir
   el nivel de los 5 últimos años es seguir el ruido.
4. **La isotónica es inestable en todos los casos** (hasta +7,2 % en el ajuste y +6,2 % en la decisión). Con pocos
   bloques independientes, sus escalones se ajustan al ruido.
5. **El régimen solo ayuda donde la serie es más pobre.** `platt_bayes_regime` es el mejor método en el ajuste de
   S y L a 60 sesiones, pero no se mantiene en la decisión.
6. **Calibrar entre horizontes (`pooled_h`) no aporta nada** frente a calibrar cada horizonte por separado
   (`platt_pos`): las diferencias son ≤ 0,3 puntos.

### Cuándo funciona cada método (R6-B02)

Las series se separan según su dispersión en el ajuste: casi constantes (desviación típica < 0,02) o dispersas.
Mediana de Δ frente a `none` en el ajuste, casi constantes / dispersas:

| Método | S 20 | S 60 | L 60 |
|---|---|---|---|
| `platt` | **−1,21** / +2,05 | **−1,74** / +3,35 | +3,15 / +2,83 |
| `platt_pos` | +2,15 / +1,36 | +2,23 / +1,76 | +1,05 / +1,81 |
| `platt_bayes` | +1,45 / +1,26 | −0,72 / −0,44 | +0,49 / +0,60 |
| `platt_bayes_regime` | +0,63 / +0,58 | −2,07 / −1,74 | −0,17 / +0,38 |
| `isotonic` | +2,13 / +3,56 | +4,83 / +10,23 | +3,62 / +3,13 |

El Platt sin restricciones solo "mejora" en las series casi constantes de S, y lo hace invirtiéndolas: su
ordenación era contraria en 2000-2009. Con la pendiente restringida a ser positiva, esa mejora desaparece. Ningún
método mejora de forma consistente a las series dispersas.

## 5. Por qué la calibración no puede arreglar esto

1. **No hay ordenación estable que recalibrar.** Los finalistas recalibrados de la ronda 6 tienen pendiente de
   calibración **negativa** en la decisión: −1,78 a 5 sesiones, −0,52 a 20 y −2,93 a 60
   (`decision.json`). Lo que el modelo ordenaba bien en 2000-2009 lo ordena al revés en 2010-2020.
2. **El nivel cambia entre décadas y el calibrador lo persigue con retraso.** A 60 sesiones hay unas 4 observaciones
   independientes por año. Cualquier intercepto aprendido refleja la década anterior.
3. **El error de la frecuencia histórica no es de forma, sino de nivel y de régimen.** A 60 sesiones, en 2010-2020,
   dice 0,68 y sube el 75 % de las veces. Con volatilidad alta dice 0,68 y sube el 89 %, pero con solo 11
   observaciones independientes (`lines_eval.json`, `production_regimes`). Un calibrador con datos pasados no puede
   anticipar ninguna de las dos cosas: en 2000-2009 la volatilidad alta fue acompañada de un 46 % de subidas.

## 6. Fiabilidad por intervalo de probabilidad y régimen

### 6.1 "Cuando dice 55-60 %, ¿sube un 55-60 % de las veces?"

Solo puede preguntarse a 20 sesiones: a 5 y 60 la producción es la frecuencia histórica, que da casi el mismo
número todos los días (0,57 y 0,68 en 2010-2020). Tabla de evidencia de la logística de producción a 20 sesiones
(`lines_eval.json`, `evidence`). El IC del 95 % usa el tamaño efectivo n/h.

| Dice | 2010-2020: días | Sube | IC 95 % | Test: días | Sube | IC 95 % |
|---|---|---|---|---|---|---|
| 55-60 % | 452 | **75,0 %** | 54,5-88,3 % | 12 | 66,7 % | 9,4-97,5 % |
| 60-65 % | 1.674 | 65,4 % | 54,7-74,7 % | 932 | 66,3 % | 52,0-78,2 % |
| 65-70 % | 443 | 63,4 % | 42,8-80,1 % | 517 | 63,1 % | 43,9-78,8 % |
| > 80 % | 191 (todos en 2020) | 84,3 % | n efectivo ≈ 9 | 0 | — | — |

Lectura:
- **En el rango central (55-70 %) la frecuencia observada no crece con la probabilidad: decrece.** Pasa en
  2010-2020 (75,0 → 65,4 → 63,4 %) y en el test (66,7 → 66,3 → 63,1 %). Los intervalos se solapan, así que no
  hay evidencia de inversión, pero tampoco de ordenación.
- **El nivel medio sí es correcto:** en el intervalo con más días (60-65 %) la frecuencia observada cae dentro del
  IC, en las dos ventanas.
- **Las probabilidades extremas son de un único episodio.** Todos los días por encima del 80 % son de 2020. El
  contraste *post hoc* (§6.3) muestra que ese tipo de días fue muy perjudicial en 2000-2009.

### 6.2 Volatilidad alta y baja

| Dice 60-65 % | 2010-2020, vol. baja | 2010-2020, vol. alta | Test, vol. baja | Test, vol. alta |
|---|---|---|---|---|
| Sube | 64,8 % (n ef. 40) | 69,5 % (n ef. 17) | 54,2 % (n ef. 8) | 57,3 % (n ef. 19) |

En el test, con volatilidad alta, la producción dice 63 % y sube el 57,3 %. Dentro del IC (35,7-76,4 %), pero
es la misma dirección del error que la ronda 5 vio a 1 sesión. Por régimen (`production_regimes`), la ventaja de la
logística sobre la frecuencia histórica a 20 sesiones:

| Régimen | 2010-2020 | Test |
|---|---|---|
| Volatilidad alta | −5,7 % (mejor; n ef. 34) | −0,0 % (n ef. 25) |
| Volatilidad baja | +2,3 % (peor; n ef. 61) | −0,5 % (n ef. 13) |
| Tendencia bajista | −4,8 % (n ef. 21) | −0,2 % (n ef. 14) |
| Diferencial de crédito ampliándose | +1,2 % | −1,7 % |

La ventaja en volatilidad alta de 2010-2020 no se repite en el test.

### 6.3 Predicciones extremas y abstención

Contraste *post hoc* (`posthoc_extremes.json`) del 10 % de días en que la logística de las rondas 1-4 más se
aleja de la frecuencia histórica. Es Δ log loss frente a la frecuencia histórica en esos días (negativo = mejor):

| h | 2000-2009 | 2010-2020 (donde se vio) | Test | Días extremos (p > 0,8 o < 0,4) por año |
|---|---|---|---|---|
| 20 | +7,3 % | −6,3 % | +1,2 % | 2020: 191 |
| 60 | **+41,2 %** | −27,5 % | −4,6 % | 2000: 107 · 2001: 138 · 2009: 80 · 2020: 194 |

Las señales fuertes ganan en una década y pierden en otra. A 60 sesiones, en 2000-2009 el modelo se alejó de la
base hacia abajo (el 96 % de esos días predijo menos que la base) y acertó menos que ella. En 2010-2020 se alejó
hacia arriba tras los desplomes y acertó. **No hay confirmación**: sería necesario el mismo signo en 2000-2009 y en
el test.

**Indicadores de confianza (§7 del preregistro).** Para cada indicador se compara la ventaja frente a la base en
su tercio alto y en su tercio bajo (`lines_eval.json`, `indicators`). Holm se aplica sobre la familia completa de
12 indicadores (4 × 3 horizontes):

| Indicador | h | Diferencia en decisión | p Holm | Diferencia en test | Cumple §7 |
|---|---|---|---|---|---|
| \|p − b\| de `r5_zoo` | 60 | +0,0178 | < 0,001 | +0,0048 | **sí** |
| Desacuerdo de los miembros de `r5_zoo` | 60 | +0,0110 | 0,176 (sin ajustar: 0,016) | −0,0081 | no (cambia el signo) |
| Los otros 10 (OOD, \|p − b\| de la logística, a 5 y 20) | — | — | 1,00 | — | no |

El único indicador que cumple la regla dice que `r5_zoo` a 60 sesiones **pierde más cuanto más se aleja de la
base**: su confianza es una señal de desconfianza. Confirma que no debe mostrarse. No tiene uso en producción, porque
allí a 60 sesiones ya se muestra la base.

**Abstención.** El finalista `r6_selective_L` (abstenerse cuando |p − b| < τ) ganaba un 1,22 % en el ajuste. En la
decisión empeora un 0,42 % (p 0,56). En el ajuste L, el 10 % de días más seguro del modelo estructural ganaba un
13,2 % a la base, con un 84 % de aciertos frente al 76,5 % de la clase mayoritaria. No se mantuvo fuera del
ajuste.

### 6.4 Intervalos (conformal de Mondrian)

Rango del 80 %, error medio de cobertura por tercil de volatilidad (`lines_eval.json`, `mondrian`):

| h | Ventana | Rango `vol_scaled` (producción a 5 y 20; a 60 la producción usa el incondicional) | Conformal global | Mondrian | Anchura Mondrian / global |
|---|---|---|---|---|---|
| 5 | 2010-2020 | **0,98 pp** | 1,57 pp | 1,45 pp | +0,0 % |
| 5 | Test | 3,64 pp | 4,10 pp | **2,67 pp** | +1,0 % |
| 20 | 2010-2020 | 1,44 pp | **0,66 pp** | 1,97 pp | +0,9 % |
| 20 | Test | 4,63 pp | 5,22 pp | **3,13 pp** | +1,7 % |
| 60 | 2010-2020 | **3,11 pp** | 7,47 pp | 10,16 pp | −1,1 % |
| 60 | Test | **1,75 pp** | 4,85 pp | 5,31 pp | +2,1 % |

- A 5 sesiones, Mondrian **cumple la regla preregistrada**, que lo compara con el conformal global: mejora en
  decisión y en test sin ensanchar el rango.
- **Pero no mejora al rango que ya muestra la producción en 2010-2020** (1,45 frente a 0,98 puntos). Solo lo
  mejora en el test: con volatilidad alta, la cobertura sube del 74,3 % al 78,0 %.
- Por eso no se recomienda sustituir el rango de producción. Queda como candidato a seguimiento en vivo.
- A 20 y 60 sesiones no cumple: con 46-138 bloques independientes, los cuantiles por tercil son ruidosos.

## 7. Conclusiones

- **Se confirma** el defecto de la temperatura de la ronda 5 y **se descubre** otro mayor: el Platt sin
  restricciones invierte la mayoría de las series. Ese es el origen del AUC de 0,698.
- **Ningún calibrador mejora de forma estable** a las predicciones sin calibrar: ni con intercepto, ni bayesiano,
  ni beta, ni isotónico, ni por régimen, por periodo u horizonte.
- **Recomendación:** mantener la producción sin calibrar, como está. Si en el futuro se recalibra algún modelo,
  usar `platt_bayes` (pendiente ≥ 0, prior escalado por n/h) y nunca un Platt sin restricción de signo ni una
  temperatura sin intercepto.
