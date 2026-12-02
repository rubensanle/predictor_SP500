# ROUND5_REPORT — Resultados de la ronda 5 (5, 20 y 60 sesiones)

Documento generado automáticamente (2026-12-02T14:09:07Z) por `python -m scripts.run_experiments --stage r5_evaluate`. No editar a mano. Plan y regla de decisión: `ROUND5_PREREGISTRATION.md`.

**Regla:** Un finalista sustituye a la producción si (1) mejora al mejor baseline en SU ventana de decisión, (2) p DM ajustado por Holm entre finalistas < 0.1 y (3) no empeora a la producción actual en 2010-2020.

Δ = cambio relativo de la pérdida frente al mejor baseline de la ventana (negativo = mejor). Pérdida: log loss en dirección y MSE en retorno. p = Diebold-Mariano con varianza HAC; p Holm = ajustado entre los finalistas del horizonte.

## Horizonte de 5 sesiones

### Dirección: P(subida)

Producción actual: `hist_mean`. Seleccionado por la regla: **ninguno (se mantiene la producción)**.

| Finalista | Prot. | Ventana de decisión | n indep. | Mejor baseline | Δ decisión | p | p Holm | Δ vs producción 2010-2020 | Δ test (p) | ¿Adopta? |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Calendario de la ventana futura (`r5_calendar`) | L | 1990-2020 | 1562 | `r5_logistic_long` | -0.20 % | 0.183 | 1.000 | +0.05 % | +0.30 % (0.311) | No |
| Mezcla bayesiana online de expertos (`r5_mix`) | S | 2010-2020 | 553 | `hist_mean` | -0.05 % | 0.853 | 1.000 | -0.05 % | +0.05 % (0.276) | No |
| LightGBM historia larga (Optuna) (`r5_long_gbm`) | L | 1990-2020 | 1562 | `r5_logistic_long` | +0.02 % | 0.839 | 1.000 | +0.01 % | +0.07 % (0.724) | No |
| Estructural (unión de las anteriores) (`r5_struct`) | L | 1990-2020 | 1562 | `r5_logistic_long` | +0.04 % | 0.792 | 1.000 | +0.26 % | +0.17 % (0.613) | No |
| Tasa base por régimen (tendencia × volatilidad) (`r5_regime_rate`) | L | 1990-2020 | 1562 | `r5_logistic_long` | +0.04 % | 0.772 | 1.000 | +0.30 % | +0.17 % (0.603) | No |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) (`r5_valuation`) | L | 1990-2020 | 1562 | `r5_logistic_long` | +0.07 % | 0.640 | 1.000 | +0.29 % | +0.18 % (0.608) | No |
| Logística volatilidad + tendencia (`r5_voltrend`) | L | 1990-2020 | 1562 | `r5_logistic_long` | +0.09 % | 0.628 | 1.000 | -0.00 % | +0.14 % (0.712) | No |
| Expertos por régimen de volatilidad (`r5_regime_experts`) | L | 1990-2020 | 1562 | `r5_logistic_long` | +0.14 % | 0.379 | 1.000 | +0.51 % | +0.14 % (0.686) | No |
| Media de la batería de 5-9 modelos (Optuna) (`r5_zoo`) | S | 2010-2020 | 553 | `hist_mean` | +1.08 % | < 0.001 | < 0.001 | +1.08 % | +0.20 % (0.406) | No |

Fiabilidad de las probabilidades de cada finalista en su ventana de decisión (Brier = fiabilidad − resolución + incertidumbre; pendiente de calibración < 1 = sobreconfianza):

| Finalista | Calibración elegida | Log loss | Brier | Resolución | Fiabilidad | ECE [IC95] | Pendiente | AUC [IC95] | Desv. típ. de P | Acierto / F1 / MCC (umbral tasa base) |
|---|---|---:|---:|---:|---:|---|---:|---|---:|---|
| `r5_calendar` | none | 0.6809 | 0.2439 | 0.0000 | 0.0005 | 0.023 [0.007-0.041] | 1.22 | 0.535 [0.514-0.555] | 0.025 | 50.9 % / 0.49 / 0.055 |
| `r5_mix` | none | 0.6723 | 0.2396 | 0.0007 | 0.0022 | 0.046 [0.012-0.081] | 0.84 | 0.532 [0.492-0.579] | 0.030 | 50.2 % / 0.51 / 0.049 |
| `r5_long_gbm` | none | 0.6824 | 0.2446 | 0.0002 | 0.0002 | 0.014 [0.002-0.034] | 0.46 | 0.510 [0.487-0.527] | 0.020 | 52.0 % / 0.58 / 0.020 |
| `r5_struct` | none | 0.6825 | 0.2447 | 0.0000 | 0.0004 | 0.019 [0.002-0.038] | 3.18 | 0.513 [0.492-0.533] | 0.004 | 51.0 % / 0.53 / 0.030 |
| `r5_regime_rate` | none | 0.6825 | 0.2447 | 0.0000 | 0.0003 | 0.017 [0.003-0.036] | 0.56 | 0.503 [0.475-0.523] | 0.005 | 53.4 % / 0.62 / 0.023 |
| `r5_valuation` | none | 0.6827 | 0.2448 | 0.0000 | 0.0004 | 0.019 [0.002-0.038] | -0.80 | 0.495 [0.470-0.517] | 0.003 | 48.1 % / 0.46 / -0.004 |
| `r5_voltrend` | none | 0.6828 | 0.2449 | 0.0002 | 0.0007 | 0.013 [0.005-0.033] | 0.28 | 0.512 [0.490-0.537] | 0.028 | 54.3 % / 0.64 / 0.026 |
| `r5_regime_experts` | none | 0.6832 | 0.2450 | 0.0000 | 0.0003 | 0.017 [0.003-0.036] | -0.29 | 0.495 [0.470-0.515] | 0.015 | 49.1 % / 0.52 / -0.017 |
| `r5_zoo` | sigmoid | 0.6799 | 0.2434 | 0.0001 | 0.0043 | 0.064 [0.032-0.095] | -1.24 | 0.472 [0.424-0.506] | 0.018 | 41.7 % / 0.21 / -0.008 |

