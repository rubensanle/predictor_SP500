# MODEL_COMPARISON_REPORT

> Generado automáticamente por `python -m scripts.run_experiments --stage report` el 2026-12-01T20:54:03Z a partir de `data/processed/backtest/oos_predictions.parquet`. Las cifras son resultados reales fuera de muestra; no editar a mano.

## Cómo leer este informe

- Todas las filas de una tabla usan exactamente las mismas fechas y observaciones.
- `ref` = mejor baseline en la ventana de validación (se mantiene la misma referencia en el test).
- Δ = métrica del candidato − métrica de la referencia (en log loss/Brier/MSE, negativo = mejor).
- p DM = p-valor bilateral de Diebold-Mariano con varianza HAC (Newey-West, retardo ≥ h−1) y corrección HLN. p Clark-West: contraste unilateral frente a la media histórica (modelos anidados).
- IC95%: bootstrap por bloques móviles (bloque = max(20, 2h) sesiones, 300 réplicas).
- Sufijo `+sigmoid` / `+isotonic`: probabilidad calibrada walk-forward (calibrador entrenado solo con predicciones OOS de años anteriores).

- Entrenamiento: ventana expansiva desde 1991-01-01, reentrenamiento anual (1 de enero).
- Ventana de ajuste de hiperparámetros (OOS): 2000-01-01 → 2009-12-31.
- Ventana de validación / selección (OOS): 2010-01-01 → 2020-12-31.
- Test final (OOS, no usado en decisiones): 2021-01-01 → última sesión con objetivo vencido.
- Purgado de h sesiones + embargo de 5 sesiones entre entrenamiento y test.

## Horizonte 1 sesión

### Validation — clasificación (ref = `logistic`, 2010-01-04 → 2020-12-31)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lightgbm | 2769 | 55.04% | 0.4912 | 0.2477 | 0.6885 | 0.5504 | 1.0000 | 0.0144 | -0.0002 | -0.02 | 0.632 | 0.00% | [0.469, 0.514] | [-0.015, 0.012] |
| lightgbm+isotonic | 2769 | 55.04% | 0.4922 | 0.2473 | 0.6886 | 0.5504 | 1.0000 | 0.0188 | -0.0001 | -0.02 | 0.944 | 0.00% | [0.471, 0.514] | [-0.021, 0.019] |
| xgboost | 2769 | 55.04% | 0.4932 | 0.2477 | 0.6886 | 0.5504 | 1.0000 | 0.0150 | -0.0001 | -0.02 | 0.689 | 0.00% | [0.472, 0.516] | [-0.014, 0.013] |
| xgboost+isotonic | 2769 | 55.04% | 0.4920 | 0.2478 | 0.6887 | 0.5504 | 1.0000 | 0.0185 | -0.0000 | -0.00 | 0.984 | 0.00% | [0.470, 0.511] | [-0.024, 0.018] |
| logistic | 2769 | 55.04% | 0.4928 | 0.2478 | 0.6887 | 0.5505 | 0.9980 | 0.0133 | 0.0000 | 0.00 | - | 0.00% | [0.474, 0.513] | - |
| hist_mean | 2769 | 55.04% | 0.4875 | 0.2478 | 0.6887 | 0.5504 | 1.0000 | 0.0170 | 0.0000 | 0.00 | 0.952 | 0.00% | [0.463, 0.505] | [-0.033, 0.016] |
| lightgbm+sigmoid | 2769 | 55.04% | 0.4921 | 0.2478 | 0.6888 | 0.5504 | 1.0000 | 0.0178 | 0.0001 | 0.02 | 0.744 | 0.00% | [0.472, 0.516] | [-0.016, 0.014] |
| logistic+isotonic | 2769 | 55.18% | 0.4906 | 0.2478 | 0.6889 | 0.5515 | 0.9941 | 0.0145 | 0.0002 | 0.02 | 0.817 | 0.14% | [0.467, 0.514] | [-0.023, 0.020] |
| logistic+sigmoid | 2769 | 55.04% | 0.4910 | 0.2479 | 0.6889 | 0.5504 | 1.0000 | 0.0165 | 0.0002 | 0.03 | 0.473 | 0.00% | [0.469, 0.516] | [-0.015, 0.011] |
| xgboost+sigmoid | 2769 | 55.04% | 0.4922 | 0.2479 | 0.6889 | 0.5504 | 1.0000 | 0.0192 | 0.0002 | 0.03 | 0.564 | 0.00% | [0.469, 0.516] | [-0.022, 0.018] |
| zero | 2769 | 44.96% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0504 | 0.0044 | 0.65 | 0.001 | -10.08% | [0.500, 0.500] | [-0.013, 0.026] |

