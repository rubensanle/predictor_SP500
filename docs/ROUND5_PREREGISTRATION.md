# Ronda 5 — Plan preregistrado (5, 20 y 60 sesiones)

Fecha: 2 de diciembre de 2026. Este documento se escribe **antes** de calcular ningún resultado de validación de
la ronda 5. Fija las hipótesis, las ventanas, los finalistas y la regla de decisión. Así, probar muchos enfoques
no se convierte en buscar hasta encontrar un resultado favorable por azar.

## 1. Punto de partida

Tras cuatro rondas (unos 45 candidatos por horizonte), ningún modelo supera a la frecuencia histórica de subidas a
5, 20 y 60 sesiones tras la corrección de Holm (ver `IMPROVEMENT_EXPERIMENTS.md`). El riesgo sí es predecible.

Hay tres limitaciones estructurales:
1. **Potencia estadística.** En 2010-2020 hay unas 140 observaciones independientes a 20 sesiones y unas 46 a 60.
   La mejora mínima detectable es del 1,6 % y el 3,9 % del log loss, y las mejoras realistas rondan el 1 %.
2. **Penalización por comparaciones múltiples.** Holm sobre 45 candidatos exige p < 0,0022 al mejor.
3. **La señal, si existe, es pequeña.** Los modelos ricos con muchas variables se sobreajustan.

## 2. Exploración previa (solo datos anteriores a 1990)

La única exploración se hizo con datos de 1955-1989. Es entrenamiento y ajuste del protocolo largo y no se solapa
con ninguna ventana de decisión. Motivó tres hipótesis:
- **Efecto cambio de mes.** Incluye la última sesión del mes y las tres primeras del siguiente. En esos días el
  retorno medio diario fue de +13 pb, frente a +0,05 pb el resto. A 5 sesiones, P(subida) pasó del 52,6 % (ningún
  día de cambio de mes en la ventana) al 64,0 % (cuatro días).
- **Tendencia y volatilidad interactúan.** A 60 sesiones, P(subida) fue del 43 % con el precio bajo su media de
  200 sesiones y la volatilidad baja, y del 73 % con el precio por encima y la volatilidad alta.
- **La fracción de días alcistas recientes** se asocia con P(subida) a 20 y 60 sesiones.

## 3. Hipótesis y familias

| Id | Hipótesis | Horizonte principal | Protocolo |
|---|---|---|---|
| H1 | La probabilidad de subida depende del régimen de volatilidad y tendencia (tasa base condicionada) | 20, 60 | Largo |
| H2 | La composición de calendario de la ventana futura (días de cambio de mes, vísperas de festivo, reuniones del FOMC, meses nov-abr) es conocida de antemano y desplaza P(subida) | 5 (20) | Largo |
| H3 | Las valoraciones (CAPE, rendimiento de beneficios y dividendos, prima frente al bono) predicen el retorno a medio plazo | 60 (20) | Largo |
| H4 | Indicadores técnicos ampliados, volatilidad ampliada, otros activos y macro adicional, con modelos flexibles | 5, 20 | Estándar |
| H5 | Arquitectura: combinación dinámica *online* (mezcla bayesiana con pesos actualizados solo con objetivos vencidos) | todos | Ambos |
| H6 | Modelos especializados por régimen y regímenes latentes (HMM con reajuste anual) | 20, 60 | Largo |
| H7 | Modelos alternativos: ElasticNet, GAM (*splines*), Random Forest, Extra Trees, CatBoost, MLP y GRU secuencial, con hiperparámetros elegidos por Optuna | 5, 20 | Estándar |

## 4. Protocolos y ventanas

| Protocolo | Entrenamiento | Ajuste (hiperparámetros, finalistas, calibración) | Decisión | Test (solo informe) |
|---|---|---|---|---|
| Estándar (S) | desde 1991 | OOS 2000-2009 | OOS 2010-2020 | 2021-hoy |
| Largo (L) | desde 1955 | OOS 1975-1989 | OOS 1990-2020 | 2021-hoy |

El protocolo L solo admite variables con historia desde los años 50-70: precio del índice, volatilidad realizada,
tipos del Tesoro, macro ALFRED, calendario y valoraciones de Shiller.

**Ningún finalista, hiperparámetro, conjunto de variables ni calibración se elige con las ventanas de decisión.**
Todo se decide con la ventana de ajuste de cada protocolo.

## 5. Finalistas por horizonte (máximo 10) y control de comparaciones

Cada familia aporta un único finalista, fijado en su ventana de ajuste:

| Finalista | Descripción |
|---|---|
| `r5_regime_rate` (L) | Frecuencia de subidas por celda tendencia × tercil de volatilidad, con contracción bayesiana hacia la frecuencia global |
| `r5_voltrend` (L) | Logística con log-volatilidad EWMA, distancia a la media de 200 sesiones y su interacción |
| `r5_calendar` (L) | Logística con la composición de calendario de la ventana futura |
| `r5_valuation` (L) | Logística con CAPE, prima de rendimiento de beneficios, rendimiento por dividendo, pendiente de la curva y spread de crédito |
| `r5_struct` (L) | Logística con la unión de las variables de H1, H2 y H3 (unas 10) |
| `r5_long_gbm` (L) | Mejor GBM (Optuna, 1975-1989) con todas las variables de historia larga, incluido el HMM |
| `r5_zoo` (S) | Media de los modelos de la batería (H7), cada uno ajustado por Optuna en 2000-2009 con las variables nuevas |
| `r5_mix` (S) | Mezcla bayesiana *online* de todos los expertos anteriores más los baselines, con prior del 50 % sobre la frecuencia histórica |
| `r5_regime_experts` (L) | Logística especializada por régimen de volatilidad |

