# RISK_REPORT (bloque A: volatilidad, rango probable y caídas fuertes)

> Generado automáticamente por `python -m scripts.run_experiments --stage risk` el 2026-12-03T11:01:02Z a partir de `data/processed/backtest/risk_oos.parquet`. Cifras reales fuera de muestra.

Protocolo idéntico al de la dirección: walk-forward anual con purgado/embargo, ajuste 2000-2009, selección 2010-2020 (un candidato sustituye al baseline solo si mejora con p DM < 0,10) y test 2021-hoy. Excepción: las salidas marcadas con * se adoptaron por la regla preregistrada de una ronda de investigación (ver notas).

## Resumen de la selección

| h | Volatilidad (confianza) | Caída fuerte (umbral, confianza) | Rango 80 % (confianza) |
|---:|---|---|---|
| 1 | `xgboost` (Alta) | `xgboost_asia` (-2%, Alta) | `vol_scaled` (Alta) |
| 5 | `xgboost_asia` (Alta) | `logit_vol` (-3%, Alta) | `vol_scaled` (Alta) |
| 20 | `har` (Alta) | `hist_mean` (-5%, Baja) | `vol_scaled` (Alta) |
| 60 | `har_long`\* (Moderada) | `hist_mean` (-10%, Baja) | `uncond` (Moderada) |

## Horizonte 1 sesiones

