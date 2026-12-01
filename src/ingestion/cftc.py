"""CFTC Commitments of Traders (informe legacy de futuros): posicionamiento en futuros del S&P 500.

- Datos con fecha del martes ("As of Date"); la CFTC los publica normalmente el viernes a las 15:30 ET.
  Se consideran utilizables desde la sesión siguiente a (fecha + `publication_lag_days`).
  Limitación documentada: durante cierres del Gobierno de EE. UU. (oct-2013, dic-2018/ene-2019) la
  publicación se retrasó semanas y esta regla supone un pequeño adelanto de información en esos periodos.
- Se combinan el contrato grande (138741, desde 1986) y el E-mini (13874A, desde 1997, 1/5 del grande)
  en equivalentes del contrato grande.
Fuente: https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm (dominio público).
"""
from __future__ import annotations

import io
import zipfile

import pandas as pd

from src.ingestion.base import FetchResult, IngestionError, RawStore, http_get, merge_into_interim, with_retries
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)

COLS = {"Open Interest (All)": "open_interest",
        "Noncommercial Positions-Long (All)": "noncomm_long",
        "Noncommercial Positions-Short (All)": "noncomm_short",
        "Commercial Positions-Long (All)": "comm_long",
        "Commercial Positions-Short (All)": "comm_short"}


def parse_cot_zip(content: bytes, codes: dict[str, float]) -> pd.DataFrame:
    """Extrae y combina las filas del S&P 500 de un zip del informe legacy."""
    z = zipfile.ZipFile(io.BytesIO(content))
    df = pd.read_csv(z.open(z.namelist()[0]), low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    date_col = next(c for c in df.columns if c.lower().startswith("as of date in form yyyy-mm-dd"))
    code_col = next(c for c in df.columns if c.lower() == "cftc contract market code")
    df[code_col] = df[code_col].astype(str).str.strip()
    df = df[df[code_col].isin(codes)]
    if df.empty:
        raise IngestionError("El fichero COT no contiene filas del S&P 500")
    missing = [c for c in COLS if c not in df.columns]
    if missing:
        raise IngestionError(f"Columnas COT ausentes: {missing}")
    out = df[[date_col, code_col] + list(COLS)].rename(columns={date_col: "date", code_col: "code", **COLS})
    out["date"] = pd.to_datetime(out["date"])
    for c in COLS.values():
        out[c] = pd.to_numeric(out[c], errors="coerce") * out["code"].map(codes)
    agg = out.groupby("date")[list(COLS.values())].sum(min_count=1)
    agg["n_contracts"] = out.groupby("date")["code"].nunique()
    agg.index.name = "date"
    return agg.sort_index()


def fetch(store: RawStore) -> FetchResult:
    cfg = get_sources()["cftc"]
    urls = [cfg["history_url"]] + [cfg["annual_url"].format(year=y)
                                   for y in range(cfg["first_annual_year"], pd.Timestamp.today().year + 1)]
    frames, errors = [], []
    for url in urls:
        try:
            content = with_retries(lambda u=url: http_get(u, timeout=180).content, max_retries=cfg["max_retries"],
                                   backoff=cfg["backoff_seconds"], what=f"cftc {url.rsplit('/', 1)[-1]}")
            part = parse_cot_zip(content, cfg["codes"])
        except Exception as exc:  # noqa: BLE001 - un año ausente no detiene al resto
            errors.append(f"{url.rsplit('/', 1)[-1]}: {str(exc)[:120]}")
            continue
        store.save_snapshot("cftc", "COT_SP500", content, "zip", url=url, meta={"rows": len(part), "status": "ok"})
        frames.append(part)
    if not frames:
        store.log_failure("cftc", "COT_SP500", "; ".join(errors))
        return FetchResult("cftc", "COT_SP500", "error", error="; ".join(errors)[:500])
    df = pd.concat(frames)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["release_date"] = df.index + pd.Timedelta(days=int(cfg["publication_lag_days"]))
    consolidated, n_rev = merge_into_interim("cftc", "COT_SP500", df, store, replace=True)
    if errors:
        log.warning("CFTC: ficheros no disponibles: %s", errors)
    return FetchResult("cftc", "COT_SP500", "ok", rows=len(consolidated),
                       first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), revisions=n_rev,
                       extra={"file_errors": errors})
