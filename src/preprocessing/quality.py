"""Validaciones automáticas de calidad de datos.

Cada función devuelve diagnósticos; NINGUNA elimina observaciones por ser extremas
(en mercados financieros pueden ser movimientos reales). Las decisiones de tratamiento
se aplican en `clean.py` y quedan registradas.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.config import path
from src.utils.io import read_jsonl
from src.utils.market_calendar import sessions

PRICE_COLS = ("open", "high", "low", "close", "adj_close")


def latest_snapshot(provider: str, series_id: str) -> dict | None:
    """Última entrada correcta del manifiesto para la serie."""
    entries = [e for e in read_jsonl(path("data_raw") / "manifest.jsonl")
               if e.get("provider") == provider and e.get("series_id") == series_id and e.get("status") == "ok"]
    return entries[-1] if entries else None


def raw_duplicates(provider: str, series_id: str) -> tuple[int, int]:
    """(filas en el último snapshot bruto, fechas duplicadas en él)."""
    snap = latest_snapshot(provider, series_id)
    if snap is None:
        return 0, 0
    fp = Path(path("data_raw")) / snap["file"]
    if not fp.exists():
        return int(snap.get("rows", 0)), 0
    try:
        if fp.suffix == ".csv":
            df = pd.read_csv(fp)
            dates = df.iloc[:, 0]
        elif fp.suffix == ".json":
            payloads = json.loads(fp.read_text(encoding="utf-8"))
            dates = pd.Series([o["date"] for p in payloads for o in p.get("observations", [])])
        else:
            return int(snap.get("rows", 0)), 0
    except Exception:  # noqa: BLE001
        return int(snap.get("rows", 0)), 0
    return int(len(dates)), int(dates.duplicated().sum())


def missing_pct(df: pd.DataFrame) -> dict[str, float]:
    return {c: round(float(df[c].isna().mean() * 100), 3) for c in df.columns}


def invalid_dates(df: pd.DataFrame, today: pd.Timestamp | None = None) -> dict[str, int]:
    today = (today or pd.Timestamp.today()).normalize()
    idx = df.index
    return {
        "future_dates": int((idx > today).sum()),
        "weekend_dates": int((idx.dayofweek >= 5).sum()),
        "unsorted": int(not idx.is_monotonic_increasing),
        "duplicated_index": int(idx.duplicated().sum()),
    }


def calendar_gaps(df: pd.DataFrame, col: str = "close") -> dict[str, object]:
    """Compara las fechas con sesiones NYSE dentro del rango de la serie."""
    s = df[col].dropna() if col in df.columns else df.dropna(how="all")
    if s.empty:
        return {"missing_sessions": 0, "non_session_dates": 0, "missing_examples": []}
    start = max(s.index.min(), pd.Timestamp("1990-01-02"))
    sess = sessions(start, s.index.max())
    present = s.index[s.index >= start]
    missing = sess.difference(present)
    extra = present.difference(sess)
    return {"missing_sessions": int(len(missing)), "non_session_dates": int(len(extra)),
            "missing_examples": [str(d.date()) for d in missing[-5:]],
            "non_session_examples": [str(d.date()) for d in extra[-5:]]}


def ohlc_inconsistencies(df: pd.DataFrame) -> dict[str, int]:
    if not {"open", "high", "low", "close"}.issubset(df.columns):
        return {}
    o, h, l, c = (df[k] for k in ("open", "high", "low", "close"))
    return {
        "high_below_max_oc": int((h < np.maximum(o, c) - 1e-9).sum()),
        "low_above_min_oc": int((l > np.minimum(o, c) + 1e-9).sum()),
        "high_below_low": int((h < l - 1e-9).sum()),
    }


def non_positive_prices(df: pd.DataFrame, cols=PRICE_COLS) -> int:
    present = [c for c in cols if c in df.columns]
    if not present:
        return 0
    return int((df[present] <= 0).any(axis=1).sum())


def extreme_moves(s: pd.Series, sigma: float = 8.0, window: int = 250) -> pd.DataFrame:
    """Movimientos con |r| > sigma * desviación robusta (MAD) móvil. Solo se marcan."""
    s = s.dropna()
    s = s[s > 0]
    r = np.log(s).diff()
    scale = 1.4826 * r.abs().rolling(window, min_periods=60).median().shift(1)
    z = r / scale
    mask = z.abs() > sigma
    return pd.DataFrame({"log_return": r[mask], "robust_z": z[mask]})


def stale_runs(s: pd.Series, min_run: int = 5) -> int:
    """Número de rachas de >= min_run valores idénticos consecutivos (posibles datos congelados)."""
    s = s.dropna()
    if s.empty:
        return 0
    change = s.ne(s.shift()).cumsum()
    runs = s.groupby(change).size()
    return int((runs >= min_run).sum())


def unit_breaks(s: pd.Series, factor: float = 5.0) -> list[str]:
    """Detecta saltos de escala (p. ej. rendimientos ×10) comparando niveles anuales consecutivos."""
    s = s.dropna()
    if len(s) < 500:
        return []
    yearly = s.groupby(s.index.year).median().abs().replace(0, np.nan)
    ratio = yearly / yearly.shift(1)
    # Con niveles cercanos a cero (p. ej. tipos en 2009-2021) el cociente no es informativo.
    meaningful = (yearly > 0.5) & (yearly.shift(1) > 0.5)
    breaks = ratio[meaningful & ((ratio > factor) | (ratio < 1 / factor))]
    return [str(y) for y in breaks.index]


def cross_check_returns(a: pd.Series, b: pd.Series, tol: float = 0.01) -> dict[str, object]:
    """Compara retornos diarios de dos series que deberían moverse igual (p. ej. SPY ajustado vs ^GSPC)."""
    df = pd.concat({"a": a, "b": b}, axis=1).dropna()
    ra, rb = df["a"].pct_change(), df["b"].pct_change()
    diff = (ra - rb).abs()
    bad = diff[diff > tol]
    return {"compared_days": int(diff.notna().sum()), "days_above_tol": int(len(bad)),
            "tolerance": tol, "corr": round(float(ra.corr(rb)), 5),
            "examples": [str(d.date()) for d in bad.index[-5:]]}


def series_summary(df: pd.DataFrame) -> dict[str, object]:
    return {"rows": int(len(df)), "first_date": str(df.index.min().date()) if len(df) else None,
            "last_date": str(df.index.max().date()) if len(df) else None}


def to_csv_text(df: pd.DataFrame) -> str:
    buf = io.StringIO()
    df.to_csv(buf)
    return buf.getvalue()
