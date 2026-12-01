"""Ronda 3 de mejora de la dirección/retorno.

Candidatos nuevos (mismo walk-forward, mismas ventanas, selección con corrección de Holm):
  asia_logistic / asia_linear : solo las variables de la sesión asiática posterior al cierre de EE. UU.
                                (nowcast: requiere predecir antes de la apertura de Nueva York).
  dist                        : P(subida) = Φ(μ̂ / σ̂_h), con μ̂ del modelo lineal de retorno y σ̂_h de la
                                volatilidad prevista por HAR (bloque A). Clasificación únicamente.
  stack                       : metamodelo walk-forward (logística sobre logits / Ridge sobre predicciones)
                                entrenado cada año solo con predicciones OOS pasadas con objetivo vencido.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression, Ridge

from src.calibration.calibrators import EPS, walk_forward_calibrate
from src.evaluation.metrics import classification_metrics
from src.utils.config import get_config, get_model_config, horizons, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json
from src.utils.logging_setup import get_logger
from src.validation.splits import Fold, yearly_folds
from src.validation.walkforward import run_walk_forward

log = get_logger(__name__)
LIN = {"clf": "logistic", "reg": "linear"}
ASIA = ["asia_mean_ret", "asia_n225_ret", "asia_asx_ret", "asia_ks11_ret"]


def ccfg() -> dict:
    return get_model_config()["block_c"]


def _grid(task: str) -> list[dict]:
    g = ccfg()["logistic_grid"] if task == "clf" else ccfg()["linear_grid"]
    keys = list(g)
    return [dict(zip(keys, v)) for v in itertools.product(*(g[k] for k in keys))]


def _loss(oos: pd.DataFrame, task: str) -> float:
    df = oos[oos["y"].notna()]
    if task == "clf":
        return classification_metrics(df["pred"].values, df["y"].values)["log_loss"]
    return float(np.mean((df["y"] - df["pred"]) ** 2))


def stage_tune_c(data: pd.DataFrame) -> dict:
    v = get_config()["validation"]
    folds = yearly_folds(data.index, v["oos_start"], v["tuning_end"])
    feats = [f for f in ASIA if f in data.columns]
    best = {}
    for h in horizons():
        for task in ("clf", "reg"):
            scores = [(_loss(run_walk_forward(data, feats, h, task, LIN[task], p, folds), task), p)
                      for p in _grid(task)]
            sc, p = min(scores, key=lambda x: x[0])
            best[f"{task}|asia_{LIN[task]}|{h}"] = {"params": p, "tuning_loss": sc}
            log.info("tune-C h=%d %s asia_%s loss=%.6f %s", h, task, LIN[task], sc, p)
    out = {"generated_at_utc": utc_now_str(), "best": best, "features": feats}
    write_json(out, path("reports") / "experiments" / "tuning_c.json")
    return out


def _with_cal(o: pd.DataFrame) -> pd.DataFrame:
    cal = get_config()["calibration"]
    for method in cal["methods"]:
        o[f"pred_{method}"] = walk_forward_calibrate(o, method, cal["min_samples"])
    return o


def final_candidates(data: pd.DataFrame, folds: list[Fold]) -> tuple[list[pd.DataFrame], dict]:
    tuning = read_json(path("reports") / "experiments" / "tuning_c.json")
    if tuning is None:
        raise FileNotFoundError("Ejecute antes: python -m scripts.run_experiments --stage tune_c")
    feats = tuning["features"]
    parts, meta = [], {}
    for h in horizons():
        for task in ("clf", "reg"):
            name = f"asia_{LIN[task]}"
            params = tuning["best"][f"{task}|{name}|{h}"]["params"]
            oos = run_walk_forward(data, feats, h, task, LIN[task], params, folds)
            oos["horizon"], oos["task"], oos["model"] = h, task, name
            if task == "clf":
                oos = _with_cal(oos)
            parts.append(oos.reset_index())
            meta[f"{task}|{name}|{h}"] = {"params": params, "features": feats, "feature_set": "asia"}
    return parts, meta


def dist_candidates(long: pd.DataFrame) -> list[pd.DataFrame]:
    """P(subida) = Φ(μ/σ_h) con μ del Ridge de retorno (OOS) y σ_h de la volatilidad HAR (OOS, bloque A)."""
    rp = path("data_processed") / "backtest" / "risk_oos.parquet"
    if not rp.exists():
        return []
    risk = read_parquet(rp)
    out = []
    for h in horizons():
        mu = long[(long["horizon"] == h) & (long["task"] == "reg") & (long["model"] == "linear")].set_index("date")
        har = risk[(risk["horizon"] == h) & (risk["target"] == "vol") & (risk["model"] == "har")].set_index("date")
        ref = long[(long["horizon"] == h) & (long["task"] == "clf") & (long["model"] == "hist_mean")].set_index("date")
        idx = mu.index.intersection(har.index).intersection(ref.index)
        sigma = np.exp(har.loc[idx, "pred"]) * np.sqrt(h / 252)
        p = norm.cdf(mu.loc[idx, "pred"] / sigma)
        o = ref.loc[idx, ["y", "end_date", "fold"]].copy()
        o["pred"], o["train_end"], o["n_train"] = np.clip(p, EPS, 1 - EPS), pd.NaT, np.nan
        o["horizon"], o["task"], o["model"] = h, "clf", "dist"
        out.append(_with_cal(o).reset_index())
    return out


def stack_candidates(long: pd.DataFrame) -> list[pd.DataFrame]:
    """Metamodelo walk-forward sobre las predicciones OOS de los demás candidatos."""
    min_n = int(ccfg()["stack_min_samples"])
    out = []
    for h in horizons():
        for task in ("clf", "reg"):
            df = long[(long["horizon"] == h) & (long["task"] == task)]
            if df.empty:
                continue
            piv = df.pivot_table(index="date", columns="model", values="pred")
            cols = [c for c in ccfg()["stack_inputs"][task] if c in piv.columns]
            piv = piv.dropna(subset=cols)
            ref = df.drop_duplicates("date").set_index("date")[["y", "end_date", "fold"]].reindex(piv.index)
            X = piv[cols].values
            if task == "clf":
                X = np.log(np.clip(X, EPS, 1 - EPS) / (1 - np.clip(X, EPS, 1 - EPS)))
            pred = pd.Series(np.nan, index=piv.index)
            for fold in sorted(ref["fold"].unique()):
                m = (ref["fold"] == fold).values
                past = ((ref["end_date"] < piv.index[m].min()) & ref["y"].notna()).values
                if past.sum() < min_n:
                    # Sin historia suficiente: se usa la media histórica (equivale al baseline).
                    pred[m] = piv.loc[m, "hist_mean"].values
                    continue
                if task == "clf":
                    meta = LogisticRegression(C=ccfg()["stack_C"], max_iter=1000)
                    meta.fit(X[past], ref.loc[past, "y"].astype(int))
                    pred[m] = meta.predict_proba(X[m])[:, 1]
                else:
                    meta = Ridge(alpha=ccfg()["stack_alpha"])
                    meta.fit(X[past], ref.loc[past, "y"])
                    pred[m] = meta.predict(X[m])
            o = ref.copy()
            o["pred"], o["train_end"], o["n_train"] = pred.values, pd.NaT, np.nan
            o["horizon"], o["task"], o["model"] = h, task, "stack"
            if task == "clf":
                o["pred"] = o["pred"].clip(EPS, 1 - EPS)
                o = _with_cal(o)
            out.append(o.reset_index())
            log.info("stack h=%d %s con %s", h, task, cols)
    return out
