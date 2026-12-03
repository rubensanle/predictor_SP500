# Ronda 9 — Preregistro: 60 sesiones (rango del 80 %, caída fuerte y P(subida) estructural)

Fecha: 3 de diciembre de 2026. Este documento se escribe **antes** de calcular ninguna métrica de los candidatos de
esta ronda, ni en el ajuste ni en la decisión ni en el test. Las reglas de adopción son las de la ronda 6
(`ROUND6_PREREGISTRATION.md` §6), adaptadas a cada salida como en la ronda 8 (§5). No se relajan.

## 0. Motivación y qué se ha visto ya

La ronda 8 demostró que, a 60 sesiones, el problema es de potencia y no necesariamente de señal. La volatilidad
pasó la regla al decidir en 1990-2020 con historia desde 1955. Hoy está en producción como `har_long`, con confianza
Moderada.

Esta ronda aplica el mismo protocolo L a las otras tres salidas de 60 sesiones y usa como base esa volatilidad
prevista (σ̂). Hoy, las tres salidas son referencias simples:
- **rango del 80 %**: incondicional, confianza Moderada;
- **probabilidad de caída fuerte** (< −10 %): frecuencia histórica, confianza Baja;
- **P(subida)**: frecuencia histórica, confianza Baja. Es la peor calibrada del sistema.

No se añaden variables ni modelos de dirección del tipo de las rondas 4-6.

| Material | Visto antes de este documento | Consecuencia |
|---|---|---|
| Rango a 60, protocolo S (`risk_summary.json`) | Sí. `vol_scaled` (σ̂ del HAR con VIX): −1,65 % de *pinball* en 2010-2020 (p 0,69) y +0,18 % en el test. El incondicional cubre el 81,7 % y el 79,1 % | La señal del rango en S es débil |
| Rango a 60, protocolo L (ronda 8, H8-1b) | Sí. Con σ̂ de `r8_har_rv_L`: −3,7 % de *pinball* frente al incondicional L en 1990-2020 (p 0,094). Cobertura del 86,0 % en 1990-2020, 87,9 % en 2010-2020 y 84,8 % en el test | **La motivación de la línea 1 sale de la ventana de decisión.** Las variantes son métodos estándar elegidos por motivos generales y se seleccionan en 1975-1989, pero la decisión no es ciega. El test, también visto, solo veta |
| Caída fuerte a 60, protocolo S (`risk_summary.json`) | Sí. `logit_vol` (5 variables, con VIX): +0,0076 de log loss en 2010-2020 (p 0,38) y −0,0042 en el test (p 0,22). AUC en el test 0,70, frente a 0,36 de la frecuencia histórica | Señal posible en el test, sin potencia en 2010-2020 |
| Frecuencia y episodios de caída a 60 por ventana (tabla de abajo) | Sí, calculados al redactar este documento. Solo el objetivo, sin ningún modelo | 14 episodios en la decisión L, frente a 6 en 2010-2020. La línea 2 sigue teniendo poca potencia |
| P(subida) gaussiana a partir de la volatilidad (ronda 4, *nowcast* propagado) | Sí: +5,2 % de log loss a 60 sesiones en 2010-2020 (S). Los retornos no son normales | La línea 3 usa la distribución empírica de los retornos estandarizados, no la normal |
| Efecto de la volatilidad sobre la frecuencia de subidas a 60 (ronda 6) | Sí. Diferencia entre volatilidad alta y baja: +0,21 (1975-1989), −0,18 (2000-2009), +0,18 (2010-2020) y −0,11 (test) | El modelo estructural predice el signo negativo. Falla en dos de las cuatro ventanas vistas. **Se espera un resultado nulo en la línea 3** |
| Frecuencia de subidas a 60 por ventana y ECE de producción (ronda 8 §0; 7,6 % en 2010-2020; 13,8 % en el test) | Sí | El error dominante es el nivel. La línea 3 no lo ataca directamente |
| Predicciones de `har_long` (= `r8_har_rv_L`) en todas las ventanas | Sí: es el σ̂ de las tres líneas | Las tres líneas dependen de una volatilidad ya evaluada en la decisión y en el test |
| Tipo a 3 meses (`y3m`) | Sí: empieza el 4-ene-1960, en tanto por ciento | La variante `rf` de la línea 3 entrena desde 1960 |

