"""Ronda 6: utilidades comunes (rutas aisladas, registro central de experimentos y métricas).

Registro de experimentos: `reports/experiments/round6/registry.jsonl` (una línea por experimento; un identificador
repetido sustituye a la versión anterior). `export_tracker()` lo vuelca a `docs/ROUND6_EXPERIMENT_TRACKER.csv`.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.config import PROJECT_ROOT, get_config, path
from src.utils.io import read_parquet, utc_now_str, write_json

EPS = 1e-6
R6_DIR = path("reports") / "experiments" / "round6"
FIG_DIR = PROJECT_ROOT / "docs" / "figures" / "round6"
REGISTRY = R6_DIR / "registry.jsonl"
TRACKER = PROJECT_ROOT / "docs" / "ROUND6_EXPERIMENT_TRACKER.csv"

# Ventanas (iguales a la ronda 5). La de test solo se lee para el veto de confirmación preregistrado.
WIN = {
    "S_tune": ("2000-01-01", "2009-12-31"), "S_decision": ("2010-01-01", "2020-12-31"),
    "L_tune": ("1975-01-01", "1989-12-31"), "L_decision": ("1990-01-01", "2020-12-31"),
    "test": ("2021-01-01", None), "pre2000": ("1975-01-01", "1999-12-31"),
}

TRACKER_COLS = ["id", "fecha", "fase", "linea", "hipotesis", "horizonte", "objetivo", "variables", "modelo",
                "hiperparametros", "entrenamiento", "ventana_evaluacion", "metrica", "valor", "referencia",
                "valor_referencia", "delta_pct", "p_valor", "p_holm", "regimenes", "decision", "motivo"]


def r6_path(name: str) -> Path:
    R6_DIR.mkdir(parents=True, exist_ok=True)
    return R6_DIR / name


def fig_path(name: str) -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    return FIG_DIR / name


def write_r6(obj, name: str) -> Path:
    p = r6_path(name)
    write_json(obj, p)
    return p


# ---------------------------------------------------------------------------------------------------------------
# Registro de experimentos
# ---------------------------------------------------------------------------------------------------------------

def _jsonable(v):
    if isinstance(v, (np.floating, float)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    return v


def log_experiment(**rec) -> dict:
    """Añade (o sustituye por `id`) un experimento en el registro central."""
    missing = [c for c in ("id", "fase", "hipotesis", "decision", "motivo") if c not in rec]
    if missing:
        raise ValueError(f"Faltan campos obligatorios en el registro: {missing}")
    rec = {k: _jsonable(v) for k, v in rec.items()}
    rec.setdefault("fecha", utc_now_str()[:10])
    rows = load_registry()
    rows = [r for r in rows if r["id"] != rec["id"]] + [rec]
    r6_path("registry.jsonl")
    REGISTRY.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return rec


def load_registry() -> list[dict]:
    if not REGISTRY.exists():
        return []
    return [json.loads(line) for line in REGISTRY.read_text(encoding="utf-8").splitlines() if line.strip()]


def export_tracker() -> pd.DataFrame:
    rows = load_registry()
    df = pd.DataFrame(rows)
    for c in TRACKER_COLS:
        if c not in df:
            df[c] = None
    for c in ("variables", "hiperparametros", "regimenes"):
        df[c] = df[c].map(lambda v: v if isinstance(v, str) or v is None else json.dumps(v, ensure_ascii=False))
    df = df[TRACKER_COLS].sort_values("id")
    df.to_csv(TRACKER, index=False, encoding="utf-8")
    return df


# ---------------------------------------------------------------------------------------------------------------
# Métricas
# ---------------------------------------------------------------------------------------------------------------

def ll_vec(p, y) -> np.ndarray:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def sq_vec(pred, y) -> np.ndarray:
    return (np.asarray(y, float) - np.asarray(pred, float)) ** 2


def loss_vec(pred, y, task: str) -> np.ndarray:
    return ll_vec(pred, y) if task == "clf" else sq_vec(pred, y)


def auc(p, y) -> float:
    from sklearn.metrics import roc_auc_score
    y = np.asarray(y).astype(int)
    p = np.asarray(p, float)
    if len(np.unique(y)) < 2 or np.unique(p).size < 2:
        return np.nan
    return float(roc_auc_score(y, p))


def within_period_auc(p: pd.Series, y: pd.Series, freq: str = "Y") -> dict:
    """AUC dentro de cada periodo (por defecto, año natural). El AUC agrupado mezcla capacidad de ordenar dentro
    del periodo con diferencias de NIVEL entre periodos (p. ej. un calibrador que cambia cada año)."""
    df = pd.DataFrame({"p": p, "y": y}).dropna()
    key = df.index.year if freq == "Y" else df.index.to_period(freq)
    vals = {str(k): auc(g["p"], g["y"]) for k, g in df.groupby(key)}
    v = np.array([x for x in vals.values() if not np.isnan(x)])
    return {"by_period": vals, "mean": float(v.mean()) if len(v) else np.nan,
            "frac_above_05": float((v > 0.5).mean()) if len(v) else np.nan, "n_periods": int(len(v))}


def window_mask(index: pd.DatetimeIndex, win: str | tuple) -> np.ndarray:
    a, b = WIN[win] if isinstance(win, str) else win
    m = index >= pd.Timestamp(a)
    if b:
        m &= index <= pd.Timestamp(b)
    return np.asarray(m)


def block_ci(fn, n: int, h: int, n_boot: int = 300, seed: int = 42) -> list[float]:
    from src.evaluation.stats_tests import block_bootstrap_ci
    lo, hi = block_bootstrap_ci(fn, n, max(20, 2 * h), n_boot, seed=seed)
    return [float(lo), float(hi)]


def dm_test(loss_model: np.ndarray, loss_ref: np.ndarray, h: int) -> dict:
    from src.evaluation.stats_tests import diebold_mariano
    d = diebold_mariano(np.asarray(loss_model), np.asarray(loss_ref), h)
    return {"p": d["p_value"], "stat": d["dm_stat"],
            "pct": float(100 * (np.mean(loss_model) / np.mean(loss_ref) - 1))}


def holm(pvals: dict[str, float]) -> dict[str, float]:
    from src.evaluation.compare import holm_adjusted
    clean = {k: (1.0 if v is None or np.isnan(v) else v) for k, v in pvals.items()}
    return holm_adjusted(clean)


# ---------------------------------------------------------------------------------------------------------------
# Datos y resultados previos
# ---------------------------------------------------------------------------------------------------------------

def load_r5_final() -> pd.DataFrame:
    f = read_parquet(path("data_processed") / "backtest" / "round5_final.parquet")
    f["date"] = pd.to_datetime(f["date"])
    return f


def r5_series(final: pd.DataFrame, name: str, h: int, task: str = "clf") -> pd.DataFrame:
    g = final[(final["name"] == name) & (final["horizon"] == h) & (final["task"] == task)]
    return g.set_index("date").sort_index()


def load_existing_oos() -> pd.DataFrame:
    from src.evaluation.compare import load_oos
    return load_oos()


def load_data(with_seq: bool = False) -> pd.DataFrame:
    from src.models import blocke
    from src.models.experiments import load_dataset
    return blocke.add_round5_columns(load_dataset(), with_seq=with_seq)


def model_n_jobs() -> int:
    return int(get_config()["project"]["model_n_jobs"])
