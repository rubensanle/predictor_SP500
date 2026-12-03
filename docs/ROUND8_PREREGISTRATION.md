# Ronda 8 — Preregistro: 20 y 60 sesiones (volatilidad a 60, frecuencia base a 60 y *nowcast* a 20)

Fecha: 3 de diciembre de 2026. Este documento se escribe **antes** de calcular ninguna métrica de los candidatos de
esta ronda, ni en las ventanas de ajuste ni en las de decisión ni en el test. Las reglas de adopción son las de la
ronda 6 (`ROUND6_PREREGISTRATION.md` §6) y no se relajan; solo se adaptan a cada tipo de salida (§5).

## 0. Motivación y qué se ha visto ya

A 20 y 60 sesiones, siete rondas no han encontrado ninguna mejora en la dirección. Esta ronda no busca más variables
ni más modelos de dirección. Ataca tres puntos concretos:
1. la **volatilidad a 60 sesiones**, que hoy es la media histórica (confianza Baja);
2. la **calibración de la P(subida) a 60 sesiones**, la peor del sistema;
3. un intento barato a 20 sesiones con el *nowcast* asiático de la ronda 7.

| Material | Visto antes de este documento | Consecuencia |
|---|---|---|
| Volatilidad a 60 sesiones, protocolo S (`reports/risk_summary.json`) | Sí. HAR reduce el MSE de la log-volatilidad un 17,5 % frente a la media histórica en 2010-2020 (p DM 0,23) y un 26,9 % en el test (p 0,13). No se adoptó por falta de significación | **El problema es de potencia, no de señal.** Con 60 sesiones solapadas, 2010-2020 tiene unos 46 periodos independientes |
| Volatilidad a 60 sesiones, protocolo L (decisión 1990-2020) | **No** | Es la parte nueva de la línea 1: unos 130 periodos independientes, casi el triple |
| VIX3M (volatilidad implícita a 3 meses) | Sí: solo existe desde el 18-sep-2009 | **Se descarta** (ver §1, línea 1) |
| Frecuencia de subidas a 60 sesiones por ventana (tabla de abajo) | Sí, incluidas la decisión y el test | La frecuencia de una década no anticipa la de la siguiente. Se espera un resultado nulo en la línea 2 |
| ECE de la P(subida) a 60 sesiones en el test: 13,8 % (`metrics_summary.json`) | Sí | **La motivación de la línea 2 sale del test.** Por eso el test no puede confirmarla: solo veta |
| Ronda 7 a 20 sesiones (`reports/experiments/round7/decision.json`) | Sí. El desplazamiento asiático (`orth`) mejora su propia base en 2010-2020 (−0,21 %, p 0,01), pero no al mejor baseline (`r5_logistic_rich`, 0,6328 frente a 0,6341). En el test, −0,07 % frente a su base (p 0,61) | La línea 3 está parcialmente vista. Si se suma ese efecto a la logística de producción (0,6344), saldría ≈ 0,6331: un empate con el mejor baseline. Se espera un resultado nulo |

**Frecuencia de subidas a 60 sesiones** (exploración descriptiva, sin modelos):

| Ventana | Frecuencia | Periodos independientes (n/60) |
|---|---|---|
| 1955-1974 | 61,0 % | 83 |
| 1975-1989 (ajuste L) | 63,7 % | 63 |
| 1991-1999 | 79,0 % | 37 |
| 2000-2009 (ajuste S) | 54,9 % | 41 |
| 2010-2020 (decisión S, ya vista) | 75,4 % | 46 |
| 2021-hoy (test, ya visto) | 74,5 % | 23 |

La serie sube y baja sin persistencia (61, 64, 79, 55, 75, 74 %). Una ventana corta se habría equivocado en las
transiciones de 1999-2000 y 2009-2010.

## 1. Hipótesis

