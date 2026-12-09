"""Conector entre el asistente y el modelo predictivo de producción (solo lectura).

El asistente NUNCA calcula ni modifica predicciones: lee las publicadas por el flujo diario (registro), su
fiabilidad histórica (`reports/assistant/reliability.json`) y el riesgo. Cada dato sale con su fecha de cálculo,
la versión del modelo y la fecha de los datos, para que la respuesta pueda citarlos y quede claro si están al día.
"""
from __future__ import annotations

import hashlib
import json
import math

import pandas as pd

from src.inference import service
from src.utils.config import horizons, path
from src.utils.io import read_json

HORIZON_TXT = {1: "1 sesión (próximo cierre)", 5: "5 sesiones (≈ 1 semana)", 20: "20 sesiones (≈ 1 mes)",
               60: "60 sesiones (≈ 3 meses)"}


def _clean(v):
    """Convierte tipos de numpy/pandas a tipos JSON y NaN a None."""
    if v is None:
        return None
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):
        try:
            v = v.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    return v


def reliability() -> dict:
    return read_json(path("assistant_reports") / "reliability.json", {}) or {}


def _risk_conf(row: dict) -> dict:
    rc = row.get("risk_confidence") or {}
    if isinstance(rc, str):
        try:
            rc = json.loads(rc)
        except ValueError:
            rc = {}
    return rc


def _prediction_view(row: dict, h: int, rel_h: dict) -> dict:
    p_up = row.get("prob_up")
    vol = row.get("vol_forecast")
    factors = row.get("top_factors") or {}
    sel = factors.get("selected", []) if isinstance(factors, dict) else (factors or [])
    risk_cat = {k: v.get("category") for k, v in (rel_h.get("risk") or {}).items()}
    return _clean({
        "horizon_sessions": h,
        "horizon": HORIZON_TXT.get(h, f"{h} sesiones"),
        "as_of_date": row.get("as_of_date"),
        "target_date": row.get("target_date"),
        "reference_close": row.get("reference_price"),
        "prob_up": p_up,
        "prob_down": None if p_up is None else 1 - float(p_up),
        "expected_return": row.get("expected_return"),
        "range80_return": [row.get("return_low"), row.get("return_high")],
        "range80_method": row.get("range_method"),
        "vol_annualized": vol,
        "typical_move_over_horizon": None if vol is None or pd.isna(vol) else float(vol) * (h / 252) ** 0.5,
        "large_drop_prob": row.get("crash_prob"),
        "large_drop_threshold": row.get("crash_threshold"),
        "direction_reliability": rel_h.get("category", "Evidencia insuficiente"),
        "direction_reliability_reasons": rel_h.get("reasons", []),
        "risk_reliability": risk_cat or _risk_conf(row),
        "main_factors": [{"factor": f.get("label"), "pushes": f.get("direction")} for f in sel],
        "status": row.get("status"),
        "warnings": row.get("warnings") or [],
        "model_version": row.get("model_version"),
        "data_version": row.get("data_version"),
        "training_end": row.get("training_end"),
        "computed_at_utc": row.get("created_at_utc"),
    })


def current_predictions(h: int | None = None) -> dict:
    """Última predicción válida por horizonte con su fiabilidad, incertidumbre y metadatos."""
    latest = service.latest_valid_by_horizon()
    rel = reliability().get("horizons", {})
    health = service.health()
    out = {"data_status": health.get("status", "desconocido"), "checked_at_utc": health.get("generated_at_utc"),
           "reliability_generated_at_utc": reliability().get("generated_at_utc"), "horizons": {}, "notes": []}
    for hh in ([h] if h else horizons()):
        item = latest.get(hh)
        if not item or not item.get("latest_valid"):
            out["horizons"][str(hh)] = {"available": False, "reason": "No hay ninguna predicción válida registrada."}
            continue
        view = _prediction_view(item["latest_valid"], hh, rel.get(str(hh), {}))
        last = item["latest"]
        if last.get("status") == "invalid":
            view["notice"] = (f"La predicción más reciente ({last.get('as_of_date')}) se marcó como no válida: "
                              f"{last.get('invalid_reason') or 'datos no fiables'}. Se muestra la última válida.")
        out["horizons"][str(hh)] = view
    out["notes"] = [
        "prob_up es la probabilidad estimada hoy; direction_reliability resume cómo se han comportado fuera de "
        "muestra las probabilidades de este modelo; range80_return y vol_annualized describen la incertidumbre.",
        "Las rentabilidades son simples sobre el cierre de referencia, sin dividendos, costes ni impuestos.",
    ]
    return out


def prediction_history(h: int, limit: int = 30) -> dict:
    """Predicciones oficiales recientes a ese plazo con su resultado real si ya vencieron."""
    df = service.predictions_frame()
    if df.empty:
        return {"horizon_sessions": h, "rows": [], "summary": {"n_evaluated": 0}}
    g = df[(df["horizon"] == h) & (df.get("official", True))].sort_values("as_of_date").tail(max(1, min(limit, 500)))
    rows = []
    for r in g.to_dict("records"):
        rows.append(_clean({
            "as_of_date": r["as_of_date"], "target_date": r["target_date"], "prob_up": r["prob_up"],
            "expected_return": r["expected_return"], "range80": [r.get("return_low"), r.get("return_high")],
            "status": r["status"], "realized_return": r.get("realized_return"),
            "direction_correct": None if pd.isna(r.get("direction_correct")) else bool(r.get("direction_correct")),
            "in_range80": None if pd.isna(r.get("in_range")) else bool(r.get("in_range")),
            "model_version": r["model_version"]}))
    live = (reliability().get("horizons", {}).get(str(h), {}) or {}).get("live", {"n": 0})
    return {"horizon_sessions": h, "rows": rows, "summary": _clean(live),
            "note": ("Con menos de 30 evaluaciones en vivo el histórico es anecdótico: la fiabilidad se juzga sobre "
                     "todo con la evaluación fuera de muestra desde 2010.")}


def model_info() -> dict:
    meta = service.model_metadata()
    prod = read_json(path("models") / "production.json", {}) or {}
    adopted = read_json(path("models") / "adopted.json", {}) or {}
    rel = reliability().get("horizons", {})
    hz = {}
    for h in horizons():
        m = (meta.get("horizons") or {}).get(str(h), {})
        sel = m.get("selection") or {}
        clf, reg = m.get("clf") or {}, m.get("reg") or {}
        hz[str(h)] = {"direction_model": sel.get("clf_candidate") or clf.get("model"),
                      "return_model": sel.get("reg_model") or reg.get("model"),
                      "training_period": [clf.get("train_start"), clf.get("train_end")],
                      "nowcast": bool(m.get("nowcast")),
                      "direction_reliability": (rel.get(str(h)) or {}).get("category")}
    return _clean({"version": prod.get("version") or meta.get("version"), "trained_at_utc": meta.get("created_at_utc"),
                   "last_data_date_at_training": meta.get("last_data_date"), "horizons": hz,
                   "adopted_lab_adjustments": [e for e in adopted.get("entries", []) if e.get("active")],
                   "evaluation_windows": {"seleccion": "2010-2020 (validación walk-forward)",
                                          "test": "2021-hoy (solo informe, nunca para seleccionar)"}})


def snapshot() -> dict:
    """Foto completa y congelable del estado del modelo (para el diario de decisiones)."""
    snap = {"predictions": current_predictions(), "model": model_info(), "regime": service.current_regime()}
    snap = _clean(snap)
    blob = json.dumps(snap, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return {"snapshot": snap, "sha256": hashlib.sha256(blob).hexdigest()}
