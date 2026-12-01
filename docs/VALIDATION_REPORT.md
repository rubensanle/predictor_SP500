# VALIDATION_REPORT

> Generado automáticamente por `python -m scripts.run_experiments --stage report` el 2026-12-01T22:28:43Z a partir de `data/processed/backtest/oos_predictions.parquet`. Las cifras son resultados reales fuera de muestra; no editar a mano.

## 1. Diseño

- Entrenamiento: ventana expansiva desde 1991-01-01, reentrenamiento anual (1 de enero).
- Ventana de ajuste de hiperparámetros (OOS): 2000-01-01 → 2009-12-31.
- Ventana de validación / selección (OOS): 2010-01-01 → 2020-12-31.
- Test final (OOS, no usado en decisiones): 2021-01-01 → última sesión con objetivo vencido.
- Purgado de h sesiones + embargo de 5 sesiones entre entrenamiento y test.
- Prohibida la división aleatoria: pliegues por año natural, ventana de entrenamiento expansiva.
- Purgado: una fila t entra en el entrenamiento de un pliegue solo si t + h + embargo < primera sesión del test, de modo que su objetivo era conocido y no se solapa con el periodo evaluado (`src/validation/splits.py`, comprobado en `tests/test_validation.py`).
- Escalado e imputación (modelos lineales) ajustados dentro de cada ventana de entrenamiento.
- Selección de variables/fuentes: solo con la ventana de validación (ablación por familias).
- Hiperparámetros: solo con la ventana de ajuste. El test final no se usa en ninguna decisión.
- Calibración: el calibrador del año Y se ajusta con predicciones OOS cuyo objetivo venció antes del 1 de enero de Y.

## 2. Pliegues

| Pliegue (año test) | N train h=1 | N train h=5 | N train h=20 | N train h=60 | Fin de train (h=1) |
|---|---:|---:|---:|---:|---|
| 2000 | 2269 | 2265 | 2250 | 2210 | 1999-12-22 |
| 2001 | 2521 | 2517 | 2502 | 2462 | 2000-12-20 |
| 2002 | 2769 | 2765 | 2750 | 2710 | 2001-12-20 |
| 2003 | 3021 | 3017 | 3002 | 2962 | 2002-12-20 |
| 2004 | 3273 | 3269 | 3254 | 3214 | 2003-12-22 |
| 2005 | 3525 | 3521 | 3506 | 3466 | 2004-12-22 |
| 2006 | 3777 | 3773 | 3758 | 3718 | 2005-12-21 |
| 2007 | 4028 | 4024 | 4009 | 3969 | 2006-12-20 |
| 2008 | 4279 | 4275 | 4260 | 4220 | 2007-12-20 |
| 2009 | 4532 | 4528 | 4513 | 4473 | 2008-12-22 |
| 2010 | 4784 | 4780 | 4765 | 4725 | 2009-12-22 |
| 2011 | 5036 | 5032 | 5017 | 4977 | 2010-12-22 |
| 2012 | 5288 | 5284 | 5269 | 5229 | 2011-12-21 |
| 2013 | 5538 | 5534 | 5519 | 5479 | 2012-12-20 |
| 2014 | 5790 | 5786 | 5771 | 5731 | 2013-12-20 |
| 2015 | 6042 | 6038 | 6023 | 5983 | 2014-12-22 |
| 2016 | 6294 | 6290 | 6275 | 6235 | 2015-12-22 |
| 2017 | 6546 | 6542 | 6527 | 6487 | 2016-12-21 |
| 2018 | 6797 | 6793 | 6778 | 6738 | 2017-12-20 |
| 2019 | 7048 | 7044 | 7029 | 6989 | 2018-12-20 |
| 2020 | 7300 | 7296 | 7281 | 7241 | 2019-12-20 |
| 2021 | 7553 | 7549 | 7534 | 7494 | 2020-12-22 |
| 2022 | 7805 | 7801 | 7786 | 7746 | 2021-12-22 |
| 2023 | 8056 | 8052 | 8037 | 7997 | 2022-12-21 |
| 2024 | 8306 | 8302 | 8287 | 8247 | 2023-12-20 |
| 2025 | 8558 | 8554 | 8539 | 8499 | 2024-12-20 |
| 2026 | 8808 | 8804 | 8789 | 8749 | 2025-12-22 |

## 3. Ajuste de hiperparámetros (ventana 2000-2009)

Métrica: {'clf': 'log_loss (probabilidad sin calibrar)', 'reg': 'MSE'}. Conjunto de variables: `extended` (68 variables). Tiempo: 445.4 s.

