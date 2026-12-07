"""Tests de persistencia del registro de predicciones y de la monitorización."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.inference.registry import PredictionRegistry
from src.monitoring import health


def _rec(as_of, h, p_up, price=100.0, version="v1"):
    return {"as_of_date": as_of, "horizon": h, "target_date": as_of, "reference_price": price, "prob_up": p_up,
            "prob_down": 1 - p_up, "expected_return": 0.001, "model_version": version, "status": "pending",
            "top_factors": {"selected": []}, "warnings": []}


def test_insert_dedup_and_evaluate(tmp_path):
    reg = PredictionRegistry(tmp_path / "p.db")
    rid, created = reg.insert(_rec("2024-01-02", 1, 0.6))
    rid2, created2 = reg.insert(_rec("2024-01-02", 1, 0.9))
    assert created and not created2 and rid == rid2  # sin duplicados
    reg.insert(_rec("2024-01-02", 5, 0.4))
    reg.insert({**_rec("2024-01-03", 1, 0.5), "status": "invalid", "invalid_reason": "datos"})
    close = pd.Series([100.0, 101.0, 99.0], index=pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]))
    n = reg.update_matured(close)
    assert n == 1  # h=5 aún no vence; la inválida no se evalúa
    df = reg.frame()
    ev = df[df["status"] == "evaluated"].iloc[0]
    assert abs(ev["realized_return"] - 0.01) < 1e-12 and ev["direction_correct"] == 1 and ev["realized_date"] == "2024-01-03"
    live = reg.live_metrics()
    assert live[1]["n_evaluated"] == 1 and live[1]["accuracy"] == 1.0 and live[1]["n_invalid"] == 1
    assert live[5]["n_pending"] == 1 and "n_evaluated" not in live[5]  # pendientes no cuentan


def test_psi():
    rng = np.random.default_rng(0)
    a = rng.normal(0, 1, 5000)
    assert health.psi(a, rng.normal(0, 1, 200)) < 0.1
    assert health.psi(a, rng.normal(2, 1, 200)) > 0.5


def test_freshness_critical_blocks(monkeypatch):
    monkeypatch.setattr(health, "read_json", lambda p, default=None: {
        "last_session_in_data": "2024-01-02", "columns": {"GSPC_close": "2024-01-02", "VIX_close": "2024-01-02"}})
    checks = health.check_freshness(now_utc=pd.Timestamp("2024-01-10 23:00", tz="UTC"))
    assert checks[0]["status"] == "critical" and checks[0]["details"]["lag"] >= 2
    ok = health.check_freshness(now_utc=pd.Timestamp("2024-01-02 23:00", tz="UTC"))
    assert ok[0]["status"] == "ok"


def test_official_prediction_one_per_day(tmp_path):
    """Si el mismo día se emiten varias predicciones (otra versión, o con más datos), solo cuenta la última válida."""
    from src.inference.registry import official_mask
    reg = PredictionRegistry(tmp_path / "p.db")
    reg.insert({**_rec("2024-01-02", 1, 0.40, version="v1"), "created_at_utc": "2024-01-02T22:00:00Z"})
    reg.insert({**_rec("2024-01-02", 1, 0.70, version="v2"), "created_at_utc": "2024-01-03T10:00:00Z"})
    reg.insert({**_rec("2024-01-02", 1, 0.10, version="v3"), "created_at_utc": "2024-01-03T16:00:00Z",
                "status": "invalid", "invalid_reason": "tras la apertura"})
    close = pd.Series([100.0, 101.0], index=pd.to_datetime(["2024-01-02", "2024-01-03"]))
    reg.update_matured(close)
    df = reg.frame()
    off = official_mask(df)
    assert df.loc[off, "model_version"].tolist() == ["v2"]  # la última válida; la inválida no cuenta
    live = reg.live_metrics()
    assert live[1]["n_evaluated"] == 1 and live[1]["accuracy"] == 1.0 and live[1]["n_superseded"] == 1
