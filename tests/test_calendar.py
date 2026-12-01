"""Tests del calendario bursátil."""
from __future__ import annotations

import pandas as pd

from src.utils import market_calendar as mc


def test_sessions_and_holidays():
    s = mc.sessions("2024-12-23", "2024-12-31")
    assert pd.Timestamp("2024-12-25") not in s and len(s) == 6
    assert not mc.is_session("2024-07-04")
    assert mc.add_sessions("2024-12-24", 1) == pd.Timestamp("2024-12-26")
    assert mc.is_early_close("2024-11-29")


def test_last_completed_session_respects_close():
    # 2024-12-02 (lunes) a las 15:00 NY: aún abierto -> la última sesión completa es el viernes 29.
    assert mc.last_completed_session(pd.Timestamp("2024-12-02 20:00", tz="UTC")) == pd.Timestamp("2024-11-29")
    # A las 17:30 NY ya está cerrada (cierre 16:00 + 45 min de margen)
    assert mc.last_completed_session(pd.Timestamp("2024-12-02 22:30", tz="UTC")) == pd.Timestamp("2024-12-02")
    # Fin de semana
    assert mc.last_completed_session(pd.Timestamp("2024-12-07 15:00", tz="UTC")) == pd.Timestamp("2024-12-06")


def test_sessions_between():
    assert mc.sessions_between(pd.Timestamp("2024-12-20"), pd.Timestamp("2024-12-27")) == 4
    assert mc.sessions_between(pd.Timestamp("2024-12-27"), pd.Timestamp("2024-12-27")) == 0
