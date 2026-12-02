"""Entrenamiento, versionado y carga de los modelos de producción.

Para cada horizonte se entrenan, con TODAS las observaciones cuyo objetivo ya ha vencido:
  - el modelo de clasificación seleccionado (+ su calibrador, ajustado con las predicciones OOS
    históricas del backtest walk-forward),
  - el modelo de regresión seleccionado,
  - un modelo "challenger" (mejor GBM en validación) que se muestra solo como referencia experimental.

Artefactos: models/<version>/... + models/registry.json + models/production.json (versión activa).
"""
from __future__ import annotations

import hashlib
import json

import joblib
import numpy as np
import pandas as pd

from src.calibration.calibrators import Calibrator
from src.evaluation import compare as cmp
from src.explainability.explain import global_importance, save_importance_figure
from src.models.experiments import best_params, chosen_feature_set, feature_set, load_dataset
from src.models.factory import GBM, ModelAdapter
from src.utils.config import get_config, horizons, path
from src.utils.io import read_json, utc_now_str, write_json
from src.utils.logging_setup import get_logger

log = get_logger(__name__)


def _version_id(payload: dict) -> str:
    h = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:8]
    return f"v{pd.Timestamp.utcnow().strftime('%Y%m%d')}-{h}"


def _train(data: pd.DataFrame, model: str, task: str, h: int) -> dict:
    """Entrena un modelo con todos los objetivos vencidos. Devuelve artefacto + metadatos."""
    from src.models import blockb, blockc, blockd
    if model in blockd.D_NAMES:
        return blockd.train_d_part(data, model, task, h, _train)
    if model in blockc.C_NAMES:
        return blockc.train_c_part(data, model, task, h, _train)
    if model in blockb.B_NAMES:
        return blockb.train_b_part(data, model, task, h, _train)
    ycol = f"up_{h}" if task == "clf" else f"ret_{h}"
    train_start = pd.Timestamp(get_config()["validation"]["train_start"])
    rows = data[(data.index >= train_start) & data[ycol].notna()]
    if model in ("zero", "hist_mean"):
        return {"adapter": None, "model": model, "features": [], "params": {}, "feature_set": "-",
                "n_train": int(len(rows)), "train_start": str(rows.index.min().date()),
                "train_end": str(rows.index.max().date()),
                "hist_mean_value": float(rows[ycol].mean()) if model == "hist_mean" else None}
    params = best_params(task, model, h)
    fset = chosen_feature_set(task, model, h)
    feats = feature_set(data, fset)
    adapter = ModelAdapter(model, task, params, seed=int(get_config()["project"]["seed"]),
                           n_jobs=int(get_config()["project"].get("model_n_jobs", 4)))
    adapter.fit(rows[feats], rows[ycol])
    sample = rows[feats].tail(1500)
    return {"adapter": adapter, "model": model, "features": feats, "params": params, "feature_set": fset,
            "n_train": int(len(rows)), "train_start": str(rows.index.min().date()),
            "train_end": str(rows.index.max().date()), "global_importance": global_importance(adapter, sample)}


def _meta_clean(obj):
    """Copia serializable de un artefacto: elimina modelos ajustados y objetos no JSON (recursivo)."""
    if isinstance(obj, dict):
        return {k: _meta_clean(v) for k, v in obj.items() if k not in ("adapter", "meta")}
    if isinstance(obj, (list, tuple)):
        return [_meta_clean(v) for v in obj]
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, (np.integer, np.floating)):
        return obj.item()
    return str(type(obj).__name__)


def uses_asia(part: dict | None) -> bool:
    """True si el componente (o alguno de sus subcomponentes) usa variables de la sesión asiática."""
    if not part:
        return False
    if any(str(f).startswith("asia_") for f in part.get("features", [])):
        return True
    subs = part.get("components", []) + part.get("signals", []) + [part.get("base"), part.get("mu")]
    return any(uses_asia(sp) for sp in subs if isinstance(sp, dict))


def _calibrator(long: pd.DataFrame, model: str, method: str, h: int) -> Calibrator | None:
    if method == "none" or model in ("zero", "hist_mean", "hist_mean_long"):
        return None
    # Calibrador entrenado con TODAS las predicciones OOS vencidas del candidato (backtest walk-forward).
    df = long[(long["horizon"] == h) & (long["task"] == "clf") & (long["model"] == model) & long["y"].notna()]
    return Calibrator(method).fit(df["pred"].values, df["y"].values)


