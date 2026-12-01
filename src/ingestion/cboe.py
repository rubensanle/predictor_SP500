"""Proveedor Cboe: ficheros CSV de histórico diario de índices de volatilidad.

Cboe publica el histórico completo en un único CSV por índice (fecha MM/DD/YYYY, hora de Nueva York).
Cada ejecución descarga el fichero completo, lo guarda como snapshot bruto y lo consolida.
Licencia: datos publicados en cboe.com bajo sus términos de uso; uso interno, sin redistribución.
"""
from __future__ import annotations

import io

import pandas as pd

from src.ingestion.base import FetchResult, IngestionError, RawStore, http_get, merge_into_interim, with_retries
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)


def parse_cboe_csv(content: bytes) -> pd.DataFrame:
    """Parsea el CSV de Cboe. Formatos soportados: DATE,OPEN,HIGH,LOW,CLOSE o DATE,<NOMBRE>."""
    df = pd.read_csv(io.BytesIO(content))
    df.columns = [c.strip().upper() for c in df.columns]
    if "DATE" not in df.columns:
        raise IngestionError(f"CSV de Cboe sin columna DATE: {list(df.columns)}")
    df["DATE"] = pd.to_datetime(df["DATE"], format="%m/%d/%Y", errors="coerce")
    bad = df["DATE"].isna().sum()
    if bad:
        log.warning("Cboe: %d filas con fecha inválida descartadas en el parseo", bad)
    df = df.dropna(subset=["DATE"]).set_index("DATE").sort_index()
    df.index.name = "date"
    value_cols = [c for c in df.columns]
    if "CLOSE" not in value_cols:
        if len(value_cols) != 1:
            raise IngestionError(f"Formato Cboe no reconocido: {value_cols}")
        df = df.rename(columns={value_cols[0]: "CLOSE"})
    df.columns = [c.lower() for c in df.columns]
    df = df.apply(pd.to_numeric, errors="coerce")
    if df.empty:
        raise IngestionError("CSV de Cboe vacío")
    return df


def fetch_series(series_id: str, store: RawStore) -> FetchResult:
    cfg = get_sources()["cboe"]
    spec = cfg["series"][series_id]
    url = cfg["base_url"].format(name=spec["name"])

    def _get():
        resp = http_get(url, timeout=60)
        if not resp.content or b"DATE" not in resp.content[:200].upper():
            raise IngestionError(f"Respuesta inesperada de Cboe para {series_id}")
        return resp.content

    try:
        content = with_retries(_get, max_retries=cfg["max_retries"], backoff=cfg["backoff_seconds"],
                               what=f"cboe {series_id}")
        df = parse_cboe_csv(content)
    except Exception as exc:  # noqa: BLE001 - se registra y se continúa con el resto de fuentes
        store.log_failure("cboe", series_id, str(exc), url)
        return FetchResult("cboe", series_id, "error", error=str(exc))
    snap = store.save_snapshot("cboe", series_id, content, "csv", url=url,
                               meta={"rows": len(df), "status": "ok", "mode": "full"})
    consolidated, n_rev = merge_into_interim("cboe", series_id, df, store, replace=True)
    return FetchResult("cboe", series_id, "ok", rows=len(consolidated),
                       first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), raw_file=snap.name, revisions=n_rev)


def fetch_all(store: RawStore, only: list[str] | None = None) -> list[FetchResult]:
    results = []
    for sid in get_sources()["cboe"]["series"]:
        if only and sid not in only:
            continue
        res = fetch_series(sid, store)
        log.info("cboe  %-7s %s rows=%s last=%s %s", sid, res.status, res.rows, res.last_date, res.error or "")
        results.append(res)
    return results