### Validation — regresión (ref = `linear`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lightgbm | 2769 | 0.00703 | 0.01101 | 0.0033 | 0.0017 | 54.64% | -0.05 | 0.864 | 0.057 |
| xgboost | 2769 | 0.00703 | 0.01101 | 0.0032 | 0.0015 | 54.64% | -0.03 | 0.902 | 0.074 |
| linear | 2769 | 0.00703 | 0.01102 | 0.0028 | 0.0012 | 55.15% | 0.00 | - | 0.082 |
| hist_mean | 2769 | 0.00703 | 0.01102 | 0.0017 | 0.0000 | 55.04% | 0.12 | 0.333 | - |
| zero | 2769 | 0.00705 | 0.01103 | 0.0000 | -0.0017 | 0.04% | 0.29 | 0.136 | - |

### Test — clasificación (ref = `logistic`, 2021-01-04 → 2026-11-27)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lightgbm | 1483 | 53.47% | 0.5172 | 0.2484 | 0.6899 | 0.5341 | 0.9987 | 0.0040 | -0.0005 | -0.08 | 0.351 | 0.13% | [0.489, 0.539] | [-0.029, 0.021] |
| xgboost | 1483 | 53.47% | 0.5119 | 0.2485 | 0.6901 | 0.5342 | 0.9975 | 0.0037 | -0.0004 | -0.06 | 0.469 | 0.13% | [0.486, 0.539] | [-0.027, 0.015] |
| xgboost+isotonic | 1483 | 53.20% | 0.4870 | 0.2485 | 0.6902 | 0.5328 | 0.9962 | 0.0075 | -0.0002 | -0.03 | 0.768 | -0.13% | [0.460, 0.515] | [-0.064, 0.000] |
| logistic | 1483 | 53.34% | 0.5186 | 0.2487 | 0.6904 | 0.5334 | 1.0000 | 0.0068 | 0.0000 | 0.00 | - | 0.00% | [0.491, 0.547] | - |
| lightgbm+sigmoid | 1483 | 53.34% | 0.4983 | 0.2487 | 0.6906 | 0.5334 | 1.0000 | 0.0057 | 0.0001 | 0.02 | 0.757 | 0.00% | [0.469, 0.523] | [-0.047, 0.004] |
| xgboost+sigmoid | 1483 | 53.34% | 0.4952 | 0.2488 | 0.6908 | 0.5334 | 1.0000 | 0.0049 | 0.0003 | 0.05 | 0.416 | 0.00% | [0.471, 0.522] | [-0.047, -0.001] |
| logistic+sigmoid | 1483 | 53.34% | 0.5075 | 0.2489 | 0.6909 | 0.5334 | 1.0000 | 0.0072 | 0.0005 | 0.07 | 0.041 | 0.00% | [0.480, 0.534] | [-0.019, -0.003] |
| hist_mean | 1483 | 53.34% | 0.4802 | 0.2489 | 0.6910 | 0.5334 | 1.0000 | 0.0028 | 0.0006 | 0.08 | 0.320 | 0.00% | [0.451, 0.506] | [-0.072, -0.005] |
| logistic+isotonic | 1483 | 53.47% | 0.5031 | 0.2491 | 0.6914 | 0.5342 | 0.9975 | 0.0098 | 0.0009 | 0.14 | 0.163 | 0.13% | [0.473, 0.534] | [-0.040, 0.009] |
| zero | 1483 | 46.66% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0334 | 0.0027 | 0.39 | 0.190 | -6.68% | [0.500, 0.500] | [-0.047, 0.009] |
| lightgbm+isotonic | 1483 | 53.41% | 0.4889 | 0.2487 | 0.6985 | 0.5337 | 1.0000 | 0.0116 | 0.0080 | 1.17 | 0.361 | 0.07% | [0.463, 0.517] | [-0.059, -0.004] |

### Test — regresión (ref = `linear`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lightgbm | 1483 | 0.00748 | 0.01049 | 0.0115 | 0.0093 | 52.87% | -0.65 | 0.074 | 0.005 |
| xgboost | 1483 | 0.00748 | 0.01050 | 0.0106 | 0.0084 | 52.80% | -0.56 | 0.110 | 0.006 |
| linear | 1483 | 0.00748 | 0.01053 | 0.0049 | 0.0028 | 53.27% | 0.00 | - | 0.011 |
| hist_mean | 1483 | 0.00748 | 0.01054 | 0.0022 | 0.0000 | 53.34% | 0.28 | 0.047 | - |
| zero | 1483 | 0.00750 | 0.01055 | 0.0000 | -0.0022 | 0.00% | 0.50 | 0.046 | - |

### Resultados por régimen de mercado (test, clasificación, log loss)

**Tendencia (retorno 60 sesiones en t)**

| Régimen | N | logistic | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|---:|
| alcista | 645 | 0.6917 | 0.6922 | 0.6904 | 0.6867 |
| bajista | 173 | 0.6918 | 0.6903 | 0.6891 | 0.6781 |
| lateral | 665 | 0.6888 | 0.6900 | 0.6903 | 0.7153 |

**Volatilidad (VIX en t)**