| Id | Línea | Hipótesis | Salida | h | Protocolo | Métrica |
|---|---|---|---|---|---|---|
| **H8-1** (principal) | 1 | Un HAR de volatilidad realizada entrenado desde 1955 predice la log-volatilidad a 60 sesiones mejor que las referencias, con potencia suficiente para demostrarlo | Volatilidad | 60 | L | MSE de log σ |
| H8-1b (condicionada) | 1 | Si H8-1 se adopta, el rango del 80 % escalado con esa volatilidad mejora al rango incondicional | Rango | 60 | L | *pinball* 10 % + 90 % |
| H8-2 (secundaria) | 2 | Una frecuencia base de ventana móvil o ponderada da una P(subida) mejor que la frecuencia expansiva | Dirección | 60 | S y L | log loss |
| H8-3 (secundaria) | 3 | El desplazamiento asiático de la ronda 7 sobre la logística de producción mejora la P(subida) | Dirección | 20 | S | log loss |

**Línea 1: por qué el protocolo L y no la volatilidad implícita.**
- VIX3M empieza en septiembre de 2009: no se puede elegir nada en el ajuste de 2000-2009 ni entrenar los primeros
  pliegues de la decisión.
- VIX6M no está en las fuentes del proyecto y mide un plazo de 6 meses, más largo que el horizonte.
- El HAR de producción ya usa el VIX a 30 días.
- La evidencia vista apunta a la potencia. Si el efecto fuera el mismo que en S, el estadístico z escalaría con
  √(130/46) ≈ 1,7: de ≈ 1,2 (p 0,23) a ≈ 2,0. Es una estimación grosera. El HAR del protocolo L no puede usar el
  VIX, que empieza en 1990, y la relación puede ser distinta en otras décadas.

## 2. Candidatos (lista cerrada)

### Línea 1: volatilidad a 60 sesiones

- **Objetivo:** el de producción (`risk.add_risk_columns`), log(max(σ, 1 %)), con σ = √(media de r² en t+1..t+60 · 252).
- **Candidato `r8_har_rv_L`:** Ridge sobre {`log_rv_5`, `log_rv_20`, `log_rv_60`}, con o sin `log_rv_250`.
  - La variante y el α ∈ {0,1, 1, 10, 100} (la rejilla HAR de producción) se eligen en el ajuste L (1975-1989).
  - Datos desde 1955; solo volatilidad realizada del S&P 500.
- **Referencias de la ventana:**
  - `hist_mean`: media expansiva desde 1955;
  - `persistence`: `log_rv_20` + sesgo medio con objetivos vencidos.
- **Rango (H8-1b), solo si H8-1 se adopta:** `r8_range_L`, igual que el `vol_scaled` de producción (μ + σ̂·z_q, con
  z_q de los residuos estandarizados OOS pasados), con σ̂ de `r8_har_rv_L`. Referencia: cuantiles incondicionales
  expansivos desde 1955.

### Línea 2: frecuencia base a 60 sesiones

Frecuencia de subidas a 60 sesiones con objetivos vencidos en el entrenamiento del pliegue (mismo purgado). Cuatro
variantes:
- ventana móvil de 10 años (2.520 sesiones);
- ventana móvil de 20 años (5.040 sesiones);
- media ponderada exponencial con vida media de 5 años (1.260 sesiones);
- media ponderada exponencial con vida media de 10 años.

La variante se elige en el ajuste de cada protocolo: S entrena desde 1991, L desde 1955. La base expansiva del
protocolo es la referencia directa: en S coincide con la producción (`hist_mean`).

### Línea 3: *nowcast* a 20 sesiones sobre la logística de producción

- logit P = logit(p_log) + θ·z, donde:
  - p_log es la logística de producción a 20 sesiones (`logistic`, mismas variables e hiperparámetros que el
    backtest estándar), reentrenada en cada pliegue;
  - el *offset* del entrenamiento son sus valores ajustados en las filas de entrenamiento;
  - θ se estima por máxima verosimilitud con el *offset* fijo.
