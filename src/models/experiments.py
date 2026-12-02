"""Experimentos reproducibles: ajuste de hiperparámetros, ablación de fuentes y backtest final.

Separación estricta de periodos (configs/config.yaml):
  - Ajuste de hiperparámetros:  predicciones OOS 2000-2009  (stage 'tune')
  - Selección de fuentes/modelo/calibración: OOS 2010-2020 (stage 'ablation' y comparación)
  - Test final: OOS 2021-hoy. No interviene en NINGUNA decisión; se informa al final.
"""
from __future__ import annotations

import itertools
import time

import numpy as np
import pandas as pd

from src.calibration.calibrators import walk_forward_calibrate
from src.evaluation.metrics import classification_metrics, regression_metrics
from src.features.build import compute_features, feature_columns, hmm_cache_path, load_processed
from src.features.catalog import features_for_families
from src.models.factory import GBM, MODEL_NAMES
from src.utils.config import get_config, get_model_config, horizons, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger
from src.validation.splits import yearly_folds
from src.validation.walkforward import run_walk_forward

log = get_logger(__name__)

EXP_DIR_KEY = "reports"
LINEAR_FOR = {"clf": "logistic", "reg": "linear"}


def exp_dir():
    d = path("reports") / "experiments"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_dataset() -> pd.DataFrame:
    # compute_features registra el catálogo de variables (metadatos) en memoria.
    compute_features(*load_processed(), hmm_cache=hmm_cache_path())
    return read_parquet(path("data_processed") / "dataset.parquet")


def feature_set(data: pd.DataFrame, name: str) -> list[str]:
    spec = get_model_config()["feature_sets"][name]
    if isinstance(spec, dict):  # lista explícita de variables (conjuntos definidos a priori por teoría)
        feats = [f for f in spec["features"] if f in data.columns]
    else:
        feats = features_for_families(spec, feature_columns(data))
    # Una variable sin ningún dato (p. ej. macro sin FRED_API_KEY) no aporta: se excluye.
    return [f for f in feats if data[f].notna().any()]


def grid_configs(task: str, model: str) -> list[dict]:
    spec = get_model_config()["classification" if task == "clf" else "regression"][model]
    fixed = spec.get("fixed", {})
    grid = spec["grid"]
    keys = list(grid)
    return [{**fixed, **dict(zip(keys, vals))} for vals in itertools.product(*(grid[k] for k in keys))]


def loss(oos: pd.DataFrame, task: str, start=None, end=None) -> float:
    df = oos
    if start is not None:
        df = df[df.index >= pd.Timestamp(start)]
    if end is not None:
        df = df[df.index <= pd.Timestamp(end)]
    df = df[df["y"].notna()]
    if df.empty:
        return np.nan
    if task == "clf":
        return classification_metrics(df["pred"].values, df["y"].values)["log_loss"]
    return float(np.mean((df["y"] - df["pred"]) ** 2))


# ---------------------------------------------------------------------------------------------
# Stage 1: ajuste de hiperparámetros (ventana de ajuste)
# ---------------------------------------------------------------------------------------------

def stage_tune(data: pd.DataFrame | None = None) -> dict:
    data = load_dataset() if data is None else data
    vcfg = get_config()["validation"]
    folds = yearly_folds(data.index, vcfg["oos_start"], vcfg["tuning_end"])
    feats = feature_set(data, get_model_config()["tuning_feature_set"])
    results, best = [], {}
    t0 = time.time()
    for h in horizons():
        for task in ("clf", "reg"):
            for model in (LINEAR_FOR[task], "xgboost", "lightgbm"):
                scores = []
                for params in grid_configs(task, model):
                    oos = run_walk_forward(data, feats, h, task, model, params, folds)
                    sc = loss(oos, task)
                    scores.append((sc, params))
                    results.append({"horizon": h, "task": task, "model": model, "params": params, "loss": sc,
                                    "n": int(oos["y"].notna().sum())})
                sc, params = min(scores, key=lambda x: (np.inf if np.isnan(x[0]) else x[0]))
                best[f"{task}|{model}|{h}"] = {"params": params, "tuning_loss": sc}
                log.info("tune h=%d %s %-9s mejor loss=%.5f %s", h, task, model, sc, params)
    out = {"generated_at_utc": utc_now_str(), "window": [vcfg["oos_start"], vcfg["tuning_end"]],
           "feature_set": get_model_config()["tuning_feature_set"], "n_features": len(feats),
           "metric": {"clf": "log_loss (probabilidad sin calibrar)", "reg": "MSE"},
           "elapsed_s": round(time.time() - t0, 1), "best": best, "all": results}
    write_json(out, exp_dir() / "tuning.json")
    return out


