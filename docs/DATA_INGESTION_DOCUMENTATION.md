# DATA_INGESTION_DOCUMENTATION

## 1. Visión general

```
proveedor ──descarga (reintentos, límites)──► data/raw/<prov>/<serie>/<serie>_<timestamp>.<ext>   (inmutable)
                                         └──► data/raw/manifest.jsonl  (hash, filas, URL sin secretos, estado)
          ──consolidación (dedup, revisiones)─► data/interim/<prov>/<serie>.parquet
                                         └──► data/raw/source_changes.jsonl (revisiones/cambios de esquema)
          ──limpieza y alineación──────────► data/processed/*.parquet  (ver DATA_QUALITY_REPORT.md)
```

Código: `src/ingestion/` (un módulo por proveedor) y orquestador `src/ingestion/pipeline.py`.
CLI: `python -m scripts.run_ingestion [--mode incremental|full] [--providers ...]`.
Resumen de la última ejecución: `data/raw/last_ingestion.json`.

## 2. Proveedores

| Proveedor | Módulo | Series | Modo de actualización | Zona horaria / fecha | Frecuencia |
|---|---|---|---|---|---|
| Yahoo Finance | `yahoo.py` | 26 (ver `configs/sources.yaml`) | Incremental: descarga desde (última fecha − 15 días); si cambia el factor de ajuste (dividendos/splits) del solapamiento → descarga completa | Fecha de negociación del mercado de cada activo, sin hora | Diaria |
| Cboe | `cboe.py` | VIX, SKEW, VIX9D, VIX3M, VVIX | Completa (Cboe publica un CSV con todo el histórico) + diff con lo almacenado | Fecha de Nueva York (MM/DD/YYYY) | Diaria |
| FRED/ALFRED | `fred.py` | 6 macro (primera publicación) + 2 diarias | Completa; macro en trozos de 10 años de observación | Fecha de observación + `realtime_start` (publicación) | Mensual/semanal/diaria |
| EPU | `epu.py` | Índice diario | Completa | Fecha natural (EE. UU.) | Diaria (t+1) |
| Federal Reserve | `fomc.py` | Reuniones programadas | Página actual + páginas históricas por año (las inexistentes devuelven 404 y se ignoran) | Fecha del comunicado | Ocho al año |

## 3. Robustez

- **Reintentos** con backoff exponencial (`with_retries`): errores de red, 5xx y 429. Los 4xx (salvo 429) no se
  reintentan (`ClientError`).
- **Límites de API**: `RateLimiter` de ventana deslizante (FRED: 100 peticiones/min, por debajo de 120);
  pausa de 1 s entre tickers de Yahoo.
- **Fallos aislados**: una serie caída se registra en el manifiesto (`status=error`) y el resto continúa. El
  código de salida solo es ≠ 0 si falla la serie objetivo (^GSPC).
- **Sin descargas simuladas**: si un proveedor devuelve 0 filas o un formato inesperado se lanza error.
- **Duplicados**: se eliminan al consolidar (prevalece la descarga más reciente).
- **Control de cambios en las fuentes**: los valores solapados que cambian respecto a la versión consolidada se
  registran en `source_changes.jsonl` (`value_revision`), igual que los cambios de columnas (`schema_change`).
- **Trazabilidad**: cada snapshot tiene SHA-256, nº de filas, modo y URL (con `api_key` enmascarada).
- **Inmutabilidad**: los snapshots brutos nunca se sobrescriben ni se modifican durante la limpieza.

## 4. Secretos

`FRED_API_KEY` se lee del entorno o de `.env` (no versionado). Nunca se escribe en snapshots ni en logs
(filtro `SecretFilter` en `src/utils/logging_setup.py`). Sin clave, FRED se marca `skipped`.

## 5. Ejecución real del 1-dic-2026

Primera descarga completa: 33 series correctas (26 Yahoo, 5 Cboe, EPU, FOMC), 8 series FRED omitidas por falta
de clave, 0 errores. ^GSPC: 10.560 filas (1985-01-02 → 2026-12-01, la última sesión se descartó al limpiar por
estar en curso). FOMC: 272 reuniones programadas 1994-2027.

## 6. Licencias y almacenamiento

Los datos de Yahoo y Cboe se almacenan solo localmente para uso personal; `data/` está excluido de Git
(`.gitignore`). No se redistribuyen. Ver `DATA_SOURCES_RESEARCH.md` §4.