**Caídas de más del 10 % a 60 sesiones** (solo el objetivo, `crash_60`). Un episodio es un grupo de fechas con caída
separado del anterior por más de 60 sesiones; se fecha por su primera sesión.

| Ventana | Frecuencia | Episodios | Años de inicio |
|---|---|---|---|
| 1955-1974 | 6,1 % | 7 | 1957, 1962, 1966, 1969, 1969, 1973, 1974 |
| 1975-1989 (ajuste L) | 3,0 % | 7 | 1975, 1978, 1980, 1981, 1981, 1982, 1987 |
| 1990-2020 (decisión L) | 6,1 % | 14 | 1990, 1998, 2000, 2001, 2002 (2), 2007, 2008, 2010, 2011, 2015 (2), 2018, 2019 |
| de ella, 2010-2020 | 3,9 % | 6 | 2010, 2011, 2015 (2), 2018, 2019 |
| 2021-hoy (test) | 3,5 % | 4 | 2021, 2022, 2025, 2026 |

## 1. Hipótesis

| Id | Línea | Hipótesis | Salida | h | Protocolo | Métrica |
|---|---|---|---|---|---|---|
| **H9-1** (principal) | 1 | Un rango del 80 % condicionado a σ̂ mejora al incondicional y cubre cerca del 80 % | Rango | 60 | L | *pinball* 10 % + 90 % |
| H9-2 (secundaria) | 2 | Una logística sobre log σ̂ predice la caída de más del 10 % mejor que la frecuencia histórica | Caída fuerte | 60 | L | log loss |
| H9-3 (secundaria) | 3 | La P(subida) estructural 1 − F̂(−μ/σ̂) mejora a la frecuencia histórica | Dirección | 60 | L | log loss |

## 2. Candidatos (lista cerrada)

**Elementos comunes.**
- Pliegues anuales, purgado (`pos + h + 5 < inicio`) y ventanas de las rondas 6-8. El protocolo L entrena desde
  1955, ajusta en 1975-1989 y decide en 1990-2020. El test es 2021-hoy.
- **σ̂ del pliegue:** en cada pliegue se ajusta el HAR de `har_long` (`log_rv_5`, `log_rv_20`, `log_rv_60`,
  `log_rv_250`; Ridge con α = 100; desde 1955) con las filas de entrenamiento.
  - log σ̂ son sus valores ajustados en las filas de entrenamiento y su predicción en las de prueba. Esta última
    coincide con el backtest de producción.
  - σ̂ₜ = exp(log σ̂ₜ) · √(60/252) es la volatilidad prevista del periodo.
  - Usar valores ajustados en el entrenamiento introduce un optimismo despreciable: 4 variables y más de 5.000 filas.
- `ret_60` es el retorno de producción y `crash_60` = 1 si `ret_60` < −10 %.

### Línea 1: rango del 80 % a 60 sesiones

Tres variantes, todas con los cuantiles τ = 0,10 y τ = 0,90. Si los cuantiles se cruzan en un día, se ordenan.
- `qr_all`: regresión cuantílica lineal de `ret_60` sobre σ̂ₜ (q_τ = a_τ + b_τ·σ̂ₜ), una por cuantil, con todas las
  filas de entrenamiento desde 1955.
- `qr_roll20`: igual, solo con los últimos 20 años de entrenamiento (5.040 sesiones).
- `scaled_all`: μ + σ̂ₜ·z_τ, donde μ es la media de `ret_60` en el entrenamiento y z_τ los cuantiles de los
  residuos estandarizados (`ret_60` − μ)/σ̂ en el entrenamiento, desde 1955.
  - Se diferencia de `r8_range_L` en el origen de los residuos: los del pliegue desde 1955, no los OOS desde 1975
    con el respaldo normal.

Referencia directa: `uncond_L`, los cuantiles incondicionales expansivos desde 1955 con objetivos vencidos (los de
H8-1b).

### Línea 2: caída fuerte a 60 sesiones

- `r9_crash_sig`: logística de `crash_60` sobre una sola variable, log σ̂ₜ.
  - Usa el adaptador `logistic` de producción con C = 1 (con una variable estandarizada, casi sin regularización).
  - Entrena desde 1955.