Calibración de cada finalista: se elige en su ventana de ajuste entre ninguna, Platt, isotónica, *temperature
scaling* y contracción hacia la tasa base, siempre de forma *walk-forward*.

Retorno esperado: versiones Ridge de `r5_voltrend`, `r5_valuation` y `r5_struct`, más `r5_zoo` y `r5_mix` (para
la mezcla, pesos por gradiente exponenciado sobre el error cuadrático).

## 6. Regla de decisión (fijada antes de ver resultados)

Un finalista de la ronda 5 sustituye a la elección de producción de un horizonte y tarea solo si se cumplen las
tres condiciones:
1. En **su** ventana de decisión (S: 2010-2020; L: 1990-2020) reduce la pérdida (log loss o MSE) frente al mejor
   baseline de esa ventana.
2. El p-valor de Diebold-Mariano (HAC), **ajustado por Holm sobre todos los finalistas de la ronda 5** de ese
   horizonte y tarea, es menor que 0,10.
3. En la ventana común 2010-2020 no empeora la pérdida de la elección de producción actual.

Por transparencia se informa también del p-valor de Holm sobre **todos** los candidatos de las cinco rondas.
El test 2021-hoy solo se informa.

## 7. Métricas por objetivo

| Objetivo | Métrica de decisión | Métricas de diagnóstico |
|---|---|---|
| P(subida) | Log loss (regla de puntuación propia: penaliza la sobreconfianza) | Brier y su descomposición de Murphy (fiabilidad, resolución), AUC con IC, ECE con IC, pendiente y ordenada de calibración, *reliability diagrams* |
| P(subida), métricas de umbral | — | Acierto, precisión, *recall*, F1, acierto equilibrado y MCC, al umbral 0,5 y al umbral de la tasa base |
| Retorno esperado | MSE (R² fuera de muestra frente a la media histórica) | MAE, RMSE, Clark-West, acierto de signo |
| Estabilidad | — | Diferencia de pérdida por año, % de años que mejoran al baseline, variabilidad de las probabilidades |

Con tasas base del 57-64 %, decir siempre "sube" maximiza el acierto, el *recall* y el F1 a 60 sesiones. Por eso
esas métricas no se usan para decidir.

## 8. Fiabilidad e incertidumbre (independiente de la selección)

- **Tabla de evidencia histórica**: cuando el sistema dijo aproximadamente X %, ¿con qué frecuencia subió? Se da
  con un intervalo de confianza que usa el tamaño muestral efectivo (n/h).
- **Desacuerdo entre expertos** como indicador de baja fiabilidad: se comprueba si predice peores resultados.
- **Intervalos de retorno conformales adaptativos** (ACI) sobre el rango del 80 %: cobertura por régimen.

## 9. Enmienda 1 (2-dic-2026, antes de ver la ventana de decisión)

Al terminar el primer ajuste se revisó **solo la ventana de ajuste** (2000-2009 para la batería). Ninguna
predicción de 2010-2020 ni del test se había evaluado todavía.

**Problema.** Casi todos los modelos de la batería eligieron hiperparámetros en el borde de máxima regularización
de su espacio de búsqueda:
- `min_samples_leaf` ≈ 700-720 de un máximo de 800;
- `min_child_weight` ≈ 457 de 500;
- el α del MLP ≈ 29 de 30;
- el α del GAM de retorno ≈ 10⁶ de 10⁶;
- el α de ElasticNet de retorno cerca del máximo de 10⁻², con el doble de error que la media histórica a 60 sesiones.

Un óptimo en el borde significa que el espacio estaba truncado y que esos modelos no tuvieron una oportunidad justa
de acercarse a la frecuencia histórica.

**Cambio, aplicado a todos los miembros de la batería salvo la logística L1 de dirección:**
- se amplían los límites de regularización:
  - hojas mínimas hasta 2.500;
  - `min_child_weight` hasta 2.000;
  - en CatBoost, profundidad desde 1, iteraciones desde 20 y `l2_leaf_reg` hasta 10⁴;
  - α del MLP hasta 1.000;
  - α del GAM hasta 10⁹ y su C desde 10⁻⁷;
  - α de ElasticNet hasta 1;
  - tasa de aprendizaje de la GRU desde 10⁻⁴;
- el primer ensayo de Optuna se fija en la esquina de máxima regularización, para que el optimizador siempre evalúe
  el modelo "casi constante";
- los modelos se ajustan de nuevo con la misma semilla y el mismo número de ensayos.

La logística L1 queda fuera porque bajar su C por debajo de 10⁻⁴ volvería a contraer el término independiente.
En C = 10⁻⁴ ya no conserva ninguna variable (0 de 174 coeficientes distintos de cero a 5, 20 y 60 sesiones), así
que equivale a la frecuencia histórica.

**Corrección de un fallo (CatBoost de dirección).** Con `Logloss`, CatBoost parte por defecto de p = 0,5 y no de la
tasa base. Con los pocos árboles que elige el ajuste, sus probabilidades quedaban sesgadas hacia 0,5: en un ejemplo
con frecuencia 0,656 daba 0,588 de media. Ahora parte de la frecuencia de entrenamiento (`boost_from_average`), como
XGBoost y LightGBM, y se ha vuelto a ajustar. Un test lo vigila.

Las pérdidas del primer ajuste se conservan en `round5_tuning.json` (`amendment_1_previous_zoo_tuning_loss` y
`amendment_1_catboost_before_fix`). La regla de decisión, los finalistas y las ventanas no cambian.
