"""Proveedor Yahoo Finance (yfinance).

Datos diarios OHLCV sin ajustar + 'Adj Close'. Zona horaria: las fechas son días de negociación
de cada mercado (sin hora). Licencia: uso personal / investigación según los términos de Yahoo;
no se redistribuyen los datos brutos (ver docs/DATA_SOURCES_RESEARCH.md).
"""
from __future__ import annotations

import io
import time

import pandas as pd

from src.ingestion.base import (FetchResult, IngestionError, RawStore, interim_path, merge_into_interim,
                                with_retries)
from src.utils.config import get_config, get_sources
from src.utils.io import read_parquet
from src.utils.logging_setup import get_logger

log = get_logger(__name__)

COLUMN_MAP = {"Open": "open", "High": "high", "Low": "low", "Close": "close", "Adj Close": "adj_close",
              "Volume": "volume"}


def _download(symbol: str, start: str | None) -> pd.DataFrame:
    import yfinance as yf  # import diferido: acelera los tests que no lo usan

    df = yf.download(symbol, start=start or "1900-01-01", auto_adjust=False, actions=False, progress=False,
                     threads=False, multi_level_index=False, timeout=60)
    if df is None or df.empty:
        raise IngestionError(f"yfinance devolvió 0 filas para {symbol}")
    return df


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte el formato de yfinance al esquema interno (índice fecha sin zona horaria)."""
    out = df.rename(columns=COLUMN_MAP)
    keep = [c for c in COLUMN_MAP.values() if c in out.columns]
    out = out[keep].copy()
    idx = pd.to_datetime(out.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    out.index = idx.normalize()
    out.index.name = "date"
    out = out.apply(pd.to_numeric, errors="coerce")
    return out.sort_index()


def _spec(series_id: str) -> dict:
    cfg = get_sources()["yahoo"]
    return cfg["series"].get(series_id) or cfg["intl_series"][series_id]


def fetch_series(series_id: str, store: RawStore, mode: str = "incremental") -> FetchResult:
    cfg = get_sources()["yahoo"]
    spec = _spec(series_id)
    symbol = spec["symbol"]
    # ^GSPC e índices internacionales: historia larga (experimento de más datos). Resto: desde start_date.
    long_history = series_id == "GSPC" or series_id in cfg.get("intl_series", {})
    start = "1950-01-01" if long_history else get_config()["data"]["start_date"]
    target = interim_path("yahoo", series_id)
    incremental = mode == "incremental" and target.exists()
    if incremental:
        last = read_parquet(target).index.max()
        start = (last - pd.Timedelta(days=cfg["incremental_overlap_days"])).strftime("%Y-%m-%d")

    url = f"yfinance://{symbol}?start={start}"
    try:
        raw = with_retries(lambda: _download(symbol, start), max_retries=cfg["max_retries"],
                           backoff=cfg["backoff_seconds"], what=f"yahoo {symbol}")
    except IngestionError as exc:
        store.log_failure("yahoo", series_id, str(exc), url)
        return FetchResult("yahoo", series_id, "error", error=str(exc))

    buf = io.StringIO()
    raw.to_csv(buf)
    snap = store.save_snapshot("yahoo", series_id, buf.getvalue().encode("utf-8"), "csv", url=url,
                               meta={"symbol": symbol, "mode": "incremental" if incremental else "full",
                                     "rows": len(raw), "status": "ok"})
    new = normalize(raw)
    replace = not incremental
    if incremental:
        old = read_parquet(target)
        common = old.index.intersection(new.index)
        if len(common) and "adj_close" in new.columns:
            ratio_old = (old.loc[common, "adj_close"] / old.loc[common, "close"]).round(8)
            ratio_new = (new.loc[common, "adj_close"] / new.loc[common, "close"]).round(8)
            if not ratio_old.equals(ratio_new):
                # Un dividendo/split cambia el ajuste de todo el histórico: descarga completa.
                log.info("yahoo %s: factor de ajuste modificado; se descarga el histórico completo", symbol)
                return fetch_series(series_id, store, mode="full")
    consolidated, n_rev = merge_into_interim("yahoo", series_id, new, store, replace=replace)
    time.sleep(cfg["pause_between_requests"])
    return FetchResult("yahoo", series_id, "ok", rows=len(consolidated),
                       first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), raw_file=snap.name, revisions=n_rev)


def fetch_all(store: RawStore, mode: str = "incremental", only: list[str] | None = None) -> list[FetchResult]:
    results = []
    ycfg = get_sources()["yahoo"]
    for sid in list(ycfg["series"]) + list(ycfg.get("intl_series", {})):
        if only and sid not in only:
            continue
        res = fetch_series(sid, store, mode)
        log.info("yahoo %-7s %s rows=%s last=%s %s", sid, res.status, res.rows, res.last_date, res.error or "")
        results.append(res)
    return results
