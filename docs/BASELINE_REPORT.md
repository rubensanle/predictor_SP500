# BASELINE_REPORT

> Generado automáticamente por `python -m scripts.run_experiments --stage report` el 2026-12-02T23:03:53Z a partir de `data/processed/backtest/oos_predictions.parquet`. Las cifras son resultados reales fuera de muestra; no editar a mano.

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
| 1 | C=0.0001, core_asia_sentiment (61 vars) | alpha=100000.0, core_macro_asia_sentiment (77 vars) |
| 5 | C=0.0001, core (50 vars) | alpha=100000.0, core (50 vars) |
| 20 | C=0.0001, core_macro_asia_sentiment (77 vars) | alpha=100000.0, core_macro_asia_sentiment (77 vars) |
| 60 | C=0.0001, core_macro_asia_sentiment (77 vars) | alpha=100000.0, core_macro_asia_sentiment (77 vars) |

## 3. Métricas por horizonte (solo baselines)

### Horizonte 1 sesión

**Validation** (2010-01-04 → 2020-12-31, referencia = `logistic+sigmoid` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 55.04% | 0.4875 | 0.2478 | 0.6887 | 0.5504 | 1.0000 | 0.0170 | 0.0058 |
| hist_mean_long | 2769 | 55.04% | 0.4898 | 0.2479 | 0.6890 | 0.5504 | 1.0000 | 0.0214 | 0.0061 |
| logistic | 2769 | 55.51% | 0.5606 | 0.2460 | 0.6852 | 0.5532 | 0.9954 | 0.0173 | 0.0022 |
| logistic+sigmoid | 2769 | 55.83% | 0.5570 | 0.2450 | 0.6830 | 0.5561 | 0.9783 | 0.0093 | 0.0000 |
| logistic+isotonic | 2769 | 55.65% | 0.5476 | 0.2451 | 0.6845 | 0.5548 | 0.9829 | 0.0079 | 0.0015 |
| zero | 2769 | 44.96% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0504 | 0.0102 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.00703 | 0.01102 | 0.0017 | 0.0000 | 55.04% |
| hist_mean_long | 2769 | 0.00703 | 0.01102 | 0.0017 | 0.0000 | 55.04% |
| linear | 2769 | 0.00699 | 0.01094 | 0.0173 | 0.0157 | 56.12% |
| zero | 2769 | 0.00705 | 0.01103 | 0.0000 | -0.0017 | 0.04% |

**Test** (2021-01-04 → 2026-11-30, referencia = `logistic+sigmoid` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1484 | 53.37% | 0.4802 | 0.2489 | 0.6910 | 0.5337 | 1.0000 | 0.0025 | 0.0072 |
| hist_mean_long | 1484 | 53.37% | 0.4822 | 0.2489 | 0.6909 | 0.5337 | 1.0000 | 0.0029 | 0.0072 |
| logistic | 1484 | 54.11% | 0.5884 | 0.2463 | 0.6858 | 0.5386 | 0.9785 | 0.0076 | 0.0020 |
| logistic+sigmoid | 1484 | 56.00% | 0.5862 | 0.2452 | 0.6838 | 0.5520 | 0.9318 | 0.0273 | 0.0000 |
| logistic+isotonic | 1484 | 55.12% | 0.5758 | 0.2468 | 0.6932 | 0.5455 | 0.9533 | 0.0345 | 0.0094 |
| zero | 1484 | 46.63% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0337 | 0.0094 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1484 | 0.00748 | 0.01054 | 0.0022 | 0.0000 | 53.37% |
| hist_mean_long | 1484 | 0.00748 | 0.01054 | 0.0021 | -0.0001 | 53.37% |
| linear | 1484 | 0.00743 | 0.01047 | 0.0151 | 0.0130 | 56.74% |
| zero | 1484 | 0.00750 | 0.01055 | 0.0000 | -0.0022 | 0.00% |

### Horizonte 5 sesiones

**Validation** (2010-01-04 → 2020-12-31, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 60.92% | 0.4991 | 0.2398 | 0.6726 | 0.6092 | 1.0000 | 0.0418 | 0.0000 |
| hist_mean_long | 2769 | 60.92% | 0.5028 | 0.2404 | 0.6739 | 0.6092 | 1.0000 | 0.0491 | 0.0013 |
| logistic | 2769 | 60.92% | 0.4862 | 0.2403 | 0.6737 | 0.6092 | 1.0000 | 0.0432 | 0.0011 |
| logistic+sigmoid | 2769 | 60.92% | 0.5247 | 0.2421 | 0.6773 | 0.6092 | 1.0000 | 0.0660 | 0.0047 |
| logistic+isotonic | 2769 | 60.92% | 0.5154 | 0.2423 | 0.6777 | 0.6092 | 1.0000 | 0.0657 | 0.0051 |
| zero | 2769 | 39.08% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1092 | 0.0205 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.01538 | 0.02246 | 0.0099 | 0.0000 | 60.92% |
| hist_mean_long | 2769 | 0.01539 | 0.02246 | 0.0101 | 0.0001 | 60.92% |
| linear | 2769 | 0.01539 | 0.02245 | 0.0103 | 0.0004 | 60.92% |
| zero | 2769 | 0.01568 | 0.02257 | 0.0000 | -0.0100 | 0.04% |

**Test** (2021-01-04 → 2026-11-23, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1480 | 58.24% | 0.4518 | 0.2433 | 0.6797 | 0.5824 | 1.0000 | 0.0040 | 0.0000 |
| hist_mean_long | 1480 | 58.24% | 0.4591 | 0.2435 | 0.6802 | 0.5824 | 1.0000 | 0.0164 | 0.0004 |
| logistic | 1480 | 58.24% | 0.5259 | 0.2426 | 0.6783 | 0.5824 | 1.0000 | 0.0038 | -0.0014 |
| logistic+sigmoid | 1480 | 58.24% | 0.4361 | 0.2441 | 0.6813 | 0.5824 | 1.0000 | 0.0165 | 0.0015 |
| logistic+isotonic | 1480 | 58.24% | 0.4943 | 0.2434 | 0.6800 | 0.5824 | 1.0000 | 0.0073 | 0.0002 |
| zero | 1480 | 41.76% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0824 | 0.0134 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1480 | 0.01643 | 0.02207 | 0.0114 | 0.0000 | 58.24% |
| hist_mean_long | 1480 | 0.01645 | 0.02207 | 0.0112 | -0.0002 | 58.24% |
| linear | 1480 | 0.01640 | 0.02200 | 0.0176 | 0.0062 | 58.24% |
| zero | 1480 | 0.01667 | 0.02220 | 0.0000 | -0.0115 | 0.00% |

### Horizonte 20 sesiones

**Validation** (2010-01-04 → 2020-12-31, referencia = `logistic` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 67.89% | 0.4872 | 0.2215 | 0.6353 | 0.6789 | 1.0000 | 0.0580 | 0.0009 |
| hist_mean_long | 2769 | 67.89% | 0.4937 | 0.2233 | 0.6391 | 0.6789 | 1.0000 | 0.0728 | 0.0047 |
| logistic | 2769 | 67.89% | 0.4977 | 0.2204 | 0.6344 | 0.6789 | 1.0000 | 0.0499 | 0.0000 |
| logistic+sigmoid | 2769 | 63.34% | 0.4895 | 0.2475 | 0.7122 | 0.6694 | 0.9090 | 0.1236 | 0.0778 |
| logistic+isotonic | 2769 | 67.89% | 0.5066 | 0.2240 | 0.6805 | 0.6789 | 1.0000 | 0.0841 | 0.0461 |
| zero | 2769 | 32.11% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1789 | 0.0587 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.02953 | 0.04206 | 0.0446 | 0.0000 | 67.89% |
| hist_mean_long | 2769 | 0.02957 | 0.04205 | 0.0451 | 0.0005 | 67.89% |
| linear | 2769 | 0.02957 | 0.04193 | 0.0509 | 0.0066 | 67.82% |
| zero | 2769 | 0.03149 | 0.04304 | 0.0000 | -0.0467 | 0.00% |

**Test** (2021-01-04 → 2026-11-02, referencia = `logistic` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1465 | 65.26% | 0.3995 | 0.2274 | 0.6473 | 0.6526 | 1.0000 | 0.0162 | -0.0019 |
| hist_mean_long | 1465 | 65.26% | 0.4216 | 0.2283 | 0.6493 | 0.6526 | 1.0000 | 0.0376 | 0.0000 |
| logistic | 1465 | 65.26% | 0.4665 | 0.2283 | 0.6492 | 0.6526 | 1.0000 | 0.0093 | 0.0000 |
| logistic+sigmoid | 1465 | 65.26% | 0.4041 | 0.2285 | 0.6497 | 0.6526 | 1.0000 | 0.0251 | 0.0004 |
| logistic+isotonic | 1465 | 65.26% | 0.4275 | 0.2289 | 0.6505 | 0.6526 | 1.0000 | 0.0352 | 0.0012 |
| zero | 1465 | 34.74% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1526 | 0.0439 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1465 | 0.03203 | 0.04102 | 0.0511 | 0.0000 | 65.26% |
| hist_mean_long | 1465 | 0.03212 | 0.04104 | 0.0502 | -0.0010 | 65.26% |
| linear | 1465 | 0.03198 | 0.04078 | 0.0621 | 0.0115 | 65.26% |
| zero | 1465 | 0.03374 | 0.04211 | 0.0000 | -0.0539 | 0.00% |

### Horizonte 60 sesiones

**Validation** (2010-01-04 → 2020-12-31, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 75.44% | 0.4389 | 0.1918 | 0.5730 | 0.7544 | 1.0000 | 0.0765 | 0.0000 |
| hist_mean_long | 2769 | 75.44% | 0.4595 | 0.1961 | 0.5827 | 0.7544 | 1.0000 | 0.1035 | 0.0098 |
| logistic | 2769 | 75.44% | 0.4079 | 0.1945 | 0.5743 | 0.7544 | 1.0000 | 0.1178 | 0.0014 |
| logistic+sigmoid | 2769 | 68.65% | 0.5791 | 0.2328 | 0.6867 | 0.7375 | 0.9076 | 0.1896 | 0.1137 |
| logistic+isotonic | 2769 | 75.44% | 0.5095 | 0.2068 | 0.6022 | 0.7544 | 1.0000 | 0.1420 | 0.0293 |
| zero | 2769 | 24.56% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2544 | 0.1202 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.04818 | 0.06486 | 0.1498 | 0.0000 | 75.44% |
| hist_mean_long | 2769 | 0.04808 | 0.06475 | 0.1529 | 0.0036 | 75.44% |
| linear | 2769 | 0.04729 | 0.06361 | 0.1824 | 0.0383 | 75.44% |
| zero | 2769 | 0.05582 | 0.07035 | 0.0000 | -0.1762 | 0.00% |

**Test** (2021-01-04 → 2026-09-04, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1425 | 74.46% | 0.3382 | 0.1933 | 0.5757 | 0.7446 | 1.0000 | 0.1380 | 0.0000 |
| hist_mean_long | 1425 | 74.46% | 0.4088 | 0.1971 | 0.5845 | 0.7446 | 1.0000 | 0.0816 | 0.0088 |
| logistic | 1425 | 74.46% | 0.5183 | 0.1921 | 0.5724 | 0.7446 | 1.0000 | 0.0439 | -0.0033 |
| logistic+sigmoid | 1425 | 74.46% | 0.3776 | 0.1990 | 0.5887 | 0.7446 | 1.0000 | 0.0854 | 0.0130 |
| logistic+isotonic | 1425 | 74.46% | 0.3860 | 0.2003 | 0.5914 | 0.7446 | 1.0000 | 0.0904 | 0.0157 |
| zero | 1425 | 25.54% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2446 | 0.1175 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1425 | 0.05089 | 0.06453 | 0.1709 | 0.0000 | 74.46% |
| hist_mean_long | 1425 | 0.05119 | 0.06463 | 0.1683 | -0.0031 | 74.46% |
| linear | 1425 | 0.05059 | 0.06380 | 0.1894 | 0.0224 | 74.46% |
| zero | 1425 | 0.05964 | 0.07086 | 0.0000 | -0.2061 | 0.00% |

## 4. Resultados y lectura

- h=1: mejor baseline de clasificación en validación `logistic+sigmoid` (log loss 0.6830; en test 0.6838). Mejor baseline de regresión `linear`. Tasa de subidas en test: 53.4%.
- h=5: mejor baseline de clasificación en validación `hist_mean` (log loss 0.6726; en test 0.6797). Mejor baseline de regresión `linear`. Tasa de subidas en test: 58.2%.
- h=20: mejor baseline de clasificación en validación `logistic` (log loss 0.6344; en test 0.6492). Mejor baseline de regresión `linear`. Tasa de subidas en test: 65.3%.
- h=60: mejor baseline de clasificación en validación `hist_mean` (log loss 0.5730; en test 0.5757). Mejor baseline de regresión `linear`. Tasa de subidas en test: 74.5%.

## 5. Limitaciones

- Con horizontes de 20 y 60 sesiones las observaciones diarias se solapan: el número efectivo de observaciones independientes es aproximadamente N/h (p. ej. ~25 en 60 sesiones dentro del test).
- La media histórica expansiva arrastra la deriva alcista de largo plazo del índice; en mercados bajistas prolongados es una mala referencia y en alcistas es difícil de batir.
- La regresión logística/lineal es una referencia lineal; no captura interacciones.
