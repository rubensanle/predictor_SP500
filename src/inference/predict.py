"""Generación de predicciones para la última sesión cerrada.

Contrato de salida estable (independiente del algoritmo), por horizonte:
  prob_up, prob_down (= 1 - prob_up), expected_return, return_low/high (rango empírico 80 %),
  reference_price, as_of_date, target_date, model_version, data_version, top_factors, confidence_level.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.explainability.explain import top_factors
from src.inference.registry import PredictionRegistry
from src.models.experiments import load_dataset
from src.models.production import load_production
from src.utils.config import horizons, path
from src.utils.io import read_json, utc_now_str
from src.utils.logging_setup import get_logger
from src.utils.market_calendar import add_sessions

log = get_logger(__name__)


def _predict_one(part: dict, x: pd.DataFrame, task: str, data: pd.DataFrame | None = None) -> float:
    from src.models.blockb import predict_part
    return predict_part(part, x, task, data)


def _factors(part: dict, x: pd.DataFrame) -> list[dict]:
    """Principales factores de la predicción del modelo de dirección (vacío si no usa variables)."""
    if part.get("adapter") is not None:
        return top_factors(part["adapter"], x)
    if part.get("model") == "asia_shift":
        from src.models.asia_shift import factors
        return factors(part, x)
    return []


def _prob(art_clf: dict, cal, x: pd.DataFrame) -> float:
    p = _predict_one(art_clf, x, "clf")
    if cal is not None:
        p = float(cal.transform(np.array([p]))[0])
    return float(np.clip(p, 1e-3, 1 - 1e-3))


def make_predictions(health: dict | None = None, now_utc: str | None = None,
                     allow_missing_asia: bool = False) -> list[dict]:
    """Calcula las predicciones de los 4 horizontes para la última fila del dataset.

    Si un horizonte usa la sesión asiática posterior al cierre (nowcast) y esta aún no está disponible, la
    predicción se marca 'deferred' y NO se registra: la ejecución programada (11:30) la registrará con la
    información completa (el registro no admite duplicados por fecha, horizonte y versión). Si no va a haber
    sesión asiática porque todas esas bolsas cierran por festivo, se predice sin ella, igual que en el backtest.
    """
    data = load_dataset()
    meta, arts = load_production()
    t = data.index.max()
    asia_ok = "asia_mean_ret" in data.columns and pd.notna(data.loc[t, "asia_mean_ret"])
    # ¿Se emite antes de la apertura de la primera sesión objetivo? Si no, no es una predicción ex ante.
    from src.utils.market_calendar import add_sessions, asia_session_expected, get_calendar
    now = pd.Timestamp(now_utc) if now_utc else pd.Timestamp.now(tz="UTC")
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    first_target = add_sessions(t, 1)
    asia_holiday = not asia_ok and not asia_session_expected(t)
    after_open = now >= pd.Timestamp(get_calendar().session_open(first_target))
    x = data.loc[[t]]
    ref_price = float(data.loc[t, "close"])
    health = health or {}
    allowed = health.get("predictions_allowed", True)
    warnings = [c["message"] for c in health.get("checks", []) if c.get("status") in ("warning", "critical")]
    out = []
    for h in horizons():
        art, hm = arts[h], meta["horizons"][str(h)]
        rec = {"created_at_utc": now_utc or utc_now_str(), "as_of_date": str(t.date()), "horizon": h,
               "target_date": str(add_sessions(t, h).date()), "reference_price": ref_price,
               "clf_model": art["clf"]["model"], "calibration": art["calibration"], "reg_model": art["reg"]["model"],
               "model_version": meta["version"], "data_version": meta.get("data_version"),
               "dataset_version": meta.get("dataset_version"), "training_end": art["clf"]["train_end"],
               "confidence_level": (hm.get("confidence") or {}).get("level"), "warnings": warnings}
        if not allowed:
            rec.update({"status": "invalid", "invalid_reason": "Datos no fiables según la monitorización: "
                        + "; ".join(warnings)[:500]})
            out.append(rec)
            continue
        if after_open:
            rec["warnings"] = list(warnings) + [f"Emitida después de la apertura de Nueva York del {first_target.date()}: "
                                                "no es una predicción ex ante para esa sesión"]
            if h == 1:
                rec.update({"status": "invalid", "invalid_reason": "Emitida después de la apertura de la sesión objetivo"})
                out.append(rec)
                continue
        if hm.get("nowcast") and asia_holiday:
            note = ("Sin sesión asiática posterior al cierre: festivo en Tokio, Sídney y Seúl. La estimación se calcula "
                    "sin ese dato")
            rec["warnings"] = [*rec["warnings"], note]
        elif hm.get("nowcast") and not asia_ok and not allow_missing_asia:
            rec.update({"status": "deferred", "invalid_reason": "Sesión asiática posterior al cierre aún no disponible"})
            out.append(rec)
            continue
        try:
            p_up = _prob(art["clf"], art["calibrator"], x)
            exp_ret = _predict_one(art["reg"], x, "reg")
            # Aumentos del laboratorio aprobados explícitamente por el usuario (models/adopted.json). Sin ninguno
            # aprobado, no hace nada. Si su variable falta o está desactualizada, se usa la predicción de producción.
            from src.lab.apply import apply_adopted
            p_up, exp_ret, lab = apply_adopted(h, p_up, exp_ret, data)
            if lab["applied"]:
                rec["model_version"] = f"{meta['version']}+" + "+".join(lab["applied"])
            if lab["warnings"]:
                rec["warnings"] = list(rec["warnings"]) + lab["warnings"]
            q = hm.get("residual_q10_q90") or [np.nan, np.nan]
            factors = _factors(art["clf"], x)
            rec.update({"prob_up": p_up, "prob_down": 1.0 - p_up, "expected_return": exp_ret,
                        "return_low": exp_ret + q[0], "return_high": exp_ret + q[1],
                        "top_factors": {"selected": factors, "challenger": []}, "status": "pending"})
            if art.get("risk") is not None:
                from src.models.risk import predict_risk
                rr = predict_risk(art["risk"], data, h)
                rec.update({"vol_forecast": rr["vol_forecast"], "crash_prob": rr["crash_prob"],
                            "crash_threshold": rr["crash_threshold"], "range_method": rr["range_method"],
                            "return_low": rr["return_low"], "return_high": rr["return_high"],
                            "risk_confidence": (hm.get("risk") or {}).get("confidence")})
            ch = art.get("challenger")
            if ch is not None:
                rec["challenger_model"] = f"{ch['clf']['model']}+{ch['calibration']}"
                rec["challenger_prob_up"] = _prob(ch["clf"], ch["calibrator"], x)
                rec["challenger_expected_return"] = _predict_one(ch["reg"], x, "reg")
                rec["top_factors"] = {"selected": factors,
                                      "challenger": top_factors(ch["clf"]["adapter"], x)}
        except Exception as exc:  # noqa: BLE001 - una predicción fallida se registra como inválida
            log.exception("Predicción h=%d fallida", h)
            rec.update({"status": "invalid", "invalid_reason": f"Error de predicción: {exc}"[:500]})
        out.append(rec)
    return out


def predict_and_register(health: dict | None = None) -> list[dict]:
    reg = PredictionRegistry()
    recs = make_predictions(health)
    for r in recs:
        if r["status"] == "deferred":
            r["id"], r["created"] = None, False
            log.warning("Predicción h=%d aplazada: %s", r["horizon"], r["invalid_reason"])
            continue
        rid, created = reg.insert(r)
        r["id"], r["created"] = rid, created
        log.info("Predicción h=%d as_of=%s status=%s p_up=%s nueva=%s", r["horizon"], r["as_of_date"], r["status"],
                 None if r.get("prob_up") is None else round(r["prob_up"], 4), created)
    return recs


def latest_predictions() -> pd.DataFrame:
    """Última predicción registrada por horizonte (para la app y la API)."""
    df = PredictionRegistry().frame()
    if df.empty:
        return df
    df = df.sort_values(["as_of_date", "created_at_utc"])
    return df.groupby("horizon").tail(1).set_index("horizon").sort_index()


def model_metadata() -> dict:
    prod = read_json(path("models") / "production.json")
    if not prod:
        return {}
    return read_json(path("models") / prod["version"] / "metadata.json", {})
