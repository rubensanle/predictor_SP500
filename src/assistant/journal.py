"""Diario de decisiones: foto congelada del contexto al decidir y revisión posterior honesta.

Al registrar una decisión se guarda, sin posibilidad de edición, una foto completa de lo que se sabía en ese
momento (predicciones, fiabilidad, incertidumbre, versión del modelo, simulación) con su huella SHA-256. Al vencer
el plazo, la revisión compara lo que pasó con lo que se esperaba y separa la calidad de la decisión de su
resultado: una buena decisión puede salir mal por azar, y una mala puede salir bien.
"""
from __future__ import annotations

import hashlib
import json

import pandas as pd
from sqlalchemy import and_, insert, select, update

from src.assistant import db

DECISIONS = ("invertir_todo", "invertir_por_tramos", "esperar", "no_invertir", "renta_fija", "cartera_mixta",
             "otra")
DECISION_LABEL = {"invertir_todo": "Invertir todo", "invertir_por_tramos": "Invertir por tramos",
                  "esperar": "Esperar", "no_invertir": "No invertir", "renta_fija": "Renta fija / depósito",
                  "cartera_mixta": "Cartera mixta", "otra": "Otra"}


class JournalError(ValueError):
    pass


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _target_date(as_of: str, horizon_sessions: int) -> str:
    try:
        from src.utils.market_calendar import add_sessions
        return str(pd.Timestamp(add_sessions(pd.Timestamp(as_of), int(horizon_sessions))).date())
    except Exception:  # noqa: BLE001
        return str((pd.Timestamp(as_of) + pd.tseries.offsets.BDay(int(horizon_sessions))).date())


def record_decision(account_id: int, *, amount: float, horizon_sessions: int, decision: str, rationale: str,
                    currency: str = "EUR", asset: str = "S&P 500", risks: list[str] | None = None,
                    sources: list[str] | None = None, simulation: dict | None = None, snapshot: dict | None = None,
                    engine=None) -> dict:
    if decision not in DECISIONS:
        raise JournalError(f"Decisión no válida. Opciones: {', '.join(DECISIONS)}")
    if not 0 < float(amount) <= 1e10:
        raise JournalError("Importe no válido")
    if not 1 <= int(horizon_sessions) <= 252 * 30:
        raise JournalError("Plazo no válido (sesiones bursátiles)")
    if not (rationale or "").strip():
        raise JournalError("Hay que indicar el motivo de la decisión")
    if snapshot is None:
        from src.assistant.predictive import snapshot as take
        snapshot = take()["snapshot"]
    preds = (snapshot.get("predictions") or {}).get("horizons") or {}
    ref = next((v for v in preds.values() if isinstance(v, dict) and v.get("reference_close")), None)
    if not ref:
        raise JournalError("No hay ninguna predicción válida con la que fijar el precio de referencia")
    as_of, ref_price = ref["as_of_date"], float(ref["reference_close"])
    sim = simulation or None
    frozen = {"snapshot": snapshot, "simulation": sim}
    eng = engine or db.get_engine()
    with eng.begin() as c:
        res = c.execute(insert(db.decisions).values(
            account_id=account_id, created_at=db.now_utc(), as_of_date=as_of, asset=asset[:64],
            amount=float(amount), currency=currency[:8], horizon_sessions=int(horizon_sessions),
            target_date=_target_date(as_of, horizon_sessions), decision=decision, rationale=rationale[:5000],
            risks_json=db.dumps(risks or []), sources_json=db.dumps(sources or []), reference_price=ref_price,
            snapshot_json=db.dumps(snapshot), snapshot_sha256=_sha(frozen),
            simulation_json=db.dumps(sim) if sim else None, status="abierta"))
        did = int(res.inserted_primary_key[0])
    return get_decision(account_id, did, engine=eng)


def _view(r) -> dict:
    d = dict(r._mapping)
    snap = db.loads(d.pop("snapshot_json"), {})
    sim = db.loads(d.pop("simulation_json"), None)
    d["integrity_ok"] = _sha({"snapshot": snap, "simulation": sim}) == d["snapshot_sha256"]
    d["snapshot"], d["simulation"] = snap, sim
    d["risks"] = db.loads(d.pop("risks_json"), []) or []
    d["sources"] = db.loads(d.pop("sources_json"), []) or []
    d["review"] = db.loads(d.pop("review_json"), None)
    d["decision_label"] = DECISION_LABEL.get(d["decision"], d["decision"])
    return d