Transparencia — Holm sobre los 54 candidatos de las cinco rondas en 2010-2020 (referencia `hist_mean`): `r5_mix` Δ -0.05 %, p Holm global 1.000; `r5_voltrend` Δ -0.00 %, p Holm global 1.000; `r5_long_gbm` Δ +0.01 %, p Holm global 1.000; `r5_calendar` Δ +0.05 %, p Holm global 1.000.

### Retorno esperado

Producción actual: `linear`. Seleccionado por la regla: **ninguno (se mantiene la producción)**.

| Finalista | Prot. | Ventana de decisión | n indep. | Mejor baseline | Δ decisión | p | p Holm | Δ vs producción 2010-2020 | Δ test (p) | ¿Adopta? |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Calendario de la ventana futura (`r5_calendar`) | L | 1990-2020 | 1562 | `r5_hist_mean_long` | -0.37 % | 0.092 | 0.739 | -0.46 % | +0.22 % (0.697) | No |
| Mezcla bayesiana online de expertos (`r5_mix`) | S | 2010-2020 | 553 | `r5_logistic_rich` | -0.13 % | 0.398 | 1.000 | -0.15 % | -0.18 % (0.742) | No |
| LightGBM historia larga (Optuna) (`r5_long_gbm`) | L | 1990-2020 | 1562 | `r5_hist_mean_long` | -0.09 % | 0.798 | 1.000 | -1.05 % | -0.82 % (0.204) | No |
| Estructural (unión de las anteriores) (`r5_struct`) | L | 1990-2020 | 1562 | `r5_hist_mean_long` | -0.02 % | 0.945 | 1.000 | -0.32 % | +0.65 % (0.298) | No |
| Tasa base por régimen (tendencia × volatilidad) (`r5_regime_rate`) | L | 1990-2020 | 1562 | `r5_hist_mean_long` | +0.00 % | 0.889 | 1.000 | +0.07 % | +0.01 % (0.918) | No |
| Media de la batería de 5-9 modelos (Optuna) (`r5_zoo`) | S | 2010-2020 | 553 | `r5_logistic_rich` | +0.02 % | 0.861 | 1.000 | +0.00 % | +0.23 % (0.015) | No |
| Logística volatilidad + tendencia (`r5_voltrend`) | L | 1990-2020 | 1562 | `r5_hist_mean_long` | +0.13 % | 0.818 | 1.000 | -0.37 % | -0.36 % (0.469) | No |
| Expertos por régimen de volatilidad (`r5_regime_experts`) | L | 1990-2020 | 1562 | `r5_hist_mean_long` | +0.22 % | 0.309 | 1.000 | -0.05 % | +0.22 % (0.295) | No |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) (`r5_valuation`) | L | 1990-2020 | 1562 | `r5_hist_mean_long` | +0.30 % | 0.026 | 0.238 | +0.27 % | +0.63 % (0.067) | No |

Transparencia — Holm sobre los 22 candidatos de las cinco rondas en 2010-2020 (referencia `linear`): `r5_long_gbm` Δ -1.05 %, p Holm global 0.175; `r5_calendar` Δ -0.46 %, p Holm global 1.000; `r5_voltrend` Δ -0.37 %, p Holm global 1.000; `r5_struct` Δ -0.32 %, p Holm global 1.000.

### Todos los candidatos en la ventana común (diagnóstico frente a la frecuencia/media histórica)

Dirección: Δ log loss con la calibración elegida en la ventana de ajuste y, entre paréntesis, sin calibrar. Retorno: Δ MSE.

| Modelo | Calibración | Dirección Δ 2010-2020 | AUC 2010-2020 | Dirección Δ test | AUC test | Retorno Δ 2010-2020 | Retorno Δ test |
|---|---|---:|---:|---:|---:|---:|---:|
| XGBoost | none | -0.34 % (-0.34 %) | 0.545 | +1.34 % (+1.34 %) | 0.504 | — | — |
| Mezcla bayesiana online de expertos | none | -0.05 % (-0.05 %) | 0.532 | +0.05 % (+0.05 %) | 0.460 | -0.19 % | -0.42 % |
| Logística volatilidad + tendencia | none | -0.00 % (-0.00 %) | 0.530 | +0.05 % (+0.05 %) | 0.516 | -0.41 % | -0.31 % |
| Extra Trees | none | +0.00 % (+0.00 %) | 0.511 | +0.06 % (+0.06 %) | 0.478 | -0.07 % | -0.04 % |
| LightGBM historia larga (Optuna) | none | +0.01 % (+0.01 %) | 0.523 | -0.03 % (-0.03 %) | 0.514 | -1.09 % | -0.78 % |
| LightGBM | none | +0.02 % (+0.02 %) | 0.513 | +0.01 % (+0.01 %) | 0.438 | -0.04 % | +0.00 % |
| Random Forest | none | +0.02 % (+0.02 %) | 0.513 | -0.01 % (-0.01 %) | 0.489 | — | — |
| GAM (splines) | none | +0.03 % (+0.03 %) | 0.510 | +0.03 % (+0.03 %) | 0.462 | -0.04 % | -0.00 % |
| Calendario de la ventana futura | none | +0.05 % (+0.05 %) | 0.539 | +0.21 % (+0.21 %) | 0.494 | -0.49 % | +0.26 % |
| Logística L1 / ElasticNet | none | +0.06 % (+0.06 %) | 0.513 | +0.02 % (+0.02 %) | 0.438 | -0.04 % | +0.00 % |
| Red neuronal MLP | none | +0.19 % (+0.19 %) | 0.504 | +0.06 % (+0.06 %) | 0.437 | — | — |
| Estructural (unión de las anteriores) | none | +0.26 % (+0.26 %) | 0.520 | +0.07 % (+0.07 %) | 0.488 | -0.35 % | +0.70 % |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) | none | +0.29 % (+0.29 %) | 0.511 | +0.08 % (+0.08 %) | 0.446 | +0.23 % | +0.68 % |
| Tasa base por régimen (tendencia × volatilidad) | none | +0.30 % (+0.30 %) | 0.463 | +0.07 % (+0.07 %) | 0.468 | +0.03 % | +0.05 % |
| Expertos por régimen de volatilidad | none | +0.51 % (+0.51 %) | 0.465 | +0.05 % (+0.05 %) | 0.509 | -0.08 % | +0.27 % |
| CatBoost | sigmoid | +0.57 % (+0.03 %) | 0.492 | +0.33 % (+0.04 %) | 0.525 | +0.04 % | -0.00 % |
| GRU (secuencias de 40 días) | sigmoid | +1.05 % (+0.56 %) | 0.513 | +0.18 % (+0.27 %) | 0.497 | — | — |
| Media de la batería de 5-9 modelos (Optuna) | sigmoid | +1.08 % (-0.08 %) | 0.472 | +0.20 % (+0.05 %) | 0.482 | -0.03 % | -0.02 % |

