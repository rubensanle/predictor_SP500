"""Aplicación en producción de los aumentos del laboratorio APROBADOS explícitamente por el usuario.

El modelo de producción nunca se modifica. Un aumento aprobado es una capa pequeña y versionada que se aplica
encima de su predicción (docs/CONTINUOUS_LEARNING.md):

    clf:  logit(p') = a + b_prod · logit(p) + b_feat · z
    reg:  r'        = a + b_prod · r        + b_feat · z

donde z es la variable candidata estandarizada con la media y desviación del entrenamiento del experimento.

Reglas de seguridad:
- sin `models/adopted.json` o sin entradas activas para el horizonte, devuelve la predicción intacta;
- si la variable falta, es NaN o está desactualizada, se omite ese aumento (con aviso) y se usa la de producción;
- cualquier error dentro de esta capa se captura: nunca invalida la predicción de producción.
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.config import path

log = logging.getLogger(__name__)


def adopted_path() -> Path:
    return path("models") / "adopted.json"


def load_adopted() -> dict:
    p = adopted_path()
    if not p.exists():
        return {"entries": [], "history": []}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.error("models/adopted.json ilegible: %s", exc)
        return {"entries": [], "history": [], "error": str(exc)}
    d.setdefault("entries", [])
    d.setdefault("history", [])
    return d


def _logit(p: float) -> float:
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _feature_value(entry: dict, data: pd.DataFrame) -> tuple[float | None, str | None]:
    """Último valor disponible de la variable del aumento en el panel del día (sin mirar al futuro)."""
    col = entry.get("column")
    if not col or col not in data.columns:
        return None, f"variable {col!r} no disponible hoy"
    s = data[col].dropna()
    if s.empty:
        return None, f"variable {col!r} sin datos"
    last_date, t = s.index[-1], data.index[-1]
    max_stale = int(entry.get("max_staleness_sessions", 5))
    lag = int((data.index > last_date).sum())
    if lag > max_stale:
        return None, f"variable {col!r} desactualizada ({lag} sesiones; último dato {pd.Timestamp(last_date).date()})"
    if last_date > t:  # imposible si el panel es point-in-time; defensa extra contra mirar al futuro
        return None, f"variable {col!r} con fecha posterior a la predicción"
    return float(s.iloc[-1]), None


def apply_adopted(h: int, p_up: float, exp_ret: float, data: pd.DataFrame) -> tuple[float, float, dict]:
    info = {"applied": [], "warnings": []}
    try:
        entries = [e for e in load_adopted().get("entries", [])
                   if e.get("active") and int(e.get("horizon", -1)) == int(h)]
    except Exception as exc:  # noqa: BLE001
        log.exception("Aumentos adoptados no legibles")
        info["warnings"].append(f"Aumentos del laboratorio no aplicados: {exc}")
        return p_up, exp_ret, info
    for e in entries:
        try:
            v, why = _feature_value(e, data)
            if v is None:
                info["warnings"].append(f"Aumento {e.get('id')} omitido: {why}")
                continue
            sd = float(e.get("feature_std") or 0.0)
            if not np.isfinite(v) or sd <= 0:
                info["warnings"].append(f"Aumento {e.get('id')} omitido: valor o escala no válidos")
                continue
            z = (v - float(e.get("feature_mean", 0.0))) / sd
            z = float(np.clip(z, -5, 5))
            a, bp, bf = (float(e["coef"][k]) for k in ("a", "b_prod", "b_feat"))
            if e.get("target") == "clf":
                p_up = 1.0 / (1.0 + math.exp(-(a + bp * _logit(p_up) + bf * z)))
            elif e.get("target") == "reg":
                exp_ret = a + bp * float(exp_ret) + bf * z
            else:
                info["warnings"].append(f"Aumento {e.get('id')} omitido: objetivo desconocido")
                continue
            info["applied"].append(str(e.get("id")))
        except Exception as exc:  # noqa: BLE001 - nunca invalidar producción por esta capa
            log.exception("Aumento %s fallido", e.get("id"))
            info["warnings"].append(f"Aumento {e.get('id')} omitido por error: {exc}")
    return p_up, exp_ret, info
