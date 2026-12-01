"""Infraestructura común de ingesta.

- Descargas HTTP con reintentos y backoff exponencial.
- Limitador de peticiones por minuto (límites de API).
- Almacén de datos brutos inmutable: cada descarga se guarda como un snapshot nuevo
  (nunca se sobrescribe) y se registra en un manifiesto JSONL con hash, filas y timestamps.
- Consolidación en `data/interim` con deduplicación por fecha y registro de revisiones de la fuente.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import requests

from src.utils.config import path
from src.utils.io import append_jsonl, read_parquet, sha256_bytes, utc_now, utc_now_str, write_parquet
from src.utils.logging_setup import get_logger, mask_secrets

log = get_logger(__name__)

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) sp500-predictor/1.0 (research; personal use)"


class IngestionError(RuntimeError):
    """Error en la descarga de una serie (reintentable)."""


class ClientError(RuntimeError):
    """Error HTTP 4xx (salvo 429): no tiene sentido reintentar."""


class RateLimiter:
    """Limita a `max_calls` peticiones en una ventana deslizante de `period` segundos."""

    def __init__(self, max_calls: int, period: float = 60.0):
        self.max_calls = max_calls
        self.period = period
        self.calls: deque[float] = deque()

    def wait(self) -> None:
        now = time.monotonic()
        while self.calls and now - self.calls[0] > self.period:
            self.calls.popleft()
        if len(self.calls) >= self.max_calls:
            sleep_for = self.period - (now - self.calls[0]) + 0.05
            log.info("Límite de API alcanzado; esperando %.1fs", sleep_for)
            time.sleep(max(sleep_for, 0))
        self.calls.append(time.monotonic())


def with_retries(fn: Callable, *, max_retries: int = 4, backoff: float = 5.0, what: str = "request",
                 retry_on: tuple = (requests.RequestException, IngestionError, ValueError, OSError)):
    """Ejecuta `fn` con reintentos y backoff exponencial. Propaga el último error."""
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            return fn()
        except ClientError as exc:
            raise IngestionError(f"{what}: {exc}") from exc
        except retry_on as exc:  # noqa: PERF203
            last_exc = exc
            if attempt == max_retries:
                break
            wait = backoff * (2 ** (attempt - 1))
            log.warning("%s falló (intento %d/%d): %s. Reintento en %.0fs",
                        what, attempt, max_retries, mask_secrets(str(exc))[:200], wait)
            time.sleep(wait)
    raise IngestionError(f"{what} falló tras {max_retries} intentos: {mask_secrets(str(last_exc))[:300]}")


def http_get(url: str, *, params: dict | None = None, timeout: float = 60.0,
             limiter: RateLimiter | None = None) -> requests.Response:
    if limiter is not None:
        limiter.wait()
    resp = requests.get(url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT})
    if resp.status_code == 429:
        raise IngestionError(f"HTTP 429 (rate limit) en {mask_secrets(resp.url)}")
    if resp.status_code >= 500:
        raise IngestionError(f"HTTP {resp.status_code} en {mask_secrets(resp.url)}")
    if resp.status_code >= 400:
        # Errores de cliente: no tiene sentido reintentar indefinidamente, pero se reporta.
        body = " ".join(resp.text[:300].split())
        raise ClientError(f"HTTP {resp.status_code} en {mask_secrets(resp.url)}: {body[:150]}")
    return resp


@dataclass
class FetchResult:
    provider: str
    series_id: str
    status: str  # ok | error | skipped
    rows: int = 0
    first_date: str | None = None
    last_date: str | None = None
    raw_file: str | None = None
    error: str | None = None
    revisions: int = 0
    extra: dict = field(default_factory=dict)


class RawStore:
    """Almacén inmutable de snapshots brutos + manifiesto de trazabilidad."""

    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else path("data_raw")
        self.manifest = self.root / "manifest.jsonl"
        self.changes_log = self.root / "source_changes.jsonl"

    def save_snapshot(self, provider: str, series_id: str, content: bytes, ext: str, *,
                      url: str | None, meta: dict | None = None) -> Path:
        stamp = utc_now().strftime("%Y%m%dT%H%M%S%fZ")
        folder = self.root / provider / series_id
        folder.mkdir(parents=True, exist_ok=True)
        # Inmutabilidad: nunca se sobrescribe. Si el reloj no distingue dos descargas (resolución en Windows),
        # se añade un sufijo incremental. El modo "x" falla si el fichero ya existe (protección extra).
        n = 0
        while True:
            target = folder / (f"{series_id}_{stamp}.{ext}" if n == 0 else f"{series_id}_{stamp}_{n}.{ext}")
            try:
                with open(target, "xb") as fh:
                    fh.write(content)
                break
            except FileExistsError:
                n += 1
        record = {
            "downloaded_at_utc": utc_now_str(), "provider": provider, "series_id": series_id,
            "file": str(target.relative_to(self.root)).replace("\\", "/"), "bytes": len(content),
            "sha256": sha256_bytes(content), "url": mask_secrets(url) if url else None,
        }
        record.update(meta or {})
        append_jsonl(record, self.manifest)
        return target

    def log_failure(self, provider: str, series_id: str, error: str, url: str | None = None) -> None:
        append_jsonl({"downloaded_at_utc": utc_now_str(), "provider": provider, "series_id": series_id,
                      "status": "error", "error": mask_secrets(error)[:500],
                      "url": mask_secrets(url) if url else None}, self.manifest)

    def log_changes(self, record: dict) -> None:
        append_jsonl({"detected_at_utc": utc_now_str(), **record}, self.changes_log)


def interim_path(provider: str, series_id: str) -> Path:
    return path("data_interim") / provider / f"{series_id}.parquet"


def detect_revisions(old: pd.DataFrame, new: pd.DataFrame, rtol: float = 1e-6) -> pd.DataFrame:
    """Filas solapadas cuyos valores cambian entre la versión almacenada y la nueva descarga."""
    common_idx = old.index.intersection(new.index)
    common_cols = [c for c in old.columns if c in new.columns and pd.api.types.is_numeric_dtype(old[c])]
    if len(common_idx) == 0 or not common_cols:
        return pd.DataFrame()
    a = old.loc[common_idx, common_cols].astype(float)
    b = new.loc[common_idx, common_cols].astype(float)
    diff = ~np.isclose(a.values, b.values, rtol=rtol, atol=1e-9, equal_nan=True)
    rows = diff.any(axis=1)
    if not rows.any():
        return pd.DataFrame()
    out = pd.concat({"old": a[rows], "new": b[rows]}, axis=1)
    return out


def merge_into_interim(provider: str, series_id: str, new: pd.DataFrame, store: RawStore,
                       *, replace: bool = False) -> tuple[pd.DataFrame, int]:
    """Consolida `new` en el fichero interim de la serie.

    - Deduplica por fecha (la descarga más reciente prevalece).
    - Registra revisiones de valores ya almacenados (control de cambios de la fuente).
    - Si `replace` es True, la nueva descarga sustituye al histórico completo (descargas completas).
    Devuelve (serie consolidada, número de filas revisadas).
    """
    new = new.copy()
    new = new[~new.index.duplicated(keep="last")].sort_index()
    target = interim_path(provider, series_id)
    n_rev = 0
    if target.exists():
        old = read_parquet(target)
        if set(old.columns) != set(new.columns):
            store.log_changes({"provider": provider, "series_id": series_id, "type": "schema_change",
                               "old_columns": list(old.columns), "new_columns": list(new.columns)})
            log.warning("%s/%s: cambio de esquema detectado (%s -> %s)", provider, series_id,
                        list(old.columns), list(new.columns))
        rev = detect_revisions(old, new)
        n_rev = len(rev)
        if n_rev:
            store.log_changes({"provider": provider, "series_id": series_id, "type": "value_revision",
                               "rows": n_rev, "first": str(rev.index.min().date()),
                               "last": str(rev.index.max().date())})
            log.info("%s/%s: %d filas revisadas por la fuente (%s..%s)", provider, series_id, n_rev,
                     rev.index.min().date(), rev.index.max().date())
        if not replace:
            missing_in_new = old.loc[~old.index.isin(new.index)]
            new = pd.concat([missing_in_new, new]).sort_index()
            new = new[~new.index.duplicated(keep="last")]
    new.index.name = "date"
    write_parquet(new, target)
    return new, n_rev