| Régimen | N | logistic | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|---:|
| vol_alta | 200 | 0.6960 | 0.6965 | 0.6988 | 0.7716 |
| vol_baja | 276 | 0.6892 | 0.6898 | 0.6897 | 0.6904 |
| vol_media | 1007 | 0.6897 | 0.6902 | 0.6886 | 0.6862 |

![Fiabilidad h=1](../reports/figures/reliability_h1.png)
![Log loss por año h=1](../reports/figures/logloss_by_year_h1.png)

## Horizonte 5 sesiones

### Validation — clasificación (ref = `hist_mean`, 2010-01-04 → 2020-12-31)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 60.92% | 0.4991 | 0.2398 | 0.6726 | 0.6092 | 1.0000 | 0.0418 | 0.0000 | 0.00 | - | 0.00% | [0.453, 0.536] | - |
| logistic | 2769 | 60.92% | 0.4862 | 0.2403 | 0.6737 | 0.6092 | 1.0000 | 0.0432 | 0.0011 | 0.17 | 0.185 | 0.00% | [0.449, 0.528] | [-0.044, 0.027] |
| xgboost | 2769 | 60.92% | 0.4918 | 0.2404 | 0.6738 | 0.6092 | 1.0000 | 0.0432 | 0.0012 | 0.18 | 0.292 | 0.00% | [0.453, 0.533] | [-0.042, 0.036] |
| lightgbm | 2769 | 60.92% | 0.4851 | 0.2404 | 0.6740 | 0.6092 | 1.0000 | 0.0397 | 0.0013 | 0.20 | 0.246 | 0.00% | [0.448, 0.525] | [-0.056, 0.033] |
| lightgbm+sigmoid | 2769 | 60.92% | 0.5290 | 0.2419 | 0.6769 | 0.6092 | 1.0000 | 0.0656 | 0.0043 | 0.64 | 0.010 | 0.00% | [0.488, 0.567] | [0.002, 0.061] |
| logistic+sigmoid | 2769 | 60.92% | 0.5247 | 0.2421 | 0.6773 | 0.6092 | 1.0000 | 0.0660 | 0.0047 | 0.69 | 0.005 | 0.00% | [0.479, 0.560] | [0.005, 0.050] |
| lightgbm+isotonic | 2769 | 60.92% | 0.5154 | 0.2422 | 0.6774 | 0.6092 | 1.0000 | 0.0648 | 0.0048 | 0.71 | 0.003 | 0.00% | [0.472, 0.555] | [0.005, 0.031] |
| xgboost+sigmoid | 2769 | 60.92% | 0.5198 | 0.2422 | 0.6774 | 0.6092 | 1.0000 | 0.0659 | 0.0048 | 0.72 | 0.004 | 0.00% | [0.473, 0.557] | [0.006, 0.038] |
| xgboost+isotonic | 2769 | 60.42% | 0.5164 | 0.2422 | 0.6774 | 0.6078 | 0.9876 | 0.0638 | 0.0048 | 0.72 | 0.004 | -0.51% | [0.471, 0.558] | [0.005, 0.032] |
| logistic+isotonic | 2769 | 60.92% | 0.5154 | 0.2423 | 0.6777 | 0.6092 | 1.0000 | 0.0657 | 0.0051 | 0.76 | 0.003 | 0.00% | [0.472, 0.555] | [0.005, 0.031] |
| zero | 2769 | 39.08% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1092 | 0.0205 | 3.05 | 0.000 | -21.85% | [0.500, 0.500] | [-0.036, 0.047] |

### Validation — regresión (ref = `linear`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| xgboost | 2769 | 0.01540 | 0.02243 | 0.0122 | 0.0023 | 60.82% | -0.20 | 0.550 | 0.199 |
| linear | 2769 | 0.01539 | 0.02245 | 0.0103 | 0.0004 | 60.92% | 0.00 | - | 0.384 |
| hist_mean | 2769 | 0.01538 | 0.02246 | 0.0099 | 0.0000 | 60.92% | 0.04 | 0.942 | - |
| lightgbm | 2769 | 0.01539 | 0.02248 | 0.0080 | -0.0019 | 60.92% | 0.23 | 0.579 | 0.419 |
| zero | 2769 | 0.01568 | 0.02257 | 0.0000 | -0.0100 | 0.04% | 1.04 | 0.254 | - |

