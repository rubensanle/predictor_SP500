# BASELINE_REPORT

> Generado automáticamente por `python -m scripts.run_experiments --stage report` el 2026-12-01T22:28:42Z a partir de `data/processed/backtest/oos_predictions.parquet`. Las cifras son resultados reales fuera de muestra; no editar a mano.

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
| 20 | C=0.0001, extended_macro (79 vars) | alpha=100000.0, core_macro_positioning (66 vars) |
| 60 | C=0.0001, core_macro (61 vars) | alpha=100000.0, core_macro (61 vars) |

## 3. Métricas por horizonte (solo baselines)

### Horizonte 1 sesión

**Validation** (2010-01-04 → 2020-12-31, referencia = `logistic` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 55.04% | 0.4875 | 0.2478 | 0.6887 | 0.5504 | 1.0000 | 0.0170 | 0.0000 |
| hist_mean_long | 2769 | 55.04% | 0.4898 | 0.2479 | 0.6890 | 0.5504 | 1.0000 | 0.0214 | 0.0003 |
| logistic | 2769 | 55.04% | 0.4928 | 0.2478 | 0.6887 | 0.5505 | 0.9980 | 0.0133 | 0.0000 |
| logistic+sigmoid | 2769 | 55.04% | 0.4910 | 0.2479 | 0.6889 | 0.5504 | 1.0000 | 0.0165 | 0.0002 |
| logistic+isotonic | 2769 | 55.18% | 0.4906 | 0.2478 | 0.6889 | 0.5515 | 0.9941 | 0.0145 | 0.0002 |
| zero | 2769 | 44.96% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0504 | 0.0044 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.00703 | 0.01102 | 0.0017 | 0.0000 | 55.04% |
| hist_mean_long | 2769 | 0.00703 | 0.01102 | 0.0017 | 0.0000 | 55.04% |
| linear | 2769 | 0.00703 | 0.01102 | 0.0028 | 0.0012 | 55.15% |
| zero | 2769 | 0.00705 | 0.01103 | 0.0000 | -0.0017 | 0.04% |

**Test** (2021-01-04 → 2026-11-30, referencia = `logistic` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1484 | 53.37% | 0.4802 | 0.2489 | 0.6910 | 0.5337 | 1.0000 | 0.0025 | 0.0005 |
| hist_mean_long | 1484 | 53.37% | 0.4822 | 0.2489 | 0.6909 | 0.5337 | 1.0000 | 0.0029 | 0.0005 |
| logistic | 1484 | 53.37% | 0.5182 | 0.2486 | 0.6904 | 0.5337 | 1.0000 | 0.0065 | 0.0000 |
| logistic+sigmoid | 1484 | 53.37% | 0.5071 | 0.2489 | 0.6909 | 0.5337 | 1.0000 | 0.0069 | 0.0005 |
| logistic+isotonic | 1484 | 53.50% | 0.5031 | 0.2491 | 0.6913 | 0.5345 | 0.9975 | 0.0094 | 0.0009 |
| zero | 1484 | 46.63% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0337 | 0.0027 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1484 | 0.00748 | 0.01054 | 0.0022 | 0.0000 | 53.37% |
| hist_mean_long | 1484 | 0.00748 | 0.01054 | 0.0021 | -0.0001 | 53.37% |
| linear | 1484 | 0.00748 | 0.01052 | 0.0050 | 0.0028 | 53.30% |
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
| hist_mean | 2769 | 67.89% | 0.4872 | 0.2215 | 0.6353 | 0.6789 | 1.0000 | 0.0580 | 0.0005 |
| hist_mean_long | 2769 | 67.89% | 0.4937 | 0.2233 | 0.6391 | 0.6789 | 1.0000 | 0.0728 | 0.0043 |
| logistic | 2769 | 67.89% | 0.4860 | 0.2208 | 0.6348 | 0.6789 | 1.0000 | 0.0491 | 0.0000 |
| logistic+sigmoid | 2769 | 63.09% | 0.4994 | 0.2450 | 0.7025 | 0.6668 | 0.9122 | 0.1156 | 0.0677 |
| logistic+isotonic | 2769 | 67.89% | 0.5032 | 0.2254 | 0.6831 | 0.6789 | 1.0000 | 0.0856 | 0.0484 |
| zero | 2769 | 32.11% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1789 | 0.0584 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.02953 | 0.04206 | 0.0446 | 0.0000 | 67.89% |
| hist_mean_long | 2769 | 0.02957 | 0.04205 | 0.0451 | 0.0005 | 67.89% |
| linear | 2769 | 0.02962 | 0.04195 | 0.0496 | 0.0052 | 67.86% |
| zero | 2769 | 0.03149 | 0.04304 | 0.0000 | -0.0467 | 0.00% |

**Test** (2021-01-04 → 2026-11-02, referencia = `logistic` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1465 | 65.26% | 0.3995 | 0.2274 | 0.6473 | 0.6526 | 1.0000 | 0.0162 | 0.0028 |
| hist_mean_long | 1465 | 65.26% | 0.4216 | 0.2283 | 0.6493 | 0.6526 | 1.0000 | 0.0376 | 0.0047 |
| logistic | 1465 | 65.26% | 0.5446 | 0.2261 | 0.6446 | 0.6526 | 1.0000 | 0.0209 | 0.0000 |
| logistic+sigmoid | 1465 | 65.26% | 0.4393 | 0.2282 | 0.6490 | 0.6526 | 1.0000 | 0.0267 | 0.0044 |
| logistic+isotonic | 1465 | 65.26% | 0.3845 | 0.2287 | 0.6500 | 0.6526 | 1.0000 | 0.0310 | 0.0054 |
| zero | 1465 | 34.74% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1526 | 0.0486 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1465 | 0.03203 | 0.04102 | 0.0511 | 0.0000 | 65.26% |
| hist_mean_long | 1465 | 0.03212 | 0.04104 | 0.0502 | -0.0010 | 65.26% |
| linear | 1465 | 0.03191 | 0.04071 | 0.0656 | 0.0152 | 65.26% |
| zero | 1465 | 0.03374 | 0.04211 | 0.0000 | -0.0539 | 0.00% |

### Horizonte 60 sesiones

**Validation** (2010-01-04 → 2020-12-31, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 75.44% | 0.4389 | 0.1918 | 0.5730 | 0.7544 | 1.0000 | 0.0765 | 0.0000 |
| hist_mean_long | 2769 | 75.44% | 0.4595 | 0.1961 | 0.5827 | 0.7544 | 1.0000 | 0.1035 | 0.0098 |
| logistic | 2769 | 75.44% | 0.4064 | 0.1951 | 0.5754 | 0.7544 | 1.0000 | 0.1183 | 0.0025 |
| logistic+sigmoid | 2769 | 68.76% | 0.5958 | 0.2303 | 0.6816 | 0.7378 | 0.9090 | 0.1813 | 0.1086 |
| logistic+isotonic | 2769 | 75.44% | 0.5279 | 0.2050 | 0.5988 | 0.7544 | 1.0000 | 0.1395 | 0.0258 |
| zero | 2769 | 24.56% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2544 | 0.1202 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 0.04818 | 0.06486 | 0.1498 | 0.0000 | 75.44% |
| hist_mean_long | 2769 | 0.04808 | 0.06475 | 0.1529 | 0.0036 | 75.44% |
| linear | 2769 | 0.04741 | 0.06371 | 0.1799 | 0.0354 | 75.44% |
| zero | 2769 | 0.05582 | 0.07035 | 0.0000 | -0.1762 | 0.00% |

**Test** (2021-01-04 → 2026-09-04, referencia = `hist_mean` / `linear`)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 1425 | 74.46% | 0.3382 | 0.1933 | 0.5757 | 0.7446 | 1.0000 | 0.1380 | 0.0000 |
| hist_mean_long | 1425 | 74.46% | 0.4088 | 0.1971 | 0.5845 | 0.7446 | 1.0000 | 0.0816 | 0.0088 |
| logistic | 1425 | 74.46% | 0.6216 | 0.1895 | 0.5665 | 0.7446 | 1.0000 | 0.0600 | -0.0092 |
| logistic+sigmoid | 1425 | 74.46% | 0.3520 | 0.1992 | 0.5892 | 0.7446 | 1.0000 | 0.0845 | 0.0135 |
| logistic+isotonic | 1425 | 74.46% | 0.4304 | 0.1999 | 0.5905 | 0.7446 | 1.0000 | 0.0913 | 0.0149 |
| zero | 1425 | 25.54% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2446 | 0.1175 |

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo |
|---|---:|---:|---:|---:|---:|---:|
| hist_mean | 1425 | 0.05089 | 0.06453 | 0.1709 | 0.0000 | 74.46% |
| hist_mean_long | 1425 | 0.05119 | 0.06463 | 0.1683 | -0.0031 | 74.46% |
| linear | 1425 | 0.05031 | 0.06348 | 0.1976 | 0.0323 | 74.46% |
| zero | 1425 | 0.05964 | 0.07086 | 0.0000 | -0.2061 | 0.00% |

## 4. Resultados y lectura

- h=1: mejor baseline de clasificación en validación `logistic` (log loss 0.6887; en test 0.6904). Mejor baseline de regresión `linear`. Tasa de subidas en test: 53.4%.
- h=5: mejor baseline de clasificación en validación `hist_mean` (log loss 0.6726; en test 0.6797). Mejor baseline de regresión `linear`. Tasa de subidas en test: 58.2%.
- h=20: mejor baseline de clasificación en validación `logistic` (log loss 0.6348; en test 0.6446). Mejor baseline de regresión `linear`. Tasa de subidas en test: 65.3%.
- h=60: mejor baseline de clasificación en validación `hist_mean` (log loss 0.5730; en test 0.5757). Mejor baseline de regresión `linear`. Tasa de subidas en test: 74.5%.

## 5. Limitaciones

- Con horizontes de 20 y 60 sesiones las observaciones diarias se solapan: el número efectivo de observaciones independientes es aproximadamente N/h (p. ej. ~25 en 60 sesiones dentro del test).
- La media histórica expansiva arrastra la deriva alcista de largo plazo del índice; en mercados bajistas prolongados es una mala referencia y en alcistas es difícil de batir.
- La regresión logística/lineal es una referencia lineal; no captura interacciones.
