# Ronda 8 — 20 y 60 sesiones: volatilidad a 60, frecuencia base a 60 y *nowcast* a 20

Fecha: 3 de diciembre de 2026. Documento escrito a mano. Las cifras salen de `reports/experiments/round8/`:
- `tune_results.json` (ajuste);
- `finalists.json` (congelación; huella `4fb417ee…886e`);
- `decision.json` (regla preregistrada);
- `posthoc.json` (comprobaciones que no deciden nada).

Reglas en `ROUND8_PREREGISTRATION.md`. Código: `src/research/r8.py` y `scripts/run_round8.py`. La investigación no
tocó producción. Después, con autorización del usuario, la volatilidad a 60 sesiones pasó a producción el 3-dic-2026
(§8).

## Resumen

1. **La volatilidad a 60 sesiones sí es predecible, y ahora se puede demostrar.** El HAR de volatilidad realizada
   entrenado desde 1955 (`r8_har_rv_L`) cumple la regla preregistrada completa:

   | `r8_har_rv_L` (log-volatilidad a 60 sesiones) | Valor |
   |---|---|
   | Decisión 1990-2020: MSE frente a la mejor referencia (`persistence_L`) | 0,1165 frente a 0,1714: **−32,1 %** |
   | Frente a la media histórica desde 1955 (`hist_mean_L`) | 0,1165 frente a 0,2268: −48,6 % |
   | p Diebold-Mariano (HAC, 59 retardos), con Holm | **< 0,0001** |
   | Efecto mínimo detectable | 14,8 % |
   | 2010-2020 frente a producción (media histórica desde 1991) | 0,1761 frente a 0,2012: −12,5 % |
   | Pendiente de Mincer-Zarnowitz en la decisión | 0,96 |
   | **Test 2021-hoy frente a producción (veto)** | 0,0958 frente a 0,1101: **−13,0 %**, lo supera |

2. **El rango del 80 % a 60 sesiones no mejora lo suficiente (H8-1b).** Reduce la pérdida *pinball* un 3,7 %
   (p 0,094) y mejora a producción en 2010-2020 y en el test. Pero es demasiado ancho: cubre el 86,0 % de los casos
   en la decisión, fuera del 80 % ± 5 exigido. No se adopta.
3. **La frecuencia base de ventana móvil (H8-2) empeora**: +1,4 % frente a la mejor referencia (p 0,53) y peor ECE
   que producción. Era el resultado esperado.
4. **El *nowcast* asiático sobre la logística a 20 sesiones (H8-3) empata.** Mejora a la logística sola un 0,16 %
   (p 0,02), pero no al mejor baseline (+0,17 %, p 0,88). En el test, −0,02 % frente a la logística. Era el
   resultado esperado.
5. **Lectura honesta de la línea 1.**
   - La significación viene de la ventana larga y de vencer a las dos referencias simples.
   - Frente a la producción actual, la mejora de 2010-2020 (−12,5 %) y la del test (−13,0 %) tienen el mismo signo,
     pero por separado no son significativas (p 0,38 y 0,45).
   - *Post hoc*, el HAR con VIX del protocolo S, que no se adoptó en el bloque A por falta de potencia, tiene un MSE
     menor que `r8_har_rv_L`: un 6,1 % en 2010-2020 y un 18,9 % en el test (p 0,02 en ambos). Elegirlo ahora sería
     decidir con ventanas ya vistas.

## 1. Diseño

- **Por qué esta ronda.** A 60 sesiones, el HAR del bloque A ya reducía el error de la volatilidad un 17,5 % en
  2010-2020 y un 26,9 % en el test, sin significación (p 0,23 y 0,13). 2010-2020 solo tiene unos 46 periodos de
  60 sesiones independientes.
- **Cómo se gana potencia.** El protocolo L decide en 1990-2020, con unos 130 periodos independientes.
  - El VIX empieza en 1990, así que el candidato usa solo volatilidad realizada (`log_rv_5`, `_20`, `_60` y
    opcionalmente `_250`).
  - VIX3M (desde septiembre de 2009) se descartó en el preregistro.

## 2. Ajuste (`tune_results.json`; Anexo A del preregistro)