Baselines lineales con todas las variables de su protocolo frente a la frecuencia/media histórica (informativo, no elegibles): clf `r5_logistic_long` decisión -0.05 % (p 0.718), test -0.18 %; clf `r5_logistic_rich` decisión +0.02 % (p 0.708), test +0.02 %; reg `r5_logistic_long` decisión +0.47 % (p 0.580), test +0.06 %; reg `r5_logistic_rich` decisión -0.05 % (p 0.756), test -0.24 %.

## Horizonte de 20 sesiones

### Dirección: P(subida)

Producción actual: `logistic`. Seleccionado por la regla: **ninguno (se mantiene la producción)**.

| Finalista | Prot. | Ventana de decisión | n indep. | Mejor baseline | Δ decisión | p | p Holm | Δ vs producción 2010-2020 | Δ test (p) | ¿Adopta? |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Calendario de la ventana futura (`r5_calendar`) | L | 1990-2020 | 390 | `r5_logistic_long` | -0.18 % | 0.617 | 1.000 | +0.42 % | +1.45 % (0.041) | No |
| Tasa base por régimen (tendencia × volatilidad) (`r5_regime_rate`) | L | 1990-2020 | 390 | `r5_logistic_long` | +0.01 % | 0.947 | 1.000 | +1.00 % | +0.15 % (0.712) | No |
| Estructural (unión de las anteriores) (`r5_struct`) | L | 1990-2020 | 390 | `r5_logistic_long` | +0.05 % | 0.791 | 1.000 | +1.05 % | +0.35 % (0.415) | No |
| LightGBM historia larga (Optuna) (`r5_long_gbm`) | L | 1990-2020 | 390 | `r5_logistic_long` | +0.17 % | 0.612 | 1.000 | -0.35 % | +0.45 % (0.402) | No |
| Logística volatilidad + tendencia (`r5_voltrend`) | L | 1990-2020 | 390 | `r5_logistic_long` | +0.18 % | 0.492 | 1.000 | +0.45 % | -0.52 % (0.404) | No |
| Expertos por régimen de volatilidad (`r5_regime_experts`) | L | 1990-2020 | 390 | `r5_logistic_long` | +0.34 % | 0.095 | 0.665 | +1.28 % | +0.42 % (0.295) | No |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) (`r5_valuation`) | L | 1990-2020 | 390 | `r5_logistic_long` | +0.83 % | 0.056 | 0.502 | +1.90 % | +0.61 % (0.260) | No |
| Media de la batería de 5-9 modelos (Optuna) (`r5_zoo`) | S | 2010-2020 | 138 | `logistic` | +1.68 % | 0.348 | 1.000 | +1.68 % | +1.64 % (0.435) | No |
| Mezcla bayesiana online de expertos (`r5_mix`) | S | 2010-2020 | 138 | `logistic` | +3.79 % | 0.070 | 0.559 | +3.79 % | +1.04 % (0.371) | No |

Fiabilidad de las probabilidades de cada finalista en su ventana de decisión (Brier = fiabilidad − resolución + incertidumbre; pendiente de calibración < 1 = sobreconfianza):

