# Ronda 7 — Preregistro: el *nowcast* asiático a 5, 20 y 60 sesiones

Fecha: 2 de diciembre de 2026. Este documento se escribe **antes** de calcular ninguna métrica de los candidatos de
esta ronda, ni en las ventanas de ajuste ni en las de decisión ni en el test. Las reglas de adopción son las de la
ronda 6 (`ROUND6_PREREGISTRATION.md` §6) y no se relajan.

## 0. Motivación y qué se ha visto ya

A 5-60 sesiones el proyecto no ha demostrado ninguna mejora en la dirección. A 1 sesión, la dirección supera a la frecuencia
histórica gracias a la sesión asiática posterior al cierre de Nueva York (ronda 3). Si esa sesión anticipa parte del
retorno del primer día, también contiene información sobre el retorno de 5, 20 o 60 días, que empieza ese mismo día.
Por teoría, la mejora de log loss debería caer más o menos como 1/h: algo menos de una quinta parte de la de 1 sesión
a 5 sesiones, y nada útil a 20 y 60.

| Material | Visto antes de este documento | Consecuencia |
|---|---|---|
| Ronda 3: modelos con variables asiáticas a 5, 20 y 60 sesiones en el protocolo S (Holm sobre 39 candidatos) | Sí: ninguno supera al baseline | La versión S de la hipótesis ya se probó con muchos parámetros y no pasó |
| Ronda 4: *nowcast* propagado gaussiano, Φ((E[r₁ \| Asia] + (h−1)·deriva)/σ̂ₕ) | Sí: peor (+0,6 % a 5 sesiones en validación) | El fallo venía del nivel: la forma gaussiana infravalora la frecuencia de subidas. Esta ronda conserva la frecuencia base y solo la desplaza |
| `r14:asia_logistic` a 5 sesiones, S, 2010-2020 | Sí (ronda 6, estudio de calibración): −0,14 % frente a la frecuencia histórica | El resultado S de 2010-2020 está parcialmente visto |
| Protocolo L (decisión 1990-2020) con la sesión asiática a 5-60 sesiones | **No** | Es la parte nueva: casi el triple de observaciones independientes que S |
| Exploración en ventanas de ajuste (permitida) | Sí, ver abajo | Motiva la variante ortogonalizada |

**Exploración en las ventanas de ajuste** (correlaciones simples, sin modelos):

| Ventana | Datos asiáticos disponibles | corr(Asia, retorno de Nueva York en t) | corr(Asia, r₁) | corr(Asia ortogonalizada, r₁) | corr(Asia, r₅) | corr(Asia ortogonalizada, r₅) |
|---|---|---|---|---|---|---|
| L, 1975-1989 | 94,9 % (solo Nikkei) | 0,37 | 0,094 | 0,074 | 0,031 | 0,029 |
| S, 2000-2009 | 99,7 % (Nikkei, ASX, Kospi) | 0,54 | 0,142 | 0,227 | 0,028 | 0,088 |

"Ortogonalizada" es el residuo de la regresión del retorno asiático sobre el retorno de Nueva York del día t. Es la
parte de la sesión asiática que no es una reacción al día que ya ha cerrado.

Parte de la correlación de la variante ortogonalizada a 5 sesiones puede ser la reversión a corto plazo del retorno
de t, que entra con signo negativo en el residuo, y no información nueva. Por eso la variante se elige solo en el
ajuste y se informa de la descomposición.

## 1. Hipótesis

| Id | Hipótesis | h | Protocolo | Métrica |
|---|---|---|---|---|
| **H7-1** (principal) | La sesión asiática posterior al cierre, como desplazamiento de un solo parámetro sobre la frecuencia base, mejora P(subida) a 5 sesiones | 5 | S y L | log loss |
| H7-1b (secundaria) | Ídem a 20 y 60 sesiones. Se espera un resultado nulo | 20, 60 | S y L | log loss |
| H7-2 (secundaria) | Ídem para el retorno esperado: media de entrenamiento + γ·z | 5, 20, 60 | S y L | MSE |

Control positivo, sin decisión: el mismo modelo a 1 sesión, en las ventanas de ajuste, debe mejorar a la frecuencia
base, como en la ronda 3. Sirve para validar la implementación.

## 2. Candidatos (lista cerrada)

Para cada protocolo P ∈ {S, L} y horizonte h ∈ {5, 20, 60}, una familia `r7_nowcast_P` con cuatro variantes de la
señal z, formadas por {sin ortogonalizar, ortogonalizada} × {sin escalar, escalada por la volatilidad}:
- a = `asia_mean_ret`, el log-retorno medio de los mercados asiáticos en su primera sesión tras el cierre de t. En
  L antes de 1992 solo existe el Nikkei. Si falta (festivo), z = 0: sin información se predice la base.
- Ortogonalizada: a − β̂·r_t, donde r_t es el log-retorno de Nueva York de t y β̂ se estima por MCO en el pliegue de
  entrenamiento.
- Escalada: dividida por σ_d = `rv_20`/√252, la volatilidad diaria de las 20 últimas sesiones, conocida en t.
- z se estandariza con la desviación típica del entrenamiento del pliegue y se recorta a ±6.

**Dirección:** logit P = logit(b) + θ·z, donde:
- b es la frecuencia de subidas a h sesiones en el entrenamiento del pliegue (la misma del baseline `hist(in-fold)`);
- θ es el único parámetro, estimado por máxima verosimilitud en el entrenamiento del pliegue con el offset fijo.

**Retorno:** E[r_h] = media de entrenamiento + γ·z, con γ estimado por MCO sobre el retorno centrado.

