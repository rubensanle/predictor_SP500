"""Particiones temporales walk-forward con purgado y embargo.

Para un pliegue cuyo periodo de test empieza en la sesión de posición p0, una observación de
entrenamiento en la posición i (horizonte h) solo es válida si su objetivo ya era conocido antes
del test y no se solapa con él:

        i + h + embargo < p0          (purgado de h sesiones + embargo adicional)

Queda PROHIBIDA cualquier división aleatoria: los pliegues son años naturales consecutivos y el
entrenamiento usa siempre una ventana expansiva del pasado.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Fold:
    test_start: pd.Timestamp
    test_end: pd.Timestamp  # inclusive

    @property
    def label(self) -> str:
        return str(self.test_start.year)


def yearly_folds(index: pd.DatetimeIndex, oos_start: str, end: str | pd.Timestamp | None = None) -> list[Fold]:
    start = pd.Timestamp(oos_start)
    last = pd.Timestamp(end) if end is not None else index.max()
    folds = []
    for year in range(start.year, last.year + 1):
        ts = max(pd.Timestamp(year=year, month=1, day=1), start)
        te = min(pd.Timestamp(year=year, month=12, day=31), last)
        if ((index >= ts) & (index <= te)).any():
            folds.append(Fold(ts, te))
    return folds


def train_test_indices(index: pd.DatetimeIndex, fold: Fold, horizon: int, embargo: int,
                       train_start: str | pd.Timestamp | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Posiciones (enteras) de entrenamiento y test para un pliegue."""
    pos = np.arange(len(index))
    test_mask = (index >= fold.test_start) & (index <= fold.test_end)
    if not test_mask.any():
        return np.array([], dtype=int), np.array([], dtype=int)
    p0 = int(pos[test_mask][0])
    train_mask = pos + horizon + embargo < p0
    if train_start is not None:
        train_mask &= index >= pd.Timestamp(train_start)
    return pos[train_mask], pos[test_mask]


def assert_no_overlap(index: pd.DatetimeIndex, train_pos: np.ndarray, test_pos: np.ndarray, horizon: int) -> None:
    """Comprobación defensiva: el objetivo de la última fila de train termina antes del test."""
    if len(train_pos) == 0 or len(test_pos) == 0:
        return
    last_train_target_end = train_pos.max() + horizon
    if last_train_target_end >= test_pos.min():
        raise AssertionError("Fuga temporal: el objetivo de entrenamiento se solapa con el test")
