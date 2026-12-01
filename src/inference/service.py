"""Capa de acceso a datos de solo lectura para la aplicación web y la API.

Nunca calcula predicciones nuevas: solo lee artefactos persistidos (registro, métricas, salud).
Todas las funciones toleran artefactos ausentes y devuelven estructuras vacías.
"""
from __future__ import annotations

import json

import pandas as pd

from src.inference.registry import PredictionRegistry
from src.utils.config import horizons, path
from src.utils.io import read_json, read_parquet

HORIZON_UI = {1: "1 día", 5: "5 días", 20: "1 mes", 60: "3 meses"}


def _loads(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return v


def predictions_frame() -> pd.DataFrame:
    try:
        df = PredictionRegistry().frame()
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    if not df.empty:
        df["top_factors"] = df["top_factors"].map(_loads)
        df["warnings"] = df["warnings"].map(_loads)
    return df


def latest_valid_by_horizon() -> dict[int, dict]:
    """Última predicción por horizonte; si la última es inválida se devuelve también la última válida."""
    df = predictions_frame()
    out: dict[int, dict] = {}
    if df.empty:
        return out
    df = df.sort_values(["as_of_date", "created_at_utc"])
    for h in horizons():
        g = df[df["horizon"] == h]
        if g.empty:
            continue
        last = g.iloc[-1].to_dict()
        valid = g[g["status"] != "invalid"]
        out[h] = {"latest": last, "latest_valid": valid.iloc[-1].to_dict() if len(valid) else None}
    return out


def metrics_summary() -> dict:
    return read_json(path("reports") / "metrics_summary.json", {})


def risk_summary() -> dict:
    return read_json(path("reports") / "risk_summary.json", {})


def health() -> dict:
    return read_json(path("reports") / "monitoring" / "health.json", {})


def model_metadata() -> dict:
    prod = read_json(path("models") / "production.json")
    if not prod:
        return {}
    return read_json(path("models") / prod["version"] / "metadata.json", {})


def feature_catalog() -> dict:
    return read_json(path("reports") / "feature_catalog.json", {})


def data_quality() -> dict:
    return read_json(path("reports") / "data_quality.json", {})


def price_history(n: int = 500) -> pd.DataFrame:
    p = path("data_processed") / "dataset.parquet"
    if not p.exists():
        p = path("data_processed") / "app_snapshot.parquet"
    if not p.exists():
        return pd.DataFrame()
    cols = ["close", "vix_level", "rv_20", "dist_sma200", "ret_20d", "ret_60d"]
    df = read_parquet(p)
    return df[[c for c in cols if c in df.columns]].tail(n)


def backtest_series(h: int, candidate: str | None = None, start: str = "2010-01-01") -> pd.DataFrame:
    """Predicciones OOS del backtest para el candidato (por defecto, el seleccionado)."""
    p = path("data_processed") / "backtest" / "oos_predictions.parquet"
    if not p.exists():
        return pd.DataFrame()
    sel = metrics_summary().get("selection", {}).get(str(h), {})
    candidate = candidate or sel.get("clf_candidate")
    if not candidate:
        return pd.DataFrame()
    model, cal = (candidate.split("+") + ["none"])[:2]
    df = read_parquet(p)
    df = df[(df["horizon"] == h) & (df["task"] == "clf") & (df["model"] == model)]
    df = df[pd.to_datetime(df["date"]) >= pd.Timestamp(start)]
    out = pd.DataFrame({"date": pd.to_datetime(df["date"]), "prob_up": df[f"pred_{cal}"], "y": df["y"]})
    reg = read_parquet(p)
    reg = reg[(reg["horizon"] == h) & (reg["task"] == "reg") & (reg["model"] == sel.get("reg_model", "hist_mean"))]
    reg = reg.set_index(pd.to_datetime(reg["date"]))
    out = out.set_index("date")
    out["expected_return"] = reg["pred"].reindex(out.index)
    out["realized_return"] = reg["y"].reindex(out.index)
    return out