def train_production() -> dict:
    data = load_dataset()
    sel_doc = read_json(path("models") / "selection.json")
    if sel_doc is None:
        raise FileNotFoundError("Falta models/selection.json: ejecute scripts.run_experiments --stage report")
    selection = {int(k): v for k, v in sel_doc["selection"].items()}
    summary = read_json(path("reports") / "metrics_summary.json", {})
    long = cmp.load_oos()
    vs, ve = cmp.windows()["validation"]
    data_info = read_json(path("data_processed") / "last_observation.json", {})
    catalog = read_json(path("reports") / "feature_catalog.json", {})
    payload = {"selection": selection, "data_version": data_info.get("data_version"),
               "dataset_version": catalog.get("dataset_version"), "config": get_config()}
    version = _version_id(payload)
    vdir = path("models") / version
    vdir.mkdir(parents=True, exist_ok=True)
    meta = {"version": version, "created_at_utc": utc_now_str(), "data_version": data_info.get("data_version"),
            "dataset_version": catalog.get("dataset_version"), "last_data_date": str(data.index.max().date()),
            "horizons": {}}
    from src.models.risk import train_risk_production
    risk_parts = train_risk_production(data)  # bloque A (vacío si no se ha ejecutado la etapa 'risk')
    for h in horizons():
        s = selection[h]
        clf = _train(data, s["clf_model"], "clf", h)
        reg = _train(data, s["reg_model"], "reg", h)
        cal = _calibrator(long, s["clf_model"], s["calibration"], h)
        # Challenger: mejor GBM (con su calibración) en validación, aunque no supere al baseline.
        wc = cmp.wide(long, h, "clf", vs, ve)
        gbm_c = [c for c in cmp.candidates(wc) if c.split("+")[0] in GBM]
        ll = {c: float(np.mean(cmp._logloss_vec(wc[c].values, wc["y"].values))) for c in gbm_c}
        ch_c = min(ll, key=ll.get)
        ch_model, ch_cal = ch_c.split("+")[0], (ch_c.split("+")[1] if "+" in ch_c else "none")
        wr = cmp.wide(long, h, "reg", vs, ve)
        ch_reg = min([c for c in cmp.candidates(wr) if c in GBM],
                     key=lambda c: float(np.mean((wr["y"] - wr[c]) ** 2)))
        challenger = None
        if not (ch_model == s["clf_model"] and ch_cal == s["calibration"]):
            challenger = {"clf": _train(data, ch_model, "clf", h), "reg": _train(data, ch_reg, "reg", h),
                          "calibrator": _calibrator(long, ch_model, ch_cal, h), "calibration": ch_cal}
        art = {"clf": clf, "reg": reg, "calibrator": cal, "calibration": s["calibration"], "challenger": challenger,
               "risk": risk_parts[h][0] if h in risk_parts else None}
        joblib.dump(art, vdir / f"h{h}.joblib")
        panels = [(f"Seleccionado: {clf['model']}", clf.get("global_importance", []))]
        if challenger is not None:
            panels.append((f"Experimental: {challenger['clf']['model']}",
                           challenger["clf"].get("global_importance", [])))
        save_importance_figure(panels, f"Importancia global h={h}", path("figures") / f"importance_h{h}.png")
        hs = summary.get("horizons", {}).get(str(h), {})

        def _m(d):
            return _meta_clean(d)

        meta["horizons"][str(h)] = {
            "clf": _m(clf), "reg": _m(reg), "calibration": s["calibration"],
            "selection": s, "confidence": hs.get("confidence"),
            "residual_q10_q90": hs.get("test", {}).get("residual_q10_q90"),
            "challenger": None if challenger is None else {
                "clf": _m(challenger["clf"]), "reg": _m(challenger["reg"]), "calibration": ch_cal,
                "val_log_loss": ll[ch_c]},
            "risk": risk_parts[h][1] if h in risk_parts else None,
            "nowcast": bool(uses_asia(clf) or uses_asia(reg) or
                            (h in risk_parts and (uses_asia(risk_parts[h][0]["vol"]) or
                                                  uses_asia(risk_parts[h][0]["crash"])))),
        }
        log.info("Producción h=%d: clf=%s(%s) reg=%s challenger=%s", h, s["clf_model"], s["calibration"],
                 s["reg_model"], ch_c if challenger else "-")
    write_json(meta, vdir / "metadata.json")
    reg_path = path("models") / "registry.json"
    registry = read_json(reg_path, {"versions": []})
    # Misma configuración + mismos datos => mismo identificador: se actualiza la entrada en lugar de duplicarla.
    registry["versions"] = [v for v in registry["versions"] if v["version"] != version]
    registry["versions"].append({"version": version, "created_at_utc": meta["created_at_utc"],
                                 "data_version": meta["data_version"], "last_data_date": meta["last_data_date"]})
    write_json(registry, reg_path)
    write_json({"version": version, "activated_at_utc": utc_now_str()}, path("models") / "production.json")
    return meta


def load_production() -> tuple[dict, dict[int, dict]]:
    prod = read_json(path("models") / "production.json")
    if prod is None:
        raise FileNotFoundError("No hay modelo en producción (ejecute scripts.train_production)")
    vdir = path("models") / prod["version"]
    meta = read_json(vdir / "metadata.json")
    arts = {h: joblib.load(vdir / f"h{h}.joblib") for h in horizons()}
    return meta, arts
