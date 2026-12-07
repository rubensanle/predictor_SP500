"""Registro persistente y auditable de predicciones (SQLite).

Cada predicción se guarda ANTES de conocer el resultado. Cuando vence su horizonte se añade el
precio observado, el retorno real y si acertó la dirección. Las pendientes nunca cuentan como
aciertos ni errores. Las filas no se borran: una predicción inválida queda con status='invalid'.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.config import path
from src.utils.io import utc_now_str

SCHEMA = """
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at_utc TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    horizon INTEGER NOT NULL,
    target_date TEXT NOT NULL,
    reference_price REAL NOT NULL,
    prob_up REAL,
    prob_down REAL,
    expected_return REAL,
    return_low REAL,
    return_high REAL,
    clf_model TEXT,
    calibration TEXT,
    reg_model TEXT,
    model_version TEXT NOT NULL,
    data_version TEXT,
    dataset_version TEXT,
    training_end TEXT,
    confidence_level TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending', 'evaluated', 'invalid')),
    invalid_reason TEXT,
    realized_date TEXT,
    realized_price REAL,
    realized_return REAL,
    direction_correct INTEGER,
    evaluated_at_utc TEXT,
    top_factors TEXT,
    warnings TEXT,
    challenger_model TEXT,
    challenger_prob_up REAL,
    challenger_expected_return REAL,
    vol_forecast REAL,
    crash_prob REAL,
    crash_threshold REAL,
    range_method TEXT,
    risk_confidence TEXT,
    realized_vol REAL,
    in_range INTEGER,
    crash_occurred INTEGER,
    UNIQUE (as_of_date, horizon, model_version)
);
CREATE INDEX IF NOT EXISTS idx_pred_status ON predictions(status);
CREATE INDEX IF NOT EXISTS idx_pred_h_date ON predictions(horizon, as_of_date);
"""

COLUMNS = ["created_at_utc", "as_of_date", "horizon", "target_date", "reference_price", "prob_up", "prob_down",
           "expected_return", "return_low", "return_high", "clf_model", "calibration", "reg_model", "model_version",
           "data_version", "dataset_version", "training_end", "confidence_level", "status", "invalid_reason",
           "top_factors", "warnings", "challenger_model", "challenger_prob_up", "challenger_expected_return",
           "vol_forecast", "crash_prob", "crash_threshold", "range_method", "risk_confidence"]

# Columnas añadidas después de la primera versión del esquema (migración sin pérdida de datos).
MIGRATIONS = {"vol_forecast": "REAL", "crash_prob": "REAL", "crash_threshold": "REAL", "range_method": "TEXT",
              "risk_confidence": "TEXT", "realized_vol": "REAL", "in_range": "INTEGER", "crash_occurred": "INTEGER"}


class PredictionRegistry:
    def __init__(self, db_path: Path | None = None):
        self.db_path = Path(db_path) if db_path else path("predictions_db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)
            existing = {row[1] for row in c.execute("PRAGMA table_info(predictions)")}
            for col, typ in MIGRATIONS.items():
                if col not in existing:
                    c.execute(f"ALTER TABLE predictions ADD COLUMN {col} {typ}")

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def insert(self, rec: dict) -> tuple[int, bool]:
        """Inserta una predicción. Devuelve (id, creada). Si ya existe (misma fecha/horizonte/versión), no duplica."""
        row = {k: rec.get(k) for k in COLUMNS}
        row["created_at_utc"] = row["created_at_utc"] or utc_now_str()
        for k in ("top_factors", "warnings", "risk_confidence"):
            if row[k] is not None and not isinstance(row[k], str):
                row[k] = json.dumps(row[k], ensure_ascii=False, default=str)
        if row["status"] is None:
            row["status"] = "pending"
        with self._conn() as c:
            cur = c.execute(f"INSERT OR IGNORE INTO predictions ({', '.join(COLUMNS)}) VALUES "
                            f"({', '.join('?' for _ in COLUMNS)})", [row[k] for k in COLUMNS])
            created = cur.rowcount == 1
            rid = c.execute("SELECT id FROM predictions WHERE as_of_date=? AND horizon=? AND model_version=?",
                            (row["as_of_date"], row["horizon"], row["model_version"])).fetchone()[0]
        return int(rid), created

    def frame(self, status: str | None = None, horizon: int | None = None) -> pd.DataFrame:
        q, params = "SELECT * FROM predictions WHERE 1=1", []
        if status:
            q += " AND status=?"
            params.append(status)
        if horizon:
            q += " AND horizon=?"
            params.append(int(horizon))
        with self._conn() as c:
            df = pd.read_sql_query(q + " ORDER BY as_of_date, horizon", c, params=params)
        return df

    def update_matured(self, close: pd.Series) -> int:
        """Evalúa las predicciones pendientes cuyo horizonte ya ha vencido según los datos disponibles.

        El precio realizado es el cierre de la h-ésima sesión posterior a as_of_date en la serie de datos
        (equivale a target_date cuando el calendario coincide con los datos).
        """
        close = close.dropna().sort_index()
        pending = self.frame(status="pending")
        n = 0
        with self._conn() as c:
            for r in pending.itertuples():
                as_of = pd.Timestamp(r.as_of_date)
                if as_of not in close.index:
                    continue
                pos = close.index.get_loc(as_of) + int(r.horizon)
                if pos >= len(close):
                    continue  # horizonte no vencido: sigue pendiente
                rdate = close.index[pos]
                rprice = float(close.iloc[pos])
                rret = rprice / float(r.reference_price) - 1.0
                pred_up = (r.prob_up or 0) > 0.5
                correct = int(pred_up == (rret > 0))
                p0 = close.index.get_loc(as_of)
                lr = np.diff(np.log(close.iloc[p0:pos + 1].values))
                rvol = float(np.sqrt(np.mean(lr ** 2) * 252))
                in_range = (int(r.return_low <= rret <= r.return_high)
                            if pd.notna(r.return_low) and pd.notna(r.return_high) else None)
                crash = int(rret < r.crash_threshold) if pd.notna(r.crash_threshold) else None
                c.execute("UPDATE predictions SET status='evaluated', realized_date=?, realized_price=?, "
                          "realized_return=?, direction_correct=?, evaluated_at_utc=?, realized_vol=?, in_range=?, "
                          "crash_occurred=? WHERE id=?",
                          (str(rdate.date()), rprice, rret, correct, utc_now_str(), rvol, in_range, crash, int(r.id)))
                n += 1
        return n

    def live_metrics(self) -> dict[int, dict]:
        """Métricas SOLO sobre predicciones OFICIALES evaluadas (una por fecha y horizonte; las pendientes y las
        sustituidas por una versión posterior del mismo día se excluyen)."""
        allp = self.frame()
        if allp.empty:
            return {}
        allp["official"] = official_mask(allp)
        df = allp[(allp["status"] == "evaluated") & allp["official"]]
        out = {}
        for h, g in df.groupby("horizon"):
            y = (g["realized_return"] > 0).astype(float).values
            p = np.clip(g["prob_up"].astype(float).values, 1e-3, 1 - 1e-3)
            out[int(h)] = {
                "n_evaluated": int(len(g)),
                "accuracy": float(g["direction_correct"].mean()),
                "brier": float(np.mean((p - y) ** 2)),
                "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
                "mae_return": float(np.mean(np.abs(g["realized_return"] - g["expected_return"]))),
                "range_coverage": float(g["in_range"].mean()) if g["in_range"].notna().any() else None,
                "crashes": int(g["crash_occurred"].fillna(0).sum()),
                "vol_log_error": (float(np.mean(np.abs(np.log(g["realized_vol"].clip(lower=1e-4)) -
                                                       np.log(g["vol_forecast"])))) if g["vol_forecast"].notna().any()
                                  else None),
                "first": str(g["as_of_date"].min()), "last": str(g["as_of_date"].max()),
            }
        for h, g in allp.groupby("horizon"):
            out.setdefault(int(h), {})["n_pending"] = int(((g["status"] == "pending") & g["official"]).sum())
            out[int(h)]["n_invalid"] = int((g["status"] == "invalid").sum())
            out[int(h)]["n_superseded"] = int(((g["status"] != "invalid") & ~g["official"]).sum())
        return out


def official_mask(df: pd.DataFrame) -> pd.Series:
    """Predicción oficial: por (fecha, horizonte), la última NO inválida emitida.

    Si el mismo día se emitió más de una (p. ej. de noche sin la sesión asiática y por la mañana con ella, o tras
    cambiar de versión del modelo), cuenta la más informada. Todas son anteriores a la apertura de la sesión
    objetivo, porque las emitidas después se registran como inválidas. Las demás quedan para auditoría.
    """
    out = pd.Series(False, index=df.index)
    valid = df[df["status"] != "invalid"]
    if valid.empty:
        return out
    last = valid.sort_values("created_at_utc").groupby(["as_of_date", "horizon"]).tail(1).index
    out.loc[last] = True
    return out
