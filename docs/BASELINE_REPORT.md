# BASELINE_REPORT

> Generado automáticamente por `python -m scripts.run_experiments --stage report` el 2026-12-01T20:54:03Z a partir de `data/processed/backtest/oos_predictions.parquet`. Las cifras son resultados reales fuera de muestra; no editar a mano.

## 1. Metodología

Los baselines son la referencia obligatoria para aceptar o rechazar cualquier modelo avanzado. Usan exactamente los mismos objetivos, fechas, datos disponibles, reglas de validación walk-forward y métricas que los modelos avanzados.

- Entrenamiento: ventana expansiva desde 1991-01-01, reentrenamiento anual (1 de enero).
- Ventana de ajuste de hiperparámetros (OOS): 2000-01-01 → 2009-12-31.
- Ventana de validación / selección (OOS): 2010-01-01 → 2020-12-31.
- Test final (OOS, no usado en decisiones): 2021-01-01 → última sesión con objetivo vencido.
- Purgado de h sesiones + embargo de 5 sesiones entre entrenamiento y test.

## 2. Modelos de referencia

| Baseline | Clasificación (P subida) | Regresión (retorno esperado) |
|---|---|---|
| `zero` | 0,5 constante (sin información) | 0 |
| `hist_mean` | frecuencia histórica expansiva de subidas con objetivos ya vencidos en t | media histórica expansiva de R(t,h) con objetivos vencidos en t |
| `logistic` / `linear` | regresión logística L2 | regresión lineal Ridge (L2) |

Los lineales imputan la mediana y estandarizan dentro de cada ventana de entrenamiento. Sus parámetros de regularización y su conjunto de variables se eligieron igual que en los modelos avanzados (ajuste en 2000-2009, conjunto de variables en 2010-2020).

### Parámetros por horizonte

| Horizonte | Logística (C, conjunto) | Lineal (alpha, conjunto) |
|---:|---|---|
| 1 | C=0.0001, core (50 vars) | alpha=100000.0, core (50 vars) |
| 5 | C=0.0001, core (50 vars) | alpha=100000.0, core (50 vars) |
| 20 | C=0.0001, core (50 vars) | alpha=100000.0, core (50 vars) |
| 60 | C=0.0001, core (50 vars) | alpha=100000.0, core (50 vars) |

## 3. Métricas por horizonte (solo baselines)

### Horizonte 1 sesión