def get_decision(account_id: int, decision_id: int, engine=None) -> dict:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        r = c.execute(select(db.decisions).where(and_(db.decisions.c.id == decision_id,
                                                      db.decisions.c.account_id == account_id))).first()
    if r is None:
        raise JournalError("Decisión no encontrada")
    return _view(r)


def list_decisions(account_id: int, engine=None) -> list[dict]:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        rows = c.execute(select(db.decisions).where(db.decisions.c.account_id == account_id)
                         .order_by(db.decisions.c.id.desc())).fetchall()
    return [_view(r) for r in rows]


def _close_on(date: str, closes: pd.Series) -> tuple[str, float] | None:
    if closes is None or closes.empty:
        return None
    t = pd.Timestamp(date)
    s = closes[closes.index >= t]
    if s.empty:
        return None
    return str(s.index[0].date()), float(s.iloc[0])


def review_decision(account_id: int, decision_id: int, notes: str = "", closes: pd.Series | None = None,
                    engine=None) -> dict:
    """Compara el resultado con lo esperado al decidir. Solo cuando el plazo ya ha vencido."""
    d = get_decision(account_id, decision_id, engine)
    if closes is None:
        from src.inference.service import closes_from_registry
        closes = closes_from_registry()
    hit = _close_on(d["target_date"], closes)
    if hit is None:
        raise JournalError(f"El plazo vence el {d['target_date']}: todavía no hay cierre con el que revisarla")
    real_date, real_price = hit
    ret = real_price / d["reference_price"] - 1
    preds = (d["snapshot"].get("predictions") or {}).get("horizons") or {}
    hs = [int(k) for k, v in preds.items() if isinstance(v, dict) and v.get("prob_up") is not None]
    expected = {}
    if hs:
        hk = min(hs, key=lambda x: abs(x - d["horizon_sessions"]))
        p = preds[str(hk)]
        lo, hi = (p.get("range80_return") or [None, None])
        expected = {"horizon_used": hk, "prob_up": p.get("prob_up"), "expected_return": p.get("expected_return"),
                    "range80": [lo, hi], "direction_reliability": p.get("direction_reliability"),
                    "same_horizon": hk == d["horizon_sessions"]}
        if lo is not None and hi is not None and hk == d["horizon_sessions"]:
            expected["inside_range80"] = bool(lo <= ret <= hi)
    sim_pos = None
    sim = d.get("simulation") or {}
    for s in sim.get("strategies", []) if isinstance(sim, dict) else []:
        pct = s.get("final_net") or {}
        inv = sim.get("invested_total") or d["amount"]
        if pct:
            outcome = inv * (1 + ret)
            below = [k for k, v in pct.items() if v <= outcome]
            sim_pos = {"strategy": s.get("strategy"), "outcome_vs_percentiles": below[-1] if below else "< p5",
                       "note": "Posición aproximada del resultado del índice (sin costes ni dividendos) frente a los "
                               "percentiles simulados de la primera estrategia."}
            break
    review = {"reviewed_at_utc": db.now_utc(), "realized_date": real_date, "realized_close": real_price,
              "index_return": ret, "expected_at_decision": expected, "simulation_position": sim_pos,
              "user_notes": (notes or "")[:3000],
              "reminder": "Revisa la decisión por la información y el razonamiento que tenía entonces, no solo por el "
                          "resultado: con un 60 % de probabilidad de subida, 4 de cada 10 veces baja."}
    eng = engine or db.get_engine()
    with eng.begin() as c:
        c.execute(update(db.decisions).where(and_(db.decisions.c.id == decision_id,
                                                  db.decisions.c.account_id == account_id)).values(
            review_json=db.dumps(review), reviewed_at=db.now_utc(), status="revisada"))
    return get_decision(account_id, decision_id, engine)


def due_for_review(account_id: int, today: str | None = None, engine=None) -> list[dict]:
    today = today or str(pd.Timestamp.now(tz="Europe/Madrid").date())
    return [d for d in list_decisions(account_id, engine) if d["status"] == "abierta" and d["target_date"] < today]
