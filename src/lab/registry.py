"""Hipótesis, experimentos y versiones de los aumentos adoptados (aprobación explícita y reversión).

Flujo: hipótesis (propuesta) → comprobación de datos → experimento con especificación congelada (SHA-256) →
resultado frente a la regla LAB-1 → **aprobación explícita de un administrador** desde la interfaz local →
entrada activa en `models/adopted.json`. Cada cambio guarda una copia versionada del fichero anterior en
`models/adopted_versions/`, así que se puede desactivar un aumento o volver a cualquier versión previa.
El asistente conversacional NO tiene acceso a adoptar, revertir ni restaurar: solo propone y consulta.
"""
from __future__ import annotations

import json
import shutil

from sqlalchemy import and_, insert, select, update

from src.assistant import db
from src.lab import apply as lab_apply
from src.utils.config import path

HYP_STATUS = ("propuesta", "datos_verificados", "datos_insuficientes", "en_experimento", "supera_regla",
              "no_supera_regla", "adoptada", "revertida", "descartada")


class LabError(ValueError):
    pass


# ---------------------------------------------------------------------------------------------- hipótesis
def create_hypothesis(account_id: int, kind: str, title: str, rationale: str, variable_spec: dict | None = None,
                      source_doc_ids: list[int] | None = None, engine=None) -> int:
    if kind not in ("variable", "hipotesis", "observacion"):
        raise LabError("kind debe ser variable, hipotesis u observacion")
    if variable_spec:
        from src.lab.variables import validate_spec
        variable_spec = validate_spec(variable_spec)
    eng = engine or db.get_engine()
    ts = db.now_utc()
    with eng.begin() as c:
        res = c.execute(insert(db.hypotheses).values(
            account_id=account_id, created_at=ts, updated_at=ts, kind=kind, title=title[:300],
            rationale=rationale[:5000], source_doc_ids_json=db.dumps(source_doc_ids or []),
            variable_spec_json=db.dumps(variable_spec) if variable_spec else None, status="propuesta"))
        return int(res.inserted_primary_key[0])


def _hyp_view(r) -> dict:
    d = dict(r._mapping)
    d["variable_spec"] = db.loads(d.pop("variable_spec_json"), None)
    d["data_check"] = db.loads(d.pop("data_check_json"), None)
    d["source_doc_ids"] = db.loads(d.pop("source_doc_ids_json"), []) or []
    return d


def list_hypotheses(account_id: int, engine=None) -> list[dict]:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        rows = c.execute(select(db.hypotheses).where(db.hypotheses.c.account_id == account_id)
                         .order_by(db.hypotheses.c.id.desc())).fetchall()
    return [_hyp_view(r) for r in rows]


def get_hypothesis(account_id: int, hyp_id: int, engine=None) -> dict:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        r = c.execute(select(db.hypotheses).where(and_(db.hypotheses.c.id == hyp_id,
                                                       db.hypotheses.c.account_id == account_id))).first()
    if r is None:
        raise LabError("Hipótesis no encontrada")
    return _hyp_view(r)


def _set_hyp(c, hyp_id: int, **vals) -> None:
    c.execute(update(db.hypotheses).where(db.hypotheses.c.id == hyp_id).values(updated_at=db.now_utc(), **vals))


def check_data(account_id: int, hyp_id: int, engine=None) -> dict:
    from src.lab.variables import data_check
    h = get_hypothesis(account_id, hyp_id, engine)
    if not h["variable_spec"]:
        raise LabError("La hipótesis no define una variable medible: añade su especificación")
    try:
        chk = data_check(h["variable_spec"])
    except Exception as exc:  # noqa: BLE001
        chk = {"passes_data_check": False, "error": str(exc)}
    eng = engine or db.get_engine()
    with eng.begin() as c:
        _set_hyp(c, hyp_id, data_check_json=db.dumps(chk),
                 status="datos_verificados" if chk.get("passes_data_check") else "datos_insuficientes")
    return chk