Pliegues, purgado (`pos + h + 5 < inicio`) y ventanas: los de la ronda 6. S entrena desde 1991, ajusta en 2000-2009
y decide en 2010-2020. L entrena desde 1955, ajusta en 1975-1989 y decide en 1990-2020. Test 2021-hoy.

## 3. Selección en el ajuste y filtro

1. En la ventana de ajuste de cada protocolo se elige la variante de menor pérdida: una por familia, protocolo,
   horizonte y tarea.
2. **Filtro anidado:** la variante elegida pasa a la decisión si, en la ventana de ajuste y en las mismas fechas,
   mejora a su propia base (`hist(in-fold)`).
   - Diferencia con la ronda 6, donde el filtro comparaba con el mejor baseline del ajuste: el candidato es "base +
     *nowcast*", y la hipótesis trata del *nowcast*.
   - En 2000-2009, p = 0,5 gana a cualquier frecuencia histórica por el nivel de esa década. Ese efecto no tiene
     relación con la hipótesis.
   - La regla de adopción (§4) sí compara con el mejor baseline de la ventana de decisión, como siempre.
3. La lista de finalistas se congela en `reports/experiments/round7/finalists.json` con su huella SHA-256. La huella
   se anota en el Anexo A antes de calcular ninguna métrica de decisión.

## 4. Regla de adopción (idéntica a la ronda 6, §6)

Un finalista sustituye a la producción de su horizonte y tarea solo si cumple todas estas condiciones:
1. En su ventana de decisión reduce la pérdida frente al mejor baseline de esa ventana, en las mismas fechas:
   - frecuencia del pliegue;
   - p = 0,5 (o 0 en el retorno);
   - baselines de las rondas 1-5 del protocolo.
2. El p de Diebold-Mariano (HAC con h − 1 retardos), ajustado por Holm entre los finalistas de esta ronda del mismo
   horizonte y tarea, es < 0,10.
3. En 2010-2020 no empeora la pérdida de la producción actual.
4. **Veto de test:** en 2021-hoy su pérdida es menor que la de producción, como estimación puntual. Solo se examina
   para el elegible de menor pérdida de decisión. Si no lo cumple, no se adopta ninguno.
5. Pendiente de calibración > 0 en la decisión (solo en la dirección).

Aunque un candidato cumpla la regla, su paso a producción requiere la autorización del usuario. Además, adoptarlo
convertiría la predicción a 5 sesiones en un *nowcast*: se emitiría después del cierre asiático, como la de 1 sesión.

Por transparencia se informan:
- el efecto mínimo detectable;
- el p con Bonferroni sobre todos los candidatos de dirección de las rondas 1-7;
- las categorías de resultado de la ronda 6 (§9);
- en el test, la ventaja frente a la propia base de cada finalista.

## 5. Protección de producción

Código en `src/research/r7_nowcast.py` y `scripts/run_round7.py`, que nada de producción importa. Salidas en
`reports/experiments/round7/` y `data/processed/backtest/round7_*.parquet`. No se tocan los modelos, la
configuración, la app, la API, `predictions.db`, la tarea programada ni la publicación.

## 6. Enmiendas

Cualquier cambio se añade como enmienda fechada y explica qué se había visto hasta ese momento. No se admiten
enmiendas sobre una familia cuyas métricas de decisión ya se han calculado.

## Anexo A — Finalistas congelados

Completado el 2026-12-02, antes de ejecutar `--stage decide`.

- Fichero: `reports/experiments/round7/finalists.json`, congelado el 2026-12-02 a las 22:18:06 UTC.
- Huella del contenido (JSON canónico sin el campo `sha256`; la verifica `r7_nowcast.load_frozen`):
  `251b8e679bd834479e7b297b69a2b4a620e24a1413a87eff6a91e1ee37cd1187`.
- Huella del fichero en disco: `ff771e1e8abe5edff216cc546289fdb828fc54366bdd2d91519037ddfe1caef2`.

**Control positivo (1 sesión, ventanas de ajuste, Δ log loss frente a la base).**
- S: −0,73 % (`raw`), −0,74 % (`raw_vol`), −1,61 % (`orth`) y −1,18 % (`orth_vol`); todos con p < 0,01.
- L: −0,28 %, −0,12 %, −0,12 % y −0,01 %.

La implementación reproduce el efecto conocido a 1 sesión.

**Ajuste: variante elegida y Δ frente a la propia base** (% de log loss o de MSE; negativo = mejor). Entre
paréntesis, la comparación con el mejor baseline del ajuste, que no es el filtro (§3).

| Tarea | h | S | L |
|---|---|---|---|
| Dirección | 5 | `orth_vol` −0,10 % (frente a `zero` +0,80 %) → finalista | `raw_vol` −0,06 % (frente a `r5_logistic_long` +0,32 %) → finalista |
| Dirección | 20 | `orth` −0,12 % → finalista | `raw_vol` +0,01 % → no pasa |
| Dirección | 60 | `orth` −0,01 % → finalista | `orth_vol` +0,01 % → no pasa |
| Retorno | 5 | `orth` −0,52 % → finalista | `raw_vol` −0,04 % → finalista |
| Retorno | 20 | `orth` −0,15 % → finalista | `raw_vol` +0,01 % → no pasa |
| Retorno | 60 | `orth` −0,04 % → finalista | `orth_vol` +0,02 % → no pasa |

Las mejoras del ajuste a 5 sesiones (−0,10 % y −0,06 %) están muy por debajo del efecto mínimo detectable de la
decisión (≈ 0,40 % en S y ≈ 0,24 % en L). Antes de la decisión ya se espera que no se pueda demostrar nada.

Holm se aplica sobre esta lista cerrada.