def best_params(task: str, model: str, h: int) -> dict:
    tuning = read_json(exp_dir() / "tuning.json")
    if tuning is None:
        raise FileNotFoundError("Ejecute antes: python -m scripts.run_experiments --stage tune")
    return tuning["best"][f"{task}|{model}|{h}"]["params"]


# ---------------------------------------------------------------------------------------------
# Stage 2: ablación de familias de variables / fuentes (ventana de validación)
# ---------------------------------------------------------------------------------------------

def _min_rel() -> float:
    return float(get_model_config().get("ablation", {}).get("min_relative_improvement", 0.0025))


def choose_feature_set(scores: dict[str, float]) -> str:
    """Regla de parsimonia: 'core' salvo mejora relativa > umbral de un conjunto más rico."""
    if "core" not in scores:
        return min(scores, key=scores.get)
    threshold = scores["core"] * (1 - _min_rel())
    better = {s: v for s, v in scores.items() if s != "core" and v < threshold}
    return min(better, key=better.get) if better else "core"


def rechoose_ablation() -> dict:
    """Reaplica la regla de elección sobre las pérdidas ya calculadas (sin reentrenar)."""
    abl = read_json(exp_dir() / "ablation.json")
    rows = pd.DataFrame(abl["all"])
    for (task, model, h), g in rows.groupby(["task", "model", "horizon"]):
        scores = dict(zip(g["feature_set"], g["val_loss"]))
        best = choose_feature_set(scores)
        abl["choice"][f"{task}|{model}|{h}"].update({"feature_set": best, "val_loss": scores[best],
                                                    "argmin_set": min(scores, key=scores.get)})
    abl["rule"] = (f"Se usa 'core' salvo que un conjunto más rico reduzca la pérdida de validación más de un "
                   f"{100 * _min_rel():.2f} % relativo (parsimonia: no añadir fuentes sin mejora demostrada)")
    write_json(abl, exp_dir() / "ablation.json")
    return abl


def stage_ablation(data: pd.DataFrame | None = None) -> dict:
    data = load_dataset() if data is None else data
    vcfg = get_config()["validation"]
    val_start = pd.Timestamp(vcfg["tuning_end"]) + pd.Timedelta(days=1)
    folds = yearly_folds(data.index, val_start, vcfg["validation_end"])
    sets = [s for s in get_model_config()["feature_sets"] if s in get_model_config()["ablation"]["sets"]]
    feats_by_set = {s: feature_set(data, s) for s in sets}
    # Un conjunto solo está disponible si añade variables con datos a su conjunto de partida.
    parents = {s: ("core" if s.startswith("core_") else "extended") for s in sets}
    available = {s: (s in ("core", "extended") or len(feats_by_set[s]) > len(feats_by_set[parents[s]]))
                 for s in sets}
    rows, choice = [], {}
    for h in horizons():
        for task in ("clf", "reg"):
            for model in (LINEAR_FOR[task], "xgboost", "lightgbm"):
                params = best_params(task, model, h)
                scores = {}
                for s in sets:
                    if not available[s]:
                        continue
                    oos = run_walk_forward(data, feats_by_set[s], h, task, model, params, folds)
                    scores[s] = loss(oos, task)
                    rows.append({"horizon": h, "task": task, "model": model, "feature_set": s,
                                 "n_features": len(feats_by_set[s]), "val_loss": scores[s],
                                 "n": int(oos["y"].notna().sum())})
                best_set = choose_feature_set(scores)
                choice[f"{task}|{model}|{h}"] = {"feature_set": best_set, "val_loss": scores[best_set],
                                                 "core_loss": scores.get("core"),
                                                 "extended_loss": scores.get("extended"),
                                                 "argmin_set": min(scores, key=scores.get)}
                log.info("ablation h=%d %s %-9s -> %s %s", h, task, model, best_set,
                         {k: round(v, 5) for k, v in scores.items()})
    out = {"generated_at_utc": utc_now_str(), "window": [str(val_start.date()), vcfg["validation_end"]],
           "rule": (f"Se usa 'core' salvo que un conjunto más rico reduzca la pérdida de validación más de un "
                    f"{100 * _min_rel():.2f} % relativo (parsimonia: no añadir fuentes sin mejora demostrada)"),
           "available_sets": available, "n_features": {s: len(v) for s, v in feats_by_set.items()},
           "choice": choice, "all": rows}
    write_json(out, exp_dir() / "ablation.json")
    return out