# ---------------------------------------------------------------------------------------------- experimentos
def create_experiment(account_id: int, hyp_id: int, horizons: list[int] | None = None,
                      targets: list[str] | None = None, engine=None) -> dict:
    from src.lab.experiment import freeze
    h = get_hypothesis(account_id, hyp_id, engine)
    if h["status"] not in ("datos_verificados", "supera_regla", "no_supera_regla"):
        raise LabError("Primero hay que comprobar que la variable tiene datos suficientes")
    spec, sha = freeze({"hypothesis_id": hyp_id, "variable": h["variable_spec"],
                        "horizons": horizons or [1, 5, 20, 60], "targets": targets or ["clf", "reg"]})
    eng = engine or db.get_engine()
    with eng.begin() as c:
        res = c.execute(insert(db.experiments).values(
            hypothesis_id=hyp_id, account_id=account_id, created_at=db.now_utc(), status="en_cola",
            spec_json=db.dumps(spec), spec_sha256=sha))
        _set_hyp(c, hyp_id, status="en_experimento")
        return {"id": int(res.inserted_primary_key[0]), "spec_sha256": sha}


def _exp_view(r) -> dict:
    d = dict(r._mapping)
    d["spec"] = db.loads(d.pop("spec_json"), {})
    d["result"] = db.loads(d.pop("result_json"), None)
    return d


def get_experiment(account_id: int | None, exp_id: int, engine=None) -> dict:
    eng = engine or db.get_engine()
    cond = db.experiments.c.id == exp_id
    if account_id is not None:
        cond = and_(cond, db.experiments.c.account_id == account_id)
    with eng.connect() as c:
        r = c.execute(select(db.experiments).where(cond)).first()
    if r is None:
        raise LabError("Experimento no encontrado")
    return _exp_view(r)


def list_experiments(account_id: int | None = None, engine=None) -> list[dict]:
    eng = engine or db.get_engine()
    q = select(db.experiments).order_by(db.experiments.c.id.desc())
    if account_id is not None:
        q = q.where(db.experiments.c.account_id == account_id)
    with eng.connect() as c:
        return [_exp_view(r) for r in c.execute(q).fetchall()]


