"""API REST de solo lectura (FastAPI) para servir predicciones y metadatos.

Separa el backend del frontend para facilitar la evolución a la versión B. La app Streamlit puede
funcionar sin esta API (lee la misma capa `src.inference.service`).

Arranque:  uvicorn src.api.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import math

import pandas as pd
from fastapi import FastAPI, HTTPException, Query

from src.inference import service
from src.utils.config import get_config, horizons

DISCLAIMER = ("Herramienta informativa y experimental. No constituye asesoramiento financiero, recomendación "
              "personalizada ni garantía de resultados.")

app = FastAPI(title="S&P 500 Predictor API", version=get_config()["project"]["version"],
              description=DISCLAIMER)


def _clean(obj):
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return obj


@app.get("/health")
def get_health() -> dict:
    h = service.health()
    return _clean({"status": h.get("status", "unknown"), "predictions_allowed": h.get("predictions_allowed"),
                   "generated_at_utc": h.get("generated_at_utc"), "checks": h.get("checks", [])})


@app.get("/predictions/latest")
def latest() -> dict:
    data = service.latest_valid_by_horizon()
    if not data:
        raise HTTPException(status_code=404, detail="No hay predicciones registradas")
    return _clean({"disclaimer": DISCLAIMER, "zero_return_convention": "P(bajada) = P(retorno <= 0)",
                   "predictions": {str(h): v for h, v in data.items()}})


@app.get("/predictions/history")
def history(horizon: int | None = Query(default=None), status: str | None = Query(default=None)) -> dict:
    if horizon is not None and horizon not in horizons():
        raise HTTPException(status_code=400, detail=f"Horizonte no válido; use {horizons()}")
    df = service.predictions_frame()
    if not df.empty:
        if horizon is not None:
            df = df[df["horizon"] == horizon]
        if status is not None:
            df = df[df["status"] == status]
    return _clean({"n": int(len(df)), "items": df.to_dict(orient="records") if not df.empty else []})


@app.get("/metrics")
def metrics() -> dict:
    m = service.metrics_summary()
    if not m:
        raise HTTPException(status_code=404, detail="No hay métricas generadas")
    return _clean({"generated_at_utc": m.get("generated_at_utc"), "windows": m.get("windows"),
                   "selection": m.get("selection"),
                   "confidence": {h: v.get("confidence") for h, v in m.get("horizons", {}).items()}})


@app.get("/model")
def model() -> dict:
    meta = service.model_metadata()
    if not meta:
        raise HTTPException(status_code=404, detail="No hay modelo en producción")
    slim = {k: v for k, v in meta.items() if k != "horizons"}
    slim["horizons"] = {h: {"clf_model": v["clf"]["model"], "calibration": v["calibration"],
                            "reg_model": v["reg"]["model"], "train_end": v["clf"]["train_end"],
                            "confidence": v.get("confidence")} for h, v in meta.get("horizons", {}).items()}
    return _clean(slim)
