"""Índice diario de incertidumbre de política económica (EPU, Baker-Bloom-Davis).

Fuente: policyuncertainty.com (descarga libre con cita). Basado en recuento de noticias de prensa
estadounidense; se publica con ~1 día de retraso y puede revisarse: las revisiones se detectan
automáticamente al consolidar (data/raw/source_changes.jsonl). Uso: familia experimental.
"""
from __future__ import annotations

import io

import pandas as pd

from src.ingestion.base import FetchResult, IngestionError, RawStore, http_get, merge_into_interim, with_retries
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)


def parse_epu_csv(content: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(content))
    df.columns = [c.strip().lower() for c in df.columns]
    needed = {"day", "month", "year", "daily_policy_index"}
    if not needed.issubset(df.columns):
        raise IngestionError(f"Formato EPU inesperado: {list(df.columns)}")
    df["date"] = pd.to_datetime(dict(year=df["year"], month=df["month"], day=df["day"]), errors="coerce")
    df = df.dropna(subset=["date"]).set_index("date").sort_index()
    out = pd.DataFrame({"epu": pd.to_numeric(df["daily_policy_index"], errors="coerce")})
    out.index.name = "date"
    return out


def fetch(store: RawStore) -> FetchResult:
    cfg = get_sources()["epu"]
    url = cfg["url"]
    try:
        content = with_retries(lambda: http_get(url, timeout=60).content, max_retries=cfg["max_retries"],
                               backoff=cfg["backoff_seconds"], what="epu")
        df = parse_epu_csv(content)
    except Exception as exc:  # noqa: BLE001
        store.log_failure("epu", "EPU", str(exc), url)
        return FetchResult("epu", "EPU", "error", error=str(exc))
    snap = store.save_snapshot("epu", "EPU", content, "csv", url=url, meta={"rows": len(df), "status": "ok"})
    consolidated, n_rev = merge_into_interim("epu", "EPU", df, store, replace=True)
    log.info("epu   EPU     ok rows=%d last=%s revisiones=%d", len(consolidated), consolidated.index.max().date(),
             n_rev)
    return FetchResult("epu", "EPU", "ok", rows=len(consolidated), first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), raw_file=snap.name, revisions=n_rev)
