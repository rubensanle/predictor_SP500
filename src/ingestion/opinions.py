"""Fuentes de "opinión" con histórico gratuito.

- AAII Sentiment Survey (American Association of Individual Investors): % de inversores alcistas, neutrales y
  bajistas a 6 meses. Semanal desde 1987; la encuesta cierra el miércoles y se publica el jueves
  ("Reported Date"). Utilizable desde la sesión siguiente a la fecha publicada.
  Licencia: datos de AAII; uso interno y personal (ver docs/DATA_SOURCES_RESEARCH.md).
- Livingston Survey (Federal Reserve Bank of Philadelphia): previsión mediana del nivel del S&P 500 a 6 y 12
  meses por economistas profesionales. Semestral (junio y diciembre) desde 1946. Fecha de encuesta = primer
  día del mes; resultados publicados a mediados/finales de mes → se usan desde el día 1 del mes siguiente.
  Dominio público.

Las "opiniones de brokers" propiamente dichas (recomendaciones y precios objetivo de analistas, encuestas a
gestores como la de BofA) no tienen histórico gratuito point-in-time y no se pueden evaluar sin contratar datos.
"""
from __future__ import annotations

import io

import pandas as pd

from src.ingestion.base import FetchResult, IngestionError, RawStore, http_get, merge_into_interim, with_retries
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)


def parse_aaii_xls(content: bytes) -> pd.DataFrame:
    raw = pd.read_excel(io.BytesIO(content), header=None)
    dates = pd.to_datetime(raw.iloc[:, 0], errors="coerce")
    rows = raw[dates.notna()].copy()
    if rows.empty:
        raise IngestionError("AAII: no se encontraron filas con fecha")
    out = pd.DataFrame({"bullish": pd.to_numeric(rows.iloc[:, 1], errors="coerce"),
                        "neutral": pd.to_numeric(rows.iloc[:, 2], errors="coerce"),
                        "bearish": pd.to_numeric(rows.iloc[:, 3], errors="coerce")})
    out.index = pd.DatetimeIndex(dates[dates.notna()].values, name="date")
    out = out.dropna()
    # Algunas versiones del fichero usan porcentajes (0-100) en lugar de fracciones.
    if out[["bullish", "neutral", "bearish"]].max().max() > 1.5:
        out = out / 100.0
    total = out.sum(axis=1)
    out = out[(total > 0.9) & (total < 1.1)]
    out = out[~out.index.duplicated(keep="last")].sort_index()
    if len(out) < 500:
        raise IngestionError(f"AAII: muy pocas observaciones válidas ({len(out)})")
    return out


def parse_livingston(content: bytes) -> pd.DataFrame:
    df = pd.read_excel(io.BytesIO(content), sheet_name="SPIF")
    need = {"Date", "SPIF_BP", "SPIF_6M", "SPIF_12M"}
    if not need.issubset(df.columns):
        raise IngestionError(f"Livingston: columnas inesperadas {list(df.columns)}")
    out = df[list(need)].dropna(subset=["SPIF_BP", "SPIF_12M"]).copy()
    out["date"] = pd.to_datetime(out["Date"])
    out = out.set_index("date").drop(columns=["Date"]).sort_index()
    out.columns = ["base_level" if c == "SPIF_BP" else c.lower().replace("spif_", "fcst_") for c in out.columns]
    return out


def _fetch(provider: str, sid: str, url: str, parser, ext: str, store: RawStore) -> FetchResult:
    cfg = get_sources()[provider]
    try:
        content = with_retries(lambda: http_get(url, timeout=90).content, max_retries=cfg["max_retries"],
                               backoff=cfg["backoff_seconds"], what=provider)
        df = parser(content)
    except Exception as exc:  # noqa: BLE001
        store.log_failure(provider, sid, str(exc), url)
        return FetchResult(provider, sid, "error", error=str(exc))
    store.save_snapshot(provider, sid, content, ext, url=url, meta={"rows": len(df), "status": "ok"})
    consolidated, n_rev = merge_into_interim(provider, sid, df, store, replace=True)
    return FetchResult(provider, sid, "ok", rows=len(consolidated), first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), revisions=n_rev)


def fetch_aaii(store: RawStore) -> FetchResult:
    return _fetch("aaii", "AAII_SENTIMENT", get_sources()["aaii"]["url"], parse_aaii_xls, "xls", store)


def fetch_livingston(store: RawStore) -> FetchResult:
    return _fetch("livingston", "LIVINGSTON_SP500", get_sources()["livingston"]["url"], parse_livingston, "xlsx",
                  store)