| Clave (tarea|modelo|h) | Mejores parámetros | Pérdida |
|---|---|---:|
| clf|logistic|1 | {'C': 0.0001} | 0.693875 |
| clf|xgboost|1 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 20} | 0.693224 |
| clf|lightgbm|1 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 100} | 0.692940 |
| reg|linear|1 | {'alpha': 100000.0} | 0.000196 |
| reg|xgboost|1 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 100} | 0.000196 |
| reg|lightgbm|1 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 100} | 0.000196 |
| clf|logistic|5 | {'C': 0.0001} | 0.701156 |
| clf|xgboost|5 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 100} | 0.702355 |
| clf|lightgbm|5 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 100} | 0.702676 |
| reg|linear|5 | {'alpha': 100000.0} | 0.000780 |
| reg|xgboost|5 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 100} | 0.000795 |
| reg|lightgbm|5 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 400} | 0.000787 |
| clf|logistic|20 | {'C': 0.0001} | 0.717942 |
| clf|xgboost|20 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 100} | 0.722854 |
| clf|lightgbm|20 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 400} | 0.725907 |
| reg|linear|20 | {'alpha': 100000.0} | 0.002876 |
| reg|xgboost|20 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 100} | 0.002995 |
| reg|lightgbm|20 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 400} | 0.002955 |
| clf|logistic|60 | {'C': 0.0001} | 0.807548 |
| clf|xgboost|60 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 100} | 0.817088 |
| clf|lightgbm|60 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 400} | 0.841429 |
| reg|linear|60 | {'alpha': 100000.0} | 0.008972 |
| reg|xgboost|60 | {'max_depth': 1, 'n_estimators': 50, 'min_child_weight': 100} | 0.010831 |
| reg|lightgbm|60 | {'num_leaves': 2, 'n_estimators': 50, 'min_child_samples': 400} | 0.009403 |

## 4. Ablación de fuentes / familias de variables (ventana 2010-2020)

Conjuntos disponibles: {'core': True, 'extended': True, 'extended_epu': True, 'extended_fomc': True, 'extended_macro': True, 'core_macro': True, 'core_positioning': True, 'core_macro_positioning': True}. Nº de variables: {'core': 50, 'extended': 68, 'extended_epu': 71, 'extended_fomc': 70, 'extended_macro': 79, 'core_macro': 61, 'core_positioning': 55, 'core_macro_positioning': 66}.

| Tarea|modelo|h | core | extended | extended_epu | extended_fomc | extended_macro | core_macro | core_positioning | core_macro_positioning | Elegido |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| clf|lightgbm|1 | 0.688532 | 0.688041 | 0.688176 | 0.688047 | 0.688117 | 0.688779 | 0.688573 | 0.688603 | core |
| clf|lightgbm|5 | 0.673954 | 0.673658 | 0.673266 | 0.673589 | 0.672947 | 0.673215 | 0.672749 | 0.672874 | core |
| clf|lightgbm|20 | 0.637778 | 0.638809 | 0.638787 | 0.638520 | 0.641197 | 0.641583 | 0.635026 | 0.636519 | core_positioning |
| clf|lightgbm|60 | 0.582996 | 0.588035 | 0.588744 | 0.589914 | 0.595518 | 0.596229 | 0.578661 | 0.584966 | core_positioning |
| clf|logistic|1 | 0.688702 | 0.689023 | 0.689064 | 0.688893 | 0.697581 | 0.697330 | 0.688629 | 0.697363 | core |
| clf|logistic|5 | 0.673727 | 0.673816 | 0.673637 | 0.673584 | 0.676006 | 0.675854 | 0.673848 | 0.676004 | core |
| clf|logistic|20 | 0.639281 | 0.639152 | 0.637813 | 0.639388 | 0.634783 | 0.636079 | 0.639443 | 0.636385 | extended_macro |
| clf|logistic|60 | 0.587482 | 0.589015 | 0.586941 | 0.588841 | 0.575530 | 0.575444 | 0.589251 | 0.577530 | core_macro |
| clf|xgboost|1 | 0.688561 | 0.688204 | 0.688225 | 0.688191 | 0.688273 | 0.688495 | 0.688537 | 0.688591 | core |
| clf|xgboost|5 | 0.673786 | 0.673727 | 0.673114 | 0.673367 | 0.673294 | 0.673323 | 0.672232 | 0.672792 | core |
| clf|xgboost|20 | 0.638314 | 0.639717 | 0.639199 | 0.639258 | 0.643424 | 0.641651 | 0.633995 | 0.638120 | core_positioning |
| clf|xgboost|60 | 0.581952 | 0.589667 | 0.588749 | 0.589375 | 0.594382 | 0.590297 | 0.578925 | 0.583519 | core_positioning |
| reg|lightgbm|1 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | core |
| reg|lightgbm|5 | 0.000505 | 0.000506 | 0.000506 | 0.000506 | 0.000506 | 0.000504 | 0.000504 | 0.000504 | core |
| reg|lightgbm|20 | 0.001778 | 0.001782 | 0.001781 | 0.001779 | 0.001782 | 0.001779 | 0.001779 | 0.001784 | core |
| reg|lightgbm|60 | 0.004169 | 0.004353 | 0.004332 | 0.004361 | 0.004416 | 0.004344 | 0.004274 | 0.004418 | core |
| reg|linear|1 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | core |
| reg|linear|5 | 0.000504 | 0.000504 | 0.000504 | 0.000504 | 0.000507 | 0.000507 | 0.000504 | 0.000506 | core |
| reg|linear|20 | 0.001771 | 0.001775 | 0.001772 | 0.001775 | 0.001764 | 0.001761 | 0.001771 | 0.001760 | core_macro_positioning |
| reg|linear|60 | 0.004295 | 0.004346 | 0.004316 | 0.004347 | 0.004102 | 0.004059 | 0.004298 | 0.004063 | core_macro |
| reg|xgboost|1 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | 0.000121 | core |
| reg|xgboost|5 | 0.000503 | 0.000505 | 0.000508 | 0.000504 | 0.000504 | 0.000503 | 0.000503 | 0.000502 | core |
| reg|xgboost|20 | 0.001765 | 0.001781 | 0.001781 | 0.001783 | 0.001773 | 0.001766 | 0.001769 | 0.001772 | core |
| reg|xgboost|60 | 0.004254 | 0.004463 | 0.004426 | 0.004470 | 0.004419 | 0.004356 | 0.004347 | 0.004404 | core |

