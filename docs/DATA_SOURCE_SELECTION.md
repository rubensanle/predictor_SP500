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
| FRED/ALFRED macro + BAA10Y/T10YIE | Sí (si hay clave) | Pendiente | Requiere `FRED_API_KEY`; se evaluará con la misma ablación |
| Resto (ver comparación) | No | No | Descartadas por disponibilidad, licencia, coste o falta de justificación |

Las fuentes "en ingesta pero no en producción" se conservan porque su coste de mantenimiento es bajo y
permiten repetir la ablación cuando haya más datos (p. ej. cada año). Si una reevaluación futura supera el
umbral, el cambio se hace solo editando la configuración y relanzando `scripts.run_experiments`.

## 4. Cómo completar la evaluación macro (requiere acción del usuario)

1. Obtener una clave gratuita en <https://fredaccount.stlouisfed.org/apikeys>.
2. Copiar `.env.example` a `.env` y rellenar `FRED_API_KEY=...`.
3. Ejecutar: `python -m scripts.run_ingestion --providers fred`, `python -m scripts.build_dataset`,
   `python -m scripts.run_experiments --stage all` y `python -m scripts.train_production`.
   La familia `extended_macro` entrará automáticamente en la ablación.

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
