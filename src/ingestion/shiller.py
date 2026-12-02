"""Datos mensuales de Robert Shiller (Irrational Exuberance): precio, dividendos, beneficios, IPC y CAPE.

Serie mensual desde 1871 del índice S&P Composite. Los dividendos y beneficios mensuales se interpolan a partir de
datos trimestrales, y los últimos meses se estiman. Por eso las variables derivadas se usan con un retraso
conservador (ver `configs/sources.yaml` → shiller.publication_lag_months y `clean._valuation_pit`).

Fecha decimal del fichero: 1871.01 = enero de 1871; 2023.1 = octubre de 2023 (dos dígitos de mes).
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from src.ingestion.base import FetchResult, IngestionError, RawStore, http_get, merge_into_interim, with_retries
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)

COLUMNS = {1: "price", 2: "dividend", 3: "earnings", 4: "cpi", 6: "gs10", 12: "cape"}


def parse_shiller_xls(content: bytes) -> pd.DataFrame:
    raw = pd.read_excel(io.BytesIO(content), sheet_name="Data", header=None)
    dec = pd.to_numeric(raw.iloc[:, 0], errors="coerce")
    rows = raw[dec.notna() & (dec > 1800)].copy()
    if len(rows) < 1000:
        raise IngestionError(f"Shiller: muy pocas filas mensuales ({len(rows)})")
    dec = dec[rows.index]
    year = np.floor(dec).astype(int)
    month = np.rint((dec - year) * 100).astype(int)
    if not month.between(1, 12).all():
        raise IngestionError("Shiller: formato de fecha decimal inesperado")
    idx = pd.to_datetime(dict(year=year, month=month, day=1))
    out = pd.DataFrame({name: pd.to_numeric(rows.iloc[:, col], errors="coerce") for col, name in COLUMNS.items()})
    out.index = pd.DatetimeIndex(idx.values, name="date")
    out = out[~out.index.duplicated(keep="last")].sort_index()
    if out["price"].isna().mean() > 0.05:
        raise IngestionError("Shiller: columna de precio con demasiados huecos (¿cambio de formato?)")
    return out


def fetch(store: RawStore) -> FetchResult:
    cfg = get_sources()["shiller"]
    last_exc: Exception | None = None
    best: tuple[pd.DataFrame, bytes, str] | None = None
    # Se prueban todas las URLs y se queda la que llega más lejos (los espejos no siempre están al día).
    for url in cfg["urls"]:
        try:
            content = with_retries(lambda u=url: http_get(u, timeout=90).content, max_retries=cfg["max_retries"],
                                   backoff=cfg["backoff_seconds"], what="shiller")
            df = parse_shiller_xls(content)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            log.warning("Shiller %s: %s", url, exc)
            continue
        last_e = df["earnings"].last_valid_index()
        if best is None or last_e > best[0]["earnings"].last_valid_index():
            best = (df, content, url)
    if best is None:
        store.log_failure("shiller", "SHILLER", str(last_exc), cfg["urls"][0])
        return FetchResult("shiller", "SHILLER", "error", error=str(last_exc))
    df, content, url = best
    store.save_snapshot("shiller", "SHILLER", content, "xls", url=url, meta={"rows": len(df), "status": "ok"})
    consolidated, n_rev = merge_into_interim("shiller", "SHILLER", df, store, replace=True)
    return FetchResult("shiller", "SHILLER", "ok", rows=len(consolidated),
                       first_date=str(consolidated.index.min().date()),
                       last_date=str(df["earnings"].last_valid_index().date()), revisions=n_rev)