- Sin variantes: con 7 episodios en el ajuste, elegir entre varias sería ruido.
- Referencia directa: `hist_mean_L`, la frecuencia expansiva de caídas desde 1955 con objetivos vencidos.

### Línea 3: P(subida) estructural a 60 sesiones

La fórmula es Pₜ = 1 − F̂(−μₜ/σ̂ₜ), donde F̂ es la función de distribución empírica de los residuos estandarizados
uᵢ = (Rᵢ − μᵢ)/σ̂ᵢ de las filas de entrenamiento. Un retorno exactamente 0 cuenta como "no sube", como en todo el
sistema. No tiene parámetros libres aparte de μ y F̂, que se estiman en el pliegue.

Dos variantes:
- `drift`: μ es la media de `ret_60` en el entrenamiento, desde 1955.
- `rf`: μₜ = `y3m`ₜ/100 · 60/252 + ERP.
  - ERP es la media en el entrenamiento de (Rᵢ − `y3m`ᵢ/100 · 60/252).
  - Entrena desde 1960, porque `y3m` empieza ahí.

Referencia directa: `hist_mean_L`, la frecuencia expansiva de subidas del pliegue desde 1955.

## 3. Selección en el ajuste y filtro

1. **Elección.** En 1975-1989 se elige una variante por línea:
   - línea 1: la de menor *pinball* entre las variantes con cobertura del 80 % ± 5 en el ajuste;
   - línea 2: no hay elección;
   - línea 3: la de menor log loss.
2. **Filtro.** La variante elegida pasa a la decisión si, en el ajuste y en las mismas fechas, tiene menor pérdida
   que su referencia directa (`uncond_L` o `hist_mean_L`).
3. **Congelación.** Los finalistas se guardan en `reports/experiments/round9/finalists.json` con su huella SHA-256.
   La huella se anota en el Anexo A antes de calcular ninguna métrica de decisión.

## 4. Potencia

En la decisión se informa del efecto mínimo detectable de cada finalista: 5 % bilateral, potencia del 80 % y
varianza HAC del diferencial.

Referencias previas:
- volatilidad a 60 en L: 14,8 % de MSE (ronda 8);
- P(subida) a 60 en L: 2,0-3,4 % de log loss (ronda 6);
- rango y caída a 60 en L: no hay cifra previa.

Con 14 episodios en la decisión, la línea 2 solo detectará mejoras grandes.

## 5. Regla de adopción (la de la ronda 6, §6, adaptada a cada salida)

Un finalista sustituye a la producción de su salida solo si cumple todas estas condiciones:
1. **Mejora en la decisión.** En 1990-2020 reduce la pérdida frente a la mejor referencia, en las mismas fechas:
   - línea 1: `uncond_L`;
   - línea 2: `hist_mean_L`;
   - línea 3: los baselines de las rondas 1-5 del protocolo L, la frecuencia del pliegue y p = 0,5.
2. **Significación.** El p de Diebold-Mariano (HAC con 59 retardos), ajustado por Holm entre los finalistas de esta
   ronda de la misma salida, es < 0,10.
3. **No empeora a producción en 2010-2020:**
   - línea 1: el rango `uncond`;
   - línea 2: la caída `hist_mean`;
   - línea 3: la P(subida) `hist_mean`.
4. **Veto de test.** En 2021-hoy su pérdida es menor que la de producción, como estimación puntual. En la línea 1
   también exige una cobertura del test de 80 % ± 5. Si no lo cumple, no se adopta.
5. **Condición propia de cada salida:**
   - línea 1: cobertura en la decisión de 80 % ± 5 puntos;
   - líneas 2 y 3, sin inversión: pendiente de calibración > 0 en la decisión.

Aunque un candidato cumpla la regla, su paso a producción requiere la autorización del usuario.

**Por transparencia se informan:**
- el efecto mínimo detectable;
- el p con Bonferroni sobre todos los candidatos de la misma salida a 60 de las rondas 1-8:
  - rango: 2 (`vol_scaled` del bloque A y `r8_range_L`);
  - caída: 3 (`logit_vol`, `xgboost` y `xgboost_asia`);
  - P(subida): 59 (58 hasta la ronda 7 y `r8_base_S`);