| Finalista | Calibración elegida | Log loss | Brier | Resolución | Fiabilidad | ECE [IC95] | Pendiente | AUC [IC95] | Desv. típ. de P | Acierto / F1 / MCC (umbral tasa base) |
|---|---|---:|---:|---:|---:|---|---:|---|---:|---|
| `r5_calendar` | none | 0.6595 | 0.2334 | 0.0006 | 0.0014 | 0.037 [0.008-0.081] | 0.79 | 0.534 [0.496-0.572] | 0.034 | 51.5 % / 0.56 / 0.051 |
| `r5_regime_rate` | none | 0.6607 | 0.2339 | 0.0000 | 0.0012 | 0.035 [0.010-0.079] | -0.55 | 0.493 [0.444-0.527] | 0.008 | 52.4 % / 0.63 / -0.040 |
| `r5_struct` | none | 0.6610 | 0.2341 | 0.0000 | 0.0013 | 0.037 [0.010-0.080] | -1.44 | 0.493 [0.451-0.533] | 0.006 | 48.6 % / 0.53 / -0.009 |
| `r5_long_gbm` | none | 0.6618 | 0.2344 | 0.0005 | 0.0007 | 0.021 [0.006-0.061] | -0.07 | 0.509 [0.463-0.557] | 0.036 | 58.2 % / 0.70 / 0.035 |
| `r5_voltrend` | none | 0.6619 | 0.2345 | 0.0001 | 0.0016 | 0.025 [0.008-0.067] | -0.26 | 0.502 [0.462-0.544] | 0.030 | 55.4 % / 0.67 / -0.005 |
| `r5_regime_experts` | none | 0.6629 | 0.2350 | 0.0009 | 0.0030 | 0.040 [0.022-0.080] | -2.24 | 0.457 [0.410-0.497] | 0.015 | 48.3 % / 0.56 / -0.062 |
| `r5_valuation` | sigmoid | 0.6661 | 0.2366 | 0.0018 | 0.0061 | 0.074 [0.041-0.114] | 0.18 | 0.514 [0.470-0.550] | 0.023 | 36.3 % / 0.04 / -0.082 |
| `r5_zoo` | sigmoid | 0.6450 | 0.2262 | 0.0000 | 0.0090 | 0.093 [0.037-0.150] | 1.00 | 0.536 [0.470-0.620] | 0.024 | 38.0 % / 0.25 / 0.016 |
| `r5_mix` | sigmoid | 0.6585 | 0.2328 | 0.0014 | 0.0157 | 0.125 [0.061-0.180] | 0.83 | 0.513 [0.457-0.583] | 0.024 | 33.9 % / 0.07 / 0.041 |

Transparencia — Holm sobre los 54 candidatos de las cinco rondas en 2010-2020 (referencia `logistic`): `r5_long_gbm` Δ -0.35 %, p Holm global 1.000; `r5_calendar` Δ +0.42 %, p Holm global 1.000; `r5_voltrend` Δ +0.45 %, p Holm global 1.000; `r5_regime_rate` Δ +1.00 %, p Holm global 1.000.

### Retorno esperado

Producción actual: `linear`. Seleccionado por la regla: **ninguno (se mantiene la producción)**.

| Finalista | Prot. | Ventana de decisión | n indep. | Mejor baseline | Δ decisión | p | p Holm | Δ vs producción 2010-2020 | Δ test (p) | ¿Adopta? |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Calendario de la ventana futura (`r5_calendar`) | L | 1990-2020 | 390 | `r5_hist_mean_long` | -0.41 % | 0.373 | 1.000 | +0.33 % | +0.97 % (0.335) | No |
| Tasa base por régimen (tendencia × volatilidad) (`r5_regime_rate`) | L | 1990-2020 | 390 | `r5_hist_mean_long` | -0.02 % | 0.809 | 1.000 | +0.76 % | +0.05 % (0.829) | No |
| Media de la batería de 5-9 modelos (Optuna) (`r5_zoo`) | S | 2010-2020 | 138 | `linear` | +0.55 % | 0.480 | 1.000 | +0.55 % | +1.16 % (0.227) | No |
| Mezcla bayesiana online de expertos (`r5_mix`) | S | 2010-2020 | 138 | `linear` | +0.76 % | 0.422 | 1.000 | +0.76 % | +1.92 % (0.159) | No |
| Expertos por régimen de volatilidad (`r5_regime_experts`) | L | 1990-2020 | 390 | `r5_hist_mean_long` | +0.91 % | 0.162 | 1.000 | +0.30 % | +1.81 % (0.068) | No |
| Logística volatilidad + tendencia (`r5_voltrend`) | L | 1990-2020 | 390 | `r5_hist_mean_long` | +1.05 % | 0.330 | 1.000 | -0.48 % | -0.92 % (0.501) | No |
| Estructural (unión de las anteriores) (`r5_struct`) | L | 1990-2020 | 390 | `r5_hist_mean_long` | +1.14 % | 0.100 | 0.799 | +1.01 % | +2.94 % (0.064) | No |
| LightGBM historia larga (Optuna) (`r5_long_gbm`) | L | 1990-2020 | 390 | `r5_hist_mean_long` | +1.35 % | 0.270 | 1.000 | -1.51 % | +1.82 % (0.543) | No |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) (`r5_valuation`) | L | 1990-2020 | 390 | `r5_hist_mean_long` | +1.40 % | 0.006 | 0.056 | +1.90 % | +2.84 % (0.059) | No |

Transparencia — Holm sobre los 22 candidatos de las cinco rondas en 2010-2020 (referencia `linear`): `r5_long_gbm` Δ -1.51 %, p Holm global 1.000; `r5_voltrend` Δ -0.48 %, p Holm global 1.000; `r5_regime_experts` Δ +0.30 %, p Holm global 1.000; `r5_calendar` Δ +0.33 %, p Holm global 1.000.

### Todos los candidatos en la ventana común (diagnóstico frente a la frecuencia/media histórica)

Dirección: Δ log loss con la calibración elegida en la ventana de ajuste y, entre paréntesis, sin calibrar. Retorno: Δ MSE.