**Validation** (2010-01-04 → 2020-12-31, referencia = `logistic` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 55.04% | 0.4875 | 0.2478 | 0.6887 | 0.5504 | 1.0000 | 0.0170 | 0.0000 |
| logistic | 2769 | 55.04% | 0.4928 | 0.2478 | 0.6887 | 0.5505 | 0.9980 | 0.0133 | 0.0000 |
| logistic+sigmoid | 2769 | 55.04% | 0.4910 | 0.2479 | 0.6889 | 0.5504 | 1.0000 | 0.0165 | 0.0002 |
| logistic+isotonic | 2769 | 55.18% | 0.4906 | 0.2478 | 0.6889 | 0.5515 | 0.9941 | 0.0145 | 0.0002 |
| zero | 2769 | 44.96% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0504 | 0.0044 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.00703 | 0.01102 | 0.0017 | 0.0000 | 55.04% |
| linear | 2769 | 0.00703 | 0.01102 | 0.0028 | 0.0012 | 55.15% |
| zero | 2769 | 0.00705 | 0.01103 | 0.0000 | -0.0017 | 0.04% |

**Test** (2021-01-04 → 2026-11-27, referencia = `logistic` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1483 | 53.34% | 0.4802 | 0.2489 | 0.6910 | 0.5334 | 1.0000 | 0.0028 | 0.0006 |
| logistic | 1483 | 53.34% | 0.5186 | 0.2487 | 0.6904 | 0.5334 | 1.0000 | 0.0068 | 0.0000 |
| logistic+sigmoid | 1483 | 53.34% | 0.5075 | 0.2489 | 0.6909 | 0.5334 | 1.0000 | 0.0072 | 0.0005 |
| logistic+isotonic | 1483 | 53.47% | 0.5031 | 0.2491 | 0.6914 | 0.5342 | 0.9975 | 0.0098 | 0.0009 |
| zero | 1483 | 46.66% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0334 | 0.0027 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1483 | 0.00748 | 0.01054 | 0.0022 | 0.0000 | 53.34% |
| linear | 1483 | 0.00748 | 0.01053 | 0.0049 | 0.0028 | 53.27% |
| zero | 1483 | 0.00750 | 0.01055 | 0.0000 | -0.0022 | 0.00% |

### Horizonte 5 sesiones

**Validation** (2010-01-04 → 2020-12-31, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 60.92% | 0.4991 | 0.2398 | 0.6726 | 0.6092 | 1.0000 | 0.0418 | 0.0000 |
| logistic | 2769 | 60.92% | 0.4862 | 0.2403 | 0.6737 | 0.6092 | 1.0000 | 0.0432 | 0.0011 |
| logistic+sigmoid | 2769 | 60.92% | 0.5247 | 0.2421 | 0.6773 | 0.6092 | 1.0000 | 0.0660 | 0.0047 |
| logistic+isotonic | 2769 | 60.92% | 0.5154 | 0.2423 | 0.6777 | 0.6092 | 1.0000 | 0.0657 | 0.0051 |
| zero | 2769 | 39.08% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1092 | 0.0205 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.01538 | 0.02246 | 0.0099 | 0.0000 | 60.92% |
| linear | 2769 | 0.01539 | 0.02245 | 0.0103 | 0.0004 | 60.92% |
| zero | 2769 | 0.01568 | 0.02257 | 0.0000 | -0.0100 | 0.04% |

**Test** (2021-01-04 → 2026-11-20, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1479 | 58.22% | 0.4518 | 0.2434 | 0.6798 | 0.5822 | 1.0000 | 0.0037 | 0.0000 |
| logistic | 1479 | 58.22% | 0.5258 | 0.2427 | 0.6784 | 0.5822 | 1.0000 | 0.0041 | -0.0014 |
| logistic+sigmoid | 1479 | 58.22% | 0.4356 | 0.2441 | 0.6813 | 0.5822 | 1.0000 | 0.0162 | 0.0015 |
| logistic+isotonic | 1479 | 58.22% | 0.4938 | 0.2435 | 0.6801 | 0.5822 | 1.0000 | 0.0070 | 0.0002 |
| zero | 1479 | 41.78% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0822 | 0.0133 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1479 | 0.01643 | 0.02207 | 0.0113 | 0.0000 | 58.22% |
| linear | 1479 | 0.01639 | 0.02200 | 0.0174 | 0.0062 | 58.22% |
| zero | 1479 | 0.01667 | 0.02220 | 0.0000 | -0.0114 | 0.00% |

### Horizonte 20 sesiones

**Validation** (2010-01-04 → 2020-12-31, referencia = `hist_mean` / `hist_mean`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 67.89% | 0.4872 | 0.2215 | 0.6353 | 0.6789 | 1.0000 | 0.0580 | 0.0000 |
| logistic | 2769 | 67.89% | 0.4413 | 0.2234 | 0.6393 | 0.6789 | 1.0000 | 0.0561 | 0.0040 |
| logistic+sigmoid | 2769 | 67.89% | 0.5492 | 0.2254 | 0.6433 | 0.6789 | 1.0000 | 0.0955 | 0.0080 |
| logistic+isotonic | 2769 | 67.89% | 0.5025 | 0.2259 | 0.6445 | 0.6789 | 1.0000 | 0.0888 | 0.0092 |
| zero | 2769 | 32.11% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1789 | 0.0579 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.02953 | 0.04206 | 0.0446 | 0.0000 | 67.89% |
| linear | 2769 | 0.02964 | 0.04209 | 0.0435 | -0.0011 | 67.89% |
| zero | 2769 | 0.03149 | 0.04304 | 0.0000 | -0.0467 | 0.00% |

**Test** (2021-01-04 → 2026-10-30, referencia = `hist_mean` / `hist_mean`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1464 | 65.30% | 0.4000 | 0.2273 | 0.6471 | 0.6530 | 1.0000 | 0.0167 | 0.0000 |
| logistic | 1464 | 65.30% | 0.5103 | 0.2264 | 0.6452 | 0.6530 | 1.0000 | 0.0096 | -0.0019 |
| logistic+sigmoid | 1464 | 65.30% | 0.4386 | 0.2313 | 0.6555 | 0.6530 | 1.0000 | 0.0486 | 0.0084 |
| logistic+isotonic | 1464 | 65.30% | 0.3852 | 0.2283 | 0.6493 | 0.6530 | 1.0000 | 0.0278 | 0.0022 |
| zero | 1464 | 34.70% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1530 | 0.0461 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1464 | 0.03204 | 0.04103 | 0.0513 | 0.0000 | 65.30% |
| linear | 1464 | 0.03197 | 0.04084 | 0.0600 | 0.0092 | 65.30% |
| zero | 1464 | 0.03375 | 0.04212 | 0.0000 | -0.0541 | 0.00% |

### Horizonte 60 sesiones

**Validation** (2010-01-04 → 2020-12-31, referencia = `hist_mean` / `hist_mean`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 75.44% | 0.4389 | 0.1918 | 0.5730 | 0.7544 | 1.0000 | 0.0765 | 0.0000 |
| logistic | 2769 | 75.37% | 0.3778 | 0.1982 | 0.5875 | 0.7542 | 0.9990 | 0.0816 | 0.0145 |
| logistic+sigmoid | 2769 | 75.44% | 0.6407 | 0.2041 | 0.5993 | 0.7544 | 1.0000 | 0.1549 | 0.0263 |
| logistic+isotonic | 2769 | 75.44% | 0.5244 | 0.2100 | 0.6120 | 0.7544 | 1.0000 | 0.1540 | 0.0390 |
| zero | 2769 | 24.56% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2544 | 0.1202 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.04818 | 0.06486 | 0.1498 | 0.0000 | 75.44% |
| linear | 2769 | 0.04869 | 0.06554 | 0.1321 | -0.0209 | 75.44% |
| zero | 2769 | 0.05582 | 0.07035 | 0.0000 | -0.1762 | 0.00% |

**Test** (2021-01-04 → 2026-09-03, referencia = `hist_mean` / `hist_mean`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1424 | 74.51% | 0.3392 | 0.1931 | 0.5752 | 0.7451 | 1.0000 | 0.1376 | 0.0000 |
| logistic | 1424 | 74.51% | 0.5452 | 0.1907 | 0.5695 | 0.7451 | 1.0000 | 0.0389 | -0.0057 |
| logistic+sigmoid | 1424 | 74.51% | 0.4240 | 0.2053 | 0.6021 | 0.7451 | 1.0000 | 0.1067 | 0.0269 |
| logistic+isotonic | 1424 | 74.51% | 0.4385 | 0.1986 | 0.5877 | 0.7451 | 1.0000 | 0.0844 | 0.0125 |
| zero | 1424 | 25.49% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2451 | 0.1179 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1424 | 0.05088 | 0.06453 | 0.1713 | 0.0000 | 74.51% |
| linear | 1424 | 0.05048 | 0.06394 | 0.1863 | 0.0181 | 74.51% |
| zero | 1424 | 0.05966 | 0.07088 | 0.0000 | -0.2067 | 0.00% |

## 4. Resultados y lectura

- h=1: mejor baseline de clasificación en validación `logistic` (log loss 0.6887; en test 0.6904). Mejor baseline de regresión `linear`. Tasa de subidas en test: 53.3%.
- h=5: mejor baseline de clasificación en validación `hist_mean` (log loss 0.6726; en test 0.6798). Mejor baseline de regresión `linear`. Tasa de subidas en test: 58.2%.
- h=20: mejor baseline de clasificación en validación `hist_mean` (log loss 0.6353; en test 0.6471). Mejor baseline de regresión `hist_mean`. Tasa de subidas en test: 65.3%.
- h=60: mejor baseline de clasificación en validación `hist_mean` (log loss 0.5730; en test 0.5752). Mejor baseline de regresión `hist_mean`. Tasa de subidas en test: 74.5%.

## 5. Limitaciones

- Con horizontes de 20 y 60 sesiones las observaciones diarias se solapan: el número efectivo de observaciones independientes es aproximadamente N/h (p. ej. ~25 en 60 sesiones dentro del test).
- La media histórica expansiva arrastra la deriva alcista de largo plazo del índice; en mercados bajistas prolongados es una mala referencia y en alcistas es difícil de batir.
- La regresión logística/lineal es una referencia lineal; no captura interacciones.