### Test — clasificación (ref = `hist_mean`, 2021-01-04 → 2026-11-20)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logistic | 1479 | 58.22% | 0.5258 | 0.2427 | 0.6784 | 0.5822 | 1.0000 | 0.0041 | -0.0014 | -0.21 | 0.284 | 0.00% | [0.477, 0.574] | [0.020, 0.121] |
| xgboost | 1479 | 58.22% | 0.5183 | 0.2431 | 0.6792 | 0.5822 | 1.0000 | 0.0019 | -0.0007 | -0.10 | 0.615 | 0.00% | [0.467, 0.580] | [0.021, 0.124] |
| lightgbm | 1479 | 58.22% | 0.5113 | 0.2431 | 0.6794 | 0.5822 | 1.0000 | 0.0064 | -0.0005 | -0.07 | 0.715 | 0.00% | [0.460, 0.566] | [0.016, 0.112] |
| hist_mean | 1479 | 58.22% | 0.4518 | 0.2434 | 0.6798 | 0.5822 | 1.0000 | 0.0037 | 0.0000 | 0.00 | - | 0.00% | [0.404, 0.501] | - |
| logistic+isotonic | 1479 | 58.22% | 0.4938 | 0.2435 | 0.6801 | 0.5822 | 1.0000 | 0.0070 | 0.0002 | 0.03 | 0.714 | 0.00% | [0.443, 0.557] | [-0.002, 0.094] |
| lightgbm+isotonic | 1479 | 58.22% | 0.4647 | 0.2436 | 0.6804 | 0.5822 | 1.0000 | 0.0098 | 0.0005 | 0.08 | 0.373 | 0.00% | [0.412, 0.521] | [-0.024, 0.057] |
| xgboost+isotonic | 1479 | 58.22% | 0.4688 | 0.2438 | 0.6806 | 0.5822 | 1.0000 | 0.0067 | 0.0008 | 0.11 | 0.222 | 0.00% | [0.424, 0.522] | [-0.019, 0.063] |
| xgboost+sigmoid | 1479 | 58.22% | 0.4300 | 0.2438 | 0.6807 | 0.5822 | 1.0000 | 0.0132 | 0.0009 | 0.13 | 0.311 | 0.00% | [0.377, 0.491] | [-0.074, 0.036] |
| lightgbm+sigmoid | 1479 | 58.22% | 0.4625 | 0.2440 | 0.6812 | 0.5822 | 1.0000 | 0.0154 | 0.0013 | 0.20 | 0.272 | 0.00% | [0.414, 0.514] | [-0.072, 0.086] |
| logistic+sigmoid | 1479 | 58.22% | 0.4356 | 0.2441 | 0.6813 | 0.5822 | 1.0000 | 0.0162 | 0.0015 | 0.22 | 0.215 | 0.00% | [0.384, 0.494] | [-0.075, 0.051] |
| zero | 1479 | 41.78% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.0822 | 0.0133 | 1.96 | 0.054 | -16.43% | [0.500, 0.500] | [-0.001, 0.096] |

### Test — regresión (ref = `linear`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lightgbm | 1479 | 0.01641 | 0.02197 | 0.0203 | 0.0091 | 58.22% | -0.29 | 0.343 | 0.006 |
| linear | 1479 | 0.01639 | 0.02200 | 0.0174 | 0.0062 | 58.22% | 0.00 | - | 0.009 |
| xgboost | 1479 | 0.01643 | 0.02201 | 0.0171 | 0.0059 | 57.81% | 0.03 | 0.940 | 0.032 |
| hist_mean | 1479 | 0.01643 | 0.02207 | 0.0113 | 0.0000 | 58.22% | 0.62 | 0.035 | - |
| zero | 1479 | 0.01667 | 0.02220 | 0.0000 | -0.0114 | 0.00% | 1.77 | 0.078 | - |

### Resultados por régimen de mercado (test, clasificación, log loss)

**Tendencia (retorno 60 sesiones en t)**

| Régimen | N | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|
| alcista | 645 | 0.6861 | 0.6864 | 0.6855 |
| bajista | 170 | 0.6574 | 0.6567 | 0.6583 |
| lateral | 664 | 0.6795 | 0.6811 | 0.6811 |

**Volatilidad (VIX en t)**

| Régimen | N | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|
| vol_alta | 197 | 0.6728 | 0.6731 | 0.6740 |
| vol_baja | 276 | 0.6742 | 0.6757 | 0.6753 |
| vol_media | 1006 | 0.6828 | 0.6834 | 0.6830 |

![Fiabilidad h=5](../reports/figures/reliability_h5.png)
![Log loss por año h=5](../reports/figures/logloss_by_year_h5.png)

## Horizonte 20 sesiones