| Modelo | Calibración | Dirección Δ 2010-2020 | AUC 2010-2020 | Dirección Δ test | AUC test | Retorno Δ 2010-2020 | Retorno Δ test |
|---|---|---:|---:|---:|---:|---:|---:|
| LightGBM historia larga (Optuna) | none | -0.49 % (-0.49 %) | 0.554 | +0.57 % (+0.57 %) | 0.524 | -2.15 % | +2.04 % |
| Red neuronal MLP | none | -0.01 % (-0.01 %) | 0.492 | +0.06 % (+0.06 %) | 0.370 | — | — |
| Calendario de la ventana futura | none | +0.28 % (+0.28 %) | 0.568 | +1.57 % (+1.57 %) | 0.439 | -0.33 % | +1.19 % |
| Logística volatilidad + tendencia | none | +0.31 % (+0.31 %) | 0.526 | -0.40 % (-0.40 %) | 0.549 | -1.13 % | -0.70 % |
| Tasa base por régimen (tendencia × volatilidad) | none | +0.86 % (+0.86 %) | 0.484 | +0.27 % (+0.27 %) | 0.494 | +0.09 % | +0.27 % |
| Estructural (unión de las anteriores) | none | +0.91 % (+0.91 %) | 0.509 | +0.46 % (+0.46 %) | 0.436 | +0.35 % | +3.16 % |
| Expertos por régimen de volatilidad | none | +1.14 % (+1.14 %) | 0.454 | +0.54 % (+0.54 %) | 0.460 | -0.36 % | +2.03 % |
| Random Forest | sigmoid | +1.53 % (+0.06 %) | 0.510 | +1.42 % (+0.22 %) | 0.587 | — | — |
| Media de la batería de 5-9 modelos (Optuna) | sigmoid | +1.53 % (+0.04 %) | 0.536 | +1.94 % (+0.07 %) | 0.532 | -0.11 % | -0.00 % |
| LightGBM | sigmoid | +1.55 % (+0.03 %) | 0.510 | +2.26 % (+0.08 %) | 0.577 | -0.11 % | -0.00 % |
| GAM (splines) | sigmoid | +1.55 % (+0.03 %) | 0.514 | +2.26 % (+0.08 %) | 0.586 | -0.11 % | -0.00 % |
| GRU (secuencias de 40 días) | sigmoid | +1.56 % (+0.25 %) | 0.539 | +1.69 % (-0.11 %) | 0.464 | — | — |
| CatBoost | sigmoid | +1.57 % (+0.02 %) | 0.506 | +1.87 % (+0.18 %) | 0.598 | -0.04 % | +0.02 % |
| Extra Trees | sigmoid | +1.60 % (+0.03 %) | 0.527 | +1.94 % (+0.15 %) | 0.593 | -0.17 % | -0.01 % |
| XGBoost | sigmoid | +1.61 % (+0.03 %) | 0.510 | +2.23 % (+0.08 %) | 0.533 | — | — |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) | sigmoid | +1.76 % (+0.94 %) | 0.523 | +0.73 % (+0.49 %) | 0.409 | +1.23 % | +3.07 % |
| Logística L1 / ElasticNet | sigmoid | +1.91 % (+0.09 %) | 0.510 | +2.45 % (+0.09 %) | 0.533 | -0.11 % | -0.00 % |
| Mezcla bayesiana online de expertos | sigmoid | +3.65 % (+0.10 %) | 0.513 | +1.33 % (+0.11 %) | 0.399 | +0.10 % | +0.75 % |

Baselines lineales con todas las variables de su protocolo frente a la frecuencia/media histórica (informativo, no elegibles): clf `r5_logistic_long` decisión -0.00 % (p 0.992), test -0.31 %; clf `r5_logistic_rich` decisión +5.29 % (p 0.026), test +0.27 %; reg `r5_logistic_long` decisión +0.87 % (p 0.292), test +0.07 %; reg `r5_logistic_rich` decisión -0.18 % (p 0.307), test -0.38 %.

## Horizonte de 60 sesiones

### Dirección: P(subida)

Producción actual: `hist_mean`. Seleccionado por la regla: **ninguno (se mantiene la producción)**.