def run_experiment(account_id: int | None, exp_id: int, engine=None, oos=None, feature=None) -> dict:
    """Ejecuta un experimento en cola. Verifica que la especificación no se ha alterado desde que se congeló."""
    from src.lab.experiment import run_lab1
    exp = get_experiment(account_id, exp_id, engine)
    if exp["status"] not in ("en_cola", "fallido"):
        raise LabError(f"El experimento está en estado {exp['status']}")
    import hashlib
    import json as _json

    from src.lab.experiment import rule
    stored = exp["spec"]
    blob = _json.dumps(stored, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    if hashlib.sha256(blob).hexdigest() != exp["spec_sha256"] or stored.get("rule") != rule():
        raise LabError("La especificación o la regla cambiaron después de congelarla: crea un experimento nuevo")
    spec = {k: v for k, v in stored.items() if k != "rule"}
    eng = engine or db.get_engine()
    with eng.begin() as c:
        c.execute(update(db.experiments).where(db.experiments.c.id == exp_id).values(status="en_curso"))
    try:
        result = run_lab1(spec, oos=oos, feature=feature)
        status, error = "terminado", None
    except Exception as exc:  # noqa: BLE001
        result, status, error = None, "fallido", f"{type(exc).__name__}: {exc}"
    with eng.begin() as c:
        c.execute(update(db.experiments).where(db.experiments.c.id == exp_id).values(
            status=status, result_json=db.dumps(result) if result else None, error=error,
            finished_at=db.now_utc()))
        if result:
            passed = any(result["summary"].values())
            _set_hyp(c, exp["hypothesis_id"], status="supera_regla" if passed else "no_supera_regla")
    return get_experiment(account_id, exp_id, engine)


# ---------------------------------------------------------------------------------------------- versiones
def versions_dir():
    d = path("models") / "adopted_versions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _write_adopted(data: dict, event: dict) -> str:
    """Guarda una copia del fichero actual y escribe el nuevo con el evento en el historial."""
    p = lab_apply.adopted_path()
    stamp = db.now_utc().replace(":", "").replace("-", "")
    backup = None
    if p.exists():
        backup = versions_dir() / f"adopted_{stamp}.json"
        n = 1
        while backup.exists():
            backup = versions_dir() / f"adopted_{stamp}_{n}.json"
            n += 1
        shutil.copy2(p, backup)
    data.setdefault("history", []).append({**event, "at": db.now_utc(), "previous_version": backup.name if backup else None})
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(p)
    return backup.name if backup else ""


def list_versions() -> list[str]:
    return sorted(x.name for x in versions_dir().glob("adopted_*.json"))


def adopt(exp_id: int, horizon: int, target: str, approved_by: str, is_admin: bool, confirm_text: str,
          engine=None, oos=None, feature=None) -> dict:
    """Activa en producción un aumento que superó la regla. Solo administradores y con confirmación escrita."""
    from src.lab.experiment import final_coefficients
    from src.lab.variables import load_variable
    if not is_admin:
        raise LabError("Solo un administrador puede aprobar cambios en producción")
    if confirm_text.strip().upper() != "APROBAR":
        raise LabError("Escribe APROBAR para confirmar el cambio en producción")
    exp = get_experiment(None, exp_id, engine)
    if exp["status"] != "terminado" or not exp["result"]:
        raise LabError("El experimento no ha terminado")
    key = f"h{int(horizon)}_{target}"
    r = exp["result"]["results"].get(key)
    if not r or not r.get("passes_rule"):
        raise LabError("Ese resultado no supera la regla LAB-1: no se puede adoptar")
    var = exp["spec"]["variable"]
    if var.get("source") != "panel":
        raise LabError("La variable no está en el dataset diario: hay que añadirla antes a la ingesta "
                       "(configs/sources.yaml) y repetir el experimento con la columna resultante")
    if feature is None:
        feature, _ = load_variable(var)
    fc = final_coefficients(int(horizon), target, feature, oos)
    entry = {"id": f"lab{exp_id}-{key}", "experiment_id": exp_id, "spec_sha256": exp["spec_sha256"],
             "rule_version": exp["result"]["rule_version"], "horizon": int(horizon), "target": target,
             "column": var["column"], "transform": var.get("transform", "level"), **fc,
             "max_staleness_sessions": int(exp["spec"]["rule"].get("max_staleness_sessions") or 5),
             "validation": {k: r["validation"].get(k) for k in ("improvement_pct", "share_years_improved")},
             "p_holm": r["p_holm"], "active": True, "approved_by": approved_by, "approved_at": db.now_utc()}
    if entry["transform"] != "level":
        raise LabError("Solo se pueden adoptar variables en nivel (la transformación debe existir como columna del "
                       "dataset para calcularse igual en producción)")
    data = lab_apply.load_adopted()
    if any(e["id"] == entry["id"] and e.get("active") for e in data["entries"]):
        raise LabError("Ese aumento ya está activo")
    data["entries"] = [e for e in data["entries"] if e["id"] != entry["id"]] + [entry]
    backup = _write_adopted(data, {"action": "adopt", "entry": entry["id"], "by": approved_by})
    eng = engine or db.get_engine()
    with eng.begin() as c:
        c.execute(update(db.experiments).where(db.experiments.c.id == exp_id).values(
            decision="aprobado", decided_by=approved_by, decided_at=db.now_utc()))
        _set_hyp(c, exp["hypothesis_id"], status="adoptada")
    return {"entry": entry, "previous_version": backup}


def revert(entry_id: str, by: str, is_admin: bool, engine=None) -> dict:
    if not is_admin:
        raise LabError("Solo un administrador puede revertir cambios en producción")
    data = lab_apply.load_adopted()
    hit = [e for e in data["entries"] if e["id"] == entry_id and e.get("active")]
    if not hit:
        raise LabError("No hay ningún aumento activo con ese identificador")
    for e in data["entries"]:
        if e["id"] == entry_id:
            e["active"] = False
            e["reverted_by"], e["reverted_at"] = by, db.now_utc()
    backup = _write_adopted(data, {"action": "revert", "entry": entry_id, "by": by})
    eng = engine or db.get_engine()
    with eng.begin() as c:
        c.execute(update(db.experiments).where(db.experiments.c.id == hit[0]["experiment_id"]).values(
            decision="revertido", decided_by=by, decided_at=db.now_utc()))
    return {"reverted": entry_id, "previous_version": backup}


def rollback(version_name: str, by: str, is_admin: bool) -> dict:
    """Restaura una versión anterior completa de models/adopted.json (guardando antes la actual)."""
    if not is_admin:
        raise LabError("Solo un administrador puede restaurar versiones")
    src = versions_dir() / version_name
    if "/" in version_name or "\\" in version_name or not src.exists():
        raise LabError("Versión no encontrada")
    data = json.loads(src.read_text(encoding="utf-8"))
    data.setdefault("entries", [])
    data["history"] = lab_apply.load_adopted().get("history", [])  # el historial no se pierde al restaurar
    backup = _write_adopted(data, {"action": "rollback", "to": version_name, "by": by})
    return {"restored": version_name, "previous_version": backup}