### Validation — clasificación (ref = `hist_mean`, 2010-01-04 → 2020-12-31)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 67.89% | 0.4872 | 0.2215 | 0.6353 | 0.6789 | 1.0000 | 0.0580 | 0.0000 | 0.00 | - | 0.00% | [0.391, 0.554] | - |
| lightgbm | 2769 | 67.89% | 0.4404 | 0.2227 | 0.6378 | 0.6789 | 1.0000 | 0.0439 | 0.0025 | 0.39 | 0.418 | 0.00% | [0.385, 0.510] | [-0.129, 0.093] |
| xgboost | 2769 | 67.89% | 0.4411 | 0.2229 | 0.6383 | 0.6789 | 1.0000 | 0.0468 | 0.0030 | 0.48 | 0.362 | 0.00% | [0.381, 0.518] | [-0.146, 0.107] |
| logistic | 2769 | 67.89% | 0.4413 | 0.2234 | 0.6393 | 0.6789 | 1.0000 | 0.0561 | 0.0040 | 0.63 | 0.037 | 0.00% | [0.371, 0.504] | [-0.100, 0.029] |
| lightgbm+sigmoid | 2769 | 67.89% | 0.5422 | 0.2253 | 0.6433 | 0.6789 | 1.0000 | 0.0902 | 0.0080 | 1.26 | 0.064 | 0.00% | [0.452, 0.605] | [0.010, 0.108] |
| xgboost+isotonic | 2769 | 67.89% | 0.4878 | 0.2254 | 0.6433 | 0.6789 | 1.0000 | 0.0808 | 0.0080 | 1.26 | 0.013 | 0.00% | [0.389, 0.554] | [-0.029, 0.035] |
| logistic+sigmoid | 2769 | 67.89% | 0.5492 | 0.2254 | 0.6433 | 0.6789 | 1.0000 | 0.0955 | 0.0080 | 1.27 | 0.106 | 0.00% | [0.469, 0.607] | [-0.021, 0.155] |
| lightgbm+isotonic | 2769 | 67.89% | 0.4818 | 0.2256 | 0.6439 | 0.6789 | 1.0000 | 0.0817 | 0.0086 | 1.35 | 0.007 | 0.00% | [0.383, 0.547] | [-0.042, 0.035] |
| xgboost+sigmoid | 2769 | 67.89% | 0.5329 | 0.2257 | 0.6440 | 0.6789 | 1.0000 | 0.0905 | 0.0087 | 1.37 | 0.049 | 0.00% | [0.441, 0.595] | [0.005, 0.096] |
| logistic+isotonic | 2769 | 67.89% | 0.5025 | 0.2259 | 0.6445 | 0.6789 | 1.0000 | 0.0888 | 0.0092 | 1.46 | 0.018 | 0.00% | [0.408, 0.567] | [-0.012, 0.045] |
| zero | 2769 | 32.11% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1789 | 0.0579 | 9.11 | 0.000 | -35.79% | [0.500, 0.500] | [-0.054, 0.109] |

### Validation — regresión (ref = `hist_mean`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| xgboost | 2769 | 0.02956 | 0.04201 | 0.0471 | 0.0026 | 67.03% | -0.26 | 0.779 | 0.279 |
| hist_mean | 2769 | 0.02953 | 0.04206 | 0.0446 | 0.0000 | 67.89% | 0.00 | - | - |
| linear | 2769 | 0.02964 | 0.04209 | 0.0435 | -0.0011 | 67.89% | 0.11 | 0.801 | 0.505 |
| lightgbm | 2769 | 0.02947 | 0.04216 | 0.0401 | -0.0048 | 67.39% | 0.48 | 0.623 | 0.408 |
| zero | 2769 | 0.03149 | 0.04304 | 0.0000 | -0.0467 | 0.00% | 4.67 | 0.031 | - |

### Test — clasificación (ref = `hist_mean`, 2021-01-04 → 2026-10-30)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logistic | 1464 | 65.30% | 0.5103 | 0.2264 | 0.6452 | 0.6530 | 1.0000 | 0.0096 | -0.0019 | -0.29 | 0.558 | 0.00% | [0.388, 0.645] | [0.015, 0.204] |
| lightgbm | 1464 | 65.30% | 0.5113 | 0.2267 | 0.6460 | 0.6530 | 1.0000 | 0.0420 | -0.0011 | -0.17 | 0.801 | 0.00% | [0.411, 0.630] | [0.039, 0.215] |
| xgboost | 1464 | 65.30% | 0.5057 | 0.2269 | 0.6463 | 0.6530 | 1.0000 | 0.0444 | -0.0008 | -0.12 | 0.861 | 0.00% | [0.401, 0.629] | [0.033, 0.202] |
| hist_mean | 1464 | 65.30% | 0.4000 | 0.2273 | 0.6471 | 0.6530 | 1.0000 | 0.0167 | 0.0000 | 0.00 | - | 0.00% | [0.306, 0.507] | - |
| xgboost+isotonic | 1464 | 65.30% | 0.4354 | 0.2276 | 0.6477 | 0.6530 | 1.0000 | 0.0246 | 0.0006 | 0.09 | 0.739 | 0.00% | [0.341, 0.567] | [-0.056, 0.139] |
| lightgbm+isotonic | 1464 | 65.30% | 0.3831 | 0.2279 | 0.6484 | 0.6530 | 1.0000 | 0.0256 | 0.0013 | 0.21 | 0.423 | 0.00% | [0.294, 0.504] | [-0.120, 0.078] |
| logistic+isotonic | 1464 | 65.30% | 0.3852 | 0.2283 | 0.6493 | 0.6530 | 1.0000 | 0.0278 | 0.0022 | 0.33 | 0.279 | 0.00% | [0.296, 0.504] | [-0.115, 0.079] |
| xgboost+sigmoid | 1464 | 65.30% | 0.4353 | 0.2289 | 0.6506 | 0.6530 | 1.0000 | 0.0348 | 0.0035 | 0.54 | 0.278 | 0.00% | [0.334, 0.548] | [-0.125, 0.204] |
| lightgbm+sigmoid | 1464 | 65.30% | 0.4517 | 0.2291 | 0.6510 | 0.6530 | 1.0000 | 0.0476 | 0.0039 | 0.60 | 0.279 | 0.00% | [0.347, 0.560] | [-0.116, 0.230] |
| logistic+sigmoid | 1464 | 65.30% | 0.4386 | 0.2313 | 0.6555 | 0.6530 | 1.0000 | 0.0486 | 0.0084 | 1.30 | 0.187 | 0.00% | [0.327, 0.554] | [-0.132, 0.223] |
| zero | 1464 | 34.70% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.1530 | 0.0461 | 7.12 | 0.046 | -30.60% | [0.500, 0.500] | [-0.007, 0.194] |

