"""Estudio de historia larga para 20 y 60 sesiones (más potencia estadística).

Problema: con el test 2021-2026 hay ~73 (h=20) y ~23 (h=60) observaciones independientes; la mejora mínima
demostrable es ~2,9 % y ~6,8 % del log loss (ver análisis de potencia). Solución parcial: evaluar con una
validación mucho más larga usando solo variables con historia desde los años 60 (precio, tipos del Tesoro y
macro point-in-time de ALFRED).

Ventanas propias (mismo test que el resto del sistema):
  ajuste 1975-1989 · validación 1990-2020 · test 2021-hoy. Entrenamiento expansivo desde 1962.
Baseline: frecuencia/media histórica expansiva desde 1953.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from src.baselines.baselines import historical_mean_predictions
from src.evaluation.compare import holm_adjusted
from src.evaluation.metrics import classification_metrics
from src.evaluation.stats_tests import diebold_mariano
from src.utils.config import get_model_config, path
from src.utils.io import utc_now_str, write_json
from src.utils.logging_setup import get_logger
from src.validation.splits import yearly_folds
from src.validation.walkforward import run_walk_forward

log = get_logger(__name__)
EPS = 1e-3


def lcfg() -> dict:
    return get_model_config()["long_study"]


def _grid(spec: dict) -> list[dict]:
    keys = list(spec)
    return [dict(zip(keys, v)) for v in itertools.product(*(spec[k] for k in keys))]


def _ll(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _window(df: pd.DataFrame, a: str, b: str | None) -> pd.DataFrame:
    df = df[df.index >= pd.Timestamp(a)]
    return df[df.index <= pd.Timestamp(b)] if b else df


def run_long_study(data: pd.DataFrame) -> dict:
    c = lcfg()
    feats = [f for f in c["features"] if f in data.columns]
    train_start = c["train_start"]
    tune_folds = yearly_folds(data.index, c["oos_start"], c["tuning_end"])
    folds = yearly_folds(data.index, c["oos_start"])
    results = {"generated_at_utc": utc_now_str(), "features": feats, "windows": {
        "tuning": [c["oos_start"], c["tuning_end"]], "validation": [c["validation_start"], c["validation_end"]],
        "test": [c["test_start"], None]}, "horizons": {}}
    for h in c["horizons"]:
        hs = {}
        for task in ("clf", "reg"):
            ycol = f"up_{h}" if task == "clf" else f"ret_{h}"
            cands = {}
            hist = historical_mean_predictions(data[ycol], h, start=c["baseline_start"])
            cands["hist_mean_long"] = hist
            for base, spec in (("logistic" if task == "clf" else "linear", c["linear_grid"] if task == "reg"
                                else c["logistic_grid"]), ("xgboost", None)):
                grid = _grid(spec) if spec else _grid(c["xgboost_grid"])
                if base == "xgboost":
                    grid = [{**c["xgboost_fixed"], **g} for g in grid]
                scores = []
                for p in grid:
                    o = run_walk_forward(data, feats, h, task, base, p, tune_folds, train_start=train_start)
                    o = o[o["y"].notna()]
                    sc = (classification_metrics(o["pred"].values, o["y"].values)["log_loss"] if task == "clf"
                          else float(np.mean((o["y"] - o["pred"]) ** 2)))
                    scores.append((sc, p))
                best_p = min(scores, key=lambda x: x[0])[1]
                o = run_walk_forward(data, feats, h, task, base, best_p, folds, train_start=train_start)
                cands[f"longmacro_{base}"] = o["pred"]
                hs.setdefault("params", {})[f"{task}|{base}"] = best_p
            y = data[ycol]
            frame = pd.DataFrame(cands)
            frame["combo"] = frame[[k for k in frame.columns if k != "hist_mean_long"] + ["hist_mean_long"]].mean(axis=1)
            frame["y"] = y.reindex(frame.index)
            frame = frame.dropna()
            tab = {}
            for wname, (a, b) in (("validation", (c["validation_start"], c["validation_end"])),
                                  ("test", (c["test_start"], None))):
                w = _window(frame, a, b)
                yy = w["y"].values
                loss = {k: (_ll(w[k].values, yy) if task == "clf" else (yy - w[k].values) ** 2)
                        for k in w.columns if k != "y"}
                ref = loss["hist_mean_long"]
                pv = {k: diebold_mariano(v, ref, h)["p_value"] for k, v in loss.items() if k != "hist_mean_long"}
                adj = holm_adjusted(pv)
                tab[wname] = {"n": int(len(w)), "n_eff": int(len(w) // h), "period": [str(w.index.min().date()),
                                                                                    str(w.index.max().date())],
                              "ref_loss": float(ref.mean()),
                              "candidates": {k: {"loss": float(v.mean()), "d_pct": float(100 * (v.mean() / ref.mean() - 1)),
                                                 "p": pv[k], "p_holm": adj[k]}
                                             for k, v in loss.items() if k != "hist_mean_long"}}
            val, test = tab["validation"]["candidates"], tab["test"]["candidates"]
            winners = [k for k, r in val.items() if r["d_pct"] < 0 and r["p_holm"] < 0.10]
            best = min(winners, key=lambda k: val[k]["loss"]) if winners else None
            tab["selected"] = best
            tab["confirmed_in_test"] = bool(best and test[best]["d_pct"] < 0 and test[best]["p"] < 0.10)
            tab["not_worse_in_test"] = bool(best and test[best]["d_pct"] <= 0)
            hs[task] = tab
            log.info("long_study h=%d %s -> %s (test: %s)", h, task, best,
                     None if best is None else round(test[best]["d_pct"], 2))
        results["horizons"][str(h)] = hs
    write_json(results, path("reports") / "experiments" / "long_study.json")
    return results