def chosen_feature_set(task: str, model: str, h: int) -> str:
    abl = read_json(exp_dir() / "ablation.json")
    if abl is None:
        return get_model_config()["tuning_feature_set"]
    return abl["choice"][f"{task}|{model}|{h}"]["feature_set"]


# ---------------------------------------------------------------------------------------------
# Stage 3: backtest final de todos los candidatos (2000-hoy) + calibración walk-forward
# ---------------------------------------------------------------------------------------------

def stage_final(data: pd.DataFrame | None = None) -> pd.DataFrame:
    data = load_dataset() if data is None else data
    cfg = get_config()
    vcfg = cfg["validation"]
    folds = yearly_folds(data.index, vcfg["oos_start"])
    parts, meta = [], {}
    for h in horizons():
        for task in ("clf", "reg"):
            for model in MODEL_NAMES[task]:
                if model in ("zero", "hist_mean"):
                    params, fset, feats = {}, "-", feature_set(data, "core")
                else:
                    params = best_params(task, model, h)
                    fset = chosen_feature_set(task, model, h)
                    feats = feature_set(data, fset)
                oos = run_walk_forward(data, feats, h, task, model, params, folds)
                oos["horizon"], oos["task"], oos["model"] = h, task, model
                if task == "clf":
                    for method in cfg["calibration"]["methods"]:
                        if model == "zero" and method != "none":
                            oos[f"pred_{method}"] = oos["pred"]
                            continue
                        oos[f"pred_{method}"] = walk_forward_calibrate(oos, method, cfg["calibration"]["min_samples"])
                parts.append(oos.reset_index())
                meta[f"{task}|{model}|{h}"] = {"params": params, "feature_set": fset, "n_features": len(feats),
                                               "features": feats}
                log.info("final h=%d %s %-9s n=%d", h, task, model, len(oos))
    # Bloque B: candidatos parsimoniosos, historia larga, panel internacional y combinaciones.
    from src.models import blockb
    b_parts, b_meta = blockb.final_candidates(data, folds)
    parts += b_parts
    meta.update(b_meta)
    from src.models import blockc
    c_parts, c_meta = blockc.final_candidates(data, folds)
    parts += c_parts
    meta.update(c_meta)
    long = pd.concat(parts, ignore_index=True)
    long = pd.concat([long] + blockb.combination_candidates(long), ignore_index=True)
    long = pd.concat([long] + blockc.dist_candidates(long), ignore_index=True)
    long = pd.concat([long] + blockc.stack_candidates(long), ignore_index=True)
    bt_dir = path("data_processed") / "backtest"
    bt_dir.mkdir(parents=True, exist_ok=True)
    write_parquet(long, bt_dir / "oos_predictions.parquet")
    write_json({"generated_at_utc": utc_now_str(), "folds": [f.label for f in folds], "models": meta},
               exp_dir() / "final_models.json")
    return long