### Test — regresión (ref = `hist_mean`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| xgboost | 1464 | 0.03164 | 0.04040 | 0.0800 | 0.0302 | 65.30% | -3.02 | 0.088 | 0.031 |
| lightgbm | 1464 | 0.03176 | 0.04067 | 0.0677 | 0.0173 | 66.87% | -1.73 | 0.241 | 0.075 |
| linear | 1464 | 0.03197 | 0.04084 | 0.0600 | 0.0092 | 65.30% | -0.92 | 0.269 | 0.099 |
| hist_mean | 1464 | 0.03204 | 0.04103 | 0.0513 | 0.0000 | 65.30% | 0.00 | - | - |
| zero | 1464 | 0.03375 | 0.04212 | 0.0000 | -0.0541 | 0.00% | 5.41 | 0.120 | - |

### Resultados por régimen de mercado (test, clasificación, log loss)

**Tendencia (retorno 60 sesiones en t)**

| Régimen | N | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|
| alcista | 645 | 0.6314 | 0.6310 | 0.6315 |
| bajista | 166 | 0.6060 | 0.6031 | 0.6057 |
| lateral | 653 | 0.6730 | 0.6755 | 0.6760 |

**Volatilidad (VIX en t)**

| Régimen | N | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|
| vol_alta | 192 | 0.6247 | 0.6243 | 0.6288 |
| vol_baja | 276 | 0.6403 | 0.6400 | 0.6406 |
| vol_media | 996 | 0.6533 | 0.6543 | 0.6544 |

![Fiabilidad h=20](../reports/figures/reliability_h20.png)
![Log loss por año h=20](../reports/figures/logloss_by_year_h20.png)

## Horizonte 60 sesiones

### Validation — clasificación (ref = `hist_mean`, 2010-01-04 → 2020-12-31)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 75.44% | 0.4389 | 0.1918 | 0.5730 | 0.7544 | 1.0000 | 0.0765 | 0.0000 | 0.00 | - | 0.00% | [0.276, 0.554] | - |
| xgboost | 2769 | 75.44% | 0.4546 | 0.1960 | 0.5820 | 0.7544 | 1.0000 | 0.0776 | 0.0090 | 1.57 | 0.175 | 0.00% | [0.326, 0.561] | [-0.078, 0.151] |
| lightgbm | 2769 | 75.44% | 0.4431 | 0.1964 | 0.5830 | 0.7544 | 1.0000 | 0.0759 | 0.0100 | 1.75 | 0.158 | 0.00% | [0.313, 0.546] | [-0.096, 0.149] |
| logistic | 2769 | 75.37% | 0.3778 | 0.1982 | 0.5875 | 0.7542 | 0.9990 | 0.0816 | 0.0145 | 2.53 | 0.009 | -0.07% | [0.228, 0.479] | [-0.134, 0.005] |
| logistic+sigmoid | 2769 | 75.44% | 0.6407 | 0.2041 | 0.5993 | 0.7544 | 1.0000 | 0.1549 | 0.0263 | 4.59 | 0.131 | 0.00% | [0.511, 0.737] | [0.078, 0.359] |
| xgboost+isotonic | 2769 | 75.41% | 0.5287 | 0.2059 | 0.6033 | 0.7543 | 0.9995 | 0.1395 | 0.0304 | 5.30 | 0.026 | -0.04% | [0.348, 0.633] | [0.040, 0.153] |
| lightgbm+isotonic | 2769 | 75.01% | 0.5286 | 0.2064 | 0.6044 | 0.7534 | 0.9943 | 0.1407 | 0.0314 | 5.48 | 0.023 | -0.43% | [0.348, 0.633] | [0.040, 0.153] |
| lightgbm+sigmoid | 2769 | 75.44% | 0.5623 | 0.2067 | 0.6049 | 0.7544 | 1.0000 | 0.1498 | 0.0319 | 5.57 | 0.053 | 0.00% | [0.424, 0.666] | [-0.015, 0.258] |
| xgboost+sigmoid | 2769 | 75.44% | 0.5541 | 0.2077 | 0.6070 | 0.7544 | 1.0000 | 0.1519 | 0.0340 | 5.94 | 0.041 | 0.00% | [0.413, 0.666] | [-0.005, 0.251] |
| logistic+isotonic | 2769 | 75.44% | 0.5244 | 0.2100 | 0.6120 | 0.7544 | 1.0000 | 0.1540 | 0.0390 | 6.81 | 0.015 | 0.00% | [0.344, 0.633] | [0.038, 0.150] |
| zero | 2769 | 24.56% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2544 | 0.1202 | 20.97 | 0.000 | -50.88% | [0.500, 0.500] | [-0.054, 0.224] |