## 5. Calibración (ventana de validación, log loss / ECE)

| h | Modelo | sin calibrar | sigmoide | isotónica |
|---:|---|---|---|---|
| 1 | logistic | 0.6887 / 0.013 | 0.6889 / 0.017 | 0.6889 / 0.014 |
| 1 | xgboost | 0.6886 / 0.015 | 0.6889 / 0.019 | 0.6887 / 0.018 |
| 1 | lightgbm | 0.6885 / 0.014 | 0.6888 / 0.018 | 0.6886 / 0.019 |
| 5 | logistic | 0.6737 / 0.043 | 0.6773 / 0.066 | 0.6777 / 0.066 |
| 5 | xgboost | 0.6738 / 0.043 | 0.6774 / 0.066 | 0.6774 / 0.064 |
| 5 | lightgbm | 0.6740 / 0.040 | 0.6769 / 0.066 | 0.6774 / 0.065 |
| 20 | logistic | 0.6348 / 0.049 | 0.7025 / 0.116 | 0.6831 / 0.086 |
| 20 | xgboost | 0.6340 / 0.041 | 0.6466 / 0.092 | 0.6402 / 0.071 |
| 20 | lightgbm | 0.6350 / 0.043 | 0.6472 / 0.095 | 0.6405 / 0.076 |
| 60 | logistic | 0.5754 / 0.118 | 0.6816 / 0.181 | 0.5988 / 0.139 |
| 60 | xgboost | 0.5789 / 0.071 | 0.6163 / 0.162 | 0.6059 / 0.140 |
| 60 | lightgbm | 0.5787 / 0.071 | 0.6142 / 0.160 | 0.6088 / 0.147 |

## 6. Selección final (solo validación)

| h | Clasificación | Calibración | Regresión |
|---:|---|---|---|
| 1 | `logistic` | none | `linear` |
| 5 | `hist_mean` | none | `linear` |
| 20 | `logistic` | none | `linear` |
| 60 | `hist_mean` | none | `linear` |

## 7. Controles anti-fuga

- `tests/test_leakage.py`: recalcular las variables truncando el futuro produce valores idénticos.
- `tests/test_validation.py`: ningún objetivo de entrenamiento se solapa con el test; folds disjuntos.
- `tests/test_leakage.py`: la media histórica en t solo usa objetivos vencidos en t; las variables macro solo se usan desde la sesión siguiente a su primera publicación.
- `tests/test_calibration_evaluation.py`: el calibrador de cada año solo ve predicciones con objetivo vencido (alterar el futuro no cambia la calibración del pasado).
