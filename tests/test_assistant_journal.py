"""Diario de decisiones: foto congelada con huella, aislamiento por cuenta y revisión al vencer."""
from __future__ import annotations

import pandas as pd
import pytest

from src.assistant import accounts, db, journal
from src.assistant.journal import JournalError

PW = "clave-segura-123"
SNAP = {"predictions": {"horizons": {"5": {"as_of_date": "2026-12-01", "reference_close": 7000.0, "prob_up": 0.58,
                                           "expected_return": 0.004, "range80_return": [-0.03, 0.035],
                                           "direction_reliability": "Fiabilidad limitada"}}},
        "model": {"version": "vTEST"}}


@pytest.fixture()
def eng(tmp_path):
    e = db.get_engine(f"sqlite:///{(tmp_path / 'j.db').as_posix()}")
    yield e
    e.dispose()


def test_record_review_and_integrity(eng):
    a = accounts.register("diarista", PW, engine=eng)
    b = accounts.register("otra_persona", PW, engine=eng)
    sim = {"invested_total": 10000, "strategies": [{"strategy": "Invertir todo hoy",
                                                    "final_net": {"p5": 9500, "p50": 10050, "p95": 10600}}]}
    d = journal.record_decision(a.id, amount=10000, horizon_sessions=5, decision="invertir_todo",
                                rationale="Horizonte largo", risks=["caída a corto plazo"], simulation=sim,
                                snapshot=SNAP, engine=eng)
    assert d["integrity_ok"] and d["status"] == "abierta" and d["reference_price"] == 7000.0
    assert d["target_date"] > d["as_of_date"]
    with pytest.raises(JournalError):
        journal.get_decision(b.id, d["id"], engine=eng)
    assert journal.list_decisions(b.id, engine=eng) == []

    early = pd.Series([7010.0], index=pd.to_datetime(["2026-12-02"]))
    with pytest.raises(JournalError, match="todavía"):
        journal.review_decision(a.id, d["id"], closes=early, engine=eng)
    closes = pd.Series([7010.0, 7140.0], index=pd.to_datetime(["2026-12-02", d["target_date"]]))
    r = journal.review_decision(a.id, d["id"], notes="Salió bien", closes=closes, engine=eng)
    rev = r["review"]
    assert r["status"] == "revisada" and rev["index_return"] == pytest.approx(0.02)
    assert rev["expected_at_decision"]["inside_range80"] is True
    assert rev["simulation_position"]["outcome_vs_percentiles"] == "p50"
    assert r["integrity_ok"]

    with eng.begin() as c:  # alterar la foto congelada se detecta
        c.execute(db.decisions.update().where(db.decisions.c.id == d["id"]).values(
            snapshot_json=db.dumps({**SNAP, "model": {"version": "manipulada"}})))
    assert journal.get_decision(a.id, d["id"], engine=eng)["integrity_ok"] is False


def test_validation(eng):
    a = accounts.register("validador", PW, engine=eng)
    base = dict(amount=1000, horizon_sessions=20, decision="esperar", rationale="x", snapshot=SNAP, engine=eng)
    with pytest.raises(JournalError):
        journal.record_decision(a.id, **{**base, "decision": "apostar"})
    with pytest.raises(JournalError):
        journal.record_decision(a.id, **{**base, "rationale": "  "})
    with pytest.raises(JournalError):
        journal.record_decision(a.id, **{**base, "snapshot": {"predictions": {"horizons": {}}}})