### Validation — regresión (ref = `hist_mean`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lightgbm | 2769 | 0.04795 | 0.06456 | 0.1577 | 0.0092 | 74.86% | -0.92 | 0.692 | 0.211 |
| hist_mean | 2769 | 0.04818 | 0.06486 | 0.1498 | 0.0000 | 75.44% | 0.00 | - | - |
| xgboost | 2769 | 0.04845 | 0.06522 | 0.1404 | -0.0111 | 75.15% | 1.11 | 0.416 | 0.690 |
| linear | 2769 | 0.04869 | 0.06554 | 0.1321 | -0.0209 | 75.44% | 2.09 | 0.003 | 0.998 |
| zero | 2769 | 0.05582 | 0.07035 | 0.0000 | -0.1762 | 0.00% | 17.62 | 0.007 | - |

### Test — clasificación (ref = `hist_mean`, 2021-01-04 → 2026-09-03)

| Candidato | N | Acierto direccional | ROC-AUC | Brier | Log loss | Precisión | Recall | ECE | Δ log loss vs ref | Δ% log loss | p DM (log loss) | Δ acierto | IC95% AUC | IC95% ΔAUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logistic | 1424 | 74.51% | 0.5452 | 0.1907 | 0.5695 | 0.7451 | 1.0000 | 0.0389 | -0.0057 | -1.00 | 0.396 | 0.00% | [0.377, 0.706] | [0.024, 0.371] |
| hist_mean | 1424 | 74.51% | 0.3392 | 0.1931 | 0.5752 | 0.7451 | 1.0000 | 0.1376 | 0.0000 | 0.00 | - | 0.00% | [0.161, 0.564] | - |
| xgboost | 1424 | 74.51% | 0.4813 | 0.1960 | 0.5816 | 0.7451 | 1.0000 | 0.0888 | 0.0064 | 1.11 | 0.523 | 0.00% | [0.269, 0.669] | [-0.066, 0.316] |
| xgboost+isotonic | 1424 | 74.51% | 0.3790 | 0.1966 | 0.5834 | 0.7451 | 1.0000 | 0.0710 | 0.0082 | 1.42 | 0.283 | 0.00% | [0.260, 0.553] | [-0.197, 0.285] |
| lightgbm | 1424 | 74.51% | 0.4544 | 0.1971 | 0.5841 | 0.7451 | 1.0000 | 0.0871 | 0.0088 | 1.54 | 0.376 | 0.00% | [0.263, 0.633] | [-0.080, 0.308] |
| lightgbm+isotonic | 1424 | 74.51% | 0.3787 | 0.1971 | 0.5844 | 0.7451 | 1.0000 | 0.0723 | 0.0092 | 1.60 | 0.248 | 0.00% | [0.260, 0.553] | [-0.197, 0.285] |
| lightgbm+sigmoid | 1424 | 74.51% | 0.5150 | 0.1984 | 0.5873 | 0.7451 | 1.0000 | 0.0952 | 0.0120 | 2.09 | 0.446 | 0.00% | [0.337, 0.730] | [-0.196, 0.511] |
| logistic+isotonic | 1424 | 74.51% | 0.4385 | 0.1986 | 0.5877 | 0.7451 | 1.0000 | 0.0844 | 0.0125 | 2.17 | 0.285 | 0.00% | [0.314, 0.629] | [-0.112, 0.331] |
| xgboost+sigmoid | 1424 | 74.51% | 0.4987 | 0.1995 | 0.5896 | 0.7451 | 1.0000 | 0.0999 | 0.0143 | 2.49 | 0.375 | 0.00% | [0.303, 0.743] | [-0.219, 0.503] |
| logistic+sigmoid | 1424 | 74.51% | 0.4240 | 0.2053 | 0.6021 | 0.7451 | 1.0000 | 0.1067 | 0.0269 | 4.67 | 0.191 | 0.00% | [0.263, 0.626] | [-0.251, 0.372] |
| zero | 1424 | 25.49% | 0.5000 | 0.2500 | 0.6931 | 0.0000 | 0.0000 | 0.2451 | 0.1179 | 20.50 | 0.038 | -49.02% | [0.500, 0.500] | [-0.064, 0.339] |

### Test — regresión (ref = `hist_mean`)

