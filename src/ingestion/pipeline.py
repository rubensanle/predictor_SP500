"""Orquestador de ingesta: ejecuta todos los proveedores y guarda un resumen trazable."""
from __future__ import annotations

from dataclasses import asdict

from src.ingestion import cboe, cftc, epu, finra, fomc, fred, opinions, shiller, yahoo
from src.ingestion.base import FetchResult, RawStore
from src.utils.config import path
from src.utils.io import utc_now_str, write_json
from src.utils.logging_setup import get_logger

log = get_logger(__name__)

PROVIDERS = ("yahoo", "cboe", "fred", "epu", "fomc", "cftc", "finra", "aaii", "livingston", "shiller")


def run_ingestion(mode: str = "incremental", providers: tuple[str, ...] = PROVIDERS) -> dict:
    """Descarga todas las fuentes. Una fuente caída no detiene a las demás."""
    store = RawStore()
    started = utc_now_str()
    results: list[FetchResult] = []
    if "yahoo" in providers:
        results += yahoo.fetch_all(store, mode=mode)
    if "cboe" in providers:
        results += cboe.fetch_all(store)
    if "fred" in providers:
        results += fred.fetch_all(store)
    if "epu" in providers:
        results.append(epu.fetch(store))
    if "fomc" in providers:
        results.append(fomc.fetch(store))
    if "cftc" in providers:
        results.append(cftc.fetch(store))
    if "finra" in providers:
        results.append(finra.fetch(store))
    if "aaii" in providers:
        results.append(opinions.fetch_aaii(store))
    if "livingston" in providers:
        results.append(opinions.fetch_livingston(store))
    if "shiller" in providers:
        results.append(shiller.fetch(store))
    summary = {
        "started_at_utc": started,
        "finished_at_utc": utc_now_str(),
        "mode": mode,
        "n_ok": sum(r.status == "ok" for r in results),
        "n_error": sum(r.status == "error" for r in results),
        "n_skipped": sum(r.status == "skipped" for r in results),
        "results": [asdict(r) for r in results],
    }
    write_json(summary, path("data_raw") / "last_ingestion.json")
    log.info("Ingesta terminada: %d ok, %d error, %d omitidas", summary["n_ok"], summary["n_error"],
             summary["n_skipped"])
    return summary
