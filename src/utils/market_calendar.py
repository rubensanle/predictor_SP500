"""Calendario bursátil de NYSE (XNYS) basado en exchange_calendars.

Se usa para: validar huecos en los datos, detectar sesiones incompletas (la sesión en curso),
calcular la fecha de vencimiento de cada horizonte (t + h sesiones) y la frescura de los datos.
Las sesiones son fechas sin zona horaria (fecha de negociación en Nueva York).
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.utils.config import get_config

try:
    import exchange_calendars as xcals
except ImportError:  # pragma: no cover - dependencia declarada en requirements
    xcals = None

MARKET_TZ = "America/New_York"
ASIA_CALENDARS = ("XTKS", "XASX", "XKRX")   # Tokio (Nikkei), Sídney (ASX) y Seúl (Kospi)


@lru_cache(maxsize=1)
def get_calendar():
    if xcals is None:
        raise ImportError("exchange_calendars no está instalado")
    end = pd.Timestamp.today().normalize() + pd.DateOffset(years=2)
    return xcals.get_calendar("XNYS", start="1950-01-01", end=end.strftime("%Y-%m-%d"))


@lru_cache(maxsize=len(ASIA_CALENDARS))
def _asia_calendar(code: str):
    end = pd.Timestamp.today().normalize() + pd.DateOffset(years=1)
    return xcals.get_calendar(code, start="2000-01-01", end=end.strftime("%Y-%m-%d"))


def _naive(ts) -> pd.Timestamp:
    ts = pd.Timestamp(ts)
    return ts.tz_localize(None) if ts.tzinfo is not None else ts


def sessions(start, end) -> pd.DatetimeIndex:
    s = get_calendar().sessions_in_range(_naive(start).normalize(), _naive(end).normalize())
    return pd.DatetimeIndex(s, freq=None)


def is_session(date) -> bool:
    return bool(get_calendar().is_session(_naive(date).normalize()))


def to_session(date, direction: str = "previous") -> pd.Timestamp:
    return _naive(get_calendar().date_to_session(_naive(date).normalize(), direction=direction))


def add_sessions(date, n: int) -> pd.Timestamp:
    """Sesión situada n sesiones después de `date` (si `date` no es sesión se usa la anterior)."""
    return _naive(get_calendar().session_offset(to_session(date), n))


def session_close_utc(date) -> pd.Timestamp:
    """Hora de cierre (UTC) de la sesión; contempla las sesiones de cierre anticipado."""
    return pd.Timestamp(get_calendar().session_close(_naive(date).normalize()))


def is_early_close(date) -> bool:
    return bool(_naive(date).normalize() in get_calendar().early_closes)


def last_completed_session(now_utc=None) -> pd.Timestamp:
    """Última sesión cuyo cierre (+ margen configurado) ya se ha producido en `now_utc`."""
    buffer = pd.Timedelta(minutes=get_config()["data"]["session_close_buffer_minutes"])
    now = pd.Timestamp.now(tz="UTC") if now_utc is None else pd.Timestamp(now_utc)
    if now.tzinfo is None:
        now = now.tz_localize("UTC")
    today_ny = now.tz_convert(MARKET_TZ).normalize().tz_localize(None)
    candidate = to_session(today_ny, "previous")
    if session_close_utc(candidate) + buffer <= now:
        return candidate
    return _naive(get_calendar().previous_session(candidate))


def sessions_between(start, end) -> int:
    """Número de sesiones en el intervalo (start, end]."""
    start, end = _naive(start).normalize(), _naive(end).normalize()
    if end <= start:
        return 0
    s = sessions(start, end)
    return int((s > start).sum())


def asia_session_expected(date) -> bool:
    """¿Abre alguna bolsa asiática entre el cierre de Nueva York de `date` y el siguiente día laborable?

    Es la misma ventana que usa `clean._asia_overnight`. Si es False, ese cierre nunca tendrá sesión asiática (en la
    práctica, el último del año: el 1 de enero está todo cerrado) y no hay nada que esperar. Ante la duda, True.
    """
    start = _naive(date).normalize()
    days = pd.date_range(start + pd.Timedelta(days=1), start + pd.offsets.BDay(1))
    try:
        return any(_asia_calendar(c).is_session(d) for c in ASIA_CALENDARS for d in days)
    except Exception:  # noqa: BLE001 - fuera del rango del calendario: se espera al dato, como siempre
        return True


def is_session_complete(date, now_utc=None) -> bool:
    return _naive(date).normalize() <= last_completed_session(now_utc)
