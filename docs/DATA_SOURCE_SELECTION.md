# DATA_SOURCE_SELECTION

Decisión final, reproducible, sobre qué fuentes usa el sistema. Evidencia: `reports/experiments/ablation.json`
(se regenera con `python -m scripts.run_experiments --stage ablation`).

## 1. Regla de decisión

1. Una fuente entra en el **pipeline de ingesta** si es gratuita, tiene histórico suficiente para validar, su
   licencia permite el uso interno y su riesgo de look-ahead es controlable.
2. Una fuente entra en los **modelos de producción** solo si su familia de variables mejora la pérdida de
   validación (OOS 2010-2020) **más de un 0,25 % relativo** frente al conjunto `core` (parsimonia;
   `configs/models.yaml → ablation.min_relative_improvement`). Las diferencias menores se consideran ruido.
3. Nada de pago se contrata sin autorización expresa; las fuentes premium quedan como propuestas de experimento.

## 2. Resultado de la ablación (ventana de validación 2010-2020, mismas fechas para todos)

Pérdida = log loss (clasificación, `clf`) o MSE (regresión, `reg`). Δ% = cambio relativo frente a `core`
(negativo = mejora). Hiperparámetros fijados en la ventana de ajuste 2000-2009.

| Tarea | Modelo | h | core | extended (Δ%) | +EPU (Δ%) | +FOMC (Δ%) |
|---|---|---:|---:|---:|---:|---:|
| clf | lightgbm | 1 | 0.688532 | -0.07 % | -0.05 % | -0.07 % |
| clf | lightgbm | 5 | 0.673954 | -0.04 % | -0.10 % | -0.05 % |
| clf | lightgbm | 20 | 0.637778 | +0.16 % | +0.19 % | +0.12 % |
| clf | lightgbm | 60 | 0.582996 | +0.86 % | +0.99 % | +1.19 % |
| clf | logistic | 1 | 0.688702 | +0.05 % | +0.05 % | +0.03 % |
| clf | logistic | 5 | 0.673727 | +0.01 % | -0.01 % | -0.02 % |
| clf | logistic | 20 | 0.639281 | -0.02 % | -0.23 % | +0.02 % |
| clf | logistic | 60 | 0.587482 | +0.26 % | -0.09 % | +0.23 % |
| clf | xgboost | 1 | 0.688561 | -0.05 % | -0.05 % | -0.05 % |
| clf | xgboost | 5 | 0.673786 | -0.01 % | -0.10 % | -0.06 % |
| clf | xgboost | 20 | 0.638314 | +0.22 % | +0.14 % | +0.15 % |
| clf | xgboost | 60 | 0.581952 | +1.32 % | +1.17 % | +1.28 % |
| reg | lightgbm | 1 | 0.0001213 | -0.04 % | +0.04 % | +0.00 % |
| reg | lightgbm | 5 | 0.0005053 | +0.13 % | +0.11 % | +0.23 % |
| reg | lightgbm | 20 | 0.0017779 | +0.23 % | +0.18 % | +0.08 % |
| reg | lightgbm | 60 | 0.0041685 | +4.42 % | +3.91 % | +4.61 % |
| reg | linear | 1 | 0.0001213 | -0.01 % | +0.00 % | -0.04 % |
| reg | linear | 5 | 0.0005042 | +0.01 % | +0.04 % | -0.05 % |
| reg | linear | 20 | 0.0017714 | +0.18 % | +0.03 % | +0.20 % |
| reg | linear | 60 | 0.0042952 | +1.19 % | +0.48 % | +1.20 % |
| reg | xgboost | 1 | 0.0001213 | -0.09 % | -0.02 % | -0.06 % |
| reg | xgboost | 5 | 0.0005032 | +0.29 % | +0.87 % | +0.24 % |
| reg | xgboost | 20 | 0.0017648 | +0.94 % | +0.92 % | +1.04 % |
| reg | xgboost | 60 | 0.0042540 | +4.91 % | +4.05 % | +5.08 % |

`extended` = core + estructura temporal de volatilidad (VIX9D, VIX3M, VVIX) + materias primas + crédito
(HYG/LQD/TIP vs IEF) + amplitud (RSP vs SPY) + sectores. `+EPU` y `+FOMC` se añaden sobre `extended`.

**Lectura**: la mayor mejora observada es −0,23 % (logística, h=20, con EPU), por debajo del umbral; a 20 y
60 sesiones las familias adicionales **empeoran** hasta un 5 % (más variables = más sobreajuste con pocas
observaciones independientes). La variante macro (`extended_macro`) no pudo evaluarse sin `FRED_API_KEY`.

## 2 bis. Segunda ablación (con FRED_API_KEY, COT de la CFTC y deuda en margen de FINRA)

Misma ventana 2010-2020 y mismos hiperparámetros. Δ% frente a `core` (negativo = mejora):

