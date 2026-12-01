"""Backtesting predictivo walk-forward.

Procedimiento por pliegue (año natural):
  1. Entrenar SOLO con observaciones cuyo objetivo venció antes del inicio del test (purgado + embargo).
  2. Predecir todas las sesiones del año siguiente.
  3. Guardar las predicciones con la fecha de fin de entrenamiento.
  4. Avanzar un año y reentrenar con la ventana expandida.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from src.baselines.baselines import historical_mean_predictions
from src.models.factory import ModelAdapter
from src.utils.config import get_config
from src.validation.splits import Fold, assert_no_overlap, train_test_indices


def target_column(task: str, horizon: int) -> str:
    return f"up_{horizon}" if task == "clf" else f"ret_{horizon}"


def _fit_predict_fold(data: pd.DataFrame, features: list[str], y: pd.Series, fold: Fold, horizon: int,
                      task: str, model_name: str, params: dict, embargo: int, train_start, min_train: int,
                      seed: int, n_jobs: int) -> pd.DataFrame | None:
    index = data.index
    tr, te = train_test_indices(index, fold, horizon, embargo, train_start)
    tr = tr[y.iloc[tr].notna().values]
    if len(tr) < min_train or len(te) == 0:
        return None
    assert_no_overlap(index, tr, te, horizon)
    model = ModelAdapter(model_name, task, params, seed=seed, n_jobs=n_jobs)
    model.fit(data.iloc[tr][features], y.iloc[tr])
    pred = model.predict(data.iloc[te][features])
    return pd.DataFrame({"pred": pred, "fold": fold.label, "train_end": index[tr.max()], "n_train": len(tr)},
                        index=index[te])


def run_walk_forward(data: pd.DataFrame, features: list[str], horizon: int, task: str, model_name: str,
                     params: dict | None, folds: list[Fold], *, fold_jobs: int = 4, model_jobs: int | None = None,
                     target_col: str | None = None, train_start: str | None = None) -> pd.DataFrame:
    """`target_col` permite otros objetivos (p. ej. volatilidad futura o caídas fuertes) y `train_start`
    una ventana de entrenamiento distinta (experimento de historia larga)."""
    cfg = get_config()["validation"]
    seed = int(get_config()["project"]["seed"])
    model_jobs = int(model_jobs or get_config()["project"].get("model_n_jobs", 4))
    ycol = target_col or target_column(task, horizon)
    y = data[ycol]
    train_start = train_start or cfg["train_start"]
    if model_name == "hist_mean":
        pred = historical_mean_predictions(y, horizon, start=train_start)
        parts = []
        for fold in folds:
            mask = (data.index >= fold.test_start) & (data.index <= fold.test_end)
            parts.append(pd.DataFrame({"pred": pred[mask], "fold": fold.label, "train_end": pd.NaT,
                                       "n_train": np.nan}, index=data.index[mask]))
        out = pd.concat(parts)
    else:
        results = Parallel(n_jobs=fold_jobs, backend="threading")(
            delayed(_fit_predict_fold)(data, features, y, fold, horizon, task, model_name, params or {},
                                       int(cfg["embargo_sessions"]), train_start, int(cfg["min_train_sessions"]),
                                       seed, model_jobs)
            for fold in folds)
        results = [r for r in results if r is not None]
        if not results:
            return pd.DataFrame(columns=["pred", "fold", "train_end", "n_train", "y", "end_date"])
        out = pd.concat(results).sort_index()
    out["y"] = y.reindex(out.index)
    out["end_date"] = data[f"end_date_{horizon}"].reindex(out.index)
    out.index.name = "date"
    return out
