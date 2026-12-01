# MONITORING

Código: `src/monitoring/health.py`. Se ejecuta en cada flujo diario (`scripts/run_daily.py`) y escribe
`reports/monitoring/health.json` (estado actual), `health_history.jsonl` (histórico) y `runs.jsonl`
(cada ejecución del flujo, con pasos, estado y traza de error si la hubo). Los logs van a
`logs/pipeline.log` (rotativo, 5 × 5 MB, sin secretos).

## Controles

| Control | Qué detecta | Estado | Efecto |
|---|---|---|---|
| `ingestion` | Errores de descarga en la última ingesta | critical si fallan ^GSPC o VIX; warning si fallan otras | Bloquea predicciones si es crítico |
| `optional_sources` | Fuentes omitidas (p. ej. FRED sin clave) | ok (informativo) | - |
| `freshness` | Sesiones de retraso del último dato frente a la última sesión cerrada (calendario NYSE) | ok = 0; warning = 1; critical ≥ 2 | Bloquea si ≥ 2 |
| `input_<serie>` | Última observación real de entradas clave (VIX, tipos, volumen, DXY) frente al índice | warning ≤ 2 sesiones; critical > 2 en series críticas | Bloquea si crítico |
| `anomaly` | Último retorno > 8 desviaciones robustas | warning | Avisa (puede ser real) |
| `validation_range` | Variables del modelo con valor actual fuera de p0,5-p99,5 del histórico | warning si > 10 % | Aviso "fuera del rango de validación" |
| `drift` | PSI mediano (60 sesiones vs histórico) por encima del percentil 95 de su propia historia | warning | Aviso de cambio de distribución |
| `model` | Antigüedad del modelo (> 400 días) o ausencia | warning / critical | Bloquea si no hay modelo |
| `degradation_h*` | Log loss en vivo vs validación (+0,05 nats), con ≥ 30 predicciones evaluadas | warning | Aviso de degradación |

Estado global = peor estado. `predictions_allowed = (estado != critical)`. Si no se permite, el flujo
registra las predicciones del día como `invalid` con el motivo, y la app muestra un error claro junto con la
última predicción válida y su fecha ("datos incompletos; última predicción válida de …").

## Calibración del control de deriva

El PSI de 60 sesiones de variables muy persistentes (niveles de tipos, medias largas) es alto casi siempre
(mediana ≈ 2). Un umbral fijo produciría avisos permanentes; por eso el aviso se dispara solo si el PSI actual
supera el percentil 95 de ese mismo estadístico calculado cada ~6 meses desde 2000.
Estado el 1-dic-2026: PSI mediano 1,98, percentil 15 % → ok; 1/50 variables fuera de rango (vix_chg_5).

## Publicación tardía de entradas

El 1-dic-2026 el flujo se ejecutó a las 17:30 ET y Cboe aún no había publicado el VIX del día: el control
`input_VIX_close` marcó *warning* (relleno con el valor anterior) y las predicciones quedaron registradas con
ese aviso. Por eso la ejecución programada pasa a la mañana siguiente. Además, `run_daily` repite la descarga
si el índice está al día pero alguna entrada clave va retrasada.

## Datos congelados

La limpieza anula rachas de ≥ 5 valores idénticos en EPU (detectado: 1-30 nov 2026) y el informe de calidad
cuenta rachas en todas las series.

## Operación

- Revisar `reports/monitoring/health.json` o la API `GET /health`.
- Revisar `reports/monitoring/runs.jsonl` para fallos del flujo.
- Las revisiones de datos de los proveedores aparecen en `data/raw/source_changes.jsonl`.