| Finalista | Prot. | Ventana de decisión | n indep. | Mejor baseline | Δ decisión | p | p Holm | Δ vs producción 2010-2020 | Δ test (p) | ¿Adopta? |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Tasa base por régimen (tendencia × volatilidad) (`r5_regime_rate`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | -0.26 % | 0.587 | 1.000 | +2.75 % | -1.46 % (0.276) | No |
| Calendario de la ventana futura (`r5_calendar`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | -0.03 % | 0.942 | 1.000 | +1.71 % | +1.02 % (0.225) | No |
| LightGBM historia larga (Optuna) (`r5_long_gbm`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +0.13 % | 0.845 | 1.000 | +0.95 % | -0.93 % (0.366) | No |
| Estructural (unión de las anteriores) (`r5_struct`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +0.25 % | 0.075 | 0.447 | +2.47 % | +0.16 % (0.689) | No |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) (`r5_valuation`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +0.26 % | < 0.001 | 0.002 | +2.31 % | +0.22 % (0.165) | No |
| Expertos por régimen de volatilidad (`r5_regime_experts`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +0.69 % | 0.040 | 0.282 | +2.63 % | +1.31 % (0.172) | No |
| Logística volatilidad + tendencia (`r5_voltrend`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +0.96 % | 0.429 | 1.000 | +1.14 % | -2.75 % (0.249) | No |
| Media de la batería de 5-9 modelos (Optuna) (`r5_zoo`) | S | 2010-2020 | 46 | `hist_mean` | +1.76 % | 0.472 | 1.000 | +1.76 % | +1.76 % (0.606) | No |
| Mezcla bayesiana online de expertos (`r5_mix`) | S | 2010-2020 | 46 | `hist_mean` | +2.56 % | 0.010 | 0.078 | +2.56 % | +0.93 % (0.609) | No |

Fiabilidad de las probabilidades de cada finalista en su ventana de decisión (Brier = fiabilidad − resolución + incertidumbre; pendiente de calibración < 1 = sobreconfianza):

| Finalista | Calibración elegida | Log loss | Brier | Resolución | Fiabilidad | ECE [IC95] | Pendiente | AUC [IC95] | Desv. típ. de P | Acierto / F1 / MCC (umbral tasa base) |
|---|---|---:|---:|---:|---:|---|---:|---|---:|---|
| `r5_regime_rate` | none | 0.6210 | 0.2147 | 0.0003 | 0.0033 | 0.055 [0.015-0.110] | 0.36 | 0.513 [0.438-0.595] | 0.031 | 55.3 % / 0.66 / 0.013 |
| `r5_calendar` | none | 0.6225 | 0.2153 | 0.0000 | 0.0030 | 0.055 [0.004-0.109] | -0.13 | 0.503 [0.419-0.587] | 0.021 | 51.5 % / 0.58 / 0.063 |
| `r5_long_gbm` | shrink | 0.6235 | 0.2157 | 0.0005 | 0.0023 | 0.045 [0.006-0.101] | -2.92 | 0.414 [0.331-0.475] | 0.021 | 69.1 % / 0.81 / 0.057 |
| `r5_struct` | none | 0.6242 | 0.2161 | 0.0000 | 0.0028 | 0.053 [0.005-0.108] | -4.92 | 0.420 [0.346-0.495] | 0.012 | 47.1 % / 0.56 / -0.075 |
| `r5_valuation` | none | 0.6242 | 0.2161 | 0.0000 | 0.0029 | 0.054 [0.005-0.109] | -8.55 | 0.398 [0.321-0.466] | 0.009 | 40.4 % / 0.45 / -0.111 |
| `r5_regime_experts` | none | 0.6269 | 0.2174 | 0.0010 | 0.0048 | 0.054 [0.012-0.108] | -2.50 | 0.438 [0.365-0.506] | 0.023 | 50.3 % / 0.61 / -0.068 |
| `r5_voltrend` | none | 0.6287 | 0.2182 | 0.0026 | 0.0077 | 0.034 [0.030-0.090] | -0.28 | 0.490 [0.429-0.561] | 0.061 | 57.1 % / 0.70 / -0.038 |
| `r5_zoo` | sigmoid | 0.5831 | 0.1963 | 0.0088 | 0.0232 | 0.136 [0.082-0.215] | 7.83 | 0.698 [0.600-0.787] | 0.028 | 30.2 % / 0.15 / 0.119 |
| `r5_mix` | none | 0.5876 | 0.1985 | 0.0007 | 0.0121 | 0.105 [0.020-0.181] | -3.53 | 0.429 [0.315-0.510] | 0.018 | 25.0 % / 0.02 / -0.020 |

Transparencia — Holm sobre los 54 candidatos de las cinco rondas en 2010-2020 (referencia `hist_mean`): `r5_long_gbm` Δ +0.95 %, p Holm global 1.000; `r5_voltrend` Δ +1.14 %, p Holm global 1.000; `r5_calendar` Δ +1.71 %, p Holm global 1.000; `r5_zoo` Δ +1.76 %, p Holm global 1.000.

### Retorno esperado

Producción actual: `linear`. Seleccionado por la regla: **ninguno (se mantiene la producción)**.

| Finalista | Prot. | Ventana de decisión | n indep. | Mejor baseline | Δ decisión | p | p Holm | Δ vs producción 2010-2020 | Δ test (p) | ¿Adopta? |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Calendario de la ventana futura (`r5_calendar`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | -0.77 % | 0.518 | 1.000 | +3.41 % | +2.70 % (0.312) | No |
| Tasa base por régimen (tendencia × volatilidad) (`r5_regime_rate`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +0.20 % | 0.722 | 1.000 | +4.76 % | +0.41 % (0.787) | No |
| Logística volatilidad + tendencia (`r5_voltrend`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +2.10 % | 0.432 | 1.000 | -1.43 % | -2.16 % (0.591) | No |
| Expertos por régimen de volatilidad (`r5_regime_experts`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +2.46 % | 0.088 | 0.529 | +2.13 % | +4.86 % (0.021) | No |
| Estructural (unión de las anteriores) (`r5_struct`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +3.70 % | 0.068 | 0.474 | +5.13 % | +8.16 % (0.044) | No |
| Media de la batería de 5-9 modelos (Optuna) (`r5_zoo`) | S | 2010-2020 | 46 | `linear` | +3.87 % | 0.364 | 1.000 | +3.87 % | +2.92 % (0.017) | No |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) (`r5_valuation`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +4.51 % | 0.003 | 0.029 | +8.59 % | +8.15 % (0.107) | No |
| Mezcla bayesiana online de expertos (`r5_mix`) | S | 2010-2020 | 46 | `linear` | +4.60 % | 0.359 | 1.000 | +4.60 % | +5.10 % (0.049) | No |
| LightGBM historia larga (Optuna) (`r5_long_gbm`) | L | 1990-2020 | 130 | `r5_hist_mean_long` | +6.56 % | 0.006 | 0.051 | +8.00 % | +4.31 % (0.267) | No |

Transparencia — Holm sobre los 22 candidatos de las cinco rondas en 2010-2020 (referencia `linear`): `r5_voltrend` Δ -1.43 %, p Holm global 1.000; `r5_regime_experts` Δ +2.13 %, p Holm global 1.000; `r5_calendar` Δ +3.41 %, p Holm global 1.000; `r5_zoo` Δ +3.87 %, p Holm global 1.000.

### Todos los candidatos en la ventana común (diagnóstico frente a la frecuencia/media histórica)

Dirección: Δ log loss con la calibración elegida en la ventana de ajuste y, entre paréntesis, sin calibrar. Retorno: Δ MSE.

| Modelo | Calibración | Dirección Δ 2010-2020 | AUC 2010-2020 | Dirección Δ test | AUC test | Retorno Δ 2010-2020 | Retorno Δ test |
|---|---|---:|---:|---:|---:|---:|---:|
| LightGBM | sigmoid | +0.87 % (+0.05 %) | 0.531 | +1.72 % (+0.17 %) | 0.689 | -0.14 % | +0.25 % |
| XGBoost | sigmoid | +0.91 % (+0.05 %) | 0.531 | +1.77 % (+0.17 %) | 0.689 | — | — |
| LightGBM historia larga (Optuna) | shrink | +0.95 % (+3.62 %) | 0.464 | +0.88 % (+14.87 %) | 0.337 | +3.86 % | +5.14 % |
| Logística L1 / ElasticNet | sigmoid | +1.04 % (+0.14 %) | 0.531 | +2.02 % (+0.21 %) | 0.689 | -0.14 % | +0.25 % |
| Logística volatilidad + tendencia | none | +1.14 % (+1.14 %) | 0.481 | -0.98 % (-0.98 %) | 0.559 | -5.20 % | -1.38 % |
| GAM (splines) | sigmoid | +1.59 % (+0.93 %) | 0.599 | +3.15 % (+0.33 %) | 0.617 | -0.14 % | +0.25 % |
| Calendario de la ventana futura | none | +1.71 % (+1.71 %) | 0.565 | +2.87 % (+2.87 %) | 0.402 | -0.55 % | +3.52 % |
| Media de la batería de 5-9 modelos (Optuna) | sigmoid | +1.76 % (+1.38 %) | 0.698 | +1.76 % (+0.78 %) | 0.572 | -0.11 % | +0.62 % |
| Valoraciones (CAPE, beneficios, dividendos, curva, crédito) | none | +2.31 % (+2.31 %) | 0.457 | +2.05 % (+2.05 %) | 0.407 | +4.43 % | +9.01 % |
| Estructural (unión de las anteriores) | none | +2.47 % (+2.47 %) | 0.440 | +1.99 % (+1.99 %) | 0.474 | +1.10 % | +9.02 % |
| Mezcla bayesiana online de expertos | none | +2.56 % (+2.56 %) | 0.429 | +0.93 % (+0.93 %) | 0.484 | +0.60 % | +2.75 % |
| Expertos por régimen de volatilidad | none | +2.63 % (+2.63 %) | 0.420 | +3.16 % (+3.16 %) | 0.448 | -1.79 % | +5.70 % |
| Tasa base por régimen (tendencia × volatilidad) | none | +2.75 % (+2.75 %) | 0.429 | +0.35 % (+0.35 %) | 0.509 | +0.74 % | +1.21 % |
| CatBoost | sigmoid | +9.34 % (+0.25 %) | 0.582 | +2.83 % (+1.14 %) | 0.603 | +0.41 % | +2.37 % |
| GRU (secuencias de 40 días) | temperature | +12.94 % (+2.51 %) | 0.469 | +4.76 % (-0.18 %) | 0.440 | — | — |
| Random Forest | temperature | +13.49 % (+2.67 %) | 0.459 | +7.23 % (+2.79 %) | 0.449 | — | — |
| Red neuronal MLP | temperature | +13.57 % (+3.19 %) | 0.519 | +5.17 % (+2.05 %) | 0.424 | — | — |
| Extra Trees | temperature | +14.12 % (+4.09 %) | 0.466 | +6.65 % (+1.96 %) | 0.429 | -0.04 % | +0.27 % |

Baselines lineales con todas las variables de su protocolo frente a la frecuencia/media histórica (informativo, no elegibles): clf `r5_logistic_long` decisión +0.86 % (p 0.536), test +1.60 %; clf `r5_logistic_rich` decisión +4.25 % (p 0.121), test +2.73 %; reg `r5_logistic_long` decisión +2.81 % (p 0.278), test +3.02 %; reg `r5_logistic_rich` decisión -0.07 % (p 0.867), test -0.18 %.

## Mezcla online: pesos medios en 2010-2020

- `clf|5` (η·h = 3.0, vida media 1000): hist_mean 0.33, zoo_xgboost 0.22, r5_calendar 0.15, r5_long_gbm 0.04, r5_struct 0.03
- `reg|5` (η·h = 3.0, vida media 1000): hist_mean 0.44, r5_calendar 0.14, r5_long_gbm 0.09, r5_regime_rate 0.06, zoo_extratrees 0.03
- `clf|20` (η·h = 3.0, vida media 1000): hist_mean 0.53, r5_calendar 0.05, zoo_mlp 0.04, r5_regime_rate 0.03, r5_long_gbm 0.03
- `reg|20` (η·h = 3.0, vida media ∞): r5_calendar 0.59, r5_regime_rate 0.27, r5_valuation 0.07, hist_mean 0.04, r5_struct 0.01
- `clf|60` (η·h = 3.0, vida media ∞): r5_regime_rate 0.54, r5_calendar 0.15, r5_valuation 0.10, r5_struct 0.10, r5_regime_experts 0.09
- `reg|60` (η·h = 3.0, vida media ∞): r5_calendar 0.63, r5_regime_rate 0.17, r5_valuation 0.14, hist_mean 0.03, r5_struct 0.02

## Fiabilidad de la probabilidad publicada (producción)

Calibración por régimen en 2010-2020 y en el test (IC 95 % con tamaño efectivo n/h):

| h | Ventana | Régimen | Prob. media | Subió | IC 95 % | ¿Dentro? |
|---:|---|---|---:|---:|---|---|
| 1 | 2010-2020 | volatilidad baja | 54.2 % | 53.4 % | 51 %-56 % | sí |
| 1 | 2010-2020 | volatilidad media | 54.7 % | 56.4 % | 53 %-60 % | sí |
| 1 | 2010-2020 | volatilidad alta | 54.9 % | 56.3 % | 53 %-60 % | sí |
| 1 | 2010-2020 | tendencia alcista | 54.6 % | 54.4 % | 52 %-56 % | sí |
| 1 | 2010-2020 | tendencia bajista | 54.5 % | 58.2 % | 54 %-63 % | sí |
| 1 | test (2021+) | volatilidad baja | 55.7 % | 54.1 % | 48 %-60 % | sí |
| 1 | test (2021+) | volatilidad media | 55.5 % | 55.5 % | 52 %-59 % | sí |
| 1 | test (2021+) | volatilidad alta | 56.1 % | 50.2 % | 46 %-54 % | **no** |
| 1 | test (2021+) | tendencia alcista | 55.6 % | 54.7 % | 52 %-58 % | sí |
| 1 | test (2021+) | tendencia bajista | 56.4 % | 48.2 % | 43 %-54 % | **no** |
| 5 | 2010-2020 | volatilidad baja | 56.8 % | 56.3 % | 50 %-62 % | sí |
| 5 | 2010-2020 | volatilidad media | 56.6 % | 65.7 % | 58 %-72 % | **no** |
| 5 | 2010-2020 | volatilidad alta | 56.8 % | 63.0 % | 55 %-71 % | sí |
| 5 | 2010-2020 | tendencia alcista | 56.8 % | 60.7 % | 56 %-65 % | sí |
| 5 | 2010-2020 | tendencia bajista | 56.6 % | 62.1 % | 52 %-72 % | sí |
| 5 | test (2021+) | volatilidad baja | 57.9 % | 58.1 % | 45 %-70 % | sí |
| 5 | test (2021+) | volatilidad media | 57.9 % | 59.1 % | 51 %-67 % | sí |
| 5 | test (2021+) | volatilidad alta | 57.8 % | 57.3 % | 48 %-66 % | sí |
| 5 | test (2021+) | tendencia alcista | 57.9 % | 58.5 % | 52 %-65 % | sí |
| 5 | test (2021+) | tendencia bajista | 57.7 % | 57.2 % | 45 %-69 % | sí |
| 20 | 2010-2020 | volatilidad baja | 62.6 % | 64.1 % | 52 %-75 % | sí |
| 20 | 2010-2020 | volatilidad media | 63.4 % | 68.9 % | 54 %-81 % | sí |
| 20 | 2010-2020 | volatilidad alta | 68.7 % | 73.3 % | 57 %-85 % | sí |
| 20 | 2010-2020 | tendencia alcista | 63.9 % | 67.2 % | 58 %-75 % | sí |
| 20 | 2010-2020 | tendencia bajista | 66.4 % | 71.7 % | 51 %-86 % | sí |
| 20 | test (2021+) | volatilidad baja | 64.8 % | 62.0 % | 37 %-82 % | sí |
| 20 | test (2021+) | volatilidad media | 64.5 % | 72.4 % | 56 %-85 % | sí |
| 20 | test (2021+) | volatilidad alta | 63.8 % | 57.6 % | 39 %-74 % | sí |
| 20 | test (2021+) | tendencia alcista | 64.4 % | 67.3 % | 55 %-78 % | sí |
| 20 | test (2021+) | tendencia bajista | 63.9 % | 56.8 % | 33 %-78 % | sí |
| 60 | 2010-2020 | volatilidad baja | 67.9 % | 70.7 % | 49 %-86 % | sí |
| 60 | 2010-2020 | volatilidad media | 67.5 % | 71.8 % | 46 %-88 % | sí |
| 60 | 2010-2020 | volatilidad alta | 68.0 % | 88.6 % | 60 %-98 % | sí |
| 60 | 2010-2020 | tendencia alcista | 67.8 % | 73.1 % | 58 %-85 % | sí |
| 60 | 2010-2020 | tendencia bajista | 67.6 % | 87.7 % | 51 %-98 % | sí |
| 60 | test (2021+) | volatilidad baja | 69.8 % | 74.9 % | 31 %-95 % | sí |
| 60 | test (2021+) | volatilidad media | 69.8 % | 82.3 % | 53 %-95 % | sí |
| 60 | test (2021+) | volatilidad alta | 69.6 % | 64.0 % | 33 %-87 % | sí |
| 60 | test (2021+) | tendencia alcista | 69.8 % | 77.8 % | 55 %-91 % | sí |
| 60 | test (2021+) | tendencia bajista | 69.5 % | 61.6 % | 24 %-89 % | sí |

Rango del 80 %: cobertura del rango condicionado a la volatilidad, sin y con conformal adaptativo por régimen (ACI, γ elegido en 2000-2009):

| h | Ventana | Cobertura (sin → con ACI) | Peor régimen: desviación de 80 % (sin → con) | Pinball (sin → con) |
|---:|---|---|---|---|
| 5 | 2010-2020 | 80.4 % → 80.4 % | 1.1 % → 1.1 % | 6.983 → 7.012 (×10⁻³) |
| 5 | test (2021+) | 79.5 % → 79.9 % | 5.7 % → 3.6 % | 7.311 → 7.304 (×10⁻³) |
| 20 | 2010-2020 | 78.8 % → 80.4 % | 2.4 % → 3.6 % | 13.829 → 14.022 (×10⁻³) |
| 20 | test (2021+) | 78.8 % → 80.2 % | 7.7 % → 5.0 % | 13.721 → 14.115 (×10⁻³) |
| 60 | 2010-2020 | 78.1 % → 81.2 % | 4.0 % → 7.7 % | 23.114 → 30.432 (×10⁻³) |
| 60 | test (2021+) | 80.9 % → 81.9 % | 2.3 % → 12.3 % | 22.673 → 39.005 (×10⁻³) |