- el ECE y el AUC en la decisión y en el test;
- en la línea 1, la cobertura por cola y por década;
- los resultados por década (1990-1999, 2000-2009, 2010-2020, test) en una etapa *post hoc* que no decide nada;
- las categorías de resultado de la ronda 6 (§9). Se considera "relevante":
  - línea 1: ≥ 2 % de *pinball* frente a producción en 2010-2020;
  - línea 2: ≥ 2 % de log loss;
  - línea 3: ≥ 0,5 % de log loss.

## 6. Resultados esperados (escritos antes de calcular)

| Línea | Expectativa | Por qué |
|---|---|---|
| 1 | Probabilidad moderada-alta de pasar | En la ronda 8, σ̂ ya mejoró el *pinball* un 3,7 % (p 0,094) y el rango solo falló por su cobertura. La regresión cuantílica optimiza la *pinball* y cubre el 80 % dentro de la muestra. El riesgo es que la cobertura fuera de muestra se desvíe por décadas |
| 2 | Baja-moderada | Las caídas por choques repentinos (1987, 2020) no vienen precedidas de volatilidad alta. Las de 2000-2002 y 2008 sí, pero 14 episodios dan poca potencia |
| 3 | Nula | El efecto de la volatilidad sobre las subidas cambia de signo entre décadas, y el error dominante es el nivel, que este modelo no predice |

## 7. Protección de producción

- **Código:** `src/research/r9.py` y `scripts/run_round9.py`, con las etapas `tune`, `decide` y `posthoc`. Nada de
  producción los importa.
- **Salidas:** `reports/experiments/round9/` y `data/processed/backtest/round9_*.parquet`.
- **No se tocan:**
  - los modelos, la configuración, la app ni la API;
  - `predictions.db`;
  - la tarea programada ni la publicación.

## 8. Enmiendas

Cualquier cambio se añade como enmienda fechada y explica qué se había visto hasta ese momento. No se admiten
enmiendas sobre una línea cuyas métricas de decisión ya se han calculado.

## Anexo A — Finalistas congelados

Completado el 2026-12-03, antes de ejecutar `--stage decide`.

- Fichero: `reports/experiments/round9/finalists.json`, congelado el 2026-12-03 a las 11:37:10 UTC.
- Huella del contenido (JSON canónico sin el campo `sha256`; la verifica `r9.load_frozen`):
  `1221cb62c4780404922257a971a4daf794b6300f7eebf24873334190b36490ab`.
- Huella del fichero en disco: `a55572ed459b9918ff9e6d6fad772b0adeb38fccb69e72bffdd14fe94d01074e`.

**Ajuste** (`tune_results.json`; protocolo L, 1975-1989, 3.791 sesiones; negativo = mejor):

| Línea | Variante | Pérdida frente a su referencia directa | Cobertura | Resultado |
|---|---|---|---|---|
| 1. Rango | **`qr_all`** | *pinball* 0,02683 frente a 0,02719 de `uncond_L`: **−1,30 %** | 82,5 % (6,5 % por debajo, 11,0 % por encima) | **Elegida; finalista `r9_range_L`** |
| 1. Rango | `qr_roll20` | +0,42 % | 83,3 % | No elegida |
| 1. Rango | `scaled_all` | +1,87 % | 82,1 % | No elegida |
| 2. Caída | `r9_crash_sig` | log loss 0,1470 frente a 0,1428 de `hist_mean_L`: +2,95 % (114 sesiones con caída) | — | **No pasa el filtro** |
| 3. P(subida) | `drift` | log loss 0,6666 frente a 0,6594 de la frecuencia del pliegue: +1,09 % (p 0,002) | — | Elegida; **no pasa el filtro** |
| 3. P(subida) | `rf` | +2,25 % (p 0,010) | — | No elegida |

Notas del ajuste:
- Línea 1: con `qr_roll20`, 20 años equivalen a toda la historia disponible al principio del ajuste. Las tres
  variantes cubren dentro del 80 % ± 5.
- Línea 2: el coeficiente de log σ̂ es positivo en todos los pliegues (0,08-0,32), pero en 1975-1989 la logística
  pierde frente a la frecuencia histórica. Solo hay 7 episodios.
- Línea 3: las dos variantes empeoran de forma significativa a la frecuencia del pliegue. `drift` mueve la
  probabilidad entre el 53,9 % y el 63,9 %.

Solo la línea 1 pasa a la decisión. Holm se aplica sobre esta lista cerrada, por línea.
