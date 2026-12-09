"""Actualización diaria de los informes agregados que usa el asistente (se llama al final de run_daily).

Cada paso va aislado: un fallo aquí se registra y no afecta a las predicciones ni a los demás pasos.
Solo se escriben agregados y parámetros derivados en `reports/assistant/` (publicables; sin series diarias).
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


def refresh_assistant_reports() -> dict:
    out: dict = {}
    try:
        from src.evaluation.prediction_reliability import build_prediction_reliability
        rel = build_prediction_reliability()
        out["reliability"] = {h: e["category"] for h, e in rel["horizons"].items()}
    except Exception as exc:  # noqa: BLE001
        log.warning("Fiabilidad no actualizada: %s", exc)
        out["reliability"] = {"error": f"{type(exc).__name__}: {exc}"}
    try:
        from src.simulation.market_model import build_market_model
        mm = build_market_model()
        out["market_model"] = {"as_of": mm.get("as_of_date"), "garch": bool(mm.get("garch"))}
    except ImportError:
        pass
    except Exception as exc:  # noqa: BLE001
        log.warning("Parámetros del simulador no actualizados: %s", exc)
        out["market_model"] = {"error": f"{type(exc).__name__}: {exc}"}
    return out