**Volatilidad — validation** (2010-01-04 → 2020-12-31, referencia `persistence`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| xgboost | 2769 | 0.9730 | 0.100 | 0.212 | 0.452 | 0.000 |
| xgboost_asia | 2769 | 0.9732 | 0.100 | 0.211 | 0.452 | 0.000 |
| har | 2769 | 0.9804 | 0.087 | 0.199 | 0.438 | 0.000 |
| persistence | 2769 | 1.0259 | 0.000 | 0.123 | 0.357 | - |
| hist_mean | 2769 | 1.0957 | -0.141 | 0.000 | 0.018 | 0.000 |

**Volatilidad — test** (2021-01-04 → 2026-11-30, referencia `persistence`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| xgboost_asia | 1484 | 0.9575 | 0.107 | 0.147 | 0.381 | 0.000 |
| xgboost | 1484 | 0.9578 | 0.106 | 0.146 | 0.380 | 0.000 |
| har | 1484 | 0.9723 | 0.079 | 0.120 | 0.345 | 0.000 |
| persistence | 1484 | 1.0132 | 0.000 | 0.045 | 0.246 | - |
| hist_mean | 1484 | 1.0366 | -0.047 | 0.000 | -0.035 | 0.037 |

**Caída fuerte (R < -2%) — validation** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| xgboost_asia | 2769 | 3.5% | 0.1272 | 0.0312 | 0.818 | [0.771, 0.858] | 0.006 | -0.0235 | 0.000 |
| xgboost | 2769 | 3.5% | 0.1300 | 0.0315 | 0.795 | [0.733, 0.844] | 0.006 | -0.0208 | 0.000 |
| logit_vol | 2769 | 3.5% | 0.1308 | 0.0316 | 0.803 | [0.751, 0.849] | 0.008 | -0.0200 | 0.000 |
| hist_mean | 2769 | 3.5% | 0.1508 | 0.0335 | 0.483 | [0.394, 0.579] | 0.002 | 0.0000 | - |

**Caída fuerte (R < -2%) — test** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| xgboost_asia | 1484 | 3.0% | 0.1206 | 0.0284 | 0.776 | [0.689, 0.841] | 0.008 | -0.0158 | 0.002 |
| xgboost | 1484 | 3.0% | 0.1213 | 0.0283 | 0.767 | [0.677, 0.834] | 0.004 | -0.0151 | 0.004 |
| logit_vol | 1484 | 3.0% | 0.1231 | 0.0285 | 0.751 | [0.653, 0.829] | 0.002 | -0.0133 | 0.000 |
| hist_mean | 1484 | 3.0% | 0.1364 | 0.0294 | 0.506 | [0.402, 0.615] | 0.006 | 0.0000 | - |

**Rango del 80 % — validation**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 2769 | 82.4% | 8.7% | 8.9% | 2.4% | 0.00390 | - | - |
| vol_scaled | 2769 | 81.9% | 8.5% | 9.6% | 2.4% | 0.00332 | -15.01 | 0.000 |

**Rango del 80 % — test**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 1484 | 80.2% | 10.0% | 9.8% | 2.3% | 0.00378 | - | - |
| vol_scaled | 1484 | 81.3% | 9.1% | 9.6% | 2.5% | 0.00345 | -8.70 | 0.000 |

![Volatilidad h=1](../reports/figures/risk_vol_h1.png)

## Horizonte 5 sesiones

**Volatilidad — validation** (2010-01-04 → 2020-12-31, referencia `persistence`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| xgboost_asia | 2769 | 0.4523 | 0.316 | 0.522 | 0.717 | 0.000 |
| xgboost | 2769 | 0.4525 | 0.315 | 0.521 | 0.717 | 0.000 |
| har | 2769 | 0.4557 | 0.305 | 0.514 | 0.707 | 0.000 |
| persistence | 2769 | 0.5468 | 0.000 | 0.301 | 0.575 | - |
| hist_mean | 2769 | 0.6538 | -0.430 | 0.000 | 0.048 | 0.000 |

**Volatilidad — test** (2021-01-04 → 2026-11-23, referencia `persistence`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| xgboost | 1480 | 0.3810 | 0.365 | 0.474 | 0.686 | 0.000 |
| xgboost_asia | 1480 | 0.3811 | 0.364 | 0.474 | 0.686 | 0.000 |
| har | 1480 | 0.4088 | 0.268 | 0.394 | 0.625 | 0.000 |
| persistence | 1480 | 0.4779 | 0.000 | 0.172 | 0.486 | - |
| hist_mean | 1480 | 0.5254 | -0.208 | 0.000 | -0.076 | 0.027 |

**Caída fuerte (R < -3%) — validation** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logit_vol | 2769 | 6.6% | 0.2306 | 0.0604 | 0.698 | [0.625, 0.770] | 0.010 | -0.0144 | 0.009 |
| xgboost_asia | 2769 | 6.6% | 0.2337 | 0.0606 | 0.666 | [0.595, 0.732] | 0.009 | -0.0112 | 0.035 |
| xgboost | 2769 | 6.6% | 0.2362 | 0.0609 | 0.652 | [0.576, 0.723] | 0.011 | -0.0088 | 0.121 |
| hist_mean | 2769 | 6.6% | 0.2450 | 0.0621 | 0.479 | [0.384, 0.591] | 0.007 | 0.0000 | - |

**Caída fuerte (R < -3%) — test** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| xgboost_asia | 1480 | 6.7% | 0.2259 | 0.0599 | 0.732 | [0.643, 0.813] | 0.025 | -0.0200 | 0.008 |
| xgboost | 1480 | 6.7% | 0.2271 | 0.0599 | 0.728 | [0.632, 0.812] | 0.027 | -0.0188 | 0.015 |
| logit_vol | 1480 | 6.7% | 0.2302 | 0.0606 | 0.726 | [0.638, 0.800] | 0.005 | -0.0156 | 0.001 |
| hist_mean | 1480 | 6.7% | 0.2459 | 0.0625 | 0.469 | [0.367, 0.575] | 0.005 | 0.0000 | - |

**Rango del 80 % — validation**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 2769 | 83.2% | 8.7% | 8.1% | 5.2% | 0.00804 | - | - |
| vol_scaled | 2769 | 80.4% | 9.0% | 10.5% | 4.9% | 0.00698 | -13.19 | 0.000 |

**Rango del 80 % — test**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 1480 | 79.3% | 9.8% | 10.9% | 5.1% | 0.00797 | - | - |
| vol_scaled | 1480 | 79.5% | 9.3% | 11.3% | 5.2% | 0.00731 | -8.26 | 0.000 |

![Volatilidad h=5](../reports/figures/risk_vol_h5.png)

## Horizonte 20 sesiones

**Volatilidad — validation** (2010-01-04 → 2020-12-31, referencia `persistence`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| har | 2769 | 0.3859 | 0.393 | 0.437 | 0.651 | 0.000 |
| xgboost_asia | 2769 | 0.4022 | 0.341 | 0.388 | 0.608 | 0.000 |
| xgboost | 2769 | 0.4095 | 0.317 | 0.366 | 0.589 | 0.000 |
| persistence | 2769 | 0.4954 | 0.000 | 0.072 | 0.532 | - |
| hist_mean | 2769 | 0.5143 | -0.078 | 0.000 | 0.006 | 0.528 |

**Volatilidad — test** (2021-01-04 → 2026-11-02, referencia `persistence`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| xgboost_asia | 1465 | 0.2864 | 0.456 | 0.458 | 0.671 | 0.000 |
| xgboost | 1465 | 0.2904 | 0.440 | 0.443 | 0.666 | 0.000 |
| har | 1465 | 0.2992 | 0.406 | 0.409 | 0.634 | 0.000 |
| persistence | 1465 | 0.3883 | 0.000 | 0.005 | 0.502 | - |
| hist_mean | 1465 | 0.3892 | -0.005 | 0.000 | -0.197 | 0.978 |

**Caída fuerte (R < -5%) — validation** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logit_vol | 2769 | 6.8% | 0.2503 | 0.0639 | 0.549 | [0.438, 0.644] | 0.013 | -0.0003 | 0.950 |
| hist_mean | 2769 | 6.8% | 0.2505 | 0.0636 | 0.418 | [0.258, 0.578] | 0.015 | 0.0000 | - |
| xgboost_asia | 2769 | 6.8% | 0.2835 | 0.0695 | 0.420 | [0.329, 0.527] | 0.051 | 0.0330 | 0.005 |
| xgboost | 2769 | 6.8% | 0.2853 | 0.0696 | 0.409 | [0.326, 0.516] | 0.053 | 0.0347 | 0.005 |

**Caída fuerte (R < -5%) — test** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logit_vol | 1465 | 8.9% | 0.2896 | 0.0794 | 0.697 | [0.578, 0.804] | 0.013 | -0.0114 | 0.050 |
| xgboost_asia | 1465 | 8.9% | 0.2941 | 0.0807 | 0.642 | [0.513, 0.776] | 0.017 | -0.0069 | 0.682 |
| xgboost | 1465 | 8.9% | 0.2963 | 0.0814 | 0.639 | [0.507, 0.776] | 0.020 | -0.0047 | 0.799 |
| hist_mean | 1465 | 8.9% | 0.3010 | 0.0811 | 0.363 | [0.227, 0.489] | 0.007 | 0.0000 | - |

**Rango del 80 % — validation**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 2769 | 82.9% | 8.6% | 8.5% | 9.7% | 0.01476 | - | - |
| vol_scaled | 2769 | 78.8% | 8.0% | 13.3% | 9.7% | 0.01383 | -6.32 | 0.033 |

**Rango del 80 % — test**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 1465 | 78.0% | 10.7% | 11.3% | 9.6% | 0.01475 | - | - |
| vol_scaled | 1465 | 78.8% | 8.0% | 13.2% | 10.2% | 0.01372 | -6.97 | 0.012 |

![Volatilidad h=20](../reports/figures/risk_vol_h20.png)

## Horizonte 60 sesiones

**Volatilidad — validation** (2010-01-04 → 2020-12-31, referencia `hist_mean`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| har | 2769 | 0.4074 | 0.175 | 0.175 | 0.472 | 0.230 |
| har_long | 2769 | 0.4196 | 0.125 | 0.125 | 0.413 | 0.384 |
| xgboost | 2769 | 0.4353 | 0.058 | 0.058 | 0.286 | 0.569 |
| xgboost_asia | 2769 | 0.4356 | 0.057 | 0.057 | 0.278 | 0.564 |
| hist_mean | 2769 | 0.4485 | 0.000 | 0.000 | -0.110 | - |
| persistence | 2769 | 0.5356 | -0.426 | -0.426 | 0.391 | 0.031 |

**Volatilidad — test** (2021-01-04 → 2026-09-04, referencia `hist_mean`; objetivo log-volatilidad)

| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |
|---|---:|---:|---:|---:|---:|---:|
| har | 1425 | 0.2836 | 0.269 | 0.269 | 0.521 | 0.130 |
| har_long | 1425 | 0.3093 | 0.131 | 0.131 | 0.402 | 0.443 |
| xgboost_asia | 1425 | 0.3104 | 0.125 | 0.125 | 0.454 | 0.483 |
| xgboost | 1425 | 0.3147 | 0.101 | 0.101 | 0.437 | 0.576 |
| hist_mean | 1425 | 0.3318 | 0.000 | 0.000 | -0.398 | - |
| persistence | 1425 | 0.3771 | -0.291 | -0.291 | 0.465 | 0.361 |

**Caída fuerte (R < -10%) — validation** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_mean | 2769 | 3.9% | 0.1723 | 0.0385 | 0.316 | [0.033, 0.727] | 0.021 | 0.0000 | - |
| logit_vol | 2769 | 3.9% | 0.1799 | 0.0393 | 0.265 | [0.071, 0.573] | 0.012 | 0.0076 | 0.382 |
| xgboost_asia | 2769 | 3.9% | 0.2016 | 0.0410 | 0.320 | [0.127, 0.606] | 0.017 | 0.0293 | 0.290 |
| xgboost | 2769 | 3.9% | 0.2023 | 0.0412 | 0.322 | [0.126, 0.610] | 0.017 | 0.0300 | 0.284 |

**Caída fuerte (R < -10%) — test** (referencia `hist_mean`)

| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logit_vol | 1425 | 3.5% | 0.1530 | 0.0342 | 0.701 | [0.432, 0.843] | 0.018 | -0.0042 | 0.223 |
| hist_mean | 1425 | 3.5% | 0.1572 | 0.0343 | 0.355 | [0.138, 0.702] | 0.021 | 0.0000 | - |
| xgboost | 1425 | 3.5% | 0.2039 | 0.0443 | 0.232 | [0.087, 0.552] | 0.049 | 0.0467 | 0.008 |
| xgboost_asia | 1425 | 3.5% | 0.2045 | 0.0442 | 0.233 | [0.087, 0.550] | 0.049 | 0.0473 | 0.009 |

**Rango del 80 % — validation**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 2769 | 81.7% | 7.3% | 11.1% | 16.4% | 0.02350 | - | - |
| vol_scaled | 2769 | 78.1% | 7.3% | 14.6% | 16.9% | 0.02311 | -1.65 | 0.685 |

**Rango del 80 % — test**

| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| uncond | 1425 | 79.1% | 8.7% | 12.2% | 16.1% | 0.02263 | - | - |
| vol_scaled | 1425 | 80.9% | 5.8% | 13.3% | 17.6% | 0.02267 | 0.18 | 0.968 |

![Volatilidad h=60](../reports/figures/risk_vol_h60.png)

## Notas

- \* Volatilidad a 60 sesiones: `har_long` adoptado por Ronda 8, regla preregistrada (docs/ROUND8_REPORT.md); autorizada el 2026-12-03. La regla del bloque A habría elegido `hist_mean`.
- La volatilidad realizada a 1 sesión es |r|·√252: muy ruidosa; su R² es necesariamente bajo.
- Una caída fuerte es un suceso poco frecuente: el log loss y el Brier están dominados por la tasa base; el AUC (con su IC por bloques) indica la capacidad de ordenar los días de mayor riesgo.
- La cobertura del rango se evalúa con observaciones solapadas: con h = 60 hay pocas ventanas independientes en el test.