| Tarea | Modelo | h | core + macro | core + posicionamiento | core + macro + posicionamiento | extended + macro |
|---|---|---:|---:|---:|---:|---:|
| clf | logistic | 20 | −0,50 % | +0,03 % | −0,45 % | **−0,70 %** |
| clf | logistic | 60 | **−2,05 %** | +0,30 % | −1,69 % | −2,03 % |
| clf | xgboost | 20 | +0,52 % | **−0,68 %** | −0,03 % | +0,80 % |
| clf | xgboost | 60 | +1,43 % | **−0,52 %** | +0,27 % | +2,14 % |
| clf | lightgbm | 20 | +0,60 % | **−0,43 %** | −0,20 % | +0,54 % |
| clf | lightgbm | 60 | +2,27 % | **−0,74 %** | +0,34 % | +2,15 % |
| reg | linear | 20 | −0,57 % | −0,03 % | **−0,63 %** | −0,42 % |
| reg | linear | 60 | **−5,51 %** | +0,07 % | −5,41 % | −4,49 % |

En el resto de combinaciones (h = 1 y 5, regresión con GBM) ninguna variante supera el umbral del 0,25 %.
La macro ayuda a los modelos **lineales** a 20-60 sesiones y el posicionamiento a los **GBM** a 20-60 sesiones.
Estas variantes pasan a usarse en esos modelos, pero en la comparación final **no superan significativamente a la
frecuencia histórica** (ver `IMPROVEMENT_EXPERIMENTS.md`). Por el mismo protocolo, el modelo lineal de
20-60 sesiones con macro se convierte en el baseline seleccionado allí donde es el mejor en validación.

## 3. Decisión final

| Fuente | En ingesta | En modelos de producción | Motivo |
|---|---|---|---|
| Yahoo ^GSPC (objetivo y familias de precio) | Sí | Sí (`core`) | Imprescindible |
| Yahoo SPY (volumen) | Sí | Sí (`core`) | MVP |
| Cboe VIX, SKEW | Sí | Sí (`core`) | MVP |
| Yahoo Tesoro, DXY, ^NDX, ^RUT | Sí | Sí (`core`) | MVP |
| Calendario NYSE | Sí | Sí (`core` calendario + infraestructura) | Imprescindible para horizontes y frescura |
| Cboe VIX9D/VIX3M/VVIX | Sí | **No** | Sin mejora demostrada (ablación) |
| Futuros oro/WTI/cobre | Sí | **No** | Sin mejora demostrada |
| HYG/LQD/TIP/IEF | Sí | **No** | Sin mejora demostrada |
| RSP, sectores XL* | Sí | **No** | Sin mejora demostrada |
| FOMC (federalreserve.gov) | Sí | **No** | Sin mejora demostrada |
| EPU | Sí | **No** | Sin mejora demostrada; además, datos congelados en nov-2026 |
| FRED/ALFRED macro + BAA10Y/T10YIE | Sí (clave configurada en `.env`) | **Sí**, en la logística de dirección a 20 sesiones y en el Ridge de retorno a 20-60 | Mejora la validación por encima del umbral en modelos lineales |
| CFTC COT (posicionamiento en futuros) | Sí | Sí, en el Ridge de retorno a 20 sesiones y en los GBM experimentales a 20-60 | Mejora la validación de los GBM por encima del umbral |
| FINRA deuda en margen | Sí | Igual que COT (familia `positioning`) | Ídem |
| Índices internacionales (8) | Sí | No (solo experimento de panel) | El panel no superó al baseline |
| ^GSPC desde 1950 | Sí | No (solo experimento de historia larga) | La historia larga no superó al baseline |
| Resto (ver comparación) | No | No | Descartadas por disponibilidad, licencia, coste o falta de justificación |

Las fuentes "en ingesta pero no en producción" se conservan porque su coste de mantenimiento es bajo y
permiten repetir la ablación cuando haya más datos (p. ej. cada año). Si una reevaluación futura supera el
umbral, el cambio se hace solo editando la configuración y relanzando `scripts.run_experiments`.

## 4. Evaluación macro (completada el 1-dic-2026)

La clave de FRED está configurada en `.env` (fichero no versionado). Las 8 series se descargan como primeras
publicaciones de ALFRED, con retrasos reales de publicación (IPC ~42 días, paro y nóminas ~35 días), y se
evaluaron en la segunda ablación (§2 bis). Las series semanales (peticiones de desempleo, NFCI) solo tienen
versiones guardadas desde 2009-2011.

## 5. Propuestas de experimentación premium (no contratadas)

Orden recomendado por el documento maestro y por esta investigación. Cada experimento debe compararse con
el sistema actual en **idénticos cortes temporales** (misma ventana de validación y test, mismos modelos):

1. **Opciones SPX/SPY** (skew por delta, estructura temporal completa, volumen/open interest): candidato a
   mejorar 1-20 sesiones y la calibración. Requisitos: histórico diario ≥ 2005, licencia de almacenamiento
   interno. Métrica de éxito: Δ log loss < 0 con p DM < 0,10 en validación y confirmación en test.
2. **Constituyentes con precios sin sesgo de supervivencia** (breadth real): candidato para 20-60 sesiones.
3. **Intradía** (volatilidad realizada intradía, último tramo de sesión): solo para h = 1.
4. Fundamentales PIT / consenso y noticias: baja prioridad (horizontes del MVP cortos, mucho ruido).

Antes de contratar: pedir cotización, confirmar por escrito que la licencia cubre almacenamiento, uso en una
app personal y número de usuarios, y comprobar disponibilidad point-in-time.