| Línea | Elegido | Frente a su referencia directa | Finalista |
|---|---|---|---|
| 1 (L, 1975-1989) | `rv4`, α = 100 | −28,6 % frente a `persistence_L` | sí |
| 2 (S, 2000-2009) | `roll10` | −0,74 % frente a la expansiva | sí |
| 2 (L, 1975-1989) | `ewm10` | +0,64 % | no |
| 3 (S, 2000-2009) | `orth` | −0,12 % frente a la logística (p 0,13) | sí |

## 3. Decisión (`decision.json`)

| Línea | Finalista | Ventana | Frente a la mejor referencia | p Holm | 2010-2020 frente a producción | Condición 5 | Veto de test | Resultado |
|---|---|---|---|---|---|---|---|---|
| 1 | `r8_har_rv_L` | 1990-2020 | **−32,1 %** (`persistence_L`) | **< 0,0001** | 0,1761 frente a 0,2012 | MZ 0,96 | −13,0 % | **Cumple la regla** |
| 1b | rango con `r8_har_rv_L` | 1990-2020 | −3,7 % *pinball* (incondicional L) | 0,094 | 0,02332 frente a 0,02350 | cobertura 86,0 % | −0,6 % *pinball* | No: cobertura fuera de 80 % ± 5 |
| 2 | `r8_base_S` (`roll10`) | 2010-2020 | +1,37 % (`r14:hist_mean`) | 0,53 | 0,5808 frente a 0,5730 | ECE 9,7 % frente a 7,6 % | — | No (falla 1, 2, 3 y 5) |
| 3 | `r8_now20_S` | 2010-2020 | +0,17 % (`r5:r5_logistic_rich`) | 0,88 | 0,6338 frente a 0,6344 | pendiente 0,34 | — | No (falla 1 y 2) |

Notas:
- **Línea 1.** El Bonferroni sobre los 4 candidatos de volatilidad a 60 de las rondas 1-8 sigue siendo < 0,0001.
- **Línea 1b.** Cobertura del 87,9 % en 2010-2020 (producción: 81,7 %) y del 84,8 % en el test (producción: 79,1 %).
  El rango escalado acierta mejor el ancho relativo de cada momento, pero en conjunto es demasiado conservador.
- **Línea 2.** Frente a la expansiva del propio pliegue: +1,32 % en la decisión y +1,71 % en el test.
- **Línea 3.** Mueve la probabilidad 0,84 puntos de media; solo el 0,6 % de los días se aleja 5 puntos o más de la
  logística. θ es estable (0,067-0,076). El preregistro estimaba 0,6331 y salió 0,6338.

## 4. Comprobaciones *post hoc* de la línea 1 (`posthoc.json`; no deciden nada)

| Década | Frente a `persistence_L` | Frente a `hist_mean_L` | Frente a producción |
|---|---|---|---|
| 1990-1999 | −36,0 % (p 0,0001) | −54,4 % | — (no hay backtest de producción antes de 2000) |
| 2000-2009 | −12,2 % (p 0,39) | −69,5 % | −63,8 % (p 0,0001) |
| 2010-2020 | −38,4 % (p < 0,0001) | −12,9 % | −12,5 % (p 0,38) |
| 2021-hoy | −32,7 % (p 0,03) | −24,9 % | −13,0 % (p 0,45) |

- **Mejora a las dos referencias simples en todas las décadas.** Frente a la persistencia, la década de 2000 es la
  más débil.
- **Frente a producción.** La media histórica es muy mala en décadas con crisis (2000-2009) y razonable en las
  tranquilas. Por eso la mejora reciente frente a producción es menor que la del conjunto de la ventana.
- **Frente al HAR con VIX del protocolo S** (bloque A, no adoptado):

  | Ventana | MSE `r8_har_rv_L` | MSE HAR con VIX | Diferencia |
  |---|---|---|---|
  | 2010-2020 | 0,1761 | 0,1659 | +6,1 % (p 0,018) |
  | 2021-hoy | 0,0958 | 0,0806 | +18,9 % (p 0,017) |

  El VIX aporta información que la volatilidad realizada no tiene. Sin embargo, ese candidato se descartó en su día
  por potencia y estas ventanas ya se han visto. Una comparación limpia exigiría otro preregistro y, sobre todo,
  datos en vivo.

## 5. Categorías de resultado (§9 de la ronda 6)

