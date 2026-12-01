"""Proveedor FRED / ALFRED (Federal Reserve Bank of St. Louis).

Requiere la variable de entorno FRED_API_KEY (gratuita: https://fred.stlouisfed.org/docs/api/api_key.html).
Si no está definida, las series se marcan como 'skipped' y el resto del pipeline continúa.

Modo 'alfred': se descargan solo las PRIMERAS publicaciones de cada observación
(output_type=4, periodo de tiempo real completo). Cada fila lleva `realtime_start`, la fecha en que
el dato se publicó por primera vez, lo que permite construir variables point-in-time sin
sesgo de revisiones (look-ahead bias).

Modo 'latest': series diarias de mercado que no se revisan (p. ej. spreads), descarga estándar.
"""
from __future__ import annotations

import json
import os

import pandas as pd

from src.ingestion.base import (FetchResult, IngestionError, RateLimiter, RawStore, http_get,
                                merge_into_interim, with_retries)
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)

_LIMITER: RateLimiter | None = None


def api_key() -> str | None:
    key = os.environ.get(get_sources()["fred"]["api_key_env"], "").strip()
    return key or None


def _limiter() -> RateLimiter:
    global _LIMITER
    if _LIMITER is None:
        _LIMITER = RateLimiter(get_sources()["fred"]["max_requests_per_minute"], 60.0)
    return _LIMITER


def build_params(series_id: str, mode: str, key: str, offset: int = 0,
                 observation_start: str | None = None, observation_end: str | None = None) -> dict:
    params = {"series_id": series_id, "api_key": key, "file_type": "json", "limit": 100000, "offset": offset}
    if mode == "alfred":
        params.update({"realtime_start": "1776-07-04", "realtime_end": "9999-12-31", "output_type": 4})
    if observation_start:
        params["observation_start"] = observation_start
    if observation_end:
        params["observation_end"] = observation_end
    return params


def parse_observations(payload: dict, mode: str) -> pd.DataFrame:
    """Convierte la respuesta JSON de /fred/series/observations en un DataFrame."""
    obs = payload.get("observations")
    if obs is None:
        raise IngestionError(f"Respuesta FRED sin 'observations': {str(payload)[:200]}")
    df = pd.DataFrame(obs)
    if df.empty:
        return pd.DataFrame(columns=["value", "realtime_start"]).rename_axis("date")
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"].replace(".", None), errors="coerce")  # '.' = sin dato
    if mode == "alfred":
        df["realtime_start"] = pd.to_datetime(df["realtime_start"])
        # Con output_type=4 cada observación aparece una vez; por seguridad se conserva la primera publicación.
        df = df.sort_values(["date", "realtime_start"]).drop_duplicates("date", keep="first")
        out = df.set_index("date")[["value", "realtime_start"]]
    else:
        out = df.set_index("date")[["value"]]
    out.index.name = "date"
    return out.sort_index()


def _fetch_chunk(series_id: str, mode: str, key: str, obs_start: str | None, obs_end: str | None):
    url = get_sources()["fred"]["api_url"]
    frames, payloads, offset = [], [], 0
    while True:
        params = build_params(series_id, mode, key, offset, obs_start, obs_end)
        resp = http_get(url, params=params, timeout=90, limiter=_limiter())
        payload = resp.json()
        payloads.append(payload)
        part = parse_observations(payload, mode)
        frames.append(part)
        count = int(payload.get("count", len(part)))
        offset += int(payload.get("limit", 100000))
        if offset >= count:
            break
    frames = [f for f in frames if not f.empty]
    return (pd.concat(frames) if frames else parse_observations({"observations": []}, mode)), payloads


def fetch_series(series_id: str, store: RawStore) -> FetchResult:
    cfg = get_sources()["fred"]
    spec = cfg["series"][series_id]
    key = api_key()
    if key is None:
        msg = f"FRED_API_KEY no definida: {series_id} omitida (ver .env.example)"
        return FetchResult("fred", series_id, "skipped", error=msg)
    mode = spec["mode"]
    # ALFRED limita el número de vintages por petición: se trocea por décadas de observación.
    chunks = [(None, None)] if mode == "latest" else [
        (f"{y}-01-01", f"{y + 9}-12-31") for y in range(1950, pd.Timestamp.today().year + 1, 10)]
    frames, payloads = [], []
    try:
        for obs_start, obs_end in chunks:
            df, pl = with_retries(lambda s=obs_start, e=obs_end: _fetch_chunk(series_id, mode, key, s, e),
                                  max_retries=cfg["max_retries"], backoff=cfg["backoff_seconds"],
                                  what=f"fred {series_id} {obs_start or ''}")
            frames.append(df)
            payloads.extend(pl)
        frames = [f for f in frames if not f.empty]
        df = pd.concat(frames) if frames else pd.DataFrame(columns=["value"])
        df = df[~df.index.duplicated(keep="first")].sort_index()
        if df.empty or df["value"].notna().sum() == 0:
            raise IngestionError(f"FRED {series_id}: sin observaciones válidas")
    except Exception as exc:  # noqa: BLE001
        store.log_failure("fred", series_id, str(exc), cfg["api_url"] + f"?series_id={series_id}")
        return FetchResult("fred", series_id, "error", error=str(exc))
    for p in payloads:  # no se guarda la clave en el snapshot
        p.pop("api_key", None)
    content = json.dumps(payloads).encode("utf-8")
    snap = store.save_snapshot("fred", series_id, content, "json",
                               url=cfg["api_url"] + f"?series_id={series_id}&mode={mode}",
                               meta={"rows": len(df), "status": "ok", "mode": mode})
    consolidated, n_rev = merge_into_interim("fred", series_id, df, store, replace=True)
    return FetchResult("fred", series_id, "ok", rows=len(consolidated),
                       first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), raw_file=snap.name, revisions=n_rev)


def fetch_all(store: RawStore, only: list[str] | None = None) -> list[FetchResult]:
    results = []
    for sid in get_sources()["fred"]["series"]:
        if only and sid not in only:
            continue
        res = fetch_series(sid, store)
        log.info("fred  %-8s %s rows=%s last=%s %s", sid, res.status, res.rows, res.last_date, res.error or "")
        results.append(res)
    return results
