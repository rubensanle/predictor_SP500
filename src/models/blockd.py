"""Ronda 4: horizontes de 5, 20 y 60 sesiones.

Candidatos añadidos al backtest estándar (mismas ventanas, selección con Holm):
  nowcast_dist   : P(subida en h) = Φ(μ_h / σ_h) con μ_h = E[r(t,1) | sesión asiática] + (h-1)·deriva diaria
                   histórica y σ_h = volatilidad HAR prevista para h. Traslada la información del día siguiente
                   (la única señal demostrada) al horizonte h con la escala correcta.
  opinion_logistic / opinion_linear : 4 variables de opinión y tendencia fijadas a priori
                   (sentimiento AAII medio y relativo, distancia al objetivo Livingston, distancia a la media 200).

Estudio aparte (más potencia estadística para 20/60): ver `long_study`.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from scipy.stats import norm

from src.calibration.calibrators import EPS, walk_forward_calibrate
from src.evaluation.metrics import classification_metrics
from src.utils.config import get_config, get_model_config, horizons, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger
from src.validation.splits import yearly_folds
from src.validation.walkforward import run_walk_forward

log = get_logger(__name__)
LIN = {"clf": "logistic", "reg": "linear"}
OPINION = ["aaii_bull_bear_ma8", "aaii_bull_bear_z52", "liv_target_gap_12m", "dist_sma200"]


def dcfg() -> dict:
    return get_model_config()["block_d"]


def _with_cal(o: pd.DataFrame) -> pd.DataFrame:
    cal = get_config()["calibration"]
    for method in cal["methods"]:
        o[f"pred_{method}"] = walk_forward_calibrate(o, method, cal["min_samples"])
    return o


def nowcast_dist_candidates(long: pd.DataFrame) -> list[pd.DataFrame]:
    risk = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    src = dcfg()["nowcast_source_model"]
    m1 = long[(long["horizon"] == 1) & (long["task"] == "reg") & (long["model"] == src)].set_index("date")["pred"]
    drift = long[(long["horizon"] == 1) & (long["task"] == "reg") & (long["model"] == "hist_mean")].set_index("date")["pred"]
    out = []
    for h in horizons():
        if h == 1:
            continue
        har = risk[(risk["horizon"] == h) & (risk["target"] == "vol") & (risk["model"] == "har")].set_index("date")
        ref = long[(long["horizon"] == h) & (long["task"] == "clf") & (long["model"] == "hist_mean")].set_index("date")
        idx = ref.index.intersection(har.index).intersection(m1.index).intersection(drift.index)
        mu = m1.loc[idx] + (h - 1) * drift.loc[idx]
        sigma = np.exp(har.loc[idx, "pred"]) * np.sqrt(h / 252)
        o = ref.loc[idx, ["y", "end_date", "fold"]].copy()
        o["pred"] = np.clip(norm.cdf(mu / sigma), EPS, 1 - EPS)
        o["train_end"], o["n_train"] = pd.NaT, np.nan
        o["horizon"], o["task"], o["model"] = h, "clf", "nowcast_dist"
        out.append(_with_cal(o).reset_index())
        log.info("nowcast_dist h=%d: %d filas", h, len(o))
    return out


def _grid(task: str) -> list[dict]:
    g = dcfg()["logistic_grid"] if task == "clf" else dcfg()["linear_grid"]
    keys = list(g)
    return [dict(zip(keys, v)) for v in itertools.product(*(g[k] for k in keys))]


def _loss(oos: pd.DataFrame, task: str) -> float:
    df = oos[oos["y"].notna()]
    if task == "clf":
        return classification_metrics(df["pred"].values, df["y"].values)["log_loss"]
    return float(np.mean((df["y"] - df["pred"]) ** 2))


def opinion_candidates(data: pd.DataFrame) -> tuple[list[pd.DataFrame], dict]:
    v = get_config()["validation"]
    tune_folds = yearly_folds(data.index, v["oos_start"], v["tuning_end"])
    folds = yearly_folds(data.index, v["oos_start"])
    feats = [f for f in OPINION if f in data.columns]
    parts, best = [], {}
    for h in horizons():
        for task in ("clf", "reg"):
            scores = [(_loss(run_walk_forward(data, feats, h, task, LIN[task], p, tune_folds), task), p)
                      for p in _grid(task)]
            sc, params = min(scores, key=lambda x: x[0])
            name = f"opinion_{LIN[task]}"
            best[f"{task}|{name}|{h}"] = {"params": params, "tuning_loss": sc}
            oos = run_walk_forward(data, feats, h, task, LIN[task], params, folds)
            oos["horizon"], oos["task"], oos["model"] = h, task, name
            if task == "clf":
                oos = _with_cal(oos)
            parts.append(oos.reset_index())
    write_json({"generated_at_utc": utc_now_str(), "best": best, "features": feats},
               path("reports") / "experiments" / "tuning_d.json")
    return parts, best


def stage_round4(data: pd.DataFrame) -> pd.DataFrame:
    """Añade los candidatos de la ronda 4 al backtest estándar (idempotente)."""
    p = path("data_processed") / "backtest" / "oos_predictions.parquet"
    long = read_parquet(p)
    long = long[~long["model"].isin(["nowcast_dist", "opinion_logistic", "opinion_linear"])]
    op_parts, _ = opinion_candidates(data)
    long = pd.concat([long] + op_parts, ignore_index=True)
    long = pd.concat([long] + nowcast_dist_candidates(long), ignore_index=True)
    write_parquet(long, p)
    return long


# ---------------------------------------------------------------------------------------------
# Producción (solo si algún candidato de la ronda 4 resulta seleccionado)
# ---------------------------------------------------------------------------------------------

D_NAMES = {"nowcast_dist", "opinion_logistic", "opinion_linear"}


def train_d_part(data: pd.DataFrame, name: str, task: str, h: int, train_standard) -> dict:
    from src.models.factory import ModelAdapter
    if name in ("opinion_logistic", "opinion_linear"):
        tuning = read_json(path("reports") / "experiments" / "tuning_d.json")
        params, feats = tuning["best"][f"{task}|{name}|{h}"]["params"], tuning["features"]
        ycol = f"up_{h}" if task == "clf" else f"ret_{h}"
        rows = data[(data.index >= pd.Timestamp(get_config()["validation"]["train_start"])) & data[ycol].notna()]
        adapter = ModelAdapter(LIN[task], task, params, seed=int(get_config()["project"]["seed"])).fit(
            rows[feats], rows[ycol])
        return {"model": name, "adapter": adapter, "features": feats, "params": params, "n_train": int(len(rows)),
                "train_end": str(rows.index.max().date())}
    if name == "nowcast_dist":
        from src.models import risk
        d = risk.add_risk_columns(data)
        return {"model": name, "adapter": None, "features": [], "h": h,
                "m1": train_standard(data, dcfg()["nowcast_source_model"], "reg", 1),
                "drift": train_standard(data, "hist_mean", "reg", 1),
                "har": risk._train_part(d, "vol", "har", h), "train_end": str(data.index.max().date())}
    raise ValueError(f"Candidato desconocido: {name}")


def predict_d_part(part: dict, x: pd.DataFrame, task: str, predict_any, data: pd.DataFrame | None = None) -> float:
    if part["model"] in ("opinion_logistic", "opinion_linear"):
        return float(part["adapter"].predict(x[part["features"]])[0])
    from src.models import risk
    h = part["h"]
    mu = predict_any(part["m1"], x, "reg") + (h - 1) * predict_any(part["drift"], x, "reg")
    d = risk.add_risk_columns(data.tail(400)) if data is not None else x
    sigma = float(np.exp(risk._predict_part(part["har"], d.iloc[[-1]])) * np.sqrt(h / 252))
    return float(np.clip(norm.cdf(mu / sigma), EPS, 1 - EPS))