| Salida | Mejora en validación | Significativa | Confirmada en test | Relevante |
|---|---|---|---|---|
| Volatilidad a 60 (`r8_har_rv_L`) | sí | sí | sí (−13,0 % frente a producción) | sí (R² 12,5 % frente a producción en 2010-2020) |
| Rango a 60 | sí | sí (p 0,094) | sí | no: cobertura del 86 % |
| Dirección a 60 (frecuencia base) | no | no | no | — |
| Dirección a 20 (*nowcast*) | solo frente a la logística sola | no frente al mejor baseline | no | no |

## 6. Notas de ejecución

- **Producción de referencia en las líneas 1 y 1b:** las series `hist_mean` (volatilidad) y `uncond` (rango) de
  `data/processed/backtest/risk_oos.parquet` a 60 sesiones.
- **Condición 5 de la línea 2:** el ECE se compara en 2010-2020, donde existen el candidato S y la producción.
- **Línea 3.**
  - La logística reentrenada reproduce el backtest estándar: diferencia media de 3·10⁻⁶ y máxima de 0,002, por las
    revisiones de datos desde que se generó.
  - Su referencia `hist(in-fold)` se recalcula con la misma partición.

## 7. Recomendación

1. **Adoptar en producción la volatilidad a 60 sesiones de `r8_har_rv_L`**, con autorización del usuario (hecho, §8).
   - Cumple la regla preregistrada completa y sustituye a la media histórica, hoy con confianza Baja.
   - Con la regla de confianza del bloque A, su etiqueta sería previsiblemente Moderada: mejora a producción en el
     test, pero no de forma significativa por sí sola.
   - Habría que:
     - añadir el candidato al bloque A (entrenamiento desde 1955 con `rv4`, α = 100);
     - integrarlo en `risk_oos.parquet` y en `risk_summary.json`;
     - revisar el texto de la app.
2. **No adoptar el rango escalado a 60.** Su cobertura del 86 % es demasiado alta; el rango incondicional actual cubre
   el 79 % en el test.
3. **Cerrar la dirección a 20 y 60 sesiones.** Ni la frecuencia base ni el *nowcast* aportan. No se recomiendan más
   rondas de dirección a esos plazos con datos gratuitos.
4. **Para más adelante (preregistrado):** comparar `r8_har_rv_L` con el HAR con VIX en vivo, o con una ventana de
   decisión que el HAR con VIX no haya visto.

## 8. Adopción en producción (3 de diciembre de 2026)

El usuario autorizó la adopción el 3-dic-2026.

- **Implementación.** Candidato `har_long` del bloque A (`src/models/risk.py`, `block_a.har_long` en
  `configs/models.yaml`):
  - rasgos `log_rv_5`, `log_rv_20`, `log_rv_60` y `log_rv_250`;
  - Ridge con α = 100, entrenado desde 1955;
  - parámetros congelados: la etapa `risk` no los reajusta.
- **Selección.** `block_a.adopted` fija la volatilidad a 60 sesiones en `har_long` y deja constancia del motivo.
  - Con la regla general del bloque A seguiría `hist_mean`, porque frente a ella en 2010-2020 la mejora no es
    significativa (p 0,38).
  - `risk_summary.json` guarda las dos cosas: `selected` = `har_long` y `rule_selected` = `hist_mean`, más `adopted_by`.
- **Reproducción.** La etapa `python -m scripts.run_experiments --stage round8` añade `har_long` al backtest de
  riesgo sin repetir el resto. Sus predicciones de 2000-2026 coinciden exactamente con las de `r8_har_rv_L` en
  `round8_eval.parquet`: 6.770 sesiones, diferencia máxima 0. Las demás salidas de `risk_summary.json` no cambian.
- **Producción.** Versión `v20261203-2e2e8480`.
  - Confianza **Moderada**: mejora a la referencia en el test, pero no de forma significativa por sí sola.
  - En `risk_summary.json` (test hasta el 4-sep-2026): MSE 0,0957 frente a 0,1101 de la media histórica (R² 13,1 %).
  - Con datos hasta el 2-dic-2026 prevé una volatilidad anualizada del 17,8 % para las próximas 60 sesiones. La media
    histórica que usaba antes da 14,2 %. La volatilidad realizada actual es alta: 32 % a 20 sesiones y 20 % a 60.
- **Sin cambios:** el rango a 60 sigue siendo incondicional y la probabilidad de caída a 60 sigue siendo la frecuencia
  histórica. Nada de la dirección cambia.
