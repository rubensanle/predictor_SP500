"""FINRA: estadísticas de cuentas de margen (deuda en margen de clientes), mensual desde 1997.

No existen fechas de publicación históricas: se asume, de forma conservadora, que el dato de un mes es
utilizable 50 días después del fin de ese mes (FINRA publica hacia la tercera semana del mes siguiente).
Fuente: https://www.finra.org/rules-guidance/key-topics/margin-accounts/margin-statistics
"""
from __future__ import annotations

import io
import re

import pandas as pd

from src.ingestion.base import FetchResult, IngestionError, RawStore, http_get, merge_into_interim, with_retries
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)


def find_xlsx_url(html: str) -> str:
    links = re.findall(r'href="([^"]*margin-statistics[^"]*\.xlsx)"', html)
    if not links:
        raise IngestionError("No se encontró el Excel de estadísticas de margen en la página de FINRA")
    url = links[0]
    return url if url.startswith("http") else "https://www.finra.org" + url


def parse_margin_xlsx(content: bytes) -> pd.DataFrame:
    x = pd.read_excel(io.BytesIO(content))
    ym = next((c for c in x.columns if "year" in str(c).lower()), None)
    debit = next((c for c in x.columns if "debit" in str(c).lower()), None)
    if ym is None or debit is None:
        raise IngestionError(f"Formato FINRA inesperado: {list(x.columns)}")
    df = pd.DataFrame({"month": pd.to_datetime(x[ym].astype(str), format="%Y-%m", errors="coerce"),
                       "margin_debt": pd.to_numeric(x[debit], errors="coerce")}).dropna()
    # Fecha de la observación = último día del mes.
    df["date"] = df["month"] + pd.offsets.MonthEnd(0)
    out = df.set_index("date")[["margin_debt"]].sort_index()
    out = out[~out.index.duplicated(keep="last")]
    out.index.name = "date"
    return out


def fetch(store: RawStore) -> FetchResult:
    cfg = get_sources()["finra"]
    try:
        page = with_retries(lambda: http_get(cfg["page_url"], timeout=60).text, max_retries=cfg["max_retries"],
                            backoff=cfg["backoff_seconds"], what="finra page")
        url = find_xlsx_url(page)
        content = with_retries(lambda: http_get(url, timeout=60).content, max_retries=cfg["max_retries"],
                               backoff=cfg["backoff_seconds"], what="finra xlsx")
        df = parse_margin_xlsx(content)
    except Exception as exc:  # noqa: BLE001
        store.log_failure("finra", "MARGIN_DEBT", str(exc), cfg["page_url"])
        return FetchResult("finra", "MARGIN_DEBT", "error", error=str(exc))
    store.save_snapshot("finra", "MARGIN_DEBT", content, "xlsx", url=url, meta={"rows": len(df), "status": "ok"})
    df["release_date"] = df.index + pd.Timedelta(days=int(cfg["publication_lag_days"]))
    consolidated, n_rev = merge_into_interim("finra", "MARGIN_DEBT", df, store, replace=True)
    return FetchResult("finra", "MARGIN_DEBT", "ok", rows=len(consolidated),
                       first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), revisions=n_rev)
