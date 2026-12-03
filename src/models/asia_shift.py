"""Ronda 7 en producción: la sesión asiática como desplazamiento de un parámetro sobre la frecuencia histórica.

Dirección a h sesiones: logit P = logit(b) + θ·z, donde:
- b es la frecuencia de subidas a h sesiones en el entrenamiento;
- z es el log-retorno medio asiático en la primera sesión tras el cierre de t (`asia_mean_ret`):
  - ortogonalizado frente al log-retorno de Nueva York de t (`ret_1d`), con β por MCO en el entrenamiento;
  - dividido por la volatilidad diaria de 20 sesiones (`rv_20`/√252);
  - estandarizado con la desviación típica del entrenamiento y recortado a ±6; sin dato, z = 0 (frecuencia base);
- θ es el único parámetro, de máxima verosimilitud con el offset fijo.

Adoptado solo a 5 sesiones (`docs/ROUND7_REPORT.md`, regla preregistrada de la ronda 6 completa). Es la variante
`orth_vol` del protocolo S de `src/research/r7_nowcast.py`, reimplementada aquí porque producción no importa
`src/research/`. `tests/test_asia_shift.py` comprueba que ambas implementaciones coinciden.

Es un *nowcast*: usa información posterior al cierre de Nueva York, así que la predicción se aplaza hasta que la
sesión asiática está disponible y solo es válida si se emite antes de la apertura de Nueva York.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.utils.config import get_config, path
from src.utils.io import read_parquet, write_parquet
from src.utils.logging_setup import get_logger
from src.validation.splits import train_test_indices, yearly_folds

log = get_logger(__name__)
NAME = "asia_shift"
HORIZONS = (5,)
FEATURES = ["asia_mean_ret", "ret_1d", "rv_20"]
Z_CLIP = 6.0
MIN_TRAIN = 500


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_offset_logit(offset: float, z: np.ndarray, y: np.ndarray, n_iter: int = 100) -> float:
    """θ de máxima verosimilitud en logit P = offset + θ·z (Newton en 1-D; la verosimilitud es cóncava)."""
    th = 0.0
    for _ in range(n_iter):
        p = _sigmoid(offset + th * z)
        g = float(np.sum((y - p) * z))
        hess = float(np.sum(p * (1 - p) * z * z))
        if hess <= 1e-12:
            break
        step = g / hess
        th += step
        if abs(step) < 1e-10:
            break
    return float(th)


def _columns(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    a = df["asia_mean_ret"].to_numpy(dtype=float)
    r = df["ret_1d"].to_numpy(dtype=float)
    s = df["rv_20"].to_numpy(dtype=float) / np.sqrt(252)
    return a, r, s


def _raw(params: dict, a: np.ndarray, r: np.ndarray, s: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        return (a - params["beta_orth"] * r) / np.where(s > 0, s, np.nan)


def zscore(params: dict, df: pd.DataFrame) -> np.ndarray:
    """Señal z estandarizada con los parámetros del entrenamiento; 0 si falta algún dato."""
    x = _raw(params, *_columns(df))
    return np.clip(np.nan_to_num(x / params["sd"]), -Z_CLIP, Z_CLIP)


def fit(df: pd.DataFrame, y: np.ndarray) -> dict:
    """Parámetros (b, β, desviación típica de la señal y θ) estimados solo con las filas de `df`."""
    a, r, _ = _columns(df)
    ok = np.isfinite(a) & np.isfinite(r)
    beta = float(np.cov(a[ok], r[ok])[0, 1] / np.var(r[ok], ddof=1)) if ok.sum() > 100 else 0.0
    params = {"beta_orth": beta}
    params["sd"] = float(np.nanstd(_raw(params, *_columns(df))))
    b = float(np.mean(y))
    params["base_rate"] = b
    params["theta"] = fit_offset_logit(float(_logit(b)), zscore(params, df), y)
    return params


def predict(params: dict, df: pd.DataFrame) -> np.ndarray:
    return _sigmoid(_logit(params["base_rate"]) + params["theta"] * zscore(params, df))


# ---------------------------------------------------------------------------------------------
# Backtest estándar (walk-forward anual, mismas ventanas y purgado que el resto de candidatos)
# ---------------------------------------------------------------------------------------------

def oos_candidates(data: pd.DataFrame) -> list[pd.DataFrame]:
    v = get_config()["validation"]
    out = []
    for h in HORIZONS:
        ycol = f"up_{h}"
        y = data[ycol].to_numpy(dtype=float)
        rows = []
        for fold in yearly_folds(data.index, v["oos_start"]):
            tr, te = train_test_indices(data.index, fold, h, int(v["embargo_sessions"]), v["train_start"])
            tr = tr[~np.isnan(y[tr])]
            if len(tr) < MIN_TRAIN or len(te) == 0:
                continue
            params = fit(data.iloc[tr], y[tr])
            o = pd.DataFrame({"pred": predict(params, data.iloc[te])}, index=data.index[te])
            o["fold"], o["train_end"], o["n_train"] = fold.label, data.index[tr].max(), float(len(tr))
            rows.append(o)
        o = pd.concat(rows)
        o["y"] = data[ycol].reindex(o.index)
        o["end_date"] = data[f"end_date_{h}"].reindex(o.index)
        o["horizon"], o["task"], o["model"] = h, "clf", NAME
        # Sin recalibración: el desplazamiento ya se estima por máxima verosimilitud (regla de calibración de la
        # ronda 6: nada de Platt sin restricciones).
        o["pred_none"] = o["pred"]
        out.append(o.rename_axis("date").reset_index())
        log.info("asia_shift h=%d: %d predicciones OOS", h, len(o))
    return out


def stage_round7(data: pd.DataFrame) -> pd.DataFrame:
    """Añade el candidato de la ronda 7 al backtest estándar (idempotente)."""
    p = path("data_processed") / "backtest" / "oos_predictions.parquet"
    long = read_parquet(p)
    long = long[long["model"] != NAME]
    long = pd.concat([long] + oos_candidates(data), ignore_index=True)
    write_parquet(long, p)
    return long


# ---------------------------------------------------------------------------------------------
# Producción
# ---------------------------------------------------------------------------------------------

def train_part(data: pd.DataFrame, task: str, h: int) -> dict:
    if task != "clf":
        raise ValueError("asia_shift solo existe para la dirección")
    ycol = f"up_{h}"
    rows = data[(data.index >= pd.Timestamp(get_config()["validation"]["train_start"])) & data[ycol].notna()]
    params = fit(rows, rows[ycol].to_numpy(dtype=float))
    log.info("asia_shift h=%d: base %.4f, θ %.4f, β %.3f", h, params["base_rate"], params["theta"],
             params["beta_orth"])
    return {"model": NAME, "adapter": None, "features": list(FEATURES), "params": params,
            "feature_set": "asia_shift", "n_train": int(len(rows)), "train_start": str(rows.index.min().date()),
            "train_end": str(rows.index.max().date()), "global_importance": []}


def predict_part(part: dict, x: pd.DataFrame) -> float:
    return float(predict(part["params"], x.iloc[[-1]])[0])


def factors(part: dict, x: pd.DataFrame) -> list[dict]:
    """Explicación de una predicción: el único factor es la sesión asiática (contribución θ·z en el logit)."""
    z = float(zscore(part["params"], x.iloc[[-1]])[0])
    v = part["params"]["theta"] * z
    if abs(v) < 1e-12:
        return []
    a = x.iloc[-1]["asia_mean_ret"]
    return [{"feature": "asia_mean_ret",
             "label": "Sesión asiática posterior al cierre (descontada la reacción al día anterior)",
             "value": float(a) if pd.notna(a) else None, "contribution": float(v), "z": z,
             "direction": "al alza" if v > 0 else "a la baja"}]