- z es la señal `orth` de la ronda 7, la variante que eligió el ajuste S de 2000-2009 a 20 sesiones. No se vuelve
  a elegir.
- La logística de producción ya incluye los retornos asiáticos sin ortogonalizar (77 variables, C = 10⁻⁴), tan
  regularizados que apenas mueven la predicción. La línea 3 prueba si la señal ortogonalizada, con su propio
  coeficiente sin contraer, añade algo.
- Solo protocolo S: la logística de producción usa variables que no existen antes de 1990 (VIX, macro).

Pliegues, purgado (`pos + h + 5 < inicio`) y ventanas: los de las rondas 6 y 7. S entrena desde 1991, ajusta en
2000-2009 y decide en 2010-2020. L entrena desde 1955, ajusta en 1975-1989 y decide en 1990-2020. Test 2021-hoy.

## 3. Selección en el ajuste y filtro

1. En la ventana de ajuste de cada protocolo se elige la variante de menor pérdida: una por línea, protocolo y
   horizonte. La línea 3 no tiene elección: su variante viene de la ronda 7.
2. **Filtro:** la variante elegida pasa a la decisión si, en la ventana de ajuste y en las mismas fechas, mejora a
   su referencia directa:
   - línea 1: la mejor de `hist_mean` y `persistence`;
   - línea 2: la base expansiva del protocolo;
   - línea 3: la logística sola.
3. La lista de finalistas se congela en `reports/experiments/round8/finalists.json` con su huella SHA-256. La huella
   se anota en el Anexo A antes de calcular ninguna métrica de decisión.

## 4. Potencia

En la decisión se informa del efecto mínimo detectable de cada finalista (5 % bilateral, potencia del 80 %, varianza
HAC del diferencial), como en las rondas 6 y 7. Referencias de la ronda 6 en log loss:
- 20 sesiones en S: 2,2 %;
- 60 sesiones en S y en L: 3,9 % y 2,0-3,4 %;
- test: 2,9 % y 6,8 %.

Para la volatilidad a 60 sesiones no hay un efecto mínimo detectable previo; se calcula en la decisión.

## 5. Regla de adopción (la de la ronda 6, §6, adaptada a cada salida)

Un finalista sustituye a la producción de su salida y horizonte solo si cumple todas estas condiciones:
1. En su ventana de decisión reduce la pérdida frente a la mejor referencia de esa ventana, en las mismas fechas:
   - línea 1: `hist_mean` y `persistence` del protocolo;
   - líneas 2 y 3: los baselines de las rondas 1-5 del protocolo, más la frecuencia del pliegue y p = 0,5.
2. El p de Diebold-Mariano (HAC con h − 1 retardos), ajustado por Holm entre los finalistas de esta ronda de la
   misma salida y horizonte, es < 0,10.
3. En 2010-2020 no empeora la pérdida de la producción actual:
   - línea 1: `hist_mean` desde 1991;
   - línea 2: `hist_mean`;
   - línea 3: `logistic`.
4. **Veto de test:** en 2021-hoy su pérdida es menor que la de producción, como estimación puntual. Solo se examina
   para el elegible de menor pérdida de decisión. Si no lo cumple, no se adopta ninguno.
5. **Sin inversión:**
   - línea 1: pendiente de Mincer-Zarnowitz (regresión del objetivo sobre la predicción) > 0 en la decisión;
   - línea 3: pendiente de calibración > 0;
   - línea 2: la predicción es casi constante dentro de cada año y la pendiente no está bien definida. Se sustituye
     por un ECE de decisión no peor que el de producción.

**H8-1b** solo se evalúa si H8-1 cumple la regla. Usa las mismas condiciones con *pinball* como pérdida y, en lugar
de la condición 5, exige una cobertura en la decisión de 80 % ± 5 puntos.

**Línea 2:** como su motivación sale del test, un veto superado no cuenta como confirmación. Se informa así.