| Candidato | N | MAE | RMSE | R² OOS vs 0 | R² OOS vs media | Acierto de signo | Δ% MSE vs ref | p DM (MSE) | p Clark-West |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| linear | 1424 | 0.05048 | 0.06394 | 0.1863 | 0.0181 | 74.51% | -1.81 | 0.114 | 0.037 |
| lightgbm | 1424 | 0.05094 | 0.06415 | 0.1809 | 0.0116 | 73.10% | -1.16 | 0.664 | 0.146 |
| xgboost | 1424 | 0.05120 | 0.06435 | 0.1757 | 0.0053 | 73.24% | -0.53 | 0.823 | 0.205 |
| hist_mean | 1424 | 0.05088 | 0.06453 | 0.1713 | 0.0000 | 74.51% | 0.00 | - | - |
| zero | 1424 | 0.05966 | 0.07088 | 0.0000 | -0.2067 | 0.00% | 20.67 | 0.063 | - |

### Resultados por régimen de mercado (test, clasificación, log loss)

**Tendencia (retorno 60 sesiones en t)**

| Régimen | N | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|
| alcista | 642 | 0.5024 | 0.5179 | 0.5198 |
| bajista | 166 | 0.6439 | 0.6424 | 0.6424 |
| lateral | 616 | 0.6326 | 0.6358 | 0.6362 |

**Volatilidad (VIX en t)**

| Régimen | N | hist_mean | xgboost+isotonic | lightgbm+isotonic |
|---|---:|---:|---:|---:|
| vol_alta | 192 | 0.6417 | 0.6380 | 0.6379 |
| vol_baja | 270 | 0.5747 | 0.5834 | 0.5837 |
| vol_media | 962 | 0.5621 | 0.5725 | 0.5739 |

![Fiabilidad h=60](../reports/figures/reliability_h60.png)
![Log loss por año h=60](../reports/figures/logloss_by_year_h60.png)

## Respuestas a las preguntas clave

Las respuestas se derivan automáticamente de las tablas anteriores (validación = selección; test = confirmación).

| h | 1. Mejor baseline (clf / reg) | 2-4. Mejor avanzado y veredicto (clf) | Regresión: mejor avanzado vs ref | 5. Años en que el avanzado bate al baseline (2000-hoy) | 7. Seleccionado para producción (clf / reg) |
|---:|---|---|---|---|---|
| 1 | `logistic` / `linear` | `lightgbm`: validación: mejora no significativa; test: mejora no significativa | `lightgbm`: validación Δ%MSE -0.05% (p DM 0.864); test Δ%MSE -0.65% (p DM 0.074) | 14/27 | `logistic` / `linear` |
| 5 | `hist_mean` / `linear` | `xgboost`: validación: no mejora; test: mejora no significativa | `xgboost`: validación Δ%MSE -0.20% (p DM 0.550); test Δ%MSE +0.03% (p DM 0.940) | 12/27 | `hist_mean` / `linear` |
| 20 | `hist_mean` / `hist_mean` | `lightgbm`: validación: no mejora; test: mejora no significativa | `xgboost`: validación Δ%MSE -0.26% (p DM 0.779); test Δ%MSE -3.02% (p DM 0.088) | 11/27 | `hist_mean` / `hist_mean` |
| 60 | `hist_mean` / `hist_mean` | `xgboost`: validación: no mejora; test: no mejora | `lightgbm`: validación Δ%MSE -0.92% (p DM 0.692); test Δ%MSE -1.16% (p DM 0.664) | 8/27 | `hist_mean` / `hist_mean` |

6. **Relevancia estadística**: solo se considera convincente una mejora con Δ log loss < 0 y p DM < 0,05 tanto en validación como en test. Ver columna de veredicto.
8. **Limitaciones**: ver docs/LIMITATIONS.md (pocas observaciones independientes a 20/60 sesiones, cambios de régimen, datos gratuitos sin constituyentes históricos ni opciones detalladas).


## Anexo A. Referencia de inversión (Buy & Hold) — solo informativo

Ejercicio ilustrativo para h = 1 sesión: estar invertido al día siguiente solo si P(subida) > 50 % según `logistic`, con un coste de 5 pb por cambio de posición. No es una recomendación ni una estrategia propuesta; el acierto direccional no implica rentabilidad.

| Ventana | Estrategia | Rent. anualizada | Volatilidad | Sharpe (sin tipo libre) | Máx. drawdown | % días invertido |
|---|---|---:|---:|---:|---:|---:|
| validation | Buy & Hold | 11.37% | 17.49% | 0.65 | -33.92% | 100% |
| validation | Exposición si P>50% (logistic) | 10.91% | 17.42% | 0.63 | -33.92% | 100% |
| test | Buy & Hold | 12.35% | 16.73% | 0.74 | -25.43% | 100% |
| test | Exposición si P>50% (logistic) | 12.34% | 16.73% | 0.74 | -25.43% | 100% |