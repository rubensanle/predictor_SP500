"""Datos externos verificables para el asistente (FRED) con su fuente y fecha.

La clave de FRED se lee de la variable de entorno configurada (`FRED_API_KEY`); nunca se registra ni se muestra.
Las series se descargan bajo demanda y se guardan en caché en memoria durante la sesión.
"""
from __future__ import annotations

import time
from functools import lru_cache

import pandas as pd

_CACHE_TTL = 6 * 3600
_cache: dict[tuple, tuple[float, pd.Series]] = {}

# Series útiles para el análisis macro (identificador FRED → descripción en español).
MACRO_SERIES = {
    "CPIAUCSL": "IPC de EE. UU. (índice, desestacionalizado)",
    "CPILFESL": "IPC subyacente de EE. UU. (sin alimentos ni energía)",
    "PCEPILFE": "Deflactor del consumo subyacente (PCE core)",
    "UNRATE": "Tasa de paro de EE. UU. (%)",
    "PAYEMS": "Empleo no agrícola (miles)",
    "DFF": "Tipo de fondos federales efectivo (%)",
    "DGS2": "Bono del Tesoro a 2 años (%)",
    "DGS10": "Bono del Tesoro a 10 años (%)",
    "T10Y2Y": "Pendiente 10 años - 2 años (pp)",
    "T10YIE": "Inflación esperada a 10 años implícita (%)",
    "BAA10Y": "Diferencial Baa - bono a 10 años (pp)",
    "BAMLH0A0HYM2": "Diferencial del high yield de EE. UU. (pp)",
    "NFCI": "Condiciones financieras de Chicago (NFCI)",
    "INDPRO": "Producción industrial de EE. UU. (índice)",
    "UMCSENT": "Confianza del consumidor de Michigan",
    "GDPC1": "PIB real de EE. UU. (trimestral, miles de millones de $ encadenados)",
    "DEXUSEU": "Tipo de cambio: dólares por euro",
    "ECBDFR": "Tipo de la facilidad de depósito del BCE (%)",
    "CP0000EZ19M086NEST": "IPC armonizado de la zona euro (índice)",
}


class ResearchError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _fred_mod():
    from src.ingestion import fred
    return fred


def fred_series(series_id: str, start: str | None = None) -> pd.Series:
    """Serie de FRED (última versión publicada). Lanza ResearchError si no hay clave o falla la descarga."""
    series_id = series_id.strip().upper()
    if not series_id.replace("_", "").isalnum() or len(series_id) > 40:
        raise ResearchError("Identificador de serie no válido")
    key_t = (series_id, start)
    hit = _cache.get(key_t)
    if hit and time.time() - hit[0] < _CACHE_TTL:
        return hit[1]
    fred = _fred_mod()
    from src.utils.config import get_config
    get_config()  # carga .env sin sobrescribir variables existentes
    key = fred.api_key()
    if not key:
        raise ResearchError("No hay clave de FRED configurada (FRED_API_KEY)")
    try:
        df, _ = fred._fetch_chunk(series_id, "fred", key, start, None)
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).replace(key, "***")
        raise ResearchError(f"No se pudo descargar {series_id} de FRED: {msg[:200]}") from None
    s = df["value"].dropna().astype(float)
    s.name = series_id
    _cache[key_t] = (time.time(), s)
    return s


def fred_latest(series_id: str, observations: int = 12) -> dict:
    """Últimas observaciones de una serie de FRED con su fuente (para citar)."""
    series_id = series_id.strip().upper()
    if series_id not in MACRO_SERIES:
        raise ResearchError(f"Serie no permitida. Opciones: {', '.join(MACRO_SERIES)}")
    n = max(1, min(int(observations), 36))
    start = (pd.Timestamp.now() - pd.DateOffset(years=max(3, n // 12 + 2))).strftime("%Y-%m-%d")
    s = fred_series(series_id, start=start)
    if s.empty:
        raise ResearchError(f"{series_id} no tiene datos recientes")
    tail = s.tail(n)
    out = {"series_id": series_id, "description": MACRO_SERIES[series_id],
           "source": "FRED, Federal Reserve Bank of St. Louis",
           "url": f"https://fred.stlouisfed.org/series/{series_id}",
           "observations": [{"date": str(d.date()), "value": round(float(v), 6)} for d, v in tail.items()],
           "last_date": str(s.index[-1].date()), "retrieved_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%MZ"),
           "note": "Última versión publicada (los datos macro pueden revisarse después)."}
    # Variación interanual para índices de precios y niveles mensuales
    if series_id in ("CPIAUCSL", "CPILFESL", "PCEPILFE", "CP0000EZ19M086NEST", "INDPRO", "PAYEMS"):
        yoy = s.pct_change(12, fill_method=None).dropna()
        if len(yoy):
            out["yoy_last"] = {"date": str(yoy.index[-1].date()), "value_pct": round(float(yoy.iloc[-1] * 100), 3)}
    return out