Aunque un candidato cumpla la regla, su paso a producción requiere la autorización del usuario.

Por transparencia se informan:
- el efecto mínimo detectable;
- el p con Bonferroni sobre todos los candidatos de la misma salida y horizonte de las rondas 1-8;
- las categorías de resultado de la ronda 6 (§9). En la volatilidad, "relevante" significa un R² frente a
  producción ≥ 10 % en la decisión;
- en el test, la ventaja frente a la referencia directa de cada finalista.

## 6. Resultados esperados (escritos antes de calcular)

| Línea | Expectativa | Por qué |
|---|---|---|
| 1 | Probabilidad moderada de pasar | La señal existe en S (−17,5 % y −26,9 %); la duda es si se mantiene sin VIX y en 1990-2009 |
| 2 | Nula | La frecuencia por décadas no persiste; una ventana corta empeora en las transiciones |
| 3 | Nula o empate | Las cifras ya vistas dan ≈ 0,6331 frente a 0,6328 del mejor baseline |

## 7. Protección de producción

Código en `src/research/r8_*.py` y `scripts/run_round8.py`, que nada de producción importa. Salidas en
`reports/experiments/round8/` y `data/processed/backtest/round8_*.parquet`. No se tocan:
- los modelos, la configuración, la app ni la API;
- `predictions.db`;
- la tarea programada ni la publicación.

## 8. Enmiendas

Cualquier cambio se añade como enmienda fechada y explica qué se había visto hasta ese momento. No se admiten
enmiendas sobre una línea cuyas métricas de decisión ya se han calculado.

## Anexo A — Finalistas congelados

Completado el 2026-12-03, antes de ejecutar `--stage decide`.

- Fichero: `reports/experiments/round8/finalists.json`, congelado el 2026-12-03 a las 10:44:34 UTC.
- Huella del contenido (JSON canónico sin el campo `sha256`; la verifica `r8.load_frozen`):
  `4fb417ee7d820f6823f523dccb4067de37acc44e729d5e416f9fc01ab501886e`.
- Huella del fichero en disco: `d0914a3c663d60bf18c7347313e90f029f15039fa7e90fe421ba3bc77e7934cc`.

**Ajuste** (`tune_results.json`; negativo = mejor):

| Línea | Protocolo y ventana | Elegido | Pérdida del elegido frente a su referencia directa | Finalista |
|---|---|---|---|---|
| 1. Volatilidad a 60 | L, 1975-1989 (3.791 sesiones) | `rv4` (con `log_rv_250`), α = 100 | MSE 0,0808 frente a 0,1133 de `persistence_L`: −28,6 % (`hist_mean_L`: 0,1407) | `r8_har_rv_L` |
| 2. Frecuencia base a 60 | S, 2000-2009 | `roll10` | −0,74 % frente a la expansiva | `r8_base_S` |
| 2. Frecuencia base a 60 | L, 1975-1989 | `ewm10` | +0,64 % frente a la expansiva | no pasa |
| 3. *Nowcast* a 20 | S, 2000-2009 | `orth` (fijada en la ronda 7) | −0,12 % frente a la logística sola (p 0,13) | `r8_now20_S` |

Notas del ajuste:
- Línea 1: con `log_rv_250` todas las α dan casi lo mismo (0,0809-0,0808), y sin ella también (0,0818). α = 100 es el
  extremo de la rejilla, pero la elección apenas importa.
- Línea 2, S: `roll20` coincide con la expansiva (0,00 %). En 2000-2009 el protocolo S solo tiene datos desde 1991,
  así que una ventana de 20 años es toda la historia.
- Línea 2, L: las cuatro variantes empeoran a la expansiva en 1975-1989 (+0,6 % a +1,9 %).
- Línea 3: θ es estable en el ajuste (0,057-0,080).

Holm se aplica sobre esta lista cerrada, por línea.
